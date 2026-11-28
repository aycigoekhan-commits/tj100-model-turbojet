"""Off-design operation — model jet engine matching (operating line, idle, self-sustaining speed).

Component models:
  Compressor (semi-empirical map, calibrated with CFD):
    radial blades -> specific work independent of mass flow: w = σ·μ·U2² (σ = 0.886, 3D Euler CFD)
    design mass flow proportional to speed m_d(N) = m0·N/N0; efficiency parabolic around m/m_d
    choke flow m_ch = 1.11·m_d (CFD: 0.281/0.2525), surge line m_s = 0.80·m_d (CFD: collapse at 2.07 bar)
  Turbine: nozzle-like flow capacity m√T03/P03 = A_t·Φ(PR_t), η_t = 0.80 constant (optimistic)
  Nozzle: convergent, fixed A5, same capacity equation
  Capacity areas are calibrated from the cycle at the design point (103 470 rpm, 0.2525 kg/s, 1000 K).
At each speed the unknowns (m, TIT, PR_t) are solved from three equations: turbine capacity, power balance,
nozzle capacity.
Usage: py -X utf8 offdesign.py  -> offdesign_results.txt, offdesign_map.png, offdesign_performance.png
"""
import math
import os

import numpy as np
from scipy.optimize import fsolve

from cycle import analyze, cp_a, g_a, cp_g, g_g, R, T0, P0
from meanline import compressor

HERE = os.path.dirname(os.path.abspath(__file__))
N0, M0, TIT0 = 103470.0, 0.2525, 1000.0
D2, SIGMA, MU = 0.066, 0.886, 1.04
ETA_PK, ETA_T, ETA_M, ETA_B, DP_B, LHV = float(os.environ.get("ETA_PK", 0.73)), 0.80, 0.98, 0.90, 0.05, 43e6   # v5: hex RANS η_c ≈ 0.73
IDLE_PCT = 67      # idle chosen from the Campbell analysis (impeller EO17 crossing at 62 %), see WORK_SUMMARY.md


# Choke and surge flows (multiples of m_d), calibrated with 3D Euler CFD at two speeds, linear in speed:
#   100 % (101-103k rpm): choke 1.11, surge 0.80   |   70 % (72 429 rpm): choke ≥1.27, surge 0.74
def CH_(N):
    return 1.11 + 0.533 * (1 - N / N0)


def SU_(N):
    return 0.80 - 0.20 * (1 - N / N0)


CH, SU = 1.11, 0.80                  # values at design speed (backward compatibility)


# ---------------------------------------------------------------- compressor map
def m_d(N):
    return M0 * N / N0


def eta_c(m, N):
    """x = m/m_d: fast drop towards choke for x ≥ 1 (55 % of the peak at x = CH),
    slow drop for x < 1 (~98 % of the peak at the surge line)."""
    x = m / m_d(N)
    pk = ETA_PK - 0.10 * (1 - N / N0) ** 2
    if x >= 1:
        e = pk * (1 - 0.45 * ((x - 1) / (CH_(N) - 1)) ** 2)
    else:
        e = pk * (1 - 0.5 * (1 - x) ** 2)
    return max(e, 0.05)


def work_c(m, N):
    """Radial blades: specific work independent of flow, rising at low flow (recirculation / disc friction)."""
    x = m / m_d(N)
    U2 = math.pi * D2 * N / 60
    mu = MU * (1 + 0.30 * max(1 - x, 0))
    return SIGMA * mu * U2 ** 2


def PR_c(m, N):
    w = work_c(m, N)
    # part of the extra work at low flow is lost (only the MU part becomes pressure)
    U2 = math.pi * D2 * N / 60
    w_useful = SIGMA * MU * U2 ** 2 * (1 + 0.15 * max(1 - m / m_d(N), 0))
    return (1 + eta_c(m, N) * w_useful / (cp_a * T0)) ** (g_a / (g_a - 1)), w


# ---------------------------------------------------------------- capacity function
def Phi(pr, g):
    """m√T0/(A·P0) of a nozzle, pr = P0/p_exit (constant when choked)."""
    kr = ((g + 1) / 2) ** (g / (g - 1))
    if pr <= 1.0:
        return 0.0
    pi = 1 / min(pr, kr)
    return math.sqrt(2 * g / (R * (g - 1)) * (pi ** (2 / g) - pi ** ((g + 1) / g)))


def fuel_ratio(T3, T4):
    return cp_g * (T4 - T3) / (ETA_B * LHV - cp_g * T4)


def calibrate_design():
    c = compressor(m=M0, N=N0, D2=D2, D1t=0.0468, D1h=0.015, Z=24, b2=0.0055, eta_c=ETA_PK, sigma=SIGMA, mu=MU)
    cyc = analyze(PR_c=c["PR"], TIT=TIT0, eta_c=ETA_PK, eta_t=ETA_T, m_air=M0, N_rpm=N0, sigma=SIGMA, mu=MU, dp_b=DP_B)
    P03 = cyc["P2"] * (1 - DP_B)
    PRt = P03 / cyc["P4"]
    mg = M0 * (1 + cyc["f"])
    At = mg * math.sqrt(TIT0) / (P03 * Phi(PRt, g_g))
    A5 = mg * math.sqrt(cyc["T4"]) / (cyc["P4"] * Phi(cyc["P4"] / P0, g_g))
    return At, A5, cyc


