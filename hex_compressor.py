"""Compressor impeller — single passage (30°, main + splitter blade) STRUCTURED HEX mesh + SU2 RANS (k-ω SST,
wall resolved).

RANS on the tetrahedral meshes diverged (WORK_SUMMARY.md §16). Here the mesh is generated directly in Python:
  * meridional plane: straight TFI-like lines between hub and casing; the blade tip line (TIP) is a mesh line ->
    the tip gap is resolved
  * H-mesh in the tangential direction, sheared with the inducer camber (θc(x)); the blade surfaces
    θ = θc ± asin(h/r) are mesh lines
  * cells inside the blades are removed (blanking); blade faces become the 'hub' (rotating) wall
  * first cell D1 at the walls (y+ ~1–3), two-sided geometric growth
Geometry: same as the CAD impeller (main blade 1.2 mm, splitter 1.0 mm at 15°).
Usage: python hex_compressor.py mesh | run [stage] | post | sweep <p1,p2,...> [iterations]
Environment: CASING_VERSION=v4 for the original shroud (cfd/compressor_rans_hex), otherwise v5 (cfd/compressor_rans_hex_v5);
             HEX_POUT = back pressure of the last stage (Pa)
"""
import math
import os
import re
import shutil
import subprocess
import sys

import numpy as np

import compressor_cfd as cc
from cycle import g_a, R, T0, P0

HERE = os.path.dirname(os.path.abspath(__file__))
CASE = os.path.join(HERE, "cfd", "compressor_rans_hex" if os.environ.get("CASING_VERSION") == "v4"
                    else "compressor_rans_hex_v5")
os.makedirs(CASE, exist_ok=True)
N_RPM = 103470.0
OMEGA = 2 * math.pi * N_RPM / 60
cc.CASE, cc.OMEGA = CASE, OMEGA
cc.MJ2 = dict(cc.MJ2, N=N_RPM)
SU2 = cc.SU2

# ------------------------------------------------------------------ geometry (mm)
HUB = [(10, 8), (18, 8), (26, 9.5), (32, 13), (36, 18), (39, 25), (41, 33), (41.5, 34.6), (41.5, 40)]
SHROUD = cc.meridional()[1]
TIP = [(17.5, 23.383), (18, 23.4), (24, 23.6), (28, 24.5), (31, 26.2), (33.3, 28.8), (34.8, 31.5), (35.5, 33),
       (35.7, 33.4)]                       # small extensions at the ends (to find intersections)
X_LE, X_SLE, R_TE = 18.0, 30.0, 33.0
H_MAIN, H_SPLIT, A_SPLIT = 0.6, 0.5, 15.0  # half thickness (mm), splitter angle
SEC = 30.0

# ------------------------------------------------------------------ mesh density
D1 = 0.010                                 # mm, first cell at the walls
NI = (16, 30, 44, 20)                      # inlet-LE, LE-splitter LE, splitter LE-TE, TE-outlet
NJ = (18, 4, 36, 4, 18)                    # A, main blade, B, splitter, C
NK = (44, 16)                              # hub-tip, tip gap
DI = 0.06                                  # mm, streamwise spacing at LE/TE


def theta_c(x):
    """inducer camber (rad): 0.242(1-ξ)^3, ξ=(x-18)/10"""
    xi = min(max((x - 18.0) / 10.0, 0.0), 1.0)
    return 0.242 * (1 - xi) ** 3


def geo1(n, L, d):
    """geometric distribution starting with d, n cells, total L -> fractions [0..1]"""
    if d * n >= L * 0.999:
        return np.linspace(0, 1, n + 1)
    lo, hi = 1.0 + 1e-9, 3.0
    for _ in range(80):
        q = 0.5 * (lo + hi)
        if d * (q ** n - 1) / (q - 1) > L:
            hi = q
        else:
            lo = q
    s = np.concatenate([[0], np.cumsum(d * q ** np.arange(n))])
    return s / s[-1]


