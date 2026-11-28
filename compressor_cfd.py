"""Model jet compressor impeller — 3D single-sector CFD (SU2, rotating frame, Euler).

30° periodic sector = 1 main blade + 1 splitter blade. Flow volume: casing inner surface (wall mid-line offset
1 mm inwards), impeller hub, vaneless diffuser up to r = 40 mm. Tip clearance included.
Euler (inviscid): to check slip factor, pressure ratio and mass flow against the meanline.
Steps:  py -X utf8 compressor_cfd.py mesh | run | post
Environment: COMP_N = speed (v3: 103470; default v2 speed -> cfd/compressor_euler), COMP_PS8 = s8 back pressure (Pa),
             CASING_VERSION = v4 for the original shroud (tip gap 0.5–1.1 mm), otherwise v5 (0.4 mm)
"""
import math
import os
import subprocess
import sys

from cycle import cp_a, g_a, R, T0, P0
from meanline import compressor, static_state, solve_velocity

HERE = os.path.dirname(os.path.abspath(__file__))
SU2 = os.path.join(HERE, "tools", "su2", "bin", "SU2_CFD.exe")
STEP = os.path.join(HERE, "cad_v2", "step", "Compressor_Impeller.step")
N_RPM = float(os.environ.get("COMP_N", 101674))
CASE = os.path.join(HERE, "cfd", "compressor_euler" if N_RPM == 101674 else f"compressor_euler_{N_RPM:.0f}")
os.makedirs(CASE, exist_ok=True)

MJ2 = dict(m=0.2525, N=N_RPM, D2=0.066, D1t=0.0468, D1h=0.015, Z=24, b2=0.0055, eta_c=0.75,
           b_dif=0.0067, r_dif=0.046, L_mer=0.030)
OMEGA = 2 * math.pi * MJ2["N"] / 60
SECTOR, A0 = 30.0, -7.5           # deg; sector -7.5° .. +22.5° (main blade 0°, splitter 15°)
R_OUT = 40.0                      # mm, outlet (inside the diffuser)

# casing wall mid-line (CAD) — inner surface = 1 mm towards the flow
CASING_V4 = [(8, 26.5), (18, 24.9), (24, 25.1), (28, 26.0), (30.4, 27.8), (32.0, 30.0), (33.2, 32.4), (33.8, 35), (33.8, 48)]
# v5: 0.4 mm clearance to the blade tip everywhere (after the hex RANS study)
CASING = [(8, 26.5), (17.95, 24.8), (23.82, 24.99), (27.49, 25.82), (30.11, 27.3), (32.15, 29.61), (33.55, 32.14),
          (34.1, 33.31), (34.1, 48)]
if os.environ.get("CASING_VERSION") == "v4":
    CASING = CASING_V4


def inner_surface(pts, d=1.0):
    """Offsets a polyline by d along its right-hand normal (towards the flow)."""
    nrm = []
    for (x1, y1), (x2, y2) in zip(pts[:-1], pts[1:]):
        L = math.hypot(x2 - x1, y2 - y1)
        nrm.append(((y2 - y1) / L, -(x2 - x1) / L))
    out = []
    for i, (x, y) in enumerate(pts):
        if i == 0:
            nx, ny = nrm[0]
        elif i == len(pts) - 1:
            nx, ny = nrm[-1]
        else:
            ax, ay = nrm[i - 1]; bx, by = nrm[i]
            nx, ny = ax + bx, ay + by
            k = (ax * nx + ay * ny)
            nx, ny = nx / k, ny / k          # corner (mitre) correction
        out.append((x + d * nx, y + d * ny))
    return out


def meridional():
    s = inner_surface(CASING)
    # start at x = 10, end at r = R_OUT
    (xa, ya), (xb, yb) = s[0], s[1]
    r10 = ya + (10 - xa) * (yb - ya) / (xb - xa)
    shroud = [(10.0, r10)] + [p for p in s[1:] if p[1] < R_OUT]
    shroud.append((s[-1][0], R_OUT))
    lower = [(10, 8), (17.8, 8), (18.5, 7), (44.5, 7), (44.5, 33.6), (41.5, 34.6), (41.5, R_OUT)]
    return lower + shroud[::-1], shroud