AT, A5, CYC0 = calibrate_design()


def equations(xv, N):
    m, TIT, PRt = xv
    PRc, w = PR_c(m, N)
    T3 = T0 + w / cp_a
    f = fuel_ratio(T3, TIT)
    mg = m * (1 + f)
    P03 = P0 * PRc * (1 - DP_B)
    e1 = mg * math.sqrt(TIT) / P03 - AT * Phi(PRt, g_g)
    dTt = TIT * ETA_T * (1 - PRt ** (-(g_g - 1) / g_g))
    e2 = (m * w) - ETA_M * mg * cp_g * dTt
    T04, P04 = TIT - dTt, P03 / PRt
    e3 = mg * math.sqrt(T04) / P04 - A5 * Phi(P04 / P0, g_g)
    return [e1 / (AT * 1e-3 + 1e-12) * 1e-3, e2 / 1e4, e3 / (A5 * 1e-3) * 1e-3]


def operating_point(N, guess):
    sol, info, ier, msg = fsolve(equations, guess, args=(N,), full_output=True, xtol=1e-10)
    m, TIT, PRt = sol
    PRc, w = PR_c(m, N)
    T3 = T0 + w / cp_a
    f = fuel_ratio(T3, TIT)
    mg = m * (1 + f)
    P03 = P0 * PRc * (1 - DP_B)
    dTt = TIT * ETA_T * (1 - PRt ** (-(g_g - 1) / g_g))
    T04, P04 = TIT - dTt, P03 / PRt
    # nozzle
    kr = ((g_g + 1) / 2) ** (g_g / (g_g - 1))
    NPR = P04 / P0
    if NPR >= kr:
        T5 = T04 * 2 / (g_g + 1); V5 = math.sqrt(g_g * R * T5); P5 = P04 / kr
    else:
        T5 = T04 * (P0 / P04) ** ((g_g - 1) / g_g); V5 = math.sqrt(2 * cp_g * (T04 - T5)); P5 = P0
    F = mg * V5 + (P5 - P0) * A5
    # surge margin: pressure ratio / flow on the surge line at the same speed
    ms = SU_(N) * m_d(N)
    PRs, _ = PR_c(ms, N)
    SM = (PRs / ms) / (PRc / m) - 1
    ok = ier == 1 and max(abs(v) for v in equations(sol, N)) < 1e-6
    return dict(N=N, m=m, TIT=TIT, PRt=PRt, PRc=PRc, eta=eta_c(m, N), x=m / m_d(N), f=f, mf=f * m, F=F,
                TSFC=f * m / F * 3.6e6 if F > 0 else float("nan"), T04=T04, SM=SM, ok=ok)


