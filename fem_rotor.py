"""Rotating-part stress analysis — in-house finite-element solver (SolidWorks Simulation not available).

Method: one periodic sector from STEP (gmsh OCC), linear tetrahedral (P1) elements, linear elastic,
centrifugal body force ρω²r. Cyclic symmetry on the sector side faces (u_B = R·u_A); shaft bore held
(radially free). Optional thermal load (FEA_THERMAL=1, turbine) and modal analysis (Campbell, see campbell.py).
Usage: py -X utf8 fem_rotor.py impeller_v5 | turbine_v5 | impeller_v4 | turbine_v4 | turbine_in713c
"""
import math
import os
import sys
import time

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "fea")
os.makedirs(OUT, exist_ok=True)

PARTS = {
    # name: (STEP, sector angle°, start angle°, mesh size mm, fine size mm, E Pa, ν, ρ kg/m³, material)
    "impeller_v4": ("cad_v2/step/Compressor_Impeller.step", 30.0, -7.5, 0.45, 0.2, 71.7e9, 0.33, 2810.0, "7075-T6"),
    "turbine_v4": ("cad_v2/step/Turbine.step", 9.0, -4.5, 0.25, 0.08, 193e9, 0.29, 8000.0, "AISI 304 (CAD)"),
}
# Production material: cast Inconel 713C (ρ 7910, E ~200 GPa at room temperature / ~170 GPa at 650 °C).
# Centrifugal stress scales mainly with ρ; E only affects displacement.
PARTS["turbine_in713c"] = (PARTS["turbine_v4"][0], 9.0, -4.5,
                           float(os.environ.get("FEA_H", PARTS["turbine_v4"][3])),
                           float(os.environ.get("FEA_HI", PARTS["turbine_v4"][4])),
                           170e9, 0.30, 7910.0, "Inconel 713C (E at 650 °C)")
# v5 manufacturing model: impeller with hub boss (cad_v5); turbine geometry unchanged
PARTS["impeller_v5"] = ("cad_v5/step/Compressor_Impeller.step",) + PARTS["impeller_v4"][1:]
PARTS["turbine_v5"] = ("cad_v5/step/Turbine.step",) + PARTS["turbine_in713c"][1:]
RPM = int(os.environ.get("FEA_RPM", 103470))
BORE = 4.0                     # mm