def outlet_pressure():
    """Meanline static pressure at r = R_OUT in the vaneless diffuser (lossless, rCθ constant)."""
    c = compressor(**MJ2)
    r2, r = MJ2["D2"] / 2, R_OUT / 1e3
    Ct = c["Ct2"] * r2 / r
    Cr = solve_velocity(MJ2["m"] / (2 * math.pi * r * MJ2["b_dif"]),
                        lambda q: static_state(c["T02"], c["P02i"], math.hypot(q, Ct), cp_a, g_a)[2])
    T, p, rho = static_state(c["T02"], c["P02i"], math.hypot(Cr, Ct), cp_a, g_a)
    return p, c


def mesh():
    import gmsh
    poly, shroud = meridional()
    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    gmsh.option.setString("Geometry.OCCTargetUnit", "MM")
    gmsh.model.add("compressor")
    occ = gmsh.model.occ
    pts = [occ.addPoint(x, r, 0) for x, r in poly]
    lines = [occ.addLine(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))]
    surf = occ.addPlaneSurface([occ.addCurveLoop(lines)])
    occ.rotate([(2, surf)], 0, 0, 0, 1, 0, 0, math.radians(A0))
    vol = [e for e in occ.revolve([(2, surf)], 0, 0, 0, 1, 0, 0, math.radians(SECTOR)) if e[0] == 3]
    imp = occ.importShapes(STEP)
    occ.synchronize()
    imp_v = [e for e in imp if e[0] == 3]
    fl, _ = occ.cut(vol, imp_v)
    occ.synchronize()
    vols = [e for e in fl if e[0] == 3]
    print("flow volumes:", len(vols))

    # surface classification (from the mid-point on the surface)
    grp = {"inlet": [], "outlet": [], "per_a": [], "per_b": [], "wall": []}
    for dim, tag in gmsh.model.getBoundary(vols, oriented=False):
        lo, hi = gmsh.model.getParametrizationBounds(2, tag)
        x, y, z = gmsh.model.getValue(2, tag, [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2])
        r, phi = math.hypot(y, z), math.degrees(math.atan2(z, y))
        bb = gmsh.model.getBoundingBox(2, tag)
        if abs(bb[0] - 10) < 1e-3 and abs(bb[3] - 10) < 1e-3:
            grp["inlet"].append(tag)
        elif abs(r - R_OUT) < 0.05 and bb[0] > 34 and bb[3] < 42:
            grp["outlet"].append(tag)
        elif abs(phi - A0) < 0.01:
            grp["per_a"].append(tag)
        elif abs(phi - (A0 + SECTOR)) < 0.01:
            grp["per_b"].append(tag)
        else:
            grp["wall"].append(tag)
    print({k: len(v) for k, v in grp.items()})
    a = math.radians(SECTOR)
    T = [1, 0, 0, 0, 0, math.cos(a), -math.sin(a), 0, 0, math.sin(a), math.cos(a), 0, 0, 0, 0, 1]
    gmsh.model.mesh.setPeriodic(2, grp["per_b"], grp["per_a"], T)

    # sizes: 0.22 mm near blades/hub, 0.7 mm far away; 0.25 mm on the casing for the tip gap
    f_d = gmsh.model.mesh.field.add("Distance")
    gmsh.model.mesh.field.setNumbers(f_d, "SurfacesList", grp["wall"])
    gmsh.model.mesh.field.setNumber(f_d, "Sampling", 60)
    f_t = gmsh.model.mesh.field.add("Threshold")
    gmsh.model.mesh.field.setNumber(f_t, "InField", f_d)
    gmsh.model.mesh.field.setNumber(f_t, "SizeMin", 0.22)
    gmsh.model.mesh.field.setNumber(f_t, "SizeMax", 0.7)
    gmsh.model.mesh.field.setNumber(f_t, "DistMin", 0.3)
    gmsh.model.mesh.field.setNumber(f_t, "DistMax", 3.0)
    gmsh.model.mesh.field.setAsBackgroundMesh(f_t)
    gmsh.option.setNumber("Mesh.MeshSizeExtendFromBoundary", 0)
    gmsh.option.setNumber("Mesh.MeshSizeFromPoints", 0)
    gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", 12)
    gmsh.option.setNumber("Mesh.Algorithm3D", 10)
    gmsh.option.setNumber("General.NumThreads", max(1, (os.cpu_count() or 2) - 1))
    for k, v in grp.items():
        gmsh.model.addPhysicalGroup(2, v, name=k)
    gmsh.model.addPhysicalGroup(3, [t for _, t in vols], name="fluid")
    gmsh.model.mesh.generate(3)
    gmsh.option.setNumber("Mesh.ScalingFactor", 0.001)
    gmsh.write(os.path.join(CASE, "compressor.su2"))
    _, el, _ = gmsh.model.mesh.getElements(3)
    print("cell count:", sum(len(e) for e in el))
    gmsh.finalize()
    config()


