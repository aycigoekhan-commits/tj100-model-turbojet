"""Effect of a smaller NGV flow capacity on the engine operating point (offdesign.py model, same compressor map).

The 3D NGV CFD (ngv3d.py) and the geometric throat check (turbine_throat.py) show that the final NGV passes less than
the design mass flow at the design pressures (geometric choking limit -6 %, 3D Euler -15…-20 %). Here the turbine
capacity area A_t of the off-design model is reduced and the engine is re-matched at 100 % and at idle.
Usage: py -X utf8 ngv_capacity_effect.py -> ngv_capacity_effect.txt
"""
import os

import offdesign as od

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    out = []

    def p(s=""):
        print(s); out.append(s)
    p("NGV CAPACITY SENSITIVITY — engine re-matched with reduced turbine capacity (offdesign.py, η_c peak 0.73)")
    p(f"  {'A_t factor':>10}{'speed':>8}{'m kg/s':>9}{'PR_c':>7}{'TIT K':>7}{'EGT K':>7}{'thrust N':>10}{'surge %':>9}")
    at0 = od.AT
    res = {}
    for k in (1.00, 0.94, 0.90, 0.85, 0.80):
        od.AT = at0 * k
        for pct, g in ((100, [od.M0 * 0.97, od.TIT0 * 1.05, 1.9]), (od.IDLE_PCT, [od.M0 * 0.64, 950.0, 1.4])):
            r = od.operating_point(od.N0 * pct / 100, g)
            res[(k, pct)] = r
            flag = "" if r["ok"] else "  (no solution)"
            p(f"  {k:10.2f}{pct:7d}%{r['m']:9.4f}{r['PRc']:7.3f}{r['TIT']:7.0f}{r['T04']:7.0f}{r['F']:10.1f}{r['SM']*100:9.1f}{flag}")
    od.AT = at0
    p("")
    r0, r1 = res[(1.0, 100)], res[(0.90, 100)]
    p("  Interpretation:")
    p(f"  - A smaller NGV throat raises the compressor operating line: at 100 % speed with -10 % capacity the pressure ratio")
    p(f"    goes {r0['PRc']:.2f} -> {r1['PRc']:.2f}, air flow {r0['m']:.3f} -> {r1['m']:.3f} kg/s, surge margin"
      f" {r0['SM']*100:.0f} -> {r1['SM']*100:.0f} %, TIT {r0['TIT']:.0f} -> {r1['TIT']:.0f} K.")
    p("  - With the smaller turbine capacity the engine matches at a lower air flow and TIT at the same speed: thrust falls")
    p("    and, more critically, the surge margin shrinks (idle margin below 10 % for a capacity deficit beyond ~10 %).")
    p("    The NGV capacity therefore has to be restored (retwisted NGV, see ngv3d.py / WORK_SUMMARY.md).")
    with open(os.path.join(HERE, "ngv_capacity_effect.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