def sector_mesh(step, dth, a0, h, h_fine):
    import gmsh
    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    gmsh.option.setString("Geometry.OCCTargetUnit", "MM")
    occ = gmsh.model.occ
    imp = occ.importShapes(os.path.join(HERE, step))
    occ.synchronize()
    xmin, ymin, zmin, xmax, ymax, zmax = gmsh.model.getBoundingBox(-1, -1)
    rmax = max(abs(ymin), abs(ymax), abs(zmin), abs(zmax)) + 2
    rect = occ.addRectangle(xmin - 1, 0, 0, xmax - xmin + 2, rmax)
    occ.rotate([(2, rect)], 0, 0, 0, 1, 0, 0, math.radians(a0))
    wedge = [e for e in occ.revolve([(2, rect)], 0, 0, 0, 1, 0, 0, math.radians(dth)) if e[0] == 3]
    sec, _ = occ.intersect([e for e in imp if e[0] == 3], wedge)
    occ.synchronize()
    vols = [e for e in sec if e[0] == 3]
    if len(vols) > 1:
        fus, _ = occ.fuse([vols[0]], vols[1:]); occ.synchronize(); vols = [e for e in fus if e[0] == 3]

    def angle(tag):
        x, y, z = occ.getCenterOfMass(2, tag)
        return math.degrees(math.atan2(z, y)), (x, y, z)
    A, B = [], []
    for _, tag in gmsh.model.getBoundary(vols, oriented=False):
        phi, c = angle(tag)
        # planar side face: all corners of the surface at the same angle
        pts = gmsh.model.getBoundary([(2, tag)], recursive=True)
        angs = []
        for _, pt in pts:
            px, py, pz = gmsh.model.getValue(0, pt, [])
            if math.hypot(py, pz) > 1e-6:
                angs.append(math.degrees(math.atan2(pz, py)))
        if angs and max(abs(a - a0) for a in angs) < 1e-3:
            A.append((tag, c))
        elif angs and max(abs(a - (a0 + dth)) for a in angs) < 1e-3:
            B.append((tag, c))
    th = math.radians(dth)
    rot = lambda c: (c[0], c[1] * math.cos(th) - c[2] * math.sin(th), c[1] * math.sin(th) + c[2] * math.cos(th))
    pairs = []
    for tb, cb in B:
        best = min(A, key=lambda a: sum((p - q) ** 2 for p, q in zip(rot(a[1]), cb)))
        pairs.append((tb, best[0]))
    T = [1, 0, 0, 0, 0, math.cos(th), -math.sin(th), 0, 0, math.sin(th), math.cos(th), 0, 0, 0, 0, 1]
    gmsh.model.mesh.setPeriodic(2, [b for b, _ in pairs], [a for _, a in pairs], T)

    # thin regions (blades): curvature-based refinement and small elements near the blades
    gmsh.option.setNumber("Mesh.MeshSizeMax", h)
    gmsh.option.setNumber("Mesh.MeshSizeMin", h_fine)
    gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", 16)
    gmsh.option.setNumber("Mesh.Algorithm3D", 10)
    gmsh.option.setNumber("General.NumThreads", 4)
    gmsh.model.mesh.generate(3)
    ntag, xyz, _ = gmsh.model.mesh.getNodes()
    idx = {t: i for i, t in enumerate(ntag)}
    xyz = xyz.reshape(-1, 3) * 1e-3
    et, en = gmsh.model.mesh.getElementsByType(4)
    tets = np.array([idx[t] for t in en]).reshape(-1, 4)
    master = {}
    for tb, ta in pairs:
        _, nt, nm, _ = gmsh.model.mesh.getPeriodicNodes(2, tb, includeHighOrderNodes=False)
        for s, m in zip(nt, nm):
            master[idx[s]] = idx[m]
    gmsh.finalize()
    return xyz, tets, master, len(A), len(B)