# Staged start-up: (name, outlet pressure ratio [relative to target], iterations, extra settings)
# 1) speed ramp 0 -> full speed, low back pressure, 1st order
# 2) intermediate back pressure, 1st order   3) target back pressure, ramp to 2nd order (MUSCL)
STAGES = [
    ("s1", 0.40, 1500, "RESTART_SOL= NO\nRAMP_MOTION_FRAME= YES\nRAMP_MOTION_FRAME_COEFF= ( 0.0, 20.0, 1000.0 )\nMUSCL_FLOW= NO\n"),
] + [(f"s{k + 2}", o, 500, "RESTART_SOL= YES\nMUSCL_FLOW= NO\n")          # back pressure in ~0.25 bar steps
      for k, o in enumerate((0.50, 0.62, 0.74, 0.86, 1.00))] + [
    ("s7", 1.00, 2500, "RESTART_SOL= YES\nMUSCL_FLOW= YES\nRAMP_MUSCL= YES\nRAMP_MUSCL_COEFF= ( 0.0, 10.0, 800.0 )\n"),
    # s6 (2.07 bar) diverged: the flow dropped into stall. The design flow (0.2525 kg/s) is reached at ~1.60 bar;
    # a value > 10 is taken as an absolute pressure (Pa)
    ("s8", float(os.environ.get("COMP_PS8", 1.60e5)), 2500,
     "RESTART_SOL= YES\nMUSCL_FLOW= YES\nRAMP_MUSCL= YES\nRAMP_MUSCL_COEFF= ( 0.0, 10.0, 800.0 )\n"),
]


def config():
    p_out, c = outlet_pressure()
    for name, ratio, it, extra in STAGES:
        _write_config(name, ratio if ratio > 10 else (p_out * ratio if ratio < 1 else p_out), it, extra, c)
    print(f"SU2 config files written (target outlet static pressure {p_out/1e5:.3f} bar)")


