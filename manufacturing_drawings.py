"""TJ-100 v5 dimensioned manufacturing drawings -> cad_v5/drawings/TJ-100_manufacturing_drawings.pdf (A3, one sheet per part)

Geometry is read directly from build_turbojet_v5.ps1 (Rev-Profile point lists, Radial-/Axial-Holes, Tube-Ang cuts),
so there is no manual transfer error between CAD and drawing. Rotating parts are given as a half section with a
coordinate table (ISO 129-1 tabular dimensioning); STEP is the master for free-form surfaces (blades).
Usage: py -X utf8 manufacturing_drawings.py      (DRAWING_PNG=Part1,Part2 also writes preview PNGs)
"""
import math
import os
import re
from datetime import date

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Polygon, Rectangle

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "build_turbojet_v5.ps1")
OUT = os.path.join(HERE, "cad_v5", "drawings")
os.makedirs(OUT, exist_ok=True)
GENERAL = ("General tolerances ISO 2768-mK · Dimensions in mm · Break sharp edges 0.2×45° · "
           "Surface Ra 3.2 unless stated")

# ------------------------------------------------------------------ part data (production material, process, critical features)
P = {
    "Shaft": dict(no="01", title="Shaft", mat="AISI 4340 Q&T 40–44 HRC (welded: Ø20/Ø14 tube + 2 end stubs)",
        proc="Turning, EB welding, Q&T, cylindrical grinding", datum="A–B: bearing journals (x 50.5–57.5 and 176–183)",
        crit=[("Bearing journals Ø8", "k5 (+0.007/+0.001), Ra 0.2"), ("Impeller and turbine seats Ø8", "k5, Ra 0.4"),
              ("Runout of journals and seats", "≤ 0.003 (A–B)"), ("Shoulder faces x 57.5 and x 176", "perpendicularity 0.005 (A–B)"),
              ("Threads x 4–15 and x 199–206", "M8×0.75-6g; hand: starter and windage torque tighten the nut"),
              ("Tube bore Ø14, weld zones x≈61 and x≈171", "EB weld, magnetic-particle crack inspection")],
        notes=["Q&T after welding, then grinding; no straightening.", "Reference part for the complete-rotor dynamic balance."]),
    "Spinner_Nut": dict(no="02", title="Spinner nut", mat="AISI 4340 Q&T", proc="Turning", datum="A: thread axis",
        crit=[("Internal thread", "M8×0.75-6H, blind (bottom x 3.5)"), ("Rear face x 18 (against impeller)", "perpendicularity 0.005 (A)"),
              ("Outer cone", "runout 0.01 (A); starter cone contact")],
        notes=["Rear face ground; tightening torque 6.4 N·m (nut + lock washer).", "Optional Ø2×1 pocket for a speed-sensor magnet."]),
    "Rear_Nut": dict(no="03", title="Rear nut", mat="Inconel 718 aged (or A-286)", proc="Turning", datum="A: thread axis",
        crit=[("Internal thread", "M8×0.75-6H"), ("Front face x 197.5", "perpendicularity 0.005 (A)"), ("Hexagon", "AF 11 (Ø13 corners)")],
        notes=["Tightening torque 6.4 N·m; runs at ~400 °C, locked by a staked washer."]),
    "Front_Shim": dict(no="04", title="Front shim", mat="AISI 4340 Q&T or hardened 1.4122",
        proc="Grinding (set: 0.30–0.70 mm in 0.02 steps)", datum="—",
        crit=[("Thickness", "nominal 0.50, set 0.30–0.70 ±0.003"), ("Parallelism", "0.002"), ("Ø8 / Ø13", "Ø8 +0.02/+0.01")],
        notes=["Selected at assembly for an impeller tip clearance of 0.40 ±0.03 mm (see manufacturing_calcs.txt §4)."]),
    "Rear_Spacer": dict(no="05", title="Rear spacer", mat="AISI 4340 Q&T", proc="Grinding", datum="—",
        crit=[("Thickness", "0.50 ±0.005"), ("Parallelism", "0.002")], notes=[]),
    "Compressor_Impeller": dict(no="06", title="Compressor impeller", mat="7075-T7351 forged bar (alternative 7075-T6)",
        proc="5-axis milling, bore honing", datum="A: bore Ø8, B: rear hub face x 50",
        crit=[("Bore Ø8", "H5 (+0.006/0), Ra 0.4, entry edge R0.3"), ("Rear hub face x 50 / front face x 18", "perpendicularity 0.005 (A), parallelism 0.005"),
              ("Blade tip contour (TIP)", "profile 0.03 (A, B)"), ("Blade thickness", "main 1.20 ±0.03, splitter 1.00 ±0.03"),
              ("Flow surfaces", "Ra 0.8"), ("Balance", "G2.5: ≤ 0.026 g·mm (two planes on the assembled rotor)")],
        notes=["Blade surfaces per STEP (cad_v5/step/Compressor_Impeller.step).", "Spin test: 124 000 rpm (120 %), diameters measured before/after.",
               "Dye-penetrant inspection (blade roots)."]),
    "Turbine": dict(no="07", title="Turbine wheel", mat="Inconel 713C investment cast + HIP (alternative: 5-axis from Inconel 718 bar)",
        proc="Casting, HIP, turning, bore honing", datum="A: bore Ø8, B: front hub face x 183.5",
        crit=[("Bore Ø8", "H5, Ra 0.4"), ("Hub faces x 183.5 / 197.5", "perpendicularity 0.005 (A), parallelism 0.005"),
              ("Blade tip diameter", "Ø63.8 −0.02 (0.6 mm radial clearance to the shroud ring)"), ("Root fillet", "R0.5 ±0.1"),
              ("Trailing edge", "rounded R0.2"), ("Balance", "G2.5: ≤ 0.030 g·mm")],
        notes=["Blade surfaces per STEP (cad_v5/step/Turbine.step).", "X-ray (casting porosity) + dye penetrant; 120 % spin test.",
               "Blade angles hub/mid/tip: inlet 46.1/37.3/21.0°, exit −51.7/−57.7/−64.9°."]),
    "Compressor_Cover": dict(no="08", title="Compressor cover", mat="6061-T6", proc="CNC turning (one setup: shroud contour + sleeve)",
        datum="A: sleeve bore Ø103.2, B: front wall inner face x 35.1",
        crit=[("Sleeve bore Ø103.2 (diffuser arm pilot)", "H7 (+0.035/0)"), ("Shroud contour", "profile 0.05 (A, B), Ra 0.8"),
              ("Front wall inner face x 35.1", "flatness 0.01, perpendicularity 0.01 (A)"), ("Sleeve OD Ø109.2 (outer casing)", "g6"),
              ("Mounting flange", "4×M3 × 6 deep, Ø72 pitch circle")],
        notes=["Shroud contour and sleeve machined in one setup (concentricity ≤ 0.01).", "Clearance to blade tip 0.40 mm (set with the shim at assembly)."]),
    "Diffuser": dict(no="09", title="Diffuser", mat="6061-T6", proc="CNC milling (prismatic vanes, 3-axis) + turning",
        datum="A: centre bore Ø27.4, B: rear face x 49",
        crit=[("Centre bore Ø27.4 (tunnel pilot)", "H7 (+0.021/0)"), ("Arm ends R51.6 (Ø103.2)", "g6 (−0.012/−0.034), concentricity 0.01 (A)"),
              ("Vane tip plane x 35.10", "flatness 0.01, parallelism 0.01 (B)"), ("Vane height", "6.45 ±0.02"),
              ("Vane angles", "inlet 72.7°, exit 55° (from radial), 17 vanes, thickness 1.0")],
        notes=["Vane profiles per STEP (logarithmic-spiral camber).", "M3 tapped hole in each arm end (4, radial)."]),
    "Shaft_Tunnel": dict(no="10", title="Shaft tunnel", mat="AISI 321 (alternative 17-4PH H1150)", proc="CNC turning (both seats in one setup / line boring)",
        datum="A: front seat Ø22.1, B: rear seat Ø22.1",
        crit=[("Bearing seats Ø22.1", "+0.013/0 (0.05 mm radial clearance to the bearing)"), ("Coaxiality of seats", "≤ 0.010 (A–B)"),
              ("Front pilot Ø27.4", "g6, coaxiality 0.01 (A–B)"), ("Front flange face x 49", "perpendicularity 0.01 (A–B)"),
              ("O-ring grooves Ø23.7 × 1.4", "Ø +0.05/0, width +0.1/0, Ra 0.8 (22×1 FKM)"),
              ("Circlip grooves Ø23.0 × 1.1", "DIN 472 (22)")],
        notes=["Oil holes Ø0.8 (x 54 and x 172.5, 210°), burr-free.", "Rear flange 4×M2.5 tapped (NGV screws from behind)."]),
    "Combustor": dict(no="11", title="Combustor liner", mat="Hastelloy X sheet 0.8 mm (alternative Inconel 600)",
        proc="Sheet rolling, spinning, TIG welding, laser drilling", datum="A: outer rear spigot Ø64.0, B: inner rear spigot Ø39.0",
        crit=[("Outer rear spigot (NGV socket)", "Ø64.0 −0.05/−0.15 slip fit"), ("Inner rear spigot (NGV inner ring)", "Ø39.0 +0.15/+0.05 slip fit"),
              ("Main holes", "±0.1, combustor_holes.json"), ("Cooling holes", "outer 3×24×Ø1.9 (x 115/150/160), inner 2×22×Ø1.4 (x 115/150)"),
              ("Vaporiser sticks", "6 × Ø4×0.5 tube, x 57–95, r 31; welded to the dome")],
        notes=["Glow-plug hole Ø5.2 (x 86, top), 3 locating-pin holes Ø3.2 (x 80, 0/120/240°)."]),
    "NGV_Stator": dict(no="12", title="NGV (nozzle guide vanes)", mat="Inconel 718 rings + Inconel 625 sheet vanes (vacuum brazed) / 713C casting",
        proc="Turning + vane forming + vacuum brazing", datum="A: outer pilot Ø68.0, B: inner web rear face",
        crit=[("Turbine shroud ring bore", "Ø65.0 +0.03/0 (A); tip clearance 0.6 mm"), ("Outer pilots Ø68.0 / Ø70.0", "h7"),
              ("Vanes", "23, axial chord 8.0, thickness 0.8; metal exit angle hub/mid/tip 64/66/68° ±0.3° (twisted, Rev d)"),
              ("Throat area", "±2 % to STEP; flow exit angle 64.3° (verified by 2D RANS)"),
              ("Front sockets (x 173–177)", "outer Ø64.0 H8, inner Ø39.0 h8 (combustor spigots)")],
        notes=["Tunnel joint 4×M2.5 (Ø2.7 clearance, Ø30.8 pitch circle); outer casing 6×M2.5, nozzle 6×M2.5 blind tapped."]),
    "Outer_Casing": dict(no="13", title="Outer casing", mat="AISI 321 sheet 0.8 mm", proc="Rolling + longitudinal TIG seam, cone spinning, drilling",
        datum="A: front bore Ø109.2",
        crit=[("Front bore (over cover sleeve)", "Ø109.2 +0.1/0"), ("Rear bore (over NGV)", "Ø68.0 +0.05/0"),
              ("Screw holes", "4×Ø3.2 (x 48.25), 6×Ø2.7 (x 183)")],
        notes=["Fuel inlet Ø3.4 (x 51.8, top), glow plug Ø5.2 + welded M6 boss (x 86, top), oil inlets Ø1.4 (x 54/57.6, 210°)."]),
    "Nozzle": dict(no="14", title="Exhaust nozzle", mat="AISI 321 sheet 0.8 mm", proc="Spinning", datum="A: front bore Ø70.0",
        crit=[("Front bore (over shroud ring)", "Ø70.0 +0.05/0"), ("Exit bore x 235", "Ø49.0 ±0.1 (nozzle area 14.98 cm² with the tail cone)")],
        notes=["6×Ø2.7 screw holes (x 194), EGT thermocouple hole Ø1.6 (x 225, top). Tail-cone struts welded to the inner surface."]),
    "Tail_Cone": dict(no="15", title="Tail cone", mat="AISI 321 sheet 0.8 mm + 1.5 mm struts", proc="Spinning + TIG welding", datum="—",
        crit=[("Cone", "x 199.5–239.5, open front (clearance for the rear nut)"), ("3 struts", "welded to the nozzle, 120°")], notes=[]),
    "Bearings": dict(no="16", title="Bearings", mat="PURCHASED: 2 × 608 hybrid ceramic angular contact, P4/ABEC-7, polyamide/PEEK cage", proc="—",
        datum="—", crit=[("Arrangement", "back-to-back; rear outer ring preloaded 20 N by a wave spring"), ("Speed", "n·dm 1.55×10⁶ (high-speed class)")],
        notes=["Lubrication: fuel + 5 % turbine-oil mist, separate Ø1.2 lines to front and rear."]),
    "Circlips_Spring": dict(no="17", title="Circlips and wave spring", mat="PURCHASED: 2 × DIN 472 – 22×1 internal circlip; 1 × wave spring Ø22/Ø17, 20 N @ 1.0 mm",
        proc="—", datum="—", crit=[("Front circlip", "ahead of the front bearing, carries the axial thrust (~40–80 N)")], notes=[]),
    "Fuel_Oil_Lines": dict(no="18", title="Fuel and oil lines", mat="AISI 304 capillary tube", proc="Bending + brazing", datum="—",
        crit=[("Fuel manifold", "Ø3×0.5 tube, mean Ø62, x 51.8"), ("Needles", "6 × Ø1.2×0.3, enter the stick mouths by 1 mm"),
              ("Oil lines", "Ø1.2×0.3; front: radial at x 54, rear: radial at x 57.6 + axial at r 14.75, 210°")],
        notes=["External connections through the casing holes with O-ring fittings (after the casing is fitted)."]),
    "Glow_Plug": dict(no="19", title="Glow plug", mat="PURCHASED: model-jet glow plug (Ø5 body, M6 boss)", proc="—", datum="—",
        crit=[("Tip position", "r 43.5 (2 mm inside the liner inner surface), x 86")], notes=["Start: propane + glow plug, then kerosene."]),
}

