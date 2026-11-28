"""Rotordynamics — model jet shaft + impeller + turbine on two bearings (critical speeds, Campbell, stiffness map).

Model: Timoshenko beam finite elements (4 dof per node: y, z, θy, θz), rigid discs (m, Id, Ip, gyroscopic),
isotropic bearing springs. Equation of motion  M q'' + (C + Ω·G) q' + K q = 0  -> state-space eigenvalues.
Critical speed: forward whirl frequency = 1× speed (synchronous).
Geometry (cad_v5): Ø8 journals, Ø20/Ø14 tube between the bearings; impeller CG x≈33 mm; turbine CG x≈190.5 mm;
bearings (608) at x = 54 and 179.5 mm.
Usage: py -X utf8 rotordynamics.py [journal_diameter_mm [bore_mm]]  -> rotordynamics_*.txt, rotordynamics_*.png
"""
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
E, G_, RHO = 205e9, 80e9, 7850.0
N0 = 103470.0
PROFILE = []                       # stepped shaft: [(x0, x1, outer Ø, inner Ø)] mm; empty -> plain shaft
V5_PROFILE = [(58.5, 174, 20.0, 14.0)]
V5_BEARINGS = (54.0, 179.5)


def scan_critical_speeds(profile, k_bearing, x_bearings=(50.0, 168.0), nmod=8):
    """Returns the synchronous forward-whirl critical speeds (0–140 %)."""
    global PROFILE
    PROFILE = profile
    M, K, Gm, xs = assemble(8.0, k_bearing, x_bearings=x_bearings)
    oms = np.linspace(0, 1.4 * N0, 36) * 2 * math.pi / 60
    tab = [[f for f, direction, _ in whirl_modes(M, K, Gm, om) if direction == "forward"][:nmod] for om in oms]
    cr = []
    for mode in range(nmod):
        fw = np.array([t[mode] if len(t) > mode else np.nan for t in tab])
        g = fw - oms / (2 * math.pi)
        for i in range(len(oms) - 1):
            if g[i] > 0 and g[i + 1] <= 0:
                cr.append(float((oms[i] + (oms[i + 1] - oms[i]) * g[i] / (g[i] - g[i + 1])) * 60 / (2 * math.pi)))
    return sorted(cr)