def geo2(n, L, d):
    h = geo1(n // 2, L / 2, d) * 0.5
    return np.concatenate([h, 1 - h[::-1][1:]])


def geo_end(n, L, d):
    return 1 - geo1(n, L, d)[::-1]


class Poly:
    def __init__(self, pts):
        self.p = np.array(pts, float)
        self.s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(self.p, axis=0).T))])

    def at(self, s):
        return np.stack([np.interp(s, self.s, self.p[:, 0]), np.interp(s, self.s, self.p[:, 1])], -1)

    def s_where(self, k, v):
        """first crossing: coordinate k (0=x, 1=r) = v"""
        for a in range(len(self.p) - 1):
            c1, c2 = self.p[a, k], self.p[a + 1, k]
            if min(c1, c2) - 1e-9 <= v <= max(c1, c2) + 1e-9 and abs(c2 - c1) > 1e-12:
                return self.s[a] + (v - c1) / (c2 - c1) * (self.s[a + 1] - self.s[a])
        raise ValueError((k, v))


def intersection(a, b, poly):
    """fraction along segment a-b where it meets the polyline"""
    best = None
    for p, q in zip(poly[:-1], poly[1:]):
        d1, d2 = np.subtract(b, a), np.subtract(q, p)
        den = d1[0] * d2[1] - d1[1] * d2[0]
        if abs(den) < 1e-12:
            continue
        w = np.subtract(p, a)
        t = (w[0] * d2[1] - w[1] * d2[0]) / den
        u = (w[0] * d1[1] - w[1] * d1[0]) / den
        if -1e-9 <= u <= 1 + 1e-9 and 0 <= t <= 1:
            best = t if best is None else min(best, t)
    return best


def meridional_mesh():
    hub, sh = Poly(HUB), Poly(SHROUD)
    kh = [0, hub.s_where(0, X_LE), hub.s_where(0, X_SLE), hub.s[6], hub.s[-1]]
    ks = [0, sh.s_where(0, X_LE), sh.s_where(0, X_SLE), sh.s_where(1, R_TE), sh.s[-1]]
    # distribution with the mean length of each segment (DI near LE/TE)
    fr = []
    for g in range(4):
        L = 0.5 * ((kh[g + 1] - kh[g]) + (ks[g + 1] - ks[g]))
        n = NI[g]
        f = geo_end(n, L, DI) if g == 0 else (geo1(n, L, DI) if g == 3 else geo2(n, L, DI))
        fr.append(f if g == 0 else f[1:])
    seg = np.concatenate([np.full(len(f), g) for g, f in enumerate(fr)])
    fr = np.concatenate(fr)
    sH = np.array([kh[g] + f * (kh[g + 1] - kh[g]) for g, f in zip(seg, fr)])
    sS = np.array([ks[g] + f * (ks[g + 1] - ks[g]) for g, f in zip(seg, fr)])
    H, S = hub.at(sH), sh.at(sS)
    iLE, iSLE, iTE = NI[0], NI[0] + NI[1], NI[0] + NI[1] + NI[2]
    ftip = np.array([intersection(H[i], S[i], TIP) if iLE <= i <= iTE else np.nan for i in range(len(H))])
    ftip[:iLE] = ftip[iLE]
    ftip[iTE + 1:] = ftip[iTE]
    if np.isnan(ftip).any():
        raise RuntimeError("tip line intersection not found: " + str(np.where(np.isnan(ftip))))
    K1, K2 = NK
    XR = np.zeros((len(H), K1 + K2 + 1, 2))
    for i in range(len(H)):
        L = np.hypot(*(S[i] - H[i]))
        f = np.concatenate([ftip[i] * geo2(K1, ftip[i] * L, D1),
                            ftip[i] + (1 - ftip[i]) * geo2(K2, (1 - ftip[i]) * L, D1)[1:]])
        XR[i] = H[i] + f[:, None] * (S[i] - H[i])
    return XR, (iLE, iSLE, iTE), ftip, H, S


