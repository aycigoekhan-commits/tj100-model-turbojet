"""NGV and turbine rotor: throat area and flow capacity from the CAD blade geometry -> turbine_throat.txt

Blade sections are identical to sw_lib.ps1 Blade-Pts (camber angle aIn -> aOut linear, same thickness distribution).
At each radius the neighbouring blade is shifted circumferentially by s = 2πr/Z; throat = shortest distance between
the two blade surfaces.
Capacity: m = Cd · A_throat · P0/√(R T0) · Φ(P0/p) (isentropic nozzle, mean conditions at the throat).
"""
import math
import os

import numpy as np

import cycle
import meanline as ml

HERE = os.path.dirname(os.path.abspath(__file__))
g, R = cycle.g_g, cycle.R
lines = []


def out(s=""):
    lines.append(s); print(s)


def blade(x0, cx, a_in, a_out, t_max, n=200):
    nT = n * 20
    u = (np.arange(1, nT + 1) - 0.5) / nT
    th = np.radians(a_in + (a_out - a_in) * u)
    zs = np.concatenate([[0], np.cumsum(np.tan(th) * cx / nT)])
    zm = zs.mean()
    uu = np.linspace(0, 1, n + 1)
    th = np.radians(a_in + (a_out - a_in) * uu)
    x = x0 + uu * cx
    z = zs[::20] - zm
    w = uu ** 0.75
    t = 0.15 * t_max + 0.85 * t_max * 4 * w * (1 - w)
    upper = np.stack([x - t / 2 * np.sin(th), z + t / 2 * np.cos(th)], 1)
    lower = np.stack([x + t / 2 * np.sin(th), z - t / 2 * np.cos(th)], 1)
    return upper, lower


def throat(upper, lower, s):
    """shortest distance between the upper surface of blade A and the lower surface of blade B (z + s)"""
    b = lower + np.array([0, s])
    d = np.sqrt(((upper[:, None, :] - b[None, :, :]) ** 2).sum(-1))
    i, j = np.unravel_index(np.argmin(d), d.shape)
    return d[i, j], upper[i, 0]


def Phi(pr):
    """m√T0/(A P0) isentropic, pr = P0/p (critical when choked)"""
    prc = ((g + 1) / 2) ** (g / (g - 1))
    pr = min(pr, prc)
    M = math.sqrt(2 / (g - 1) * (pr ** ((g - 1) / g) - 1))
    return math.sqrt(g / R) * M * (1 + (g - 1) / 2 * M * M) ** (-(g + 1) / (2 * (g - 1)))


def ngv_area(cx, angles, rr, Z=23):
    """angles: [(r, metal exit angle)] interpolated over the span"""
    o = []
    for r in rr:
        a = float(np.interp(r, [k[0] for k in angles], [k[1] for k in angles]))
        up, lo = blade(0.0, cx, 0.0, a, 0.8)
        o.append(throat(up, lo, 2 * math.pi * r / Z)[0])
    o = np.array(o)
    return Z * np.trapezoid(o, rr) * 1e-6, o


