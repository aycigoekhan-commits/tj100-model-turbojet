"""3D NGV (turbine stator) CFD — one vane passage of the final v5 NGV, SU2 Euler, rotational periodicity.

Purpose: the NGV was designed from three 2D RANS sections (cascade.py, hub/mid/tip). The 2D sections showed locally
supersonic flow at the hub. This 3D run checks the spanwise exit-angle distribution, the flow capacity and the hub
Mach number with real radial equilibrium (twisted vane, cylindrical hub r 19.5 / shroud r 31.0 mm).

Geometry (same as build_turbojet_v5.ps1 NGV_Stator / sw_lib.ps1 Loft-Blade): 23 vanes, axial chord 8.0 mm,
max thickness 0.8 mm, inlet metal angle 0°, exit metal angle 70 / 71 / 73° at r 19.0 / 25.25 / 31.5 mm (quadratic in r).
Boundary conditions: inlet total 1000 K / P03 (cycle, η_c 0.73), axial; outlet static pressure = mid-span value of the
radial-equilibrium design (2 axial chords behind the trailing edge). Inviscid (Euler): no profile loss is computed;
the 2D RANS losses (Y 0.05–0.08) remain the loss reference.
Steps:  py -X utf8 ngv3d.py mesh | run | post      -> cfd/ngv_3d/ (ngv3d_results.txt, ngv3d_spanwise.png)
"""
import math
import os
import subprocess
import sys

from cascade import blade
from cycle import analyze, cp_g, g_g, R
from meanline import turbine

HERE = os.path.dirname(os.path.abspath(__file__))
SU2 = os.path.join(HERE, "tools", "su2", "bin", "SU2_CFD.exe")
Z = 23
CX, TMAX = 8.0, 0.8                          # mm
R_HUB, R_TIP = 19.5, 31.0                    # mm, flow path
# exit metal angles at r 19.0 / 25.25 / 31.5 mm; NGV3D_ANG="a_hub,a_mid,a_tip" for variants (own case folder)
_ang = [float(v) for v in os.environ.get("NGV3D_ANG", "70,71,73").split(",")]
ANG = list(zip((19.0, 25.25, 31.5), _ang))
# NGV3D_BANDS > 1: outlet split into radial bands, each with the radial-equilibrium design static pressure
NBANDS = int(os.environ.get("NGV3D_BANDS", 1))
CASE = os.path.join(HERE, "cfd", ("ngv_3d" if _ang == [70.0, 71.0, 73.0] else "ngv_3d_" + "_".join(f"{a:g}" for a in _ang))
                    + (f"_re{NBANDS}" if NBANDS > 1 else ""))
R_BANDS = [R_HUB + (R_TIP - R_HUB) * k / NBANDS for k in range(NBANDS + 1)]
os.makedirs(CASE, exist_ok=True)
SECTOR = 360.0 / Z
X_IN, X_OUT = -1.5 * CX, CX + 2.0 * CX       # mm (leading edge at x = 0)
X_EVAL = 1.5 * CX                            # evaluation plane, 0.5 chord behind the trailing edge
ALPHA_DESIGN = 64.3                          # design exit flow angle (constant nozzle angle)
SECTIONS_2D = {"hub": (19.5, 65.1), "mid": (25.25, 64.6), "tip": (31.0, 64.4)}   # 2D RANS exit angles (cascade.py)
SIZE = float(os.environ.get("NGV3D_SIZE", 1.0))   # global mesh size factor


def a_out(r):
    """Quadratic interpolation of the exit metal angle through the three CAD sections."""
    (r0, a0), (r1, a1), (r2, a2) = ANG
    return (a0 * (r - r1) * (r - r2) / ((r0 - r1) * (r0 - r2)) + a1 * (r - r0) * (r - r2) / ((r1 - r0) * (r1 - r2))
            + a2 * (r - r0) * (r - r1) / ((r2 - r0) * (r2 - r1)))