def build_mesh():
    XR, (iLE, iSLE, iTE), ftip, H, S = meridional_mesh()
    ni, nk = XR.shape[0], XR.shape[1]
    nA, nBm, nB, nBs, nC = NJ
    nj = sum(NJ) + 1
    P = np.zeros((ni, nj, nk, 3))
    for i in range(ni):
        for k in range(nk):
            x, r = XR[i, k]
            tc = theta_c(x)
            dm, ds = math.asin(H_MAIN / r), math.asin(H_SPLIT / r)
            b = [tc - math.radians(SEC / 4), tc - dm, tc + dm, tc + math.radians(A_SPLIT) - ds,
                 tc + math.radians(A_SPLIT) + ds, tc + math.radians(SEC * 0.75)]
            th = [b[0] + geo_end(nA, r * (b[1] - b[0]), D1) * (b[1] - b[0]),
                  (b[1] + np.linspace(0, 1, nBm + 1) * (b[2] - b[1]))[1:],
                  (b[2] + geo2(nB, r * (b[3] - b[2]), D1) * (b[3] - b[2]))[1:],
                  (b[3] + np.linspace(0, 1, nBs + 1) * (b[4] - b[3]))[1:],
                  (b[4] + geo1(nC, r * (b[5] - b[4]), D1) * (b[5] - b[4]))[1:]]
            th = np.concatenate(th)
            P[i, :, k] = np.stack([np.full(nj, x), r * np.cos(th), r * np.sin(th)], 1)
    # active cells
    A = np.ones((ni - 1, nj - 1, nk - 1), bool)
    K1 = NK[0]
    A[iLE:iTE, nA:nA + nBm, :K1] = False
    j0 = nA + nBm + nB
    A[iSLE:iTE, j0:j0 + nBs, :K1] = False
    return P, A, (iLE, iSLE, iTE), XR