def solve(name, modal=False, rpms=None):
    step, dth, a0, h, hi, E, nu, rho, mat = PARTS[name]
    t0 = time.time()
    xyz, tets, master, nA, nB = sector_mesh(step, dth, a0, h, hi)
    n = len(xyz)
    print(f"[{name}] mesh: {len(tets)} elements, {n} nodes, side faces {nA}/{nB}, periodic nodes {len(master)} ({time.time()-t0:.0f} s)")

    # --- P1 tetrahedral stiffness (vectorised)
    X = xyz[tets]                                     # (ne,4,3)
    Jm = np.stack([X[:, 1] - X[:, 0], X[:, 2] - X[:, 0], X[:, 3] - X[:, 0]], axis=1)   # (ne,3,3) rows: edges
    det = np.linalg.det(Jm)
    if (det < 0).any():                                # fix inverted elements
        neg = det < 0
        tets[neg] = tets[neg][:, [0, 2, 1, 3]]
        X = xyz[tets]
        Jm = np.stack([X[:, 1] - X[:, 0], X[:, 2] - X[:, 0], X[:, 3] - X[:, 0]], axis=1)
        det = np.linalg.det(Jm)
    V = det / 6.0
    inv = np.linalg.inv(Jm)                            # gradN = inv @ [[-1,1,0,0],[-1,0,1,0],[-1,0,0,1]]
    dN = np.einsum("eij,jk->eik", inv, np.array([[-1, 1, 0, 0], [-1, 0, 1, 0], [-1, 0, 0, 1]], float))  # (ne,3,4)
    ne = len(tets)
    Bm = np.zeros((ne, 6, 12))
    for a in range(4):
        bx, by, bz = dN[:, 0, a], dN[:, 1, a], dN[:, 2, a]
        c = 3 * a
        Bm[:, 0, c] = bx; Bm[:, 1, c + 1] = by; Bm[:, 2, c + 2] = bz
        Bm[:, 3, c] = by; Bm[:, 3, c + 1] = bx
        Bm[:, 4, c + 1] = bz; Bm[:, 4, c + 2] = by
        Bm[:, 5, c] = bz; Bm[:, 5, c + 2] = bx
    lam, mu = E * nu / ((1 + nu) * (1 - 2 * nu)), E / (2 * (1 + nu))
    D = np.zeros((6, 6)); D[:3, :3] = lam; D[np.arange(3), np.arange(3)] += 2 * mu; D[np.arange(3, 6), np.arange(3, 6)] = mu
    Ke = np.einsum("eki,kl,elj->eij", Bm, D, Bm) * V[:, None, None]
    dofs = (3 * tets[:, :, None] + np.arange(3)).reshape(ne, 12)
    K = sp.coo_matrix((Ke.ravel(), (np.repeat(dofs, 12, axis=1).ravel(), np.tile(dofs, (1, 12)).ravel())),
                      shape=(3 * n, 3 * n)).tocsr()
    # --- centrifugal load (lumped mass)
    om = 2 * math.pi * RPM / 60
    f = np.zeros(3 * n)
    for a in range(4):
        nd = tets[:, a]
        np.add.at(f, 3 * nd + 1, rho * om ** 2 * V / 4 * xyz[nd, 1])
        np.add.at(f, 3 * nd + 2, rho * om ** 2 * V / 4 * xyz[nd, 2])
    # --- thermal load (FEA_THERMAL=1, turbine only): T(r) = bore 450 °C -> rim (r=20) 600 °C parabolic, blade 650 °C
    #     ΔT relative to the bore temperature (uniform expansion is stress-free; the axial restraint at the bore
    #     must not create artificial stress)
    TH = None
    if os.environ.get("FEA_THERMAL") == "1" and name.startswith("turbine"):
        alpha = 14.0e-6
        cen0 = X.mean(axis=1)
        rce = np.hypot(cen0[:, 1], cen0[:, 2]) * 1e3
        Tm_ = np.where(rce <= 20.0, 450 + 150 * np.clip((rce - 4.0) / 16.0, 0, 1) ** 2,
                       600 + 50 * np.clip((rce - 20.0) / 2.0, 0, 1))
        dT = Tm_ - 450.0
        eth = np.zeros((ne, 6)); eth[:, :3] = (alpha * dT)[:, None]
        fe_th = np.einsum("eki,kl,el->ei", Bm, D, eth) * V[:, None]
        np.add.at(f, dofs.ravel(), fe_th.ravel())
        TH = eth
    # --- constraints: shaft bore, cyclic symmetry
    r = np.hypot(xyz[:, 1], xyz[:, 2])
    held = r < (BORE + 0.02) * 1e-3
    th = math.radians(dth)
    Rm = np.array([[1, 0, 0], [0, math.cos(th), -math.sin(th)], [0, math.sin(th), math.cos(th)]])
    # bore nodes: only radially free (held axially and circumferentially) -> u = e_r·q
    # (full fixing would stop the hoop growth of the bore and under-predict the bore stress)
    col = -np.ones(n, int)
    k = 0
    for i in range(n):
        if i not in master:
            col[i] = k
            k += 1 if held[i] else 3
    rows, cols, vals = [], [], []

    def link(i, m, Rmat):
        if held[m]:
            er = np.array([0.0, xyz[m, 1], xyz[m, 2]]) / r[m]
            v = Rmat @ er
            for p in range(3):
                rows.append(3 * i + p); cols.append(col[m]); vals.append(v[p])
        else:
            for p in range(3):
                for q in range(3):
                    if Rmat[p, q] != 0:
                        rows.append(3 * i + p); cols.append(col[m] + q); vals.append(Rmat[p, q])
    for i in range(n):
        if i in master:
            link(i, master[i], Rm)
        else:
            link(i, i, np.eye(3))
    Tm = sp.csr_matrix((vals, (rows, cols)), shape=(3 * n, k))
    Kr = (Tm.T @ K @ Tm).tocsc()
    fr = Tm.T @ f
    t1 = time.time()
    q = spla.spsolve(Kr, fr)
    u = Tm @ q
    print(f"[{name}] solved: {k} degrees of freedom, {time.time()-t1:.0f} s")
    # --- stresses
    ue = u[dofs]
    sig = np.einsum("ij,ejk,ek->ei", D, Bm, ue)
    if TH is not None:
        sig = sig - TH @ D.T                       # σ = D (ε - ε_th)
        out_name = name + "_thermal"
    else:
        out_name = name + (f"_{RPM}" if RPM != 103470 else "")
    sx, sy, sz, txy, tyz, txz = sig.T
    vm = np.sqrt(0.5 * ((sx - sy) ** 2 + (sy - sz) ** 2 + (sz - sx) ** 2) + 3 * (txy ** 2 + tyz ** 2 + txz ** 2))
    cen = X.mean(axis=1)
    rc = np.hypot(cen[:, 1], cen[:, 2])
    imax = int(np.argmax(vm))
    p995 = np.percentile(vm, 99.5)
    ures = np.linalg.norm(u.reshape(-1, 3), axis=1).max()
    lines = [f"{name} ({mat}) @ {RPM} rpm — sector {dth}°, {ne} elements",
             f"  von Mises max            : {vm.max()/1e6:8.1f} MPa  (x = {cen[imax,0]*1e3:.1f} mm, r = {rc[imax]*1e3:.1f} mm)",
             f"  von Mises 99.5 % value   : {p995/1e6:8.1f} MPa  (free of singular points)",
             f"  max. displacement        : {ures*1e3:8.4f} mm"]
    # regional maxima (radius bands)
    for r0, r1, nm in REGIONS[name]:
        msk = (rc >= r0 * 1e-3) & (rc < r1 * 1e-3)
        if msk.any():
            lines.append(f"  {nm:<24}: {np.percentile(vm[msk], 99.5)/1e6:8.1f} MPa (99.5 %), mean {vm[msk].mean()/1e6:.1f} MPa")
    if name.startswith("turbine"):
        # root fillet region, excluding the LE/TE corners (sharp blunt edges -> singular)
        msk = (rc >= 0.0199) & (rc < 0.0207) & (cen[:, 0] > 0.1878) & (cen[:, 0] < 0.1946)
        if msk.any():
            lines.append(f"  root fillet (excl. edge corners): max {vm[msk].max()/1e6:.1f} MPa, "
                         f"99 % {np.percentile(vm[msk], 99)/1e6:.1f} MPa")
    print("\n".join(lines))
    if modal:
        return modal_analysis(name, xyz, tets, master, K, Tm, Bm, sig, V, dN, rho, dth, r, held, rpms or [RPM])
    with open(os.path.join(OUT, f"fea_{out_name}.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    plot_stress(out_name, xyz, tets, vm, dth, a0)


def modal_analysis(name, xyz, tets, master, K, Tm, Bm, sig, V, dN, rho, dth, r, held, rpms, nmod=8):
    """Cyclic-symmetry ND0 (all blades in phase) natural frequencies versus speed:
    (K + s²·K_G - Ω²·M_⊥) φ = ω² M φ ;  K_G: geometric stiffness from the centrifugal stress at RPM (s = Ω/Ω_RPM),
    M_⊥: in-plane mass (spin softening). Bore held (radially free), as in the static solution."""
    n, ne = len(xyz), len(tets)
    dofs = (3 * tets[:, :, None] + np.arange(3)).reshape(ne, 12)
    # lumped mass
    mn = np.zeros(n)
    for a in range(4):
        np.add.at(mn, tets[:, a], rho * V / 4)
    M = sp.diags(np.repeat(mn, 3))
    Mp = sp.diags(np.column_stack([np.zeros(n), mn, mn]).ravel())
    # geometric stiffness: K_G[a,b] = V·(∇N_a·S·∇N_b)·I3
    S = np.zeros((ne, 3, 3))
    S[:, 0, 0], S[:, 1, 1], S[:, 2, 2] = sig[:, 0], sig[:, 1], sig[:, 2]
    S[:, 0, 1] = S[:, 1, 0] = sig[:, 3]; S[:, 1, 2] = S[:, 2, 1] = sig[:, 4]; S[:, 0, 2] = S[:, 2, 0] = sig[:, 5]
    g = np.einsum("eia,eij,ejb->eab", dN, S, dN) * V[:, None, None]        # (ne,4,4)
    Kg_e = np.einsum("eab,ij->eaibj", g, np.eye(3)).reshape(ne, 12, 12)
    KG = sp.coo_matrix((Kg_e.ravel(), (np.repeat(dofs, 12, axis=1).ravel(), np.tile(dofs, (1, 12)).ravel())),
                       shape=(3 * n, 3 * n)).tocsr()
    Kr, KGr, Mr, Mpr = [(Tm.T @ A @ Tm).tocsc() for A in (K, KG, M, Mp)]
    Om0 = 2 * math.pi * RPM / 60
    # radius separating blade and disc modes
    rim = 0.0255 if name.startswith("impeller") else 0.0200
    result = []
    for rpm in rpms:
        Om = 2 * math.pi * rpm / 60
        A = (Kr + (Om / Om0) ** 2 * KGr - Om ** 2 * Mpr).tocsc()
        w2, ph = spla.eigsh(A, k=nmod, M=Mr, sigma=0, which="LM")
        o = np.argsort(w2)
        fr = np.sqrt(np.maximum(w2[o], 0)) / (2 * math.pi)
        kind = []
        for j in o:
            u = (Tm @ ph[:, j]).reshape(-1, 3)
            amp = np.linalg.norm(u, axis=1)
            imx = int(np.argmax(amp))
            kind.append("blade" if r[imx] > rim + 1e-4 else "disc")
        result.append((rpm, fr, kind))
        print(f"  {rpm:7.0f} rpm: " + ", ".join(f"{f/1e3:.1f} kHz ({t})" for f, t in zip(fr, kind)))
    return result


REGIONS = {
    "impeller_v4": [(4, 10, "hub / bore"), (10, 26, "disc body"), (26, 33.1, "disc rim + blade root")],
    "turbine_v4": [(4, 14, "disc hub"), (14, 19.9, "disc rim"), (19.9, 21.5, "blade root"), (21.5, 32.2, "blade")],
}
REGIONS["turbine_in713c"] = REGIONS["turbine_v4"]
REGIONS["impeller_v5"] = REGIONS["impeller_v4"]
REGIONS["turbine_v5"] = REGIONS["turbine_v4"]


def plot_stress(name, xyz, tets, vm, dth, a0):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection
    # outer surface triangles: faces belonging to a single element
    fc = np.concatenate([tets[:, [0, 1, 2]], tets[:, [0, 1, 3]], tets[:, [0, 2, 3]], tets[:, [1, 2, 3]]])
    eid = np.tile(np.arange(len(tets)), 4)
    key = np.sort(fc, axis=1)
    _, inv, cnt = np.unique(key, axis=0, return_inverse=True, return_counts=True)
    outer = cnt[inv.ravel()] == 1
    fc, eid = fc[outer], eid[outer]
    P = xyz[fc] * 1e3
    v = vm[eid] / 1e6
    fig = plt.figure(figsize=(9, 7))
    ax = fig.add_subplot(projection="3d")
    norm = plt.Normalize(0, np.percentile(vm, 99.5) / 1e6)
    pc = Poly3DCollection(P, facecolors=plt.cm.turbo(norm(v)), edgecolor="none")
    ax.add_collection3d(pc)
    for i, lim in enumerate((ax.set_xlim, ax.set_ylim, ax.set_zlim)):
        lim(P[..., i].min(), P[..., i].max())
    ax.set_box_aspect(np.ptp(P.reshape(-1, 3), axis=0))
    ax.view_init(elev=20, azim=-60)
    ax.set_xlabel("x (mm)"); ax.set_ylabel("y (mm)"); ax.set_zlabel("z (mm)")
    sm = plt.cm.ScalarMappable(norm=norm, cmap="turbo")
    fig.colorbar(sm, ax=ax, shrink=0.6, label="von Mises (MPa)")
    ax.set_title(f"{name}: von Mises stress @ {RPM} rpm (single sector, {dth}°)")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, f"fea_{name}.png"), dpi=130)


if __name__ == "__main__":
    for a in (sys.argv[1:] or ["impeller_v5", "turbine_v5"]):
        solve(a)