def _write_config(name, p_out, it, extra, c):
    cfg = f"""% Model jet compressor impeller, 30 deg sector, Euler, rotating frame - compressor_cfd.py ({name})
SOLVER= EULER
MATH_PROBLEM= DIRECT
{extra}SOLUTION_FILENAME= restart
RESTART_FILENAME= restart
GRID_MOVEMENT= ROTATING_FRAME
MOTION_ORIGIN= 0.0 0.0 0.0
ROTATION_RATE= {OMEGA:.3f} 0.0 0.0
REF_DIMENSIONALIZATION= DIMENSIONAL
INIT_OPTION= TD_CONDITIONS
MACH_NUMBER= {c['M1']:.4f}
AOA= 0.0
SIDESLIP_ANGLE= 0.0
FREESTREAM_PRESSURE= {c['P1']:.1f}
FREESTREAM_TEMPERATURE= {c['T1']:.2f}
FLUID_MODEL= IDEAL_GAS
GAMMA_VALUE= {g_a}
GAS_CONSTANT= {R}
REF_LENGTH= 0.066
REF_AREA= 1.0
MARKER_EULER= ( wall )
MARKER_PERIODIC= ( per_a, per_b, 0.0, 0.0, 0.0, {SECTOR}, 0.0, 0.0, 0.0, 0.0, 0.0 )
INLET_TYPE= TOTAL_CONDITIONS
MARKER_INLET= ( inlet, {T0}, {P0}, 1.0, 0.0, 0.0 )
MARKER_OUTLET= ( outlet, {p_out:.1f} )
MARKER_ANALYZE= ( inlet, outlet )
MARKER_ANALYZE_AVERAGE= MASSFLUX
NUM_METHOD_GRAD= WEIGHTED_LEAST_SQUARES
CFL_NUMBER= 1.0
CFL_ADAPT= YES
CFL_ADAPT_PARAM= ( 0.5, 1.1, 0.5, 8.0 )
ITER= {it}
LINEAR_SOLVER= FGMRES
LINEAR_SOLVER_PREC= ILU
LINEAR_SOLVER_ERROR= 1E-3
LINEAR_SOLVER_ITER= 15
CONV_NUM_METHOD_FLOW= ROE
SLOPE_LIMITER_FLOW= VENKATAKRISHNAN
VENKAT_LIMITER_COEFF= 0.05
TIME_DISCRE_FLOW= EULER_IMPLICIT
CONV_FIELD= RMS_DENSITY
CONV_RESIDUAL_MINVAL= -9
CONV_STARTITER= 50
MESH_FILENAME= compressor.su2
MESH_FORMAT= SU2
SCREEN_OUTPUT= ( INNER_ITER, WALL_TIME, RMS_DENSITY, SURFACE_MASSFLOW )
SCREEN_WRT_FREQ_INNER= 50
HISTORY_OUTPUT= ( ITER, RMS_RES, FLOW_COEFF )
OUTPUT_FILES= ( RESTART, RESTART_ASCII, PARAVIEW )
OUTPUT_WRT_FREQ= 500
"""
    with open(os.path.join(CASE, f"compressor_{name}.cfg"), "w", encoding="ascii") as fh:
        fh.write(cfg)


def run(start=None):
    n = max(1, (os.cpu_count() or 2) - 1)
    names = [k[0] for k in STAGES]
    if start and "," in start:
        names = start.split(",")                    # explicit list, e.g. s1,s2,s3,s4,s8
    elif start:
        names = names[names.index(start):]
    for name in names:
        with open(os.path.join(CASE, f"su2_log_{name}.txt"), "w", encoding="utf-8") as log:
            r = subprocess.run([SU2, "-t", str(n), f"compressor_{name}.cfg"], cwd=CASE, stdout=log, stderr=subprocess.STDOUT)
        print(f"stage {name}: exit code {r.returncode}", flush=True)
        if r.returncode != 0:
            break


# ---------------------------------------------------------------- post-processing
def read_su2(path):
    import numpy as np
    with open(path) as fh:
        L = fh.read().splitlines()
    i, mark = 0, {}
    while i < len(L):
        s = L[i]
        if s.startswith("NELEM"):
            i += int(s.split("=")[1]) + 1; continue
        if s.startswith("NPOIN"):
            n = int(s.split("=")[1].split()[0])
            xyz = np.array([[float(v) for v in L[i + 1 + k].split()[:3]] for k in range(n)])
            i += n + 1; continue
        if s.startswith("MARKER_TAG"):
            tag = s.split("=")[1].strip()
            ne = int(L[i + 1].split("=")[1])
            faces = []
            for k in range(ne):
                v = list(map(int, L[i + 2 + k].split()))
                if v[0] == 5:
                    faces.append(v[1:4])
                elif v[0] == 9:
                    faces += [[v[1], v[2], v[3]], [v[1], v[3], v[4]]]
            mark[tag] = faces
            i += ne + 2; continue
        i += 1
    return xyz, mark