def design():
    """Inlet total state, required mass flow and outlet static pressure (same model as cascade.py design_ngv)."""
    cyc = analyze(PR_c=2.49, TIT=1000.0, eta_c=0.73, eta_t=0.80, m_air=0.2525, dp_b=0.05)
    mg = 0.2525 * (1 + cyc["f"])
    P03 = cyc["P2"] * 0.95
    t = turbine(mg, 103470, 0.0193, 0.0319, cyc["w_t"], 1000.0, P03, 40, 0.0076)
    a = math.radians(ALPHA_DESIGN)
    rm, rho2, ct_m = t["r_m"], t["rho2"], t["v2"]
    n = -math.sin(a) ** 2

    def p_exit(r):
        return t["P2"] + rho2 * ct_m ** 2 / (2 * n) * ((r / rm) ** (2 * n) - 1)
    A_in = math.pi * ((R_TIP * 1e-3) ** 2 - (R_HUB * 1e-3) ** 2)
    rho_in = P03 / (R * 1000.0)
    V_in = mg / (rho_in * A_in)
    T_in = 1000.0 - V_in ** 2 / (2 * cp_g)
    P_in = P03 * (T_in / 1000.0) ** (g_g / (g_g - 1))
    return dict(mg=mg, P03=P03, T03=1000.0, M_in=V_in / math.sqrt(g_g * R * T_in), P_in=P_in, T_in=T_in,
                p_out=p_exit(0.5 * (R_HUB + R_TIP) * 1e-3), p_exit=p_exit, rm=rm)


def wrap(x, z, r):
    """(axial x, circumferential arc z) at radius r -> Cartesian (x, y, z); θ = z / r."""
    th = z / r
    return x, r * math.cos(th), r * math.sin(th)


def section(r):
    """Closed 2D vane outline (x, z) at radius r: pressure side, TE arc, suction side, LE arc."""
    up, lo, cam, th_l, t_l = blade(0.0, CX, 0.0, a_out(r), TMAX, n=80)
    pts = list(up)
    c, th, rr = cam[-1], th_l[-1], t_l[-1] / 2
    pts += [(c[0] + rr * math.cos(th + math.pi / 2 - k * math.pi / 8), c[1] + rr * math.sin(th + math.pi / 2 - k * math.pi / 8))
            for k in range(1, 8)]
    pts += lo[::-1]
    c, th, rr = cam[0], th_l[0], t_l[0] / 2
    pts += [(c[0] - rr * math.cos(th + math.pi / 2 - k * math.pi / 8), c[1] - rr * math.sin(th + math.pi / 2 - k * math.pi / 8))
            for k in range(1, 8)]
    return pts, cam, th_l


def periodic_curve(cam, th_l, r, dz):
    """Camber line shifted by dz (arc length), extended to X_IN (axially) and X_OUT (along the exit metal angle)."""
    (xl, zl), (xt, zt) = cam[0], cam[-1]
    pts = [(X_IN, zl + dz)]
    pts += [(x, z + dz) for x, z in cam[::4]]
    if pts[-1][0] != xt:
        pts.append((xt, zt + dz))
    L = X_OUT - xt
    for k in range(1, 9):
        pts.append((xt + L * k / 8, zt + L * k / 8 * math.tan(th_l[-1]) + dz))
    return pts