ASSEMBLY_STEPS = [
    "Pass the shaft into the tunnel from the front (circlips not fitted yet; shaft Ø20 < seat Ø22.1).",
    "Fit the diffuser on the tunnel front pilot; tighten 4×M3 from behind the tunnel flange (2.0 N·m).",
    "Fit the oil lines to the tunnel. Slide the combustor over the tunnel from the rear (inner liner Ø35.2 > tunnel rear flange Ø34.4).",
    "Insert the NGV from the rear: the combustor spigots enter the NGV sockets; tighten 4×M2.5 from behind the NGV web (1.0 N·m).",
    "Rear: circlip (x 174), wave spring, rear bearing, spacer, turbine, rear nut (6.4 N·m, lock washer).",
    "Front: front bearing, front circlip (x 49.5), shim (first try 0.50), impeller, spinner nut (hand tight).",
    "Fit the cover on the diffuser arm ends; measure the tip clearance at 4 points, select the shim, torque the spinner nut to 6.4 N·m.",
    "Place the fuel manifold so that the needles enter the stick mouths.",
    "Slide the outer casing on from the front (front end over the cover sleeve, rear over the NGV pilot); fit 4×M3 (x 48.25) and 6×M2.5 (x 183).",
    "Fit the 3 locating pins (x 80); slide nozzle + tail cone on from the rear, 6×M2.5 (x 194).",
    "Glow plug, fuel and oil fittings, EGT thermocouple. Turn the rotor by hand: no rubbing, axial play ~0.",
    "Dynamic balance of the assembled rotor in two planes (G2.5); mark the parts.",
]