def main():
    a = cycle.analyze(2.49, 1000, 0.73, 0.80, m_air=0.2525)
    mg = 0.2525 * (1 + a["f"])
    P03 = a["P2"] * 0.95
    tr = ml.turbine(mg, 103470, 0.0193, 0.0319, a["w_t"], 1000.0, P03, 40, 0.0076)
    p2 = tr["P2"]
    out(f"Design point: m_g {mg:.4f} kg/s, P03 {P03/1e5:.3f} bar, T03 1000 K, NGV exit static p2 {p2/1e5:.3f} bar "
        f"(meanline), turbine exit T03 {tr['T03c']:.0f} K")
    Cd = 0.97
    need_A = mg / (Cd * P03 / math.sqrt(1000.0) * Phi(P03 / p2))
    rr = np.linspace(19.5, 31.0, 47)

    # ---------------- NGV as in CAD v5 (first version): 23 vanes, constant angle 0 -> 66.3, cx 5.2, t 0.8
    A_ngv, o = ngv_area(5.2, [(19.0, 66.3), (31.5, 66.3)], rr)
    m_ngv = Cd * A_ngv * P03 / math.sqrt(1000.0) * Phi(P03 / p2)
    s_m = 2 * math.pi * 25.25 / 23
    out("\nNGV, first version (23 vanes, axial chord 5.2 mm, exit metal angle 66.3°)")
    out(f"  throat o: hub {o[0]:.3f}, mid {np.interp(25.25, rr, o):.3f}, tip {o[-1]:.3f} mm; o/s at mid "
        f"{np.interp(25.25, rr, o)/s_m:.3f} (cos 66.3° = {math.cos(math.radians(66.3)):.3f})")
    out(f"  geometric throat area {A_ngv*1e4:.3f} cm² -> capacity (Cd {Cd}) {m_ngv:.4f} kg/s; required {mg:.4f} kg/s "
        f"-> ratio {m_ngv/mg:.3f}")
    out(f"  required geometric throat area {need_A*1e4:.3f} cm²")
    out("  -> low solidity: the 2D RANS (cascade.py) showed the flow leaving at 52.5° instead of 64.3°")

    # ---------------- final NGV (CAD v5b): cx 8.0, twisted 70 / 71 / 73°
    A_new, o2 = ngv_area(8.0, [(19.0, 70.0), (25.25, 71.0), (31.5, 73.0)], rr)
    m_new = Cd * A_new * P03 / math.sqrt(1000.0) * Phi(P03 / p2)
    out("\nNGV, final version (23 vanes, axial chord 8.0 mm, metal exit angle 70 / 71 / 73° hub / mid / tip)")
    out(f"  throat o: hub {o2[0]:.3f}, mid {np.interp(25.25, rr, o2):.3f}, tip {o2[-1]:.3f} mm")
    out(f"  geometric throat area {A_new*1e4:.3f} cm² -> capacity {m_new:.4f} kg/s -> ratio {m_new/mg:.3f}")
    out("  (2D RANS sections: flow 65.1 / 64.6 / 64.4°; the hub section choked at 79 % of its share, which the span")
    out("   integration had balanced with the tip; 3D Euler (ngv3d.py): annulus capacity well below the requirement)")

    # ---------------- retwisted NGV (v5c): annulus-consistent exit angle
    # The NGV flow path (r 19.5-31.0, 18.24 cm²) is 10 % smaller than the meanline turbine annulus (r 19.3-31.9,
    # 20.27 cm²). Same mass flow and same swirl Cθ2 (turbine work) need an 11 % higher axial velocity at the NGV exit,
    # i.e. an exit flow angle of ≈ 61° instead of 64.3°.
    A_ngv_ann = math.pi * (0.031 ** 2 - 0.0195 ** 2)
    Ca_ngv = mg / (tr["rho2"] * A_ngv_ann)
    a_req = math.degrees(math.atan(tr["v2"] / Ca_ngv))
    out(f"\nAnnulus check: NGV annulus {A_ngv_ann*1e4:.2f} cm² vs meanline turbine annulus {tr['A']*1e4:.2f} cm² -> NGV exit "
        f"Ca {Ca_ngv:.0f} m/s (meanline {tr['Ca']:.0f}); exit flow angle for Cθ2 = {tr['v2']:.0f} m/s: {a_req:.1f}°")
    A_c, o4 = ngv_area(8.0, [(19.0, 66.0), (25.25, 67.0), (31.5, 69.0)], rr)
    m_c = Cd * A_c * P03 / math.sqrt(1000.0) * Phi(P03 / p2)
    out("NGV v5c (retwisted, metal exit angle 66 / 67 / 69°, otherwise unchanged)")
    out(f"  throat o: hub {o4[0]:.3f}, mid {np.interp(25.25, rr, o4):.3f}, tip {o4[-1]:.3f} mm")
    out(f"  geometric throat area {A_c*1e4:.3f} cm² -> capacity {m_c:.4f} kg/s -> ratio {m_c/mg:.3f}")
    out("  (3D Euler with radial-equilibrium outlet: capacity -3.0 % (inlet) / -4.2 % (exit plane), hub shock P0 loss 8.6 %)")
    A_d, o5 = ngv_area(8.0, [(19.0, 64.0), (25.25, 66.0), (31.5, 68.0)], rr)
    m_d = Cd * A_d * P03 / math.sqrt(1000.0) * Phi(P03 / p2)
    out("NGV v5d (final, metal exit angle 64 / 66 / 68°: hub opened 2°, mid/tip 1°)")
    out(f"  throat o: hub {o5[0]:.3f}, mid {np.interp(25.25, rr, o5):.3f}, tip {o5[-1]:.3f} mm")
    out(f"  geometric throat area {A_d*1e4:.3f} cm² -> capacity {m_d:.4f} kg/s -> ratio {m_d/mg:.3f}")

    # ---------------- rotor: 40 blades, hub/mid/tip sections, cx 7.6, t 1.0, passage r 20.0-31.9
    sec = [(19.0, 46.1, -51.7), (25.6, 37.3, -57.7), (31.9, 21.0, -64.9)]
    rr2 = np.linspace(20.0, 31.9, 41)
    o3 = []
    for r in rr2:
        ai = np.interp(r, [k[0] for k in sec], [k[1] for k in sec])
        ao = np.interp(r, [k[0] for k in sec], [k[2] for k in sec])
        u3, l3 = blade(187.4, 7.6, ai, ao, 1.0)
        s = 2 * math.pi * r / 40
        o3.append(min(throat(u3, l3, s)[0], throat(l3, u3, -s)[0]))
    o3 = np.array(o3)
    A_rot = 40 * np.trapezoid(o3, rr2) * 1e-6
    # rotor relative capacity: relative total conditions (mid radius) and rotor exit static pressure
    T2, W2 = tr["T2"], tr["W2"]
    T02r = T2 + W2 ** 2 / (2 * cycle.cp_g)
    P02r = p2 * (T02r / T2) ** (g / (g - 1))
    T3 = tr["T03c"] - tr["C3"] ** 2 / (2 * cycle.cp_g)
    p3 = P03 * (1 - (1 - tr["T03c"] / 1000.0) / 0.80) ** (g / (g - 1)) * (T3 / tr["T03c"]) ** (g / (g - 1))
    m_rot = Cd * A_rot * P02r / math.sqrt(T02r) * Phi(P02r / p3)
    out("\nRotor (40 blades)")
    out(f"  throat o: hub {o3[0]:.3f}, mid {np.interp(25.6, rr2, o3):.3f}, tip {o3[-1]:.3f} mm")
    out(f"  geometric throat area {A_rot*1e4:.3f} cm²; relative total P {P02r/1e5:.3f} bar, T {T02r:.0f} K, exit p3 {p3/1e5:.3f} bar")
    out(f"  capacity {m_rot:.4f} kg/s; required {mg:.4f} -> ratio {m_rot/mg:.3f} (excl. tip leakage, ~2-3 % more)")
    out("  (this throat estimate is crude; the rotor section CFDs integrated over the span give ≈ -2 %)")
    with open(os.path.join(HERE, "turbine_throat.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
