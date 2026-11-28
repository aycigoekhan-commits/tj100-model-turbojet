"""Campbell diagrams — impeller and turbine (fem_rotor.py modal_analysis, cyclic symmetry ND0).

Excitation sources (engine orders, EO) — stationary sources only (a rotor does not excite itself with its own
blade count):
  impeller: EO1–4 (unbalance, casing), EO17 (vaned diffuser), EO4 (4 diffuser arms, v5)
  turbine:  EO1–4, EO6 (6 vaporisers + 6/6 holes), EO22 / EO24 (liner cooling holes, v5), EO23 (NGV), EO3 (struts, pins)
Operating range: 40–105 % speed. Resonance: a frequency line crossing an EO line inside this range (±5 % margin).
Usage: py -X utf8 campbell.py [impeller_v5 turbine_v5 ...] -> fea/campbell_<name>.txt, fea/campbell_<name>.png
"""
import os
import sys

import numpy as np

import fem_rotor as fr

OUT = fr.OUT
N0 = fr.RPM
SPEEDS = [0, 0.4 * N0, 0.7 * N0, 1.0 * N0, 1.05 * N0]
EXCITATION = {
    "impeller_v4": [1, 2, 3, 4, 17],
    "turbine_in713c": [1, 2, 3, 4, 5, 15, 21],          # v4 layout: 5 vaporisers (15 outer + 5 inner holes), NGV 21
    "impeller_v5": [1, 2, 3, 4, 6, 17],                 # 6 diffuser arms (EO6) -> changed to 4 arms
    "turbine_v5": [1, 2, 3, 4, 6, 22, 23, 24],          # final stator layout; inner cooling 12 -> 22 holes
}
TITLE = {"impeller_v4": "Compressor impeller v4 (7075-T6)", "turbine_in713c": "Turbine (Inconel 713C)",
         "impeller_v5": "Compressor impeller v5 with hub boss (7075-T6)",
         "turbine_v5": "Turbine v5 (Inconel 713C), final stator layout"}


def main():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    names = sys.argv[1:] or ["impeller_v5", "turbine_v5"]
    header = "CAMPBELL ANALYSIS (ND0 modes, centrifugal stiffening + spin softening included)"
    for name in names:
        lines = [header]
        res = fr.solve(name, modal=True, rpms=SPEEDS)
        rp = np.array([x[0] for x in res])
        F = np.array([x[1] for x in res])                 # (n_speed, n_mode)
        kind = res[-2][2]
        lines.append(f"\n{TITLE[name]}")
        lines.append("  mode " + "".join(f"{r/1e3:>9.0f}k" for r in rp) + "  type (at design speed)")
        for j in range(F.shape[1]):
            lines.append(f"  {j+1:>3}  " + "".join(f"{F[i, j]/1e3:>9.1f}k" for i in range(len(rp))) + f"  {kind[j]}")
        # crossings
        cross = []
        for eo in EXCITATION[name]:
            for j in range(F.shape[1]):
                g = F[:, j] - eo * rp / 60
                for i in range(len(rp) - 1):
                    if g[i] * g[i + 1] < 0:
                        rr = rp[i] + (rp[i + 1] - rp[i]) * g[i] / (g[i] - g[i + 1])
                        if 0.35 * N0 <= rr <= 1.10 * N0:
                            cross.append((eo, j + 1, rr))
        if cross:
            for eo, j, rr in cross:
                state = "IN OPERATING RANGE" if 0.40 * N0 <= rr <= 1.05 * N0 else "edge of range"
                lines.append(f"  ! EO{eo} × mode {j}: {rr:,.0f} rpm ({rr/N0*100:.0f} %) — {state}")
        else:
            lines.append("  No excitation line crosses a natural frequency in the operating range (40–105 %).")
        # margin: nearest EO line at design speed
        i0 = list(rp).index(1.0 * N0)
        for eo in EXCITATION[name]:
            fe = eo * N0 / 60
            j = int(np.argmin(np.abs(F[i0] - fe)))
            lines.append(f"  EO{eo:<3} at design speed {fe/1e3:6.1f} kHz; nearest mode {j+1} {F[i0, j]/1e3:6.1f} kHz "
                         f"(margin {(F[i0, j]/fe - 1)*100:+.0f} %)")
        print("\n".join(lines))
        with open(os.path.join(OUT, f"campbell_{name}.txt"), "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
        fig, ax = plt.subplots(figsize=(8, 6))
        x = rp / N0 * 100
        for j in range(F.shape[1]):
            ax.plot(x, F[:, j] / 1e3, "-o", ms=3, color="tab:blue" if kind[j] == "blade" else "tab:green", lw=1.2)
        xs = np.linspace(0, 110, 50)
        for eo in EXCITATION[name]:
            ax.plot(xs, eo * xs / 100 * N0 / 60 / 1e3, "--", color="tab:red", lw=0.8)
            yy = eo * 110 / 100 * N0 / 60 / 1e3
            if yy < F.max() / 1e3 * 1.15:
                ax.text(110, yy, f" EO{eo}", fontsize=8, color="tab:red", va="center")
        ax.axvspan(40, 105, color="0.9", zorder=0)
        ax.set_ylim(0, F.max() / 1e3 * 1.15)
        ax.set_xlim(0, 118)
        ax.set_xlabel("speed (% design, 100 % = 103 470 rpm)"); ax.set_ylabel("frequency (kHz)")
        ax.set_title(f"Campbell — {TITLE[name]}\n(blue: blade mode, green: disc mode; grey: operating range)", fontsize=10)
        ax.grid(alpha=0.3)
        fig.tight_layout(); fig.savefig(os.path.join(OUT, f"campbell_{name}.png"), dpi=130)


if __name__ == "__main__":
    main()