def write_su2(P, A, iTE, path):
    ni, nj, nk = P.shape[:3]
    used = np.zeros((ni, nj, nk), bool)
    ci, cj, ck = np.nonzero(A)
    for di in (0, 1):
        for dj in (0, 1):
            for dk in (0, 1):
                used[ci + di, cj + dj, ck + dk] = True
    idx = -np.ones((ni, nj, nk), int)
    idx[used] = np.arange(used.sum())
    X = P[used] / 1000.0
    hexa = np.stack([idx[ci, cj, ck], idx[ci + 1, cj, ck], idx[ci + 1, cj + 1, ck], idx[ci, cj + 1, ck],
                     idx[ci, cj, ck + 1], idx[ci + 1, cj, ck + 1], idx[ci + 1, cj + 1, ck + 1],
                     idx[ci, cj + 1, ck + 1]], 1)
    # volume sign (must be positive)
    a, b, d, e = X[hexa[:, 0]], X[hexa[:, 1]], X[hexa[:, 3]], X[hexa[:, 4]]
    vol = np.einsum("ij,ij->i", np.cross(b - a, d - a), e - a)
    if (vol < 0).mean() > 0.5:
        hexa = hexa[:, [0, 3, 2, 1, 4, 7, 6, 5]]
        vol = -vol
    cen = X[hexa].mean(1)
    print(f"cells: {len(hexa)}  nodes: {len(X)}  negative volume: {(vol <= 0).sum()}")

    mark = {m: [] for m in ("inlet", "outlet", "per_a", "per_b", "hub", "shroud")}
    Ap = np.pad(A, 1, constant_values=False)          # outside the domain = inactive

    def faces(dirn, lo_side):
        # faces where A[c] is active and the neighbour along dirn is inactive / boundary
        sh = [0, 0, 0]
        sh[dirn] = -1 if lo_side else 1
        nb = np.roll(Ap, shift=[-s for s in sh], axis=(0, 1, 2))[1:-1, 1:-1, 1:-1]
        return np.argwhere(A & ~nb)

    cell_id = -np.ones(A.shape, int)
    cell_id[A] = np.arange(A.sum())
    # cell_id order is the same as np.nonzero (C order) -> matches the hexa rows
    for dirn in range(3):
        for lo in (True, False):
            c = faces(dirn, lo)
            ii, jj, kk = c.T
            o = [ii, jj, kk]
            o[dirn] = o[dirn] + (0 if lo else 1)
            fi, fj, fk = o
            if dirn == 0:
                q = [idx[fi, fj, fk], idx[fi, fj + 1, fk], idx[fi, fj + 1, fk + 1], idx[fi, fj, fk + 1]]
            elif dirn == 1:
                q = [idx[fi, fj, fk], idx[fi + 1, fj, fk], idx[fi + 1, fj, fk + 1], idx[fi, fj, fk + 1]]
            else:
                q = [idx[fi, fj, fk], idx[fi + 1, fj, fk], idx[fi + 1, fj + 1, fk], idx[fi, fj + 1, fk]]
            q = np.stack(q, 1)
            # outward normal
            fc = X[q].mean(1)
            nrm = np.cross(X[q[:, 1]] - X[q[:, 0]], X[q[:, 3]] - X[q[:, 0]])
            out = fc - cen[cell_id[ii, jj, kk]]
            flip = np.einsum("ij,ij->i", nrm, out) < 0
            q[flip] = q[flip][:, ::-1]
            # classification
            if dirn == 0 and lo:
                dom = ii == 0
            elif dirn == 0:
                dom = ii == A.shape[0] - 1
            elif dirn == 1 and lo:
                dom = jj == 0
            elif dirn == 1:
                dom = jj == A.shape[1] - 1
            elif dirn == 2 and lo:
                dom = kk == 0
            else:
                dom = kk == A.shape[2] - 1
            name_dom = {(0, True): "inlet", (0, False): "outlet", (1, True): "per_a", (1, False): "per_b",
                        (2, False): "shroud"}.get((dirn, lo))
            if name_dom:
                mark[name_dom].append(q[dom])
            else:   # k=0: impeller hub (rotating) up to the TE, then the stationary rear diffuser wall
                mark["hub"].append(q[dom & (ii < iTE)])
                mark["shroud"].append(q[dom & (ii >= iTE)])
            mark["hub"].append(q[~dom])          # blade faces (internal boundaries)
    with open(path, "w") as fh:
        fh.write("NDIME= 3\n")
        fh.write(f"NELEM= {len(hexa)}\n")
        np.savetxt(fh, np.column_stack([np.full(len(hexa), 12), hexa, np.arange(len(hexa))]), fmt="%d")
        fh.write(f"NPOIN= {len(X)}\n")
        np.savetxt(fh, np.column_stack([X, np.arange(len(X))]), fmt="%.9e %.9e %.9e %d")
        fh.write(f"NMARK= {len(mark)}\n")
        for m, L in mark.items():
            q = np.concatenate(L) if L else np.zeros((0, 4), int)
            fh.write(f"MARKER_TAG= {m}\nMARKER_ELEMS= {len(q)}\n")
            np.savetxt(fh, np.column_stack([np.full(len(q), 9), q]), fmt="%d")
            print(f"  {m:<7} {len(q)} faces")
    return X, hexa, vol


def quality(X, hexa, vol):
    e = X[hexa]
    edges = np.stack([np.linalg.norm(e[:, a] - e[:, b], axis=1) for a, b in
                      ((0, 1), (1, 2), (2, 3), (3, 0), (4, 5), (5, 6), (6, 7), (7, 4), (0, 4), (1, 5), (2, 6), (3, 7))], 1)
    ar = edges.max(1) / edges.min(1)
    s = (f"smallest volume {vol.min():.3e} m³, aspect ratio median {np.median(ar):.1f} / 99 % {np.percentile(ar, 99):.0f}"
         f" / max {ar.max():.0f}")
    print(s)
    return s


def plot_mesh(P, A, XR, iTE):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(1, 2, figsize=(13, 6))
    for k in range(0, XR.shape[1], 2):
        ax[0].plot(XR[:, k, 0], XR[:, k, 1], "b-", lw=0.3)
    for i in range(0, XR.shape[0], 2):
        ax[0].plot(XR[i, :, 0], XR[i, :, 1], "b-", lw=0.3)
    ax[0].plot(*np.array(TIP).T, "r-", lw=1.2, label="blade tip")
    ax[0].plot(*np.array(HUB).T, "k-", lw=1.5)
    ax[0].plot(*np.array(SHROUD).T, "k-", lw=1.5)
    ax[0].set_aspect("equal"); ax[0].set_title("Meridional mesh (every 2nd line)"); ax[0].legend()
    k = NK[0] // 2
    for i in range(P.shape[0]):
        ax[1].plot(np.full(P.shape[1], i), np.degrees(np.arctan2(P[i, :, k, 2], P[i, :, k, 1])), "b.", ms=0.6)
    ii, jj = np.nonzero(~A[:, :, k])
    ax[1].plot(ii + 0.5, np.degrees(np.arctan2(P[ii, jj, k, 2], P[ii, jj, k, 1])), "rs", ms=2, label="blade (removed)")
    ax[1].set_xlabel("i (streamwise)"); ax[1].set_ylabel("θ [°]"); ax[1].set_title("Blade to blade (mid span)")
    ax[1].legend()
    fig.tight_layout()
    fig.savefig(os.path.join(CASE, "hex_mesh.png"), dpi=130)


