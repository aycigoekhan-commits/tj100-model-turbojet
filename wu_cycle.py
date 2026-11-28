"""Power Jets WU (Whittle Unit, first model, 1937) - cycle check.

Source (design assumptions, Wikipedia 'Power Jets WU'):
  pressure ratio ~4.4, mass flow ~11.7 kg/s, speed 17 750 rpm,
  TIT ~779 °C (1052 K), thrust ~6.18 kN, SFC 0.942 lb/(lbf·h),
  impeller Ø19 in (483 mm) / design data Ø500 mm, tip speed ~465 m/s.
Note: these are design targets; in the 1937 tests the engine reached at most ~13 600 rpm.
Usage: py -X utf8 wu_cycle.py -> wu_results.txt
"""
import os

import cycle
from cycle import analyze, print_report, row, out

SOURCE = dict(F=6180.0, SFC_g_Nh=0.942 * 0.4536 / 4.448 * 1000, U2=465.0, N=17750)

# 1) efficiencies close to Whittle's design assumptions (optimistic, ~80 %)
r1 = analyze(PR_c=4.4, TIT=1052.0, eta_c=0.80, eta_t=0.80, m_air=11.7, N_rpm=17750,
             dp_b=0.05, eta_n=0.95)
print_report(r1, "WHITTLE WU - DESIGN ASSUMPTION (eta_c = eta_t = 0.80)")

# 2) realistic efficiencies for 1937 technology (compressor ~65-70 %)
r2 = analyze(PR_c=4.0, TIT=1052.0, eta_c=0.68, eta_t=0.75, m_air=11.7, N_rpm=17750,
             dp_b=0.08, eta_n=0.95)
print_report(r2, "WHITTLE WU - REALISTIC 1937 EFFICIENCIES (eta_c 0.68, eta_t 0.75)")

out(" Comparison with the source (design target)")
row("Source thrust", f"{SOURCE['F']:.0f}", "N")
row("Computed thrust (assumed / realistic)", f"{r1['F']:.0f} / {r2['F']:.0f}", "N")
row("Source TSFC", f"{SOURCE['SFC_g_Nh']:.1f}", "g/(N·h)")
row("Computed TSFC (assumed / realistic)", f"{r1['TSFC']:.1f} / {r2['TSFC']:.1f}", "g/(N·h)")
row("Source impeller tip speed", f"{SOURCE['U2']:.0f}", "m/s")
row("Computed impeller tip speed (assumed)", f"{r1['U2']:.0f}", "m/s")
row("Computed impeller diameter @17 750 rpm", f"{r1['D2']*1e3:.0f}", "mm (source 483-500)")
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "wu_results.txt"), "w", encoding="utf-8") as fh:
    fh.write("\n".join(cycle._lines) + "\n")