def assemble(d_shaft=8.0, k_bearing=1.0e7, x_bearings=V5_BEARINGS, nodes=None, bore=0.0):
    """nodes: element boundaries (mm). Discs and bearings sit on nodes."""
    xs = sorted(set(list(x_bearings) + (nodes or [10, 18, 26, 33, 40, 45, 50, 60, 75, 90, 105, 120, 135, 150, 160, 168, 175,
                                                  183.5, 190.5, 197])))
    disk = {33.0: (0.099, 2.0e-5, 3.6e-5),          # impeller: m kg, Id, Ip kg·m² (CAD mass, ~disc inertia)
            190.5: (0.128, 2.4e-5, 4.4e-5)}          # turbine (blisk with thick hub)
    n = len(xs); nd = 4 * n
    M = np.zeros((nd, nd)); K = np.zeros((nd, nd)); Gm = np.zeros((nd, nd))
    kap = 0.9
    for e in range(n - 1):
        L = (xs[e + 1] - xs[e]) / 1e3
        xm = 0.5 * (xs[e] + xs[e + 1])
        dd, di = d_shaft, bore
        for (a, b, do_, di_) in PROFILE:
            if a <= xm <= b:
                dd, di = do_, di_
        ro, ri = dd / 2e3, di / 2e3
        A = math.pi * (ro ** 2 - ri ** 2); I = math.pi / 4 * (ro ** 4 - ri ** 4)
        phi = 12 * E * I / (kap * G_ * A * L ** 2)
        # single-plane bending stiffness (Timoshenko), dof: [w1, θ1, w2, θ2]
        k = E * I / ((1 + phi) * L ** 3) * np.array([[12, 6 * L, -12, 6 * L],
                                                     [6 * L, (4 + phi) * L ** 2, -6 * L, (2 - phi) * L ** 2],
                                                     [-12, -6 * L, 12, -6 * L],
                                                     [6 * L, (2 - phi) * L ** 2, -6 * L, (4 + phi) * L ** 2]])
        m = RHO * A * L / 420 * np.array([[156, 22 * L, 54, -13 * L], [22 * L, 4 * L ** 2, 13 * L, -3 * L ** 2],
                                          [54, 13 * L, 156, -22 * L], [-13 * L, -3 * L ** 2, -22 * L, 4 * L ** 2]])
        mr = RHO * I / (30 * L) * np.array([[36, 3 * L, -36, 3 * L], [3 * L, 4 * L ** 2, -3 * L, -L ** 2],
                                            [-36, -3 * L, 36, -3 * L], [3 * L, -L ** 2, -3 * L, 4 * L ** 2]])
        i0 = 4 * e
        # plane y (w=y, θ=θz) and plane z (w=z, θ=-θy) -> dof order [y, z, θy, θz]
        iy = [i0 + 0, i0 + 3, i0 + 4, i0 + 7]
        iz = [i0 + 1, i0 + 2, i0 + 5, i0 + 6]
        sz = np.array([1, -1, 1, -1])
        for idx, sgn in ((iy, np.ones(4)), (iz, sz)):
            S = np.outer(sgn, sgn)
            K[np.ix_(idx, idx)] += k * S
            M[np.ix_(idx, idx)] += (m + mr) * S
        # distributed shaft gyroscopics, simplified: Ip lumped at the nodes
        Ip_e = RHO * 2 * I * L
        for j in (e, e + 1):
            Gm[4 * j + 2, 4 * j + 3] += Ip_e / 2; Gm[4 * j + 3, 4 * j + 2] -= Ip_e / 2
    for xd, (md, Id, Ip) in disk.items():
        j = xs.index(xd)
        M[4 * j, 4 * j] += md; M[4 * j + 1, 4 * j + 1] += md
        M[4 * j + 2, 4 * j + 2] += Id; M[4 * j + 3, 4 * j + 3] += Id
        Gm[4 * j + 2, 4 * j + 3] += Ip; Gm[4 * j + 3, 4 * j + 2] -= Ip
    for xb in x_bearings:
        j = xs.index(xb)
        K[4 * j, 4 * j] += k_bearing; K[4 * j + 1, 4 * j + 1] += k_bearing
    return M, K, Gm, xs


def whirl_modes(M, K, Gm, Om):
    nd = len(M)
    Z, Iden = np.zeros((nd, nd)), np.eye(nd)
    A = np.block([[Z, Iden], [-np.linalg.solve(M, K), -np.linalg.solve(M, Om * Gm)]])
    lam, V = np.linalg.eig(A)
    out = []
    for l, v in zip(lam, V.T):
        if l.imag <= 1e-6:
            continue
        x = v[:nd]
        y_, z_ = x[0::4], x[1::4]
        # forward whirl: z lags y by 90° (with e^{iωt}: z = -i·y for forward)
        direction = np.sum((y_.conj() * z_).imag)
        out.append((l.imag / (2 * math.pi), "forward" if direction < 0 else "backward", np.abs(y_) + np.abs(z_)))
    out.sort(key=lambda t: t[0])
    return out


def critical_speeds(d_shaft, k_bearing, bore=0.0):
    M, K, Gm, xs = assemble(d_shaft, k_bearing, bore=bore)
    oms = np.linspace(0, 1.3 * N0, 27) * 2 * math.pi / 60
    table = [whirl_modes(M, K, Gm, om) for om in oms]
    result = []
    for mode in range(4):
        fw = [[f for f, dr, _ in t if dr == "forward"][mode] if len([1 for _, dr, _ in t if dr == "forward"]) > mode else np.nan
              for t in table]
        fw = np.array(fw)
        g = fw - oms / (2 * math.pi)
        for i in range(len(oms) - 1):
            if g[i] > 0 and g[i + 1] <= 0:
                om_c = oms[i] + (oms[i + 1] - oms[i]) * g[i] / (g[i] - g[i + 1])
                result.append((mode + 1, om_c * 60 / (2 * math.pi)))
    return result, oms, table, xs


