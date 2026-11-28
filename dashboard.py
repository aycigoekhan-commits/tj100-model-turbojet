"""Design dashboard: SolidWorks images of CAD v5 + key figures on one sheet -> design_dashboard.png"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
IMAGES = [("v5_1_outside.png", "Outside view"), ("v5_2_casing_hidden.png", "Casing parts hidden: internal layout"),
          ("v5_3_rotor.png", "Rotor: impeller, shaft, bearings, turbine")]


def crop(img, thr=0.035):
    g = img[..., :3].astype(float)
    if g.max() > 1:
        g /= 255
    bg = np.median(np.concatenate([g[:5].reshape(-1, 3), g[-5:].reshape(-1, 3)]), axis=0)
    diff = np.abs(g - bg).max(axis=2) > thr
    ys, xs = np.where(diff)
    if len(xs) == 0:
        return img
    p = 12
    return img[max(ys.min() - p, 0):ys.max() + p, max(xs.min() - p, 0):xs.max() + p]


SUMMARY = """TJ-100 MODEL TURBOJET — CAD v5 (manufacturing model)

Performance (design point, sea-level static)
  Thrust ≈ 100 N · air 0.2525 kg/s · fuel 4.6 g/s
  TSFC 166 g/(N·h) · pressure ratio 2.47 · TIT 1000 K
  Speed 103 470 rpm · idle 67 % (69 300 rpm, 34 N)

Compressor: radial impeller Ø66 mm, 12 main + 12 splitter
  blades, cambered inducer, b2 5.5 mm, tip gap 0.40 mm
  η_c ≈ 0.73 (hex RANS) · 17-vane diffuser 72.7°→55°
  surge margin ≈ 26 % (design), ≈ 18 % (idle)

Combustor: annular, r 18–46 mm, Hastelloy X
  6 vaporisers · 6+6 holes × 3 rows · 116 cooling holes

Turbine: single-stage axial, constant nozzle angle
  NGV 23 vanes, chord 8 mm, 66/67/69° (Rev c) · 40 blades
  section losses Y: hub 0.15 · mid 0.09 · tip 0.07 (CFD)

Strength (own FEA): impeller bore 261 MPa (SF 1.93)
  turbine (Inconel 713C, incl. thermal): SF 1.48
  Campbell: all stationary excitations ≥ 12 % away
  Rotordynamics: bending critical 126 %

Mass (CAD): 1.81 kg · 19 parts · 0 interferences"""


def main():
    fig = plt.figure(figsize=(20, 7.5), facecolor="white")
    gs = fig.add_gridspec(1, 4, width_ratios=[1, 1, 1, 1.05], wspace=0.04)
    for k, (f, t) in enumerate(IMAGES):
        ax = fig.add_subplot(gs[0, k])
        ax.imshow(crop(plt.imread(os.path.join(HERE, "cad_v5", f))))
        ax.set_title(t, fontsize=12)
        ax.axis("off")
    ax = fig.add_subplot(gs[0, 3]); ax.axis("off")
    ax.text(0.0, 0.99, SUMMARY, va="top", ha="left", fontsize=10.2, family="monospace", linespacing=1.4)
    fig.suptitle("TJ-100 model turbojet — design dashboard (SolidWorks)", fontsize=17, fontweight="bold", y=1.0)
    fig.savefig(os.path.join(HERE, "design_dashboard.png"), dpi=110, bbox_inches="tight")


if __name__ == "__main__":
    main()
