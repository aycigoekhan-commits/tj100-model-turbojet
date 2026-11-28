"""Dönen parça gerilme analizi — kendi sonlu eleman çözücümüz (SolidWorks Simulation bu kurulumda yok).

Yöntem: STEP'ten tek periyodik sektör (gmsh OCC), doğrusal dört yüzlü (P1) elemanlar, doğrusal elastik,
merkezkaç hacim kuvveti ρω²r. Sektör yan yüzlerinde döngüsel simetri (u_B = R·u_A), mil deliği sabit.
Sıcaklık etkisi yok (termal gerilme ve sıcakta düşen dayanım ayrıca değerlendirilir).
Kullanım: py -X utf8 fem_rotor.py carki | turbin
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

PARCALAR = {
    # ad: (STEP, sektör açısı°, başlangıç açısı°, ağ boyu mm, ince bölge boyu mm, E Pa, ν, ρ kg/m³, malzeme)
    "carki": ("Kompresor_Carki.step", 30.0, -7.5, 0.45, 0.2, 71.7e9, 0.33, 2810.0, "7075-T6"),
    "turbin": ("Turbin.step", 9.0, -4.5, 0.25, 0.08, 193e9, 0.29, 8000.0, "AISI 304 (CAD)"),
}
# Üretim malzemesi: Inconel 713C döküm (ρ 7910, E ~200 GPa oda / ~170 GPa 650 °C). Merkezkaç gerilmesi
# esas olarak ρ ile ölçeklenir; E yalnız yer değiştirmeyi etkiler.
PARCALAR["turbin_in713c"] = (PARCALAR["turbin"][0], 9.0, -4.5, float(os.environ.get("FEA_H", PARCALAR["turbin"][3])), float(os.environ.get("FEA_HI", PARCALAR["turbin"][4])),
                             170e9, 0.30, 7910.0, "Inconel 713C (650 °C E)")
# v5 imalat modeli: arka göbekli çark (cad_v5)
PARCALAR["carki_v5"] = (os.path.join("..", "..", "cad_v5", "step", "Kompresor_Carki.step"),) + PARCALAR["carki"][1:]
PARCALAR["turbin_v5"] = PARCALAR["turbin_in713c"]
RPM = int(os.environ.get("FEA_RPM", 103470))
BORE = 4.0                     # mm


def sektor_ag(step, dth, a0, h, h_ince):
    import gmsh
    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    gmsh.option.setString("Geometry.OCCTargetUnit", "MM")
    occ = gmsh.model.occ
    imp = occ.importShapes(os.path.normpath(os.path.join(HERE, "cad_v2", "step", step)))
    occ.synchronize()
    xmin, ymin, zmin, xmax, ymax, zmax = gmsh.model.getBoundingBox(-1, -1)
    rmax = max(abs(ymin), abs(ymax), abs(zmin), abs(zmax)) + 2
    rect = occ.addRectangle(xmin - 1, 0, 0, xmax - xmin + 2, rmax)
    occ.rotate([(2, rect)], 0, 0, 0, 1, 0, 0, math.radians(a0))
    kama = [e for e in occ.revolve([(2, rect)], 0, 0, 0, 1, 0, 0, math.radians(dth)) if e[0] == 3]
    sek, _ = occ.intersect([e for e in imp if e[0] == 3], kama)
    occ.synchronize()
    vols = [e for e in sek if e[0] == 3]
    if len(vols) > 1:
        fus, _ = occ.fuse([vols[0]], vols[1:]); occ.synchronize(); vols = [e for e in fus if e[0] == 3]

    def aci(tag):
        x, y, z = occ.getCenterOfMass(2, tag)
        return math.degrees(math.atan2(z, y)), (x, y, z)
    A, B = [], []
    for _, tag in gmsh.model.getBoundary(vols, oriented=False):
        bb = gmsh.model.getBoundingBox(2, tag)
        nx = gmsh.model.getNormal(tag, [0.5, 0.5]) if False else None
        phi, c = aci(tag)
        # düzlemsel yan yüz mü: yüzeyin tüm köşeleri aynı açıda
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
    esle = []
    for tb, cb in B:
        best = min(A, key=lambda a: sum((p - q) ** 2 for p, q in zip(rot(a[1]), cb)))
        esle.append((tb, best[0]))
    T = [1, 0, 0, 0, 0, math.cos(th), -math.sin(th), 0, 0, math.sin(th), math.cos(th), 0, 0, 0, 0, 1]
    gmsh.model.mesh.setPeriodic(2, [b for b, _ in esle], [a for _, a in esle], T)

    # ince bölgeler (kanatlar) için eğrilik + kanat yakınında küçük eleman
    gmsh.option.setNumber("Mesh.MeshSizeMax", h)
    gmsh.option.setNumber("Mesh.MeshSizeMin", h_ince)
    gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", 16)
    gmsh.option.setNumber("Mesh.Algorithm3D", 10)
    gmsh.option.setNumber("General.NumThreads", 4)
    gmsh.model.mesh.generate(3)
    ntag, xyz, _ = gmsh.model.mesh.getNodes()
    idx = {t: i for i, t in enumerate(ntag)}
    xyz = xyz.reshape(-1, 3) * 1e-3
    et, en = gmsh.model.mesh.getElementsByType(4)
    tets = np.array([idx[t] for t in en]).reshape(-1, 4)
    usta = {}
    for tb, ta in esle:
        _, nt, nm, _ = gmsh.model.mesh.getPeriodicNodes(2, tb, includeHighOrderNodes=False)
        for s, m in zip(nt, nm):
            usta[idx[s]] = idx[m]
    gmsh.finalize()
    return xyz, tets, usta, len(A), len(B)


def coz(ad, modal=False, rpms=None):
    step, dth, a0, h, hi, E, nu, rho, mal = PARCALAR[ad]
    t0 = time.time()
    xyz, tets, usta, nA, nB = sektor_ag(step, dth, a0, h, hi)
    n = len(xyz)
    print(f"[{ad}] ağ: {len(tets)} eleman, {n} düğüm, yan yüz {nA}/{nB}, periyodik düğüm {len(usta)} ({time.time()-t0:.0f} s)")

    # --- P1 dört yüzlü rijitlik (vektörel)
    X = xyz[tets]                                     # (ne,4,3)
    Jm = np.stack([X[:, 1] - X[:, 0], X[:, 2] - X[:, 0], X[:, 3] - X[:, 0]], axis=1)   # (ne,3,3) satır: kenarlar
    det = np.linalg.det(Jm)
    if (det < 0).any():                                # yönü ters elemanları düzelt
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
    # --- merkezkaç yükü (toplanmış kütle)
    om = 2 * math.pi * RPM / 60
    f = np.zeros(3 * n)
    for a in range(4):
        nd = tets[:, a]
        np.add.at(f, 3 * nd + 1, rho * om ** 2 * V / 4 * xyz[nd, 1])
        np.add.at(f, 3 * nd + 2, rho * om ** 2 * V / 4 * xyz[nd, 2])
    # --- termal yük (FEA_TERMAL=1, yalnız türbin): T(r) = delik 450 °C -> jant (r=20) 600 °C parabolik, kanat 650 °C
    #     ΔT delik sıcaklığına göre (düzgün genleşme gerilmesiz; delikteki eksenel tutma yapay gerilme üretmesin)
    TH = None
    if os.environ.get("FEA_TERMAL") == "1" and ad.startswith("turbin"):
        alfa = 14.0e-6
        cen0 = X.mean(axis=1)
        rce = np.hypot(cen0[:, 1], cen0[:, 2]) * 1e3
        Tm_ = np.where(rce <= 20.0, 450 + 150 * np.clip((rce - 4.0) / 16.0, 0, 1) ** 2,
                       600 + 50 * np.clip((rce - 20.0) / 2.0, 0, 1))
        dT = Tm_ - 450.0
        eth = np.zeros((ne, 6)); eth[:, :3] = (alfa * dT)[:, None]
        fe_th = np.einsum("eki,kl,el->ei", Bm, D, eth) * V[:, None]
        np.add.at(f, dofs.ravel(), fe_th.ravel())
        TH = eth
    # --- kısıtlar: mil deliği sabit, döngüsel simetri
    r = np.hypot(xyz[:, 1], xyz[:, 2])
    sabit = r < (BORE + 0.02) * 1e-3
    th = math.radians(dth)
    Rm = np.array([[1, 0, 0], [0, math.cos(th), -math.sin(th)], [0, math.sin(th), math.cos(th)]])
    # Mil deliği düğümleri: yalnız radyal serbest (eksenel ve çevresel tutulu) -> u = e_r·q
    # (tam sabitleme deliğin çevresel uzamasını engeller ve delik gerilmesini olduğundan düşük gösterir)
    col = -np.ones(n, int)
    k = 0
    for i in range(n):
        if i not in usta:
            col[i] = k
            k += 1 if sabit[i] else 3
    rows, cols, vals = [], [], []

    def bagla(i, m, Rmat):
        if sabit[m]:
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
        if i in usta:
            bagla(i, usta[i], Rm)
        else:
            bagla(i, i, np.eye(3))
    Tm = sp.csr_matrix((vals, (rows, cols)), shape=(3 * n, k))
    Kr = (Tm.T @ K @ Tm).tocsc()
    fr = Tm.T @ f
    t1 = time.time()
    q = spla.spsolve(Kr, fr)
    u = Tm @ q
    print(f"[{ad}] çözüm: {k} serbestlik derecesi, {time.time()-t1:.0f} s")
    # --- gerilmeler
    ue = u[dofs]
    sig = np.einsum("ij,ejk,ek->ei", D, Bm, ue)
    if TH is not None:
        sig = sig - TH @ D.T                       # σ = D (ε - ε_th)
        ad_cikti = ad + "_termal"
    else:
        ad_cikti = ad + (f"_{RPM}" if RPM != 103470 else "")
    sx, sy, sz, txy, tyz, txz = sig.T
    vm = np.sqrt(0.5 * ((sx - sy) ** 2 + (sy - sz) ** 2 + (sz - sx) ** 2) + 3 * (txy ** 2 + tyz ** 2 + txz ** 2))
    cen = X.mean(axis=1)
    rc = np.hypot(cen[:, 1], cen[:, 2])
    imax = int(np.argmax(vm))
    p995 = np.percentile(vm, 99.5)
    umax = np.abs(u.reshape(-1, 3)).max()
    ures = np.linalg.norm(u.reshape(-1, 3), axis=1).max()
    sat = [f"{ad} ({mal}) @ {RPM} rpm — sektör {dth}°, {ne} eleman",
           f"  von Mises maks          : {vm.max()/1e6:8.1f} MPa  (x = {cen[imax,0]*1e3:.1f} mm, r = {rc[imax]*1e3:.1f} mm)",
           f"  von Mises %99.5 değeri  : {p995/1e6:8.1f} MPa  (tekil nokta etkisinden arındırılmış)",
           f"  maks. yer değiştirme    : {ures*1e3:8.4f} mm"]
    # bölgesel maksimumlar (yarıçap bantları)
    for r0, r1, nm in BOLGE[ad]:
        msk = (rc >= r0 * 1e-3) & (rc < r1 * 1e-3)
        if msk.any():
            sat.append(f"  {nm:<24}: {np.percentile(vm[msk], 99.5)/1e6:8.1f} MPa (%99.5), ortalama {vm[msk].mean()/1e6:.1f} MPa")
    if ad.startswith("turbin"):
        # kök radyüsü bölgesi, hücum/firar kenarı köşeleri (keskin küt uçlar -> tekil) hariç
        msk = (rc >= 0.0199) & (rc < 0.0207) & (cen[:, 0] > 0.1878) & (cen[:, 0] < 0.1946)
        if msk.any():
            sat.append(f"  kök radyüsü (kenar köşeleri hariç): maks {vm[msk].max()/1e6:.1f} MPa, "
                       f"%99 {np.percentile(vm[msk], 99)/1e6:.1f} MPa")
    print("\n".join(sat))
    if modal:
        return modal_analiz(ad, xyz, tets, usta, K, Tm, Bm, sig, V, dN, rho, dth, r, sabit, rpms or [RPM])
    with open(os.path.join(OUT, f"fea_{ad_cikti}.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(sat) + "\n")
    ciz(ad, xyz, tets, vm, dth, a0)


def modal_analiz(ad, xyz, tets, usta, K, Tm, Bm, sig, V, dN, rho, dth, r, sabit, rpms, nmod=8):
    """Döngüsel simetri ND0 (tüm kanatlar eş fazlı) doğal frekansları, devre bağlı:
    (K + s²·K_G - Ω²·M_⊥) φ = ω² M φ ;  K_G: RPM'deki merkezkaç gerilmesinden geometrik rijitlik (s = Ω/Ω_RPM),
    M_⊥: dönme düzlemindeki kütle (spin yumuşaması). Mil deliği tutulu (radyal serbest), statik çözümdekiyle aynı."""
    n, ne = len(xyz), len(tets)
    dofs = (3 * tets[:, :, None] + np.arange(3)).reshape(ne, 12)
    # toplanmış kütle
    mn = np.zeros(n)
    for a in range(4):
        np.add.at(mn, tets[:, a], rho * V / 4)
    M = sp.diags(np.repeat(mn, 3))
    Mp = sp.diags(np.column_stack([np.zeros(n), mn, mn]).ravel())
    # geometrik rijitlik: K_G[a,b] = V·(∇N_a·S·∇N_b)·I3
    S = np.zeros((ne, 3, 3))
    S[:, 0, 0], S[:, 1, 1], S[:, 2, 2] = sig[:, 0], sig[:, 1], sig[:, 2]
    S[:, 0, 1] = S[:, 1, 0] = sig[:, 3]; S[:, 1, 2] = S[:, 2, 1] = sig[:, 4]; S[:, 0, 2] = S[:, 2, 0] = sig[:, 5]
    g = np.einsum("eia,eij,ejb->eab", dN, S, dN) * V[:, None, None]        # (ne,4,4)
    Kg_e = np.einsum("eab,ij->eaibj", g, np.eye(3)).reshape(ne, 12, 12)
    KG = sp.coo_matrix((Kg_e.ravel(), (np.repeat(dofs, 12, axis=1).ravel(), np.tile(dofs, (1, 12)).ravel())),
                       shape=(3 * n, 3 * n)).tocsr()
    Kr, KGr, Mr, Mpr = [(Tm.T @ A @ Tm).tocsc() for A in (K, KG, M, Mp)]
    Om0 = 2 * math.pi * RPM / 60
    # kanat/disk ayrımı için yarıçap
    jant = {"carki": 0.0255, "turbin": 0.0200, "turbin_in713c": 0.0200}.get(ad, 0.02)
    sonuc = []
    for rpm in rpms:
        Om = 2 * math.pi * rpm / 60
        A = (Kr + (Om / Om0) ** 2 * KGr - Om ** 2 * Mpr).tocsc()
        w2, ph = spla.eigsh(A, k=nmod, M=Mr, sigma=0, which="LM")
        o = np.argsort(w2)
        fr = np.sqrt(np.maximum(w2[o], 0)) / (2 * math.pi)
        tip = []
        for j in o:
            u = (Tm @ ph[:, j]).reshape(-1, 3)
            amp = np.linalg.norm(u, axis=1)
            imx = int(np.argmax(amp))
            tip.append("kanat" if r[imx] > jant + 1e-4 else "disk")
        sonuc.append((rpm, fr, tip))
        print(f"  {rpm:7.0f} rpm: " + ", ".join(f"{f/1e3:.1f} kHz ({t})" for f, t in zip(fr, tip)))
    return sonuc


BOLGE = {
    "carki": [(4, 10, "göbek / mil deliği"), (10, 26, "disk gövdesi"), (26, 33.1, "disk ucu + kanat kökü")],
    "turbin": [(4, 14, "disk göbeği"), (14, 19.9, "disk jantı"), (19.9, 21.5, "kanat kökü"), (21.5, 32.2, "kanat")],
}
BOLGE["turbin_in713c"] = BOLGE["turbin"]
BOLGE["carki_v5"] = BOLGE["carki"]
BOLGE["turbin_v5"] = BOLGE["turbin"]


def ciz(ad, xyz, tets, vm, dth, a0):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection
    # dış yüz üçgenleri: yalnız bir elemana ait yüzler
    fc = np.concatenate([tets[:, [0, 1, 2]], tets[:, [0, 1, 3]], tets[:, [0, 2, 3]], tets[:, [1, 2, 3]]])
    eid = np.tile(np.arange(len(tets)), 4)
    key = np.sort(fc, axis=1)
    _, inv, cnt = np.unique(key, axis=0, return_inverse=True, return_counts=True)
    dis = cnt[inv.ravel()] == 1
    fc, eid = fc[dis], eid[dis]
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
    ax.set_title(f"{ad}: von Mises gerilmesi @ {RPM} rpm (tek sektör, {dth}°)")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, f"fea_{ad}.png"), dpi=130)


if __name__ == "__main__":
    for a in (sys.argv[1:] or ["carki", "turbin"]):
        coz(a)