def main():
    global PROFILE
    PROFILE = V5_PROFILE                       # selected design (CAD v5): Ø20/Ø14 tube between the bearings
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    d = float(sys.argv[1]) if len(sys.argv) > 1 else 8.0
    bore = float(sys.argv[2]) if len(sys.argv) > 2 else 0.0
    lines = [f"ROTORDYNAMICS — Ø{d:.1f} mm journals" + (f" (bore Ø{bore:.1f})" if bore else "")
             + f", Ø20/Ø14 tube between, bearings x = {V5_BEARINGS[0]} / {V5_BEARINGS[1]} mm"]
    lines.append(f"  {'bearing stiffness':>18}  forward-whirl critical speeds (rpm, % design)")
    cmap = {}
    for k in (2e5, 5e5, 1e6, 2e6, 5e6, 1e7, 3e7, 1e8):
        cr, oms, table, xs = critical_speeds(d, k, bore)
        cmap[k] = cr
        lines.append(f"  {k:>14.0e} N/m  " + ", ".join(f"mode{m}: {r:,.0f} ({r/N0*100:.0f}%)" for m, r in cr if r < 1.3 * N0))
    # free-free bending (very soft bearings -> rigid-body modes ~0, first bending)
    M, K, Gm, xs = assemble(d, 1.0, bore=bore)
    w = whirl_modes(M, K, Gm, N0 * 2 * math.pi / 60)
    bending = [f for f, dr, _ in w if dr == "forward" and f > 50][:2]
    lines.append(f"  free-free first bending (forward, at design speed): {bending[0]:,.0f} Hz = "
                 f"{bending[0]*60:,.0f} rpm ({bending[0]*60/N0*100:.0f}%)")
    print("\n".join(lines))
    tag = f"d{d:.0f}" + (f"i{bore:.0f}" if bore else "")
    with open(os.path.join(HERE, f"rotordynamics_{tag}.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    # Campbell (k = 1e6: soft O-ring mounts) and critical-speed map
    fig, axs = plt.subplots(1, 2, figsize=(13, 5))
    for k, ax in ((1e6, axs[0]),):
        cr, oms, table, xs = critical_speeds(d, k, bore)
        rpm = oms * 60 / (2 * math.pi)
        for mode in range(4):
            for dr, st in (("forward", "-"), ("backward", "--")):
                y = [([f for f, yy, _ in t if yy == dr] + [np.nan] * 8)[mode] * 60 for t in table]
                ax.plot(rpm / N0 * 100, np.array(y) / 1e3, st, color=f"C{mode}", lw=1.3,
                        label=f"mode {mode+1} {dr}" if mode < 3 else None)
        ax.plot([0, 130], [0, 1.3 * N0 / 1e3], "k-", lw=1.5, label="1× speed")
        ax.axvspan(60, 105, color="0.9", zorder=0)
        ax.set_ylim(0, 2.5 * N0 / 1e3); ax.set_xlim(0, 130)
        ax.set_xlabel("speed (%)"); ax.set_ylabel("whirl frequency (krpm)")
        ax.set_title(f"Rotor Campbell — bearing k = {k:.0e} N/m (O-ring mounts)")
        ax.legend(fontsize=7); ax.grid(alpha=0.3)
    ax = axs[1]
    ks = sorted(cmap)
    for mode in (1, 2, 3):
        ax.semilogx(ks, [next((r / N0 * 100 for m, r in cmap[k] if m == mode), np.nan) for k in ks], "-o",
                    label=f"critical {mode}")
    ax.axhspan(60, 105, color="0.9", zorder=0)
    ax.set_xlabel("bearing radial stiffness (N/m)"); ax.set_ylabel("critical speed (% design)")
    ax.set_title("Critical-speed map (grey: operating range)"); ax.grid(alpha=0.3, which="both"); ax.legend()
    ax.set_ylim(0, 160)
    fig.tight_layout(); fig.savefig(os.path.join(HERE, f"rotordynamics_{tag}.png"), dpi=130)


if __name__ == "__main__":
    main()