def mesh():
    import gmsh
    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    gmsh.option.setString("Geometry.OCCTargetUnit", "MM")
    gmsh.model.add("ngv3d")
    occ = gmsh.model.occ
    radii = [18.6, 21.5, 25.25, 28.5, 31.9]                     # sections beyond hub/shroud, trimmed later
    vane_wires, dom_wires = [], []
    for r in radii:
        pts, cam, th_l = section(r)
        p = [occ.addPoint(*wrap(x, z, r)) for x, z in pts]
        vane_wires.append(occ.addWire([occ.addSpline(p + [p[0]])]))
        s = 2 * math.pi * r / Z
        lo = periodic_curve(cam, th_l, r, -s / 2)
        up = [(x, z + s) for x, z in lo]
        pl = [occ.addPoint(*wrap(x, z, r)) for x, z in lo]
        pu = [occ.addPoint(*wrap(x, z, r)) for x, z in up]
        c_in, c_out = occ.addPoint(X_IN, 0, 0), occ.addPoint(X_OUT, 0, 0)
        e = [occ.addSpline(pl), occ.addCircleArc(pl[-1], c_out, pu[-1]), occ.addSpline(pu[::-1]),
             occ.addCircleArc(pu[0], c_in, pl[0])]
        dom_wires.append(occ.addWire(e))
    vane = occ.addThruSections(vane_wires, makeSolid=True, makeRuled=False)
    dom = occ.addThruSections(dom_wires, makeSolid=True, makeRuled=False)
    L = X_OUT - X_IN
    outer = occ.addCylinder(X_IN - 1, 0, 0, L + 2, 0, 0, R_TIP)
    inner = occ.addCylinder(X_IN - 1, 0, 0, L + 2, 0, 0, R_HUB)
    # move the cylinder seams (θ = 90°) to θ = 270°, outside the skewed passage (θ ≈ -25…165°)
    occ.rotate([(3, outer), (3, inner)], 0, 0, 0, 1, 0, 0, math.pi)
    ann, _ = occ.cut([(3, outer)], [(3, inner)])
    fl, _ = occ.intersect([e for e in dom if e[0] == 3], ann)
    fl, _ = occ.cut(fl, [e for e in vane if e[0] == 3])
    if NBANDS > 1:
        # imprint the band circles on the outlet face (coplanar disks), then drop the leftover disk pieces
        disks = [occ.addDisk(X_OUT, 0, 0, rb, rb, zAxis=[1, 0, 0], xAxis=[0, 0, -1]) for rb in R_BANDS[1:-1]]
        fl, _ = occ.fragment([e for e in fl if e[0] == 3], [(2, t) for t in disks])
        occ.synchronize()
        v3 = [e for e in fl if e[0] == 3]
        keep2 = {t for _, t in gmsh.model.getBoundary(v3, oriented=False)}
        occ.remove([e for e in occ.getEntities(2) if e[1] not in keep2], recursive=True)
        fl = v3
    occ.synchronize()
    vols = [e for e in fl if e[0] == 3]
    print("flow volumes:", len(vols))

    grp = {"inlet": [], "outlet": [], "hub": [], "shroud": [], "vane": [], "per": []}
    for dim, tag in gmsh.model.getBoundary(vols, oriented=False):
        lo, hi = gmsh.model.getParametrizationBounds(2, tag)
        x, y, z = gmsh.model.getValue(2, tag, [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2])
        r = math.hypot(y, z)
        bb = gmsh.model.getBoundingBox(2, tag)
        if bb[3] - bb[0] < 1e-3 and abs(bb[0] - X_IN) < 1e-2:
            grp["inlet"].append(tag)
        elif bb[3] - bb[0] < 1e-3 and abs(bb[0] - X_OUT) < 1e-2:
            grp["outlet"].append(tag)
        elif abs(r - R_HUB) < 1e-3:
            grp["hub"].append(tag)
        elif abs(r - R_TIP) < 1e-3:
            grp["shroud"].append(tag)
        elif bb[0] > -0.5 and bb[3] < CX + 0.5:
            grp["vane"].append(tag)
        else:
            grp["per"].append(tag)
    # periodic pair: the face whose point, rotated by +SECTOR, lies on the other face is the master
    a = math.radians(SECTOR)
    per_a = per_b = None
    for t1 in grp["per"]:
        lo, hi = gmsh.model.getParametrizationBounds(2, t1)
        x, y, z = gmsh.model.getValue(2, t1, [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2])
        q = [x, y * math.cos(a) - z * math.sin(a), y * math.sin(a) + z * math.cos(a)]
        for t2 in grp["per"]:
            if t2 != t1:
                cp, _ = gmsh.model.getClosestPoint(2, t2, q)
                if math.dist(cp, q) < 1e-3:
                    per_a, per_b = t1, t2
    print({k: v for k, v in grp.items()}, "periodic master/slave:", per_a, per_b)
    assert per_a and per_b and len(grp["per"]) == 2, "periodic faces not identified"
    T = [1, 0, 0, 0, 0, math.cos(a), -math.sin(a), 0, 0, math.sin(a), math.cos(a), 0, 0, 0, 0, 1]
    gmsh.model.mesh.setPeriodic(2, [per_b], [per_a], T)

    f_d = gmsh.model.mesh.field.add("Distance")
    gmsh.model.mesh.field.setNumbers(f_d, "SurfacesList", grp["vane"])
    gmsh.model.mesh.field.setNumber(f_d, "Sampling", 120)
    f_t = gmsh.model.mesh.field.add("Threshold")
    gmsh.model.mesh.field.setNumber(f_t, "InField", f_d)
    gmsh.model.mesh.field.setNumber(f_t, "SizeMin", 0.10 * SIZE)
    gmsh.model.mesh.field.setNumber(f_t, "SizeMax", 0.55 * SIZE)
    gmsh.model.mesh.field.setNumber(f_t, "DistMin", 0.15)
    gmsh.model.mesh.field.setNumber(f_t, "DistMax", 3.0)
    # wake: finer behind the trailing edge
    f_b = gmsh.model.mesh.field.add("Box")
    for k, v in (("VIn", 0.20 * SIZE), ("VOut", 1e3), ("XMin", CX - 0.2), ("XMax", X_EVAL + 2.0),
                 ("YMin", -40), ("YMax", 40), ("ZMin", -40), ("ZMax", 40)):
        gmsh.model.mesh.field.setNumber(f_b, k, v)
    f_m = gmsh.model.mesh.field.add("Min")
    gmsh.model.mesh.field.setNumbers(f_m, "FieldsList", [f_t, f_b])
    gmsh.model.mesh.field.setAsBackgroundMesh(f_m)
    gmsh.option.setNumber("Mesh.MeshSizeExtendFromBoundary", 0)
    gmsh.option.setNumber("Mesh.MeshSizeFromPoints", 0)
    gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", 16)
    gmsh.option.setNumber("Mesh.MeshSizeMin", 0.03)
    gmsh.option.setNumber("Mesh.Algorithm3D", 10)
    gmsh.option.setNumber("General.NumThreads", max(1, (os.cpu_count() or 2) - 1))
    names = {"inlet": grp["inlet"], "hub": grp["hub"], "shroud": grp["shroud"],
             "vane": grp["vane"], "per_a": [per_a], "per_b": [per_b]}
    if NBANDS > 1:
        for t in grp["outlet"]:
            lo, hi = gmsh.model.getParametrizationBounds(2, t)
            _, y, z = gmsh.model.getValue(2, t, [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2])
            k = min(NBANDS - 1, max(0, int((math.hypot(y, z) - R_HUB) / (R_TIP - R_HUB) * NBANDS)))
            names.setdefault(f"outlet{k}", []).append(t)
        assert all(f"outlet{k}" in names for k in range(NBANDS)), f"outlet bands not found: {grp['outlet']}"
    else:
        names["outlet"] = grp["outlet"]
    for k, v in names.items():
        gmsh.model.addPhysicalGroup(2, v, name=k)
    gmsh.model.addPhysicalGroup(3, [t for _, t in vols], name="fluid")
    gmsh.model.mesh.generate(3)
    gmsh.option.setNumber("Mesh.ScalingFactor", 0.001)
    gmsh.write(os.path.join(CASE, "ngv3d.su2"))
    _, el, _ = gmsh.model.mesh.getElements(3)
    print("cell count:", sum(len(e) for e in el))
    gmsh.finalize()
    config()