def mesh():
    P, A, (iLE, iSLE, iTE), XR = build_mesh()
    X, hexa, vol = write_su2(P, A, iTE, os.path.join(CASE, "compressor.su2"))
    s = quality(X, hexa, vol)
    with open(os.path.join(CASE, "mesh_quality.txt"), "w", encoding="utf-8") as fh:
        fh.write(f"cells {len(hexa)}, nodes {len(X)}, D1 = {D1*1000:.0f} µm\n{s}\n")
    plot_mesh(P, A, XR, iTE)
    config()


# ------------------------------------------------------------------ SU2 settings
P_LAST = float(os.environ.get("HEX_POUT", 1.50e5))
STAGES = [("h1", 1.05e5, 2500, "RESTART_SOL= NO\nRAMP_MOTION_FRAME= YES\n"
                               "RAMP_MOTION_FRAME_COEFF= ( 0.0, 20.0, 2000.0 )\nMUSCL_FLOW= NO\n", False),
          ("h2", 1.25e5, 1000, "RESTART_SOL= YES\nMUSCL_FLOW= NO\n", True),
          ("h3", 1.40e5, 1000, "RESTART_SOL= YES\nMUSCL_FLOW= NO\n", True),
          ("h4", P_LAST, 3000, "RESTART_SOL= YES\nMUSCL_FLOW= YES\nRAMP_MUSCL= YES\n"
                               "RAMP_MUSCL_COEFF= ( 0.0, 10.0, 800.0 )\n", True)]


def config():
    _, c = cc.outlet_pressure()
    for name, p, it, extra, sh in STAGES:
        cfg = f"""% Model jet compressor, structured hex single passage, RANS SST ({name})
SOLVER= RANS
KIND_TURB_MODEL= SST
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
FREESTREAM_TURBULENCEINTENSITY= 0.03
FREESTREAM_TURB2LAMVISCRATIO= 10.0
FLUID_MODEL= IDEAL_GAS
GAMMA_VALUE= {g_a}
GAS_CONSTANT= {R}
VISCOSITY_MODEL= SUTHERLAND
MU_REF= 1.716E-5
MU_T_REF= 273.15
SUTHERLAND_CONSTANT= 110.4
CONDUCTIVITY_MODEL= CONSTANT_PRANDTL
PRANDTL_LAM= 0.72
PRANDTL_TURB= 0.90
REF_LENGTH= 0.066
REF_AREA= 1.0
MARKER_HEATFLUX= ( hub, 0.0, shroud, 0.0 )
{"MARKER_SHROUD= ( shroud )" if sh else ""}
MARKER_PERIODIC= ( per_a, per_b, 0.0, 0.0, 0.0, {SEC}, 0.0, 0.0, 0.0, 0.0, 0.0 )
INLET_TYPE= TOTAL_CONDITIONS
MARKER_INLET= ( inlet, {T0}, {P0}, 1.0, 0.0, 0.0 )
MARKER_OUTLET= ( outlet, {p:.1f} )
MARKER_ANALYZE= ( inlet, outlet )
MARKER_ANALYZE_AVERAGE= MASSFLUX
NUM_METHOD_GRAD= GREEN_GAUSS
CFL_NUMBER= 1.0
CFL_ADAPT= YES
CFL_ADAPT_PARAM= ( 0.5, 1.03, 0.5, 20.0 )
ITER= {it}
LINEAR_SOLVER= FGMRES
LINEAR_SOLVER_PREC= ILU
LINEAR_SOLVER_ERROR= 1E-3
LINEAR_SOLVER_ITER= 20
CONV_NUM_METHOD_FLOW= ROE
ENTROPY_FIX_COEFF= 0.05
SLOPE_LIMITER_FLOW= VENKATAKRISHNAN
VENKAT_LIMITER_COEFF= 0.05
TIME_DISCRE_FLOW= EULER_IMPLICIT
CONV_NUM_METHOD_TURB= SCALAR_UPWIND
MUSCL_TURB= NO
TIME_DISCRE_TURB= EULER_IMPLICIT
CONV_FIELD= RMS_DENSITY
CONV_RESIDUAL_MINVAL= -9
CONV_STARTITER= 50
MESH_FILENAME= compressor.su2
MESH_FORMAT= SU2
SCREEN_OUTPUT= ( INNER_ITER, WALL_TIME, RMS_DENSITY, RMS_TKE, AVG_CFL, SURFACE_MASSFLOW )
SCREEN_WRT_FREQ_INNER= 25
HISTORY_OUTPUT= ( ITER, RMS_RES, FLOW_COEFF, CFL_NUMBER )
VOLUME_OUTPUT= ( SOLUTION, PRIMITIVE )
OUTPUT_FILES= ( RESTART, RESTART_ASCII, PARAVIEW )
OUTPUT_WRT_FREQ= 500
"""
        with open(os.path.join(CASE, f"hex_{name}.cfg"), "w", encoding="ascii") as fh:
            fh.write(cfg)
    print("config files written:", [k[0] for k in STAGES])


