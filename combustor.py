"""Combustor preliminary design (model jet v3) — air split and liner hole sizes.

Annular combustor, CAD: liner r 18–46 mm, x 60–163 mm (build_turbojet_v5.ps1, Combustor).
Method (Lefebvre-type preliminary sizing): hole jet velocity from the liner pressure drop, Cd = 0.6.
Usage: py -X utf8 combustor.py   -> combustor_design.txt, combustor_holes.json (read by the CAD script)
"""
import json
import math
import os

from cycle import analyze, R
from meanline import compressor

HERE = os.path.dirname(os.path.abspath(__file__))
MJ3 = dict(m=0.2525, N=103470, D2=0.066, D1t=0.0468, D1h=0.015, Z=24, b2=0.0055, eta_c=0.75,
           b_dif=0.0067, r_dif=0.046, L_mer=0.030, sigma=0.886)
F_STOICH = 0.068         # stoichiometric fuel/air ratio of kerosene
CD = 0.60
DP_LINER = 0.04          # liner pressure drop / P3 (most of the total 0.05)
R_OUTER, R_INNER = 46.0, 18.0   # mm, liner walls

# (zone, air share, x position mm, outer hole count, inner hole count)
ZONES = [
    ("vaporiser sticks (6, dome)", 0.10, 60.0, 0, 0),
    ("primary holes", 0.15, 74.0, 6, 6),
    ("secondary holes", 0.15, 100.0, 6, 6),
    ("dilution holes", 0.45, 135.0, 6, 6),
    ("wall cooling (small holes)", 0.15, None, 0, 0),
]


def main():
    c = compressor(**MJ3)
    cyc = analyze(PR_c=c["PR"], TIT=1000.0, eta_c=0.75, eta_t=0.80, m_air=MJ3["m"], N_rpm=MJ3["N"],
                  sigma=c["sigma"], mu=1.04, dp_b=0.05)
    m, f, T3, P3 = MJ3["m"], cyc["f"], cyc["T2"], cyc["P2"]
    rho3 = P3 / (R * T3)
    dP = DP_LINER * P3
    Vj = math.sqrt(2 * dP / rho3)
    phi = f / F_STOICH
    out = []

    def p(s=""):
        print(s); out.append(s)
    p("COMBUSTOR PRELIMINARY DESIGN — model jet v3")
    p(f"  Air flow {m:.4f} kg/s, fuel {f*m*1e3:.2f} g/s (f = {f:.4f}, overall φ = {phi:.3f})")
    p(f"  Inlet T3 = {T3:.1f} K, P3 = {P3/1e5:.3f} bar, ρ3 = {rho3:.3f} kg/m³")
    p(f"  Liner pressure drop {DP_LINER*100:.0f} % → hole jet velocity {Vj:.1f} m/s (Cd = {CD})")
    p("")
    p(f"  {'zone':<44}{'share':>6}{'x mm':>7}{'cumul. φ':>13}{'outer holes':>16}{'inner holes':>16}")
    cum = 0.0
    holes = []
    for name, share, x, no, ni in ZONES:
        cum += share
        phi_local = f / (F_STOICH * cum)
        outer = inner = ""
        if no or ni:
            A = share * m / (CD * rho3 * Vj)                      # total hole area
            po = R_OUTER / (R_OUTER + R_INNER)                    # split by circumference
            do = math.sqrt(4 * A * po / (math.pi * no)) * 1e3
            di = math.sqrt(4 * A * (1 - po) / (math.pi * ni)) * 1e3
            outer, inner = f"{no} × Ø{do:.2f}", f"{ni} × Ø{di:.2f}"
            holes.append(dict(zone=name, x=x, outer_n=no, outer_d=round(do, 2), inner_n=ni, inner_d=round(di, 2)))
        p(f"  {name:<44}{share*100:>5.0f}%{(f'{x:.0f}' if x else '-'):>7}{phi_local:>13.2f}{outer:>16}{inner:>16}")
    p("")
    p("  Notes:")
    p("  - Primary zone φ ≈ 1 (stable flame); after dilution φ = overall value, exit 1000 K.")
    p("  - Vaporiser sticks: 6, bore ~3 mm (6-fold pattern: EO6 ≥ 20 % from the turbine blade modes; 12/15 holes were")
    p("    too close to blade modes with EO12/EO15, see campbell.py). Fuel is sprayed into the stick and vaporises.")
    p("  - Wall cooling air (15 %): rows of small liner holes (CAD v5: outer 3×24×Ø1.9, inner 2×22×Ø1.4).")
    with open(os.path.join(HERE, "combustor_design.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(out) + "\n")
    with open(os.path.join(HERE, "combustor_holes.json"), "w", encoding="utf-8") as fh:
        json.dump(holes, fh, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
