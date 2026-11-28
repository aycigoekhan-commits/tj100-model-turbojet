"""Bearing selection and load/life estimate — model jet (2 × 608 hybrid ceramic, O-ring mounted).

Axial thrust: the difference between the impeller front face (low pressure in the eye) and the rear disc face
(diffuser pressure) pulls forward; the turbine rotor pressure drop pushes aft. Simplified estimate
(no labyrinth seal, no disc-back venting).
Usage: py -X utf8 bearings.py -> bearings.txt
"""
import math
import os

N = 103470.0
d, D, B = 8.0, 22.0, 7.0                 # 608
C_dyn, C_stat = 3300.0, 1370.0           # N, catalogue (steel-ball deep groove; hybrid angular contact similar)
m_rotor = 0.181 + 0.099 + 0.128          # kg (CAD: shaft + impeller + turbine)


def main():
    om = 2 * math.pi * N / 60
    s = ["BEARING SELECTION — 2 × 608 (Ø8 × Ø22 × 7) hybrid ceramic angular contact, preloaded, O-ring mounted"]
    dm = (d + D) / 2
    s.append(f"  n·dm = {N*dm/1e6:.2f}×10⁶ mm·rpm  (steel-ball limit ~0.6×10⁶; hybrid Si3N4 with fuel-oil mist ~1.2×10⁶ catalogue)")
    s.append("  -> HYBRID REQUIRED and ABOVE the catalogue limit. Model jets use hybrid 608 bearings at this level (~1.6×10⁶),")
    s.append("     but life is shorter. Alternative: hybrid 606 (Ø6×Ø17×6, n·dm 1.19×10⁶) — needs Ø6 journals (shaft stress")
    s.append("     and rotordynamics must be re-checked). This design keeps the 608 and accepts a short service interval.")
    # radial loads: weight + G2.5 residual unbalance
    W = m_rotor * 9.81
    F_unb = sum(m * 2.5e-3 * om for m in (0.099, 0.128))       # e·ω = 2.5 mm/s (G2.5)
    s.append(f"  radial: weight {W:.1f} N + residual unbalance (G2.5) {F_unb:.1f} N -> ~{(W+F_unb)/2:.1f} N per bearing")
    # axial thrust (forward positive)
    A_c = math.pi * (0.033 ** 2 - 0.006 ** 2)
    F_c = (1.75e5 - 1.35e5) * A_c           # rear disc 1.75 bar, front face mean ~1.35 bar
    A_t = math.pi * (0.0319 ** 2 - 0.0193 ** 2)
    F_t = (1.55e5 - 1.29e5) * A_t           # turbine rotor pressure drop (aft)
    F_net = F_c - F_t
    preload = 20.0
    s.append(f"  axial: impeller {F_c:.0f} N forward, turbine {F_t:.0f} N aft -> net {F_net:.0f} N forward (+ spring preload {preload:.0f} N)")
    Fa = abs(F_net) + preload
    Fr = (W + F_unb) / 2
    P = 0.44 * Fr + 1.0 * max(Fa, 0)       # angular contact ~15°, e < Fa/Fr
    L10 = (C_dyn / P) ** 3 * 1e6 / (N * 60)
    s.append(f"  equivalent load P ≈ {P:.0f} N (front thrust bearing)  ->  catalogue L10 ≈ {L10:,.0f} h")
    s.append(f"  static safety C0/P = {C_stat/P:.1f}")
    s.append("  Real life is limited by lubrication and temperature: rear bearing ~150–200 °C, with fuel + 5 % turbine-oil mist")
    s.append("  the practical service interval is ~25–50 running hours (model-jet practice).")
    s.append("  Recommendations: fuel-oil feed and heat shield for the rear bearing; labyrinth seal + vent hole behind the impeller")
    s.append(f"  (reduces axial thrust to ~{F_net/2:.0f} N); preload spring 15–25 N; O-ring (Viton) mounts, k ≈ 1×10⁶ N/m.")
    s.append("  Rotordynamics (rotordynamics.py): O-ring k ≤ 3×10⁶ N/m is required — with stiff mounts (1–3×10⁷) the rigid-body")
    s.append("  criticals move into the operating range.")
    print("\n".join(s))
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "bearings.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(s) + "\n")


if __name__ == "__main__":
    main()