def run(start=None):
    n = os.cpu_count() or 2
    names = [k[0] for k in STAGES]
    if start:
        names = names[names.index(start):]
    for name in names:
        with open(os.path.join(CASE, f"log_{name}.txt"), "w") as log:
            r = subprocess.run([SU2, "-t", str(n), f"hex_{name}.cfg"], cwd=CASE, stdout=log, stderr=subprocess.STDOUT)
        print(f"stage {name}: exit code {r.returncode}", flush=True)
        if r.returncode != 0:
            break


def post():
    cc.post(label="CFD (hex RANS)", note="Isentropic efficiency (total-to-total)")


def sweep(pressures, it=2000):
    """back-pressure sweep (speed line) starting from the last solution; results copied for every point"""
    n = os.cpu_count() or 2
    s0 = open(os.path.join(CASE, "hex_h4.cfg")).read()
    for p in pressures:
        s = re.sub(r"MARKER_OUTLET= \( outlet, [0-9.]+ \)", f"MARKER_OUTLET= ( outlet, {p:.1f} )", s0)
        s = re.sub(r"(?m)^ITER= \d+", f"ITER= {it}", s)
        s = re.sub(r"(?m)^RAMP_MUSCL.*\n", "", s)
        cfg = f"hex_p{p/1e3:.0f}.cfg"
        open(os.path.join(CASE, cfg), "w").write(s)
        with open(os.path.join(CASE, f"log_p{p/1e3:.0f}.txt"), "w") as log:
            r = subprocess.run([SU2, "-t", str(n), cfg], cwd=CASE, stdout=log, stderr=subprocess.STDOUT)
        print(f"p = {p/1e5:.2f} bar: exit code {r.returncode}", flush=True)
        if r.returncode != 0:
            break
        post()
        for f in ("compressor_results.txt", "restart.csv", "history.csv"):
            shutil.copy(os.path.join(CASE, f), os.path.join(CASE, f"p{p/1e3:.0f}_{f}"))


if __name__ == "__main__":
    a = sys.argv[1] if len(sys.argv) > 1 else "mesh"
    if a == "sweep":
        sweep([float(v) for v in sys.argv[2].split(",")], int(sys.argv[3]) if len(sys.argv) > 3 else 2000)
    elif a == "mesh":
        mesh()
    elif a == "config":
        config()
    elif a == "run":
        run(sys.argv[2] if len(sys.argv) > 2 else None)
    elif a == "post":
        post()