def outlet_bc(d):
    """[(marker, static pressure)]: uniform mid-span value, or the radial-equilibrium profile in bands."""
    if NBANDS == 1:
        return [("outlet", float(os.environ.get("NGV3D_POUT", d["p_out"])))]
    return [(f"outlet{k}", d["p_exit"](0.5 * (R_BANDS[k] + R_BANDS[k + 1]) * 1e-3)) for k in range(NBANDS)]


def config():
    d = design()
    bc = outlet_bc(d)
    outl = ", ".join(f"{m}, {p:.1f}" for m, p in bc)
    ana = ", ".join(m for m, _ in bc)
    cfg = f"""% Model jet NGV v5, one passage (360/{Z} deg), 3D Euler - generated by ngv3d.py
SOLVER= EULER
MATH_PROBLEM= DIRECT
RESTART_SOL= {os.environ.get('NGV3D_RESTART', 'NO')}
SOLUTION_FILENAME= restart
RESTART_FILENAME= restart
REF_DIMENSIONALIZATION= DIMENSIONAL
INIT_OPTION= TD_CONDITIONS
MACH_NUMBER= {d['M_in']:.4f}
AOA= 0.0
SIDESLIP_ANGLE= 0.0
FREESTREAM_PRESSURE= {d['P_in']:.1f}
FREESTREAM_TEMPERATURE= {d['T_in']:.2f}
FLUID_MODEL= IDEAL_GAS
GAMMA_VALUE= {g_g}
GAS_CONSTANT= {R}
REF_LENGTH= {CX*1e-3}
REF_AREA= 1.0
MARKER_EULER= ( vane, hub, shroud )
MARKER_PERIODIC= ( per_a, per_b, 0.0, 0.0, 0.0, {SECTOR:.8f}, 0.0, 0.0, 0.0, 0.0, 0.0 )
INLET_TYPE= TOTAL_CONDITIONS
MARKER_INLET= ( inlet, {d['T03']:.2f}, {d['P03']:.1f}, 1.0, 0.0, 0.0 )
MARKER_OUTLET= ( {outl} )
MARKER_ANALYZE= ( inlet, {ana} )
MARKER_ANALYZE_AVERAGE= MASSFLUX
NUM_METHOD_GRAD= WEIGHTED_LEAST_SQUARES
CFL_NUMBER= 1.0
CFL_ADAPT= YES
CFL_ADAPT_PARAM= ( 0.5, 1.1, 0.5, {os.environ.get('NGV3D_CFLMAX', '20.0')} )
ITER= {int(os.environ.get('NGV3D_ITER', 3000))}
LINEAR_SOLVER= FGMRES
LINEAR_SOLVER_PREC= ILU
LINEAR_SOLVER_ERROR= 1E-3
LINEAR_SOLVER_ITER= 15
CONV_NUM_METHOD_FLOW= ROE
MUSCL_FLOW= YES
RAMP_MUSCL= YES
RAMP_MUSCL_COEFF= ( 0.0, 10.0, 500.0 )
SLOPE_LIMITER_FLOW= VENKATAKRISHNAN
VENKAT_LIMITER_COEFF= {os.environ.get('NGV3D_VENKAT', '0.05')}
TIME_DISCRE_FLOW= EULER_IMPLICIT
CONV_FIELD= RMS_DENSITY
CONV_RESIDUAL_MINVAL= -9
CONV_STARTITER= 50
MESH_FILENAME= ngv3d.su2
MESH_FORMAT= SU2
SCREEN_OUTPUT= ( INNER_ITER, WALL_TIME, RMS_DENSITY, SURFACE_MASSFLOW )
SCREEN_WRT_FREQ_INNER= 50
HISTORY_OUTPUT= ( ITER, RMS_RES, FLOW_COEFF )
OUTPUT_FILES= ( RESTART, RESTART_ASCII, PARAVIEW )
OUTPUT_WRT_FREQ= 500
"""
    with open(os.path.join(CASE, "ngv3d.cfg"), "w", encoding="ascii") as fh:
        fh.write(cfg)
    print(f"SU2 config written: outlet {d['p_out']/1e5:.4f} bar, inlet P03 {d['P03']/1e5:.4f} bar, "
          f"required mass flow {d['mg']:.4f} kg/s ({d['mg']/Z*1e3:.3f} g/s per passage)")