# ------------------------------------------------------------------ geometry from the CAD script
def read_parts():
    s = open(SRC, encoding="ascii", errors="ignore").read()
    blocks = {}
    for m in re.finditer(r"\$Parts\['(\w+)'\] = \{(.*?)\n\}", s, re.S):
        name, body = m.group(1), m.group(2)
        prof = []
        for pm in re.finditer(r"Rev-Profile \$d @\((.*?)\)\s*`?\s*@\(([-\d.,]+)\)(.*?)\)\n", body, re.S):
            pts = [(float(a), float(b)) for a, b in re.findall(r"@\(([-\d.]+),\s*([-\d.]+)\)", pm.group(1))]
            thin = re.search(r"\$true ([\d.]+) \$false", pm.group(3))
            prof.append((pts, float(thin.group(1)) if thin else None))
        holes = []
        for hm in re.finditer(r"Radial-Holes \$d \$ax (\S+) (\S+) (\S+) (\d+)", body):
            if hm.group(1).startswith("$"):
                continue
            holes.append(("radial", float(hm.group(1)), float(hm.group(2)), float(hm.group(3)), int(hm.group(4)), "equally spaced from 0°"))
        for hm in re.finditer(r"Axial-Holes \$d \$ax (\S+) (\S+) (\S+) (\d+)", body):
            holes.append(("axial", float(hm.group(1)), float(hm.group(2)), float(hm.group(3)), int(hm.group(4)), "equally spaced from 0°"))
        for hm in re.finditer(r"Tube-Ang \$d \$ax (\S+) @\(([-\d.]+), ([-\d.]+)\) @\(([-\d.]+), ([-\d.]+)\) 0 (\S+) \$true", body):
            holes.append(("angled", float(hm.group(2)), float(hm.group(3)), 2 * float(hm.group(6)), 1, f"{hm.group(1)}° radial"))
        blocks[name] = (prof, holes)
    return blocks