def post(label="CFD (Euler)", note="Isentropic efficiency (Euler: numerical loss only)"):
    import csv
    import numpy as np
    xyz, mark = read_su2(os.path.join(CASE, "compressor.su2"))
    with open(os.path.join(CASE, "restart.csv")) as fh:
        rd = csv.reader(fh)
        hdr = [h.strip().strip('"') for h in next(rd)]
        D = np.array([[float(v) for v in r] for r in rd])
    col = {h: k for k, h in enumerate(hdr)}
    rho = D[:, col["Density"]]
    V = np.stack([D[:, col["Momentum_x"]], D[:, col["Momentum_y"]], D[:, col["Momentum_z"]]], 1) / rho[:, None]
    p = (g_a - 1) * (D[:, col["Energy"]] - 0.5 * rho * (V ** 2).sum(1))

    def flux(tag, outward):
        f = np.array(mark[tag])
        a, b, c = xyz[f[:, 0]], xyz[f[:, 1]], xyz[f[:, 2]]
        n = 0.5 * np.cross(b - a, c - a)
        cen = (a + b + c) / 3
        sgn = np.sign((n * outward(cen)).sum(1))
        n = n * sgn[:, None]
        r_, V_, p_ = rho[f].mean(1), V[f].mean(1), p[f].mean(1)
        m = r_ * (V_ * n).sum(1)
        T = p_ / (r_ * R)
        V2 = (V_ ** 2).sum(1)
        T0_ = T + V2 / (2 * cp_a)
        P0_ = p_ * (T0_ / T) ** (g_a / (g_a - 1))
        phi = np.arctan2(cen[:, 2], cen[:, 1])
        Vt = -V_[:, 1] * np.sin(phi) + V_[:, 2] * np.cos(phi)
        rr = np.hypot(cen[:, 1], cen[:, 2])
        M = m.sum()
        return dict(m=M, T0=(m * T0_).sum() / M, P0=(m * P0_).sum() / M, rVt=(m * rr * Vt).sum() / M,
                    p=(p_ * np.linalg.norm(n, axis=1)).sum() / np.linalg.norm(n, axis=1).sum())

    inl = flux("inlet", lambda c: np.tile([-1.0, 0, 0], (len(c), 1)))
    out = flux("outlet", lambda c: np.stack([np.zeros(len(c)), c[:, 1], c[:, 2]], 1))
    n_sec = 360 / SECTOR
    PR = out["P0"] / inl["P0"]
    tau = out["T0"] / inl["T0"]
    eta = (PR ** ((g_a - 1) / g_a) - 1) / (tau - 1)
    r2, U2 = MJ2["D2"] / 2, OMEGA * MJ2["D2"] / 2
    sigma = (out["rVt"] - inl["rVt"]) / (r2 * U2)
    w = cp_a * (out["T0"] - inl["T0"])
    _, c = outlet_pressure()
    lines = []

    def row(a, b, d=""):
        lines.append(f"  {a:<42}{b:>18}  {d}"); print(lines[-1])
    row("", label, "meanline")
    row("Mass flow (12 sectors)", f"{-inl['m']*n_sec:.4f} / {out['m']*n_sec:.4f}", f"{MJ2['m']} kg/s (inlet / outlet)")
    row("Inlet swirl r·Cθ (should be ≈0)", f"{inl['rVt']:.3f}", "m²/s")
    row("Slip factor σ = ΔrCθ/(r2·U2)", f"{sigma:.3f}", f"{c['sigma']:.3f} (Stanitz, 24 blades)")
    row("Specific work cp·ΔT0", f"{w/1e3:.1f}", f"{c['w']/1e3:.1f} kJ/kg (incl. μ=1.04)")
    row("Total pressure ratio (r=40 mm)", f"{PR:.3f}", f"{c['PR']:.3f} (with η_c=0.75)")
    row(note, f"{eta:.3f}", "")
    row("Outlet static pressure", f"{out['p']/1e5:.3f} bar", "boundary condition")
    with open(os.path.join(CASE, "compressor_results.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    step = sys.argv[1] if len(sys.argv) > 1 else "mesh"
    if step == "run":
        run(sys.argv[2] if len(sys.argv) > 2 else None)
    else:
        {"mesh": mesh, "post": post, "config": config}[step]()
