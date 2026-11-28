"""Rotor design options: bearing position × shaft profile × bearing stiffness
-> is there a synchronous forward critical inside the operating range (55–115 %)?
Usage: py -X utf8 rotor_options.py -> rotor_options.txt
"""
import os

import rotordynamics as rd

N0 = rd.N0
OPTIONS = {
    "A: bearings 50/168, plain Ø8 (v3)": ((50.0, 168.0), []),
    "F: bearings 49/179.5, plain Ø8": ((49.0, 179.5), []),
    "G: bearings 49/179.5, Ø8 journals + Ø14 between": ((49.0, 179.5), [(53, 175, 14.0, 0.0)]),
    "H: bearings 49/179.5, Ø8 journals + Ø16/Ø10 tube": ((49.0, 179.5), [(53, 175, 16.0, 10.0)]),
    "I: bearings 49/179.5, plain Ø10": ((49.0, 179.5), [(0, 300, 10.0, 0.0)]),
    "J: bearings 49/179.5, Ø8 journals + Ø20/Ø14 tube (v4)": ((49.0, 179.5), [(53, 175, 20.0, 14.0)]),
    "K: bearings 54/179.5, Ø8 journals + Ø20/Ø14 tube (v5)": ((54.0, 179.5), [(58.5, 174, 20.0, 14.0)]),
    "L: bearings 54/179.5, Ø8 journals + solid Ø20": ((54.0, 179.5), [(58.5, 174, 20.0, 0.0)]),
}
MOUNTS = [("O-ring very soft 3e5", 3e5), ("O-ring soft 1e6", 1e6), ("O-ring medium 3e6", 3e6),
          ("stiff 1e7", 1e7), ("very stiff 3e7", 3e7)]


def main():
    lines = ["ROTOR OPTIONS — synchronous forward criticals (% design speed); forbidden band 55–115 %"]
    for name, (xb, prof) in OPTIONS.items():
        lines.append(f"\n{name}")
        for mn, k in MOUNTS:
            cr = [r / N0 * 100 for r in rd.scan_critical_speeds(prof, k, x_bearings=xb)]
            bad = [x for x in cr if 55 <= x <= 115]
            lines.append(f"  {mn:<26}: " + ", ".join(f"{x:.0f}%" for x in cr if x < 140)
                         + ("   <- CRITICAL IN RANGE" if bad else "   OK"))
    print("\n".join(lines))
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "rotor_options.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