def main():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    out = []

    def p(s=""):
        print(s); out.append(s)
    p("OFF-DESIGN OPERATION — model jet (semi-empirical compressor map, CFD calibrated)")
    p(f"  Capacity areas (from design): turbine A_t = {AT*1e4:.2f} cm², nozzle A5 = {A5*1e4:.2f} cm² "
      f"(cycle A5 {CYC0['A5']*1e4:.2f}), peak η_c = {ETA_PK}")
    p("")
    p(f"  {'N %':>5}{'rpm':>9}{'m kg/s':>9}{'m/m_d':>7}{'PR_c':>7}{'η_c':>6}{'TIT K':>8}{'EGT K':>8}"
      f"{'fuel g/s':>10}{'thrust N':>9}{'TSFC':>8}{'surge %':>9}")
    result = []
    guess = [M0, TIT0, CYC0["P2"] * (1 - DP_B) / CYC0["P4"]]
    prev = None
    # 105 -> 30 %, continuation in 1 % steps (only the 5 % points are printed)
    for pct in np.arange(105, 29, -1):
        N = N0 * pct / 100
        if prev:                                     # linear extrapolation from the previous two points
            guess = [2 * a - b for a, b in zip(prev[0], prev[1])] if prev[1] else prev[0]
        r = operating_point(N, guess)
        if not r["ok"]:
            r = operating_point(N, prev[0] if prev else guess)
        if not r["ok"]:
            p(f"  {pct:5.0f}  no solution (the engine does not reach equilibrium at this speed)")
            break
        if r["TIT"] > 1700:
            p(f"  {pct:5.0f}  TIT > 1700 K — the engine cannot sustain itself at this speed, scan stopped")
            break
        x = [r["m"], r["TIT"], r["PRt"]]
        prev = (x, prev[0] if prev else None)
        if pct % 5:
            continue
        result.append((pct, r))
        p(f"  {pct:5.0f}{N:9.0f}{r['m']:9.4f}{r['x']:7.3f}{r['PRc']:7.3f}{r['eta']:6.3f}{r['TIT']:8.0f}"
          f"{r['T04']:8.0f}{r['mf']*1e3:10.2f}{r['F']:9.1f}{r['TSFC']:8.1f}{r['SM']*100:9.1f}")
    p("")
    # idle and self-sustaining speed
    tits = [(y, r["TIT"]) for y, r in result]
    tmin = min(tits, key=lambda t: t[1])
    p(f"  Lowest TIT: {tmin[1]:.0f} K at {tmin[0]:.0f} % speed")
    lim = 1100.0
    low = [y for y, r in result if r["TIT"] <= lim]
    p(f"  Lowest speed with TIT ≤ {lim:.0f} K: {min(low):.0f} %  (self-sustaining estimate; optimistic because η_t is "
      f"assumed constant)")
    safe = [y for y, r in result if r["SM"] >= 0.10 and r["TIT"] <= 1000]
    idle = next(r for y, r in result if y == min(safe))
    p(f"  Lowest speed with surge margin ≥ 10 % and TIT ≤ 1000 K: {min(safe):.0f} % "
      f"({idle['N']:.0f} rpm), thrust {idle['F']:.1f} N, fuel {idle['mf']*1e3:.2f} g/s")
    r_idle = operating_point(N0 * IDLE_PCT / 100, [M0 * IDLE_PCT / 100, 900.0, 1.4])
    p(f"  Selected idle {IDLE_PCT} % ({N0*IDLE_PCT/100:.0f} rpm, clear of the impeller EO17 crossing at 62 %): "
      f"thrust {r_idle['F']:.1f} N, TIT {r_idle['TIT']:.0f} K, surge margin {r_idle['SM']*100:.1f} %")
    sm0 = [y for y, r in result if r["SM"] < 0]
    if sm0:
        p(f"  The operating line crosses the surge line below ~{max(sm0):.0f} % speed -> pass this region quickly at"
          f" start (high starter speed) or fit a compressor bleed valve")
    with open(os.path.join(HERE, "offdesign_results.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(out) + "\n")

    # ---- map plot
    fig, ax = plt.subplots(figsize=(8, 6))
    for y in (50, 60, 70, 80, 90, 100, 105):
        N = N0 * y / 100
        ms = np.linspace(SU_(N) * m_d(N), CH_(N) * m_d(N), 40)
        ax.plot(ms, [PR_c(m, N)[0] for m in ms], color="0.6", lw=1)
        ax.text(ms[-1], PR_c(ms[-1], N)[0], f" {y}%", fontsize=8, color="0.4", va="center")
    Ns = np.linspace(0.45, 1.05, 30) * N0
    ax.plot([SU_(N) * m_d(N) for N in Ns], [PR_c(SU_(N) * m_d(N), N)[0] for N in Ns], "r--", label="surge line (CFD calibrated)")
    ax.plot([CH_(N) * m_d(N) for N in Ns], [PR_c(CH_(N) * m_d(N), N)[0] for N in Ns], "k:", label="choke (CFD calibrated)")
    ax.plot([r["m"] for _, r in result], [r["PRc"] for _, r in result], "b-o", ms=4, label="engine operating line")
    ax.plot([M0], [PR_c(M0, N0)[0]], "k*", ms=12, label="design point")
    # CFD points (Euler: no viscous loss -> above the map)
    ax.plot([0.2757, 0.266, 0.2378], [1.441, float("nan"), 2.530], "gs", label="3D Euler CFD, 101 674 rpm")
    ax.plot([0.243], [2.645], "g^", label="3D Euler CFD, 103 470 rpm")
    ax.plot([0.2244, 0.1933, 0.1719, 0.135], [1.556, 1.603, 1.642, 1.697], "mD-", ms=5, label="3D Euler CFD, 70 % speed line")
    ax.plot([0.069], [1.722], "mx", ms=9, label="70 %: flow collapse (stall/surge)")
    ax.plot([0.214, 0.213], [2.46, 2.47], "c^", label="3D RANS (hex), 103 470 rpm")
    ax.set_xlabel("air mass flow (kg/s)"); ax.set_ylabel("total pressure ratio")
    ax.set_title("Compressor map (semi-empirical) and engine operating line")
    ax.grid(alpha=0.3); ax.legend(fontsize=8, loc="upper left")
    fig.tight_layout(); fig.savefig(os.path.join(HERE, "offdesign_map.png"), dpi=130)

    fig, axs = plt.subplots(2, 2, figsize=(10, 7))
    yy = [y for y, _ in result]
    for a, key, lab in ((axs[0, 0], "F", "thrust (N)"), (axs[0, 1], "TIT", "turbine inlet temperature (K)"),
                        (axs[1, 0], "mf", "fuel flow (kg/s)"), (axs[1, 1], "SM", "surge margin (-)")):
        a.plot(yy, [r[key] for _, r in result], "b-o", ms=3)
        a.axvline(IDLE_PCT, color="g", ls=":", lw=1)
        a.set_xlabel("speed (% design)"); a.set_ylabel(lab); a.grid(alpha=0.3)
    axs[1, 1].axhline(0.15, color="r", ls="--", lw=1)
    fig.suptitle("Model jet — off-design performance (green: idle)")
    fig.tight_layout(); fig.savefig(os.path.join(HERE, "offdesign_performance.png"), dpi=130)


if __name__ == "__main__":
    main()