def thicken(pts, t):
    """turns an open mid-line into a closed polygon by offsetting ±t/2"""
    def ofs(d):
        out = []
        for i, (x, y) in enumerate(pts):
            if i == 0:
                (x1, y1), (x2, y2) = pts[0], pts[1]
            elif i == len(pts) - 1:
                (x1, y1), (x2, y2) = pts[-2], pts[-1]
            else:
                (x1, y1), (x2, y2) = pts[i - 1], pts[i + 1]
            L = math.hypot(x2 - x1, y2 - y1)
            out.append((x + d * (y2 - y1) / L, y - d * (x2 - x1) / L))
        return out
    return ofs(t / 2) + ofs(-t / 2)[::-1]


# ------------------------------------------------------------------ sheet
def title_block(fig, name, info, sheet, total):
    ax = fig.add_axes([0.0, 0.0, 1, 1], frameon=False)
    ax.set_xlim(0, 420); ax.set_ylim(0, 297); ax.axis("off")
    ax.add_patch(Rectangle((10, 10), 400, 277, fill=False, lw=1.2))
    ax.add_patch(Rectangle((230, 10), 180, 42, fill=False, lw=1.0))
    for y in (24, 38):
        ax.plot([230, 410], [y, y], "k-", lw=0.6)
    ax.plot([320, 320], [10, 52], "k-", lw=0.6)
    ax.text(233, 45, f"TJ-100 MODEL TURBOJET · {info.get('title', name.replace('_', ' '))}", fontsize=10, weight="bold", va="center")
    ax.text(233, 31, f"Material: {info['mat'][:58]}", fontsize=6.3, va="center")
    ax.text(233, 17, f"Process: {info['proc'][:58]}", fontsize=6.3, va="center")
    ax.text(323, 31, f"Drawing no: TJ-100-{info['no']}   Rev. A", fontsize=7, va="center")
    ax.text(323, 17, f"{date.today():%d.%m.%Y} · Sheet {sheet}/{total} · A3", fontsize=7, va="center")
    ax.text(12, 13, GENERAL, fontsize=6.5, color="0.25")
    return ax