def run():
    n = max(1, (os.cpu_count() or 2) - 1)
    tag = os.environ.get("NGV3D_TAG", "")
    with open(os.path.join(CASE, f"su2_log{tag}.txt"), "w", encoding="utf-8") as log:
        r = subprocess.run([SU2, "-t", str(n), "ngv3d.cfg"], cwd=CASE, stdout=log, stderr=subprocess.STDOUT)
    print("SU2 finished, exit code", r.returncode)


def post():
    import csv
    import numpy as np
    from scipy.interpolate import LinearNDInterpolator
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    d = design()
    with open(os.path.join(CASE, "restart.csv")) as fh:
        rd = csv.reader(fh)
        hdr = [h.strip().strip('"') for h in next(rd)]
        data = np.array([[float(v) for v in r] for r in rd])
    col = {h: k for k, h in enumerate(hdr)}
    x, y, z = (data[:, col[c]] * 1e3 for c in ("x", "y", "z"))
    rho = data[:, col["Density"]]
    u, v, w = (data[:, col[c]] / rho for c in ("Momentum_x", "Momentum_y", "Momentum_z"))
    V2 = u ** 2 + v ** 2 + w ** 2
    p = (g_g - 1) * (data[:, col["Energy"]] - 0.5 * rho * V2)
    T = p / (rho * R)
    M = np.sqrt(V2 / (g_g * R * T))
    P0 = p * (1 + (g_g - 1) / 2 * M ** 2) ** (g_g / (g_g - 1))
    r = np.hypot(y, z)
    th = np.arctan2(z, y)
    ct = -v * np.sin(th) + w * np.cos(th)
    # unwrap the angle into one continuous passage around the evaluation plane
    sel = np.abs(x - X_EVAL) < 1.0
    a = math.radians(SECTOR)
    pts, vals = [], []
    for k in (-1, 0, 1, 2, 3, 4, 5, 6, 7):                  # periodic copies (the passage is strongly skewed)
        pts.append(np.c_[x[sel], r[sel], th[sel] + k * a]); vals.append(np.c_[rho[sel], u[sel], ct[sel], p[sel], P0[sel], M[sel]])
    pts, vals = np.vstack(pts), np.vstack(vals)
    # keep points within ±1 pitch of the evaluation window to limit the triangulation
    zc = []
    for rr in (R_HUB, 0.5 * (R_HUB + R_TIP), R_TIP):
        _, cam, th_l = section(rr)
        lo = periodic_curve(cam, th_l, rr, -math.pi * rr / Z)
        zc.append((rr, float(np.interp(X_EVAL, [q[0] for q in lo], [q[1] for q in lo])) / rr))
    th0 = lambda rr: float(np.interp(rr, [q[0] for q in zc], [q[1] for q in zc]))
    keep = np.abs(pts[:, 2] - np.array([th0(q) for q in pts[:, 1]]) - a / 2) < 1.2 * a
    ip = LinearNDInterpolator(pts[keep], vals[keep])
    nr, nt = 40, 80
    rs = R_HUB + (np.arange(nr) + 0.5) / nr * (R_TIP - R_HUB)
    rows, mt = [], 0.0
    for rr in rs:
        ths = th0(rr) + (np.arange(nt) + 0.5) / nt * a
        q = ip(np.c_[np.full(nt, X_EVAL), np.full(nt, rr), ths])
        rh, ux, cth, pp, p0, mm = q.T
        m = rh * ux
        dA = rr * 1e-3 * a / nt * (R_TIP - R_HUB) / nr * 1e-3
        mt += float(np.nansum(m) * dA)
        alpha = math.degrees(math.atan2(float(np.nansum(m * cth)), float(np.nansum(m * ux))))
        rows.append((rr, alpha, float(np.nansum(m * p0) / np.nansum(m)), float(np.nanmean(pp)), float(np.nansum(m * mm) / np.nansum(m)),
                     float(np.nansum(m)) / nt))
    rows = np.array(rows)
    m_total = mt * Z
    # maximum Mach near the hub and on the whole vane
    hubM = float(M[(r < R_HUB + 1.0) & (x > 0) & (x < CX + 1)].max())

    out = []

    def pr(s=""):
        print(s); out.append(s)
    pr("3D NGV CFD — 23 vanes, SU2 Euler, one periodic passage; exit metal angles "
       + " / ".join(f"{a:g}°" for _, a in ANG) + " at r 19.0 / 25.25 / 31.5 mm")
    pr(f"  evaluation plane x = {X_EVAL:.1f} mm (0.5 chord behind the trailing edge), {nr}×{nt} points")
    pr(f"  mass flow (whole annulus): {m_total:.4f} kg/s, required {d['mg']:.4f} kg/s -> capacity {(m_total/d['mg']-1)*100:+.1f} %")
    pr(f"  max. Mach in the hub region (r < {R_HUB+1:.1f} mm): {hubM:.2f}; overall max. Mach {M.max():.2f}")
    m_w = rows[:, 5] * rows[:, 0]
    pr(f"  mass-averaged exit flow angle: {np.sum(rows[:,1]*m_w)/np.sum(m_w):.1f}° (design {ALPHA_DESIGN}°)")
    pr("")
    bc = outlet_bc(d)
    if NBANDS == 1:
        pr(f"  outlet static pressure (boundary, uniform): {bc[0][1]/1e5:.3f} bar")
    else:
        pr(f"  outlet static pressure (boundary): radial-equilibrium design profile in {NBANDS} bands, "
           + " / ".join(f"{p/1e5:.3f}" for _, p in bc) + " bar (hub → tip)")
    pr(f"  {'r mm':>7}{'α 3D °':>9}{'α 2D RANS °':>13}{'Mach':>7}{'p bar':>8}{'p design bar':>14}{'P0/P03':>9}")
    for name, (rr, a2) in SECTIONS_2D.items():
        k = int(np.argmin(np.abs(rows[:, 0] - rr)))
        pr(f"  {rows[k,0]:7.2f}{rows[k,1]:9.1f}{a2:13.1f}{rows[k,4]:7.2f}{rows[k,3]/1e5:8.3f}{d['p_exit'](rr*1e-3)/1e5:14.3f}"
           f"{rows[k,2]/d['P03']:9.3f}   ({name})")
    pr("")
    pr("  Euler: no viscous deviation and no loss; the 2D RANS deviation was ~+0.5–1° relative to Euler-type turning,")
    pr("  so the viscous exit angle is expected slightly lower than the 3D Euler value.")
    if NBANDS == 1:
        pr("  Outlet boundary: SU2 imposes a uniform static pressure (design mid-span value), while the swirling flow needs p")
        pr("  rising from hub to tip; the hub sees too high a back pressure and the absolute capacity is biased low.")
        pr("  Variants are compared at the same boundary condition; NGV3D_BANDS=6 gives the radial-equilibrium outlet.")
    else:
        pr("  Outlet boundary: radial-equilibrium design pressure profile (constant nozzle angle, stepwise in bands), so the")
        pr("  capacity is evaluated against the pressure field the turbine rotor actually imposes at the design point.")
    with open(os.path.join(CASE, "ngv3d_results.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(out) + "\n")

    fig, axs = plt.subplots(1, 3, figsize=(13, 4.5), sharey=True)
    axs[0].plot(rows[:, 1], rows[:, 0], "b-", label="3D Euler")
    axs[0].plot([q[1] for q in SECTIONS_2D.values()], [q[0] for q in SECTIONS_2D.values()], "rs", label="2D RANS sections")
    axs[0].axvline(ALPHA_DESIGN, color="k", ls=":", label="design 64.3°")
    axs[0].set_xlabel("exit flow angle α (°)"); axs[0].set_ylabel("radius (mm)"); axs[0].legend(fontsize=8)
    axs[1].plot(rows[:, 4], rows[:, 0], "b-"); axs[1].axvline(1.0, color="k", ls=":")
    axs[1].set_xlabel("exit Mach (mass averaged)")
    axs[2].plot(rows[:, 3] / 1e5, rows[:, 0], "b-", label="3D Euler")
    axs[2].plot([d["p_exit"](q * 1e-3) / 1e5 for q in rows[:, 0]], rows[:, 0], "k:", label="radial equilibrium (design)")
    axs[2].set_xlabel("static pressure (bar)"); axs[2].legend(fontsize=8)
    for a_ in axs:
        a_.grid(alpha=0.3)
    fig.suptitle(f"NGV v5 — 3D Euler, plane 0.5 chord behind TE — capacity {(m_total/d['mg']-1)*100:+.1f} %")
    fig.tight_layout(); fig.savefig(os.path.join(CASE, "ngv3d_spanwise.png"), dpi=130)


if __name__ == "__main__":
    {"mesh": mesh, "run": run, "post": post, "config": config}[sys.argv[1] if len(sys.argv) > 1 else "mesh"]()