def part_sheet(pdf, name, prof, holes, info, sheet, total):
    fig = plt.figure(figsize=(16.54, 11.69))
    title_block(fig, name, info, sheet, total)
    # section: for long parts an overall view at the top + detail views of the point clusters below
    xs_all = [x for pts, _ in prof for x, _ in pts]
    ys_all = [y for pts, _ in prof for _, y in pts]
    details = []
    if xs_all and (max(xs_all) - min(xs_all)) > 3.5 * max(ys_all):
        sx = sorted(set(xs_all))
        group = [[sx[0]]]
        for x in sx[1:]:
            (group[-1].append(x) if x - group[-1][-1] < 15 else group.append([x]))
        details = [g for g in group if len(g) >= 2][:3]
    if details:
        ax = fig.add_axes([0.04, 0.74, 0.52, 0.19])
        w = 0.52 / len(details)
        dax = [fig.add_axes([0.04 + i * w + 0.01, 0.36, w - 0.02, 0.34]) for i in range(len(details))]
    else:
        ax = fig.add_axes([0.04, 0.37, 0.52, 0.56])
        dax = []
    allp = []
    points = []
    for pts, t in prof:
        poly = thicken(pts, t) if t else pts
        allp += poly
        ax.add_patch(Polygon(poly, closed=True, fc="#c9d3dc", ec="k", lw=0.9, hatch="////" if not t else None))
        ax.add_patch(Polygon([(x, -y) for x, y in poly], closed=True, fc="none", ec="0.6", lw=0.5, ls="--"))
        points.append((pts, t))
    if allp:
        xs = [p[0] for p in allp]; ys = [p[1] for p in allp]
        x0, x1 = min(xs), max(xs)
        ax.plot([x0 - 4, x1 + 4], [0, 0], "-.", color="0.3", lw=0.8)
        ax.text(x1 + 4, 0.5, "axis A", fontsize=7, color="0.3")
        k = 0
        table = []
        for pts, t in points:
            for (x, y) in pts:
                k += 1
                table.append((k, x, 2 * y, "mid-line" if t else ""))
                if len(pts) <= 30:
                    ax.plot(x, y, "o", ms=2.2, color="tab:red")
                    ax.annotate(str(k), (x, y), xytext=(3, 3), textcoords="offset points", fontsize=6.2, color="tab:red")
        for typ, x, r, dd, n, ang in holes:
            ax.plot(x, r, "x", color="tab:blue", ms=5)
        span = max(x1 - x0, max(ys) * 1.1)
        ax.set_xlim(x0 - 0.08 * span, x0 + 1.08 * span)
        ax.set_ylim(-0.25 * max(ys), max(ys) * 1.15)
        ax.set_aspect("equal")
        ax.set_xlabel("x (mm, along the engine axis, intake plane x = 0)", fontsize=8)
        ax.set_ylabel("r (mm)", fontsize=8)
        ax.tick_params(labelsize=7)
        ax.grid(alpha=0.25, lw=0.4)
        ax.set_title("Half section (hatched: machined part; open: sheet, mid-line dimensioned) — red: table points, blue ×: holes",
                     fontsize=8)
        for i, (g, dx) in enumerate(zip(details, dax)):
            gx0, gx1 = min(g) - 2.5, max(g) + 2.5
            yy = [y for pts, _ in points for x, y in pts if gx0 <= x <= gx1]
            gy0, gy1 = max(0, min(yy) - 2.5), max(yy) + 2.5
            for pts, t in points:
                poly = thicken(pts, t) if t else pts
                dx.add_patch(Polygon(poly, closed=True, fc="#c9d3dc", ec="k", lw=0.9, hatch="////" if not t else None))
            k = 0
            for pts, t in points:
                for (x, y) in pts:
                    k += 1
                    if gx0 <= x <= gx1:
                        dx.plot(x, y, "o", ms=2.5, color="tab:red")
                        dx.annotate(str(k), (x, y), xytext=(3, 3), textcoords="offset points", fontsize=6.5, color="tab:red")
            for typ, x, r, dd, n, ang in holes:
                if gx0 <= x <= gx1:
                    dx.plot(x, r, "x", color="tab:blue", ms=6)
            span = max(gx1 - gx0, gy1 - gy0)
            dx.set_xlim(gx0, gx0 + span); dx.set_ylim(gy0, gy0 + span)
            dx.set_aspect("equal"); dx.grid(alpha=0.25, lw=0.4); dx.tick_params(labelsize=6.5)
            dx.set_title(f"Detail {chr(65 + i)}  (x {gx0:.0f}–{gx1:.0f})", fontsize=8)
            ax.add_patch(Rectangle((gx0, gy0), gx1 - gx0, gy1 - gy0, fill=False, ec="tab:green", lw=0.8))
            ax.text(gx0, gy1 + 0.5, chr(65 + i), color="tab:green", fontsize=8)
    else:
        table = []
        ax.axis("off")
        ax.text(0.5, 0.5, "Purchased / standard part — envelope geometry in STEP", ha="center", fontsize=11)
    # coordinate table
    tx = fig.add_axes([0.58, 0.33, 0.4, 0.6]); tx.axis("off")
    y = 0.98
    tx.text(0, y, "COORDINATE TABLE (x, Ø)", fontsize=9, weight="bold"); y -= 0.035
    if table:
        cols = 2 if len(table) > 26 else 1
        per = math.ceil(len(table) / cols)
        for c in range(cols):
            yy = y
            tx.text(c * 0.5, yy, "No      x          Ø", fontsize=7.2, family="monospace", weight="bold"); yy -= 0.028
            for k, x, D, nt in table[c * per:(c + 1) * per]:
                tx.text(c * 0.5, yy, f"{k:>2}  {x:8.2f}  {D:8.2f} {nt[:8]}", fontsize=7.2, family="monospace"); yy -= 0.026
        y = y - 0.028 - 0.026 * per - 0.03
    if holes:
        tx.text(0, y, "HOLE TABLE", fontsize=9, weight="bold"); y -= 0.03
        for typ, x, r, dd, n, ang in holes:
            tx.text(0, y, f"{n:>2} × Ø{dd:.1f} {typ:<7} x {x:7.2f}  r {r:6.2f}  ({ang})", fontsize=7.2, family="monospace"); y -= 0.026
    # critical features + notes
    bx = fig.add_axes([0.04, 0.19, 0.52, 0.13]); bx.axis("off")
    bx.text(0, 0.98, f"CRITICAL DIMENSIONS AND TOLERANCES   (datum: {info['datum']})", fontsize=8.5, weight="bold", va="top")
    yy = 0.82
    for a, b in info["crit"]:
        bx.text(0, yy, f"• {a}", fontsize=7.4, va="top"); bx.text(0.52, yy, b, fontsize=7.4, va="top"); yy -= 0.14
    nx = fig.add_axes([0.04, 0.07, 0.52, 0.11]); nx.axis("off")
    nx.text(0, 0.98, "NOTES", fontsize=8.5, weight="bold", va="top")
    yy = 0.8
    for n in info["notes"]:
        nx.text(0, yy, f"• {n}", fontsize=7.4, va="top"); yy -= 0.2
    if name in os.environ.get("DRAWING_PNG", "").split(","):
        fig.savefig(os.path.join(OUT, f"preview_{name}.png"), dpi=70)
    pdf.savefig(fig); plt.close(fig)


def parts_list_sheet(pdf, total, mass):
    fig = plt.figure(figsize=(16.54, 11.69))
    title_block(fig, "PARTS LIST AND ASSEMBLY SEQUENCE", dict(mat="—", proc="—", no="00", title="PARTS LIST AND ASSEMBLY SEQUENCE"), 1, total)
    ax = fig.add_axes([0.04, 0.2, 0.92, 0.72]); ax.axis("off")
    ax.text(0, 1.0, "PARTS LIST (BOM)", fontsize=11, weight="bold", va="top")
    y = 0.95
    ax.text(0, y, f"{'No':<4}{'Part':<26}{'Qty':<5}{'Material / supply':<70}{'Mass (CAD)':>12}", family="monospace", fontsize=7.6, weight="bold")
    y -= 0.03
    for name, info in P.items():
        ax.text(0, y, f"{info['no']:<4}{info['title'][:25]:<26}{1:<5}{info['mat'][:68]:<70}{mass.get(name, ''):>12}",
                family="monospace", fontsize=7.4)
        y -= 0.027
    y -= 0.02
    ax.text(0, y, "ASSEMBLY SEQUENCE", fontsize=11, weight="bold", va="top"); y -= 0.04
    for i, a in enumerate(ASSEMBLY_STEPS, 1):
        ax.text(0, y, f"{i:>2}. {a}", fontsize=8, va="top"); y -= 0.032
    pdf.savefig(fig); plt.close(fig)


def main():
    blocks = read_parts()
    mass = {}
    logdir = os.path.join(HERE, "cad_v5")
    for f in os.listdir(logdir):
        if f.endswith(".txt") or f.endswith(".log"):
            for line in open(os.path.join(logdir, f), encoding="utf-8", errors="ignore"):
                m = re.search(r"\s(\w+) -> bodies.*mass: ([\d,.]+) kg", line)
                if m:
                    mass[m.group(1)] = m.group(2).replace(",", ".") + " kg"
    names = list(P)
    total = len(names) + 1
    path = os.path.join(OUT, "TJ-100_manufacturing_drawings.pdf")
    with PdfPages(path) as pdf:
        parts_list_sheet(pdf, total, mass)
        for i, name in enumerate(names, 2):
            prof, holes = blocks.get(name, ([], []))
            part_sheet(pdf, name, prof, holes, P[name], i, total)
    print(f"{path}: {total} sheets; parts read: {len(blocks)}, with profile: {sum(1 for v in blocks.values() if v[0])}")


if __name__ == "__main__":
    main()
