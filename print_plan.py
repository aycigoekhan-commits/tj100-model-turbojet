"""TJ-100 3D print plan (display / teaching model in PETG, not a running engine).

For each STL in print_v5/stl: size, volume, the print orientation with the least overhang (6 axis-aligned choices),
support area, a layer-by-layer slice at 0.2 mm (contour length and section area per layer), and an estimate of
filament and print time. Writes print_v5/print_plan.txt and print_v5/viewer/parts.json (orientation + layer data
for the simulation viewer). Python stdlib + numpy.

Usage: py -3 print_plan.py
"""
import json, os, struct
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "print_v5", "stl")
OUT = os.path.join(HERE, "print_v5")
LAYER = 0.2            # mm
WALLS = 3              # perimeters
LINE = 0.45            # extrusion width, mm
INFILL = 0.20          # gyroid
TOPBOT = 5             # solid layers top and bottom
FLOW = 12.0            # mm3/s average volumetric flow incl. accelerations (PETG, 0.4 nozzle, MK4/X1 class)
TRAVEL = 1.18          # travel, retracts, layer changes
RHO = 1.27             # PETG g/cm3
FIL_D = 1.75
OVERHANG = np.cos(np.radians(45))   # faces steeper than 45° from vertical need support
BED = (250.0, 210.0, 220.0)         # Prusa MK4 class build volume, mm


def read_stl(path):
    with open(path, "rb") as f:
        f.read(80); n = struct.unpack("<I", f.read(4))[0]
        data = np.frombuffer(f.read(n * 50), dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]))
    return data["v"].astype(np.float64)          # (n, 3, 3)


ORIENT = {"+Z": np.eye(3), "-Z": np.diag([1, -1, -1]),
          "+X": np.array([[0, 0, -1], [0, 1, 0], [1, 0, 0]]), "-X": np.array([[0, 0, 1], [0, 1, 0], [-1, 0, 0]]),
          "+Y": np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]]), "-Y": np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]])}


def overhang_area(tri):
    e1, e2 = tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]
    nrm = np.cross(e1, e2); area = np.linalg.norm(nrm, axis=1) / 2
    nz = nrm[:, 2] / np.maximum(np.linalg.norm(nrm, axis=1), 1e-12)
    zmin = tri[:, :, 2].min()
    on_bed = tri[:, :, 2].max(axis=1) < zmin + 0.3
    down = (nz < -OVERHANG) & ~on_bed
    return float(area[down].sum()), float(area[on_bed & (nz < -0.99)].sum())


def slice_layers(tri, step=LAYER):
    """Per layer: section area (mm2) and contour length (mm), from triangle/plane intersections."""
    z0, z1 = tri[:, :, 2].min(), tri[:, :, 2].max()
    zs = np.arange(z0 + step / 2, z1, step)
    tz = tri[:, :, 2]; lo, hi = tz.min(axis=1), tz.max(axis=1)
    order = np.argsort(lo); lo_s = lo[order]
    areas, lengths = [], []
    for z in zs:
        idx = order[: np.searchsorted(lo_s, z)]
        idx = idx[hi[idx] > z]
        t = tri[idx]
        if len(t) == 0:
            areas.append(0.0); lengths.append(0.0); continue
        d = t[:, :, 2] - z
        segs = []
        for (a, b) in ((0, 1), (1, 2), (2, 0)):
            m = (d[:, a] * d[:, b]) < 0
            s = d[m, a] / (d[m, a] - d[m, b])
            p = t[m, a] + (t[m, b] - t[m, a]) * s[:, None]
            segs.append((np.where(m)[0], p[:, :2]))
        pts = {}
        for ids, p in segs:
            for i, q in zip(ids, p):
                pts.setdefault(i, []).append(q)
        P = np.array([v for v in pts.values() if len(v) == 2])
        if len(P) == 0:
            areas.append(0.0); lengths.append(0.0); continue
        a, b = P[:, 0], P[:, 1]
        lengths.append(float(np.linalg.norm(b - a, axis=1).sum()))
        # area by the shoelace sum over oriented segments; orientation from the triangle normal
        n = np.cross(t[list(pts.keys())][:, 1] - t[list(pts.keys())][:, 0], t[list(pts.keys())][:, 2] - t[list(pts.keys())][:, 0])
        n = n[[i for i, v in enumerate(pts.values()) if len(v) == 2]]
        seg = b - a
        flip = (seg[:, 0] * n[:, 1] - seg[:, 1] * n[:, 0]) > 0       # outward normal must be on the right
        a2, b2 = np.where(flip[:, None], b, a), np.where(flip[:, None], a, b)
        areas.append(float(abs(0.5 * np.sum(a2[:, 0] * b2[:, 1] - b2[:, 0] * a2[:, 1]))))
    return zs - z0, np.array(areas), np.array(lengths)


def main():
    rows, parts = [], []
    for name in sorted(os.listdir(SRC)):
        if not name.lower().endswith(".stl"):
            continue
        tri = read_stl(os.path.join(SRC, name))
        size0 = tri.reshape(-1, 3).max(0) - tri.reshape(-1, 3).min(0)
        vol = float(np.sum(np.einsum("ij,ij->i", tri[:, 0], np.cross(tri[:, 1], tri[:, 2]))) / 6)
        best = None
        for key in ("+X", "-X"):                      # every part turns about the engine axis (X): stand it upright
            R = ORIENT[key]
            t = tri @ R.T
            ov, base = overhang_area(t)
            score = ov - 0.2 * base
            if best is None or score < best[0]:
                best = (score, key, ov, base, t)
        _, key, ov, base, t = best
        t = t - t.reshape(-1, 3).min(0)
        size = t.reshape(-1, 3).max(0)
        zs, area, length = slice_layers(t)
        nl = len(zs)
        # extruded volume per layer: walls + (top/bottom solid or infill) on the rest of the section
        wall_v = np.minimum(length * WALLS * LINE * LAYER, area * LAYER)
        core = np.maximum(area * LAYER - wall_v, 0)
        solid = np.zeros(nl, bool); solid[:TOPBOT] = True; solid[-TOPBOT:] = True
        # a layer is "top" where its section shrinks a lot against the one above (roofs inside the part)
        shrink = np.r_[area[1:], 0] < 0.6 * area
        if nl > TOPBOT:
            solid |= np.convolve(shrink.astype(float), np.ones(TOPBOT), "same") > 0
        else:
            solid[:] = True                           # a thin part is solid through
        fill_v = np.where(solid, core, core * INFILL)
        support_v = ov * 3.0 * 0.15                   # ~3 mm average support height under overhangs, 15 % density
        ext = float(wall_v.sum() + fill_v.sum() + support_v)
        grams = ext / 1000 * RHO
        metres = ext / (np.pi * (FIL_D / 2) ** 2) / 1000
        minutes = ext / FLOW / 60 * TRAVEL + nl * 2.5 / 60
        fits = all(s <= b for s, b in zip(sorted(size[:2], reverse=True) + [size[2]], sorted(BED[:2], reverse=True) + [BED[2]]))
        rows.append((name[:-4], size0, vol / 1000, key, size, ov, nl, grams, metres, minutes, fits))
        step = max(1, nl // 120)
        # the engine axis in this STL: SolidWorks shifted Y and Z into positive space, so fit a circle (Kasa) to YZ
        # centre of the round body: the bbox middle over the thin slab of the part whose Y and Z extents agree best
        # (struts and stubs make one side longer elsewhere)
        v = tri.reshape(-1, 3); x0, x1 = v[:, 0].min(), v[:, 0].max(); best_c = None
        for a in np.linspace(x0, x1, 25)[:-1]:
            sl = v[(v[:, 0] >= a) & (v[:, 0] <= a + max(1.0, (x1 - x0) / 24))]
            if len(sl) < 40:
                continue
            ey, ez = np.ptp(sl[:, 1]), np.ptp(sl[:, 2])
            score = abs(ey - ez) - 0.01 * min(ey, ez)
            if best_c is None or score < best_c[0]:
                best_c = (score, (sl[:, 1].min() + sl[:, 1].max()) / 2, (sl[:, 2].min() + sl[:, 2].max()) / 2)
        cy, cz = (best_c[1], best_c[2]) if best_c else (np.ptp(v[:, 1]) / 2, np.ptp(v[:, 2]) / 2)
        parts.append({"name": name[:-4], "file": f"../stl/{name}", "orient": key, "R": ORIENT[key].tolist(),
                      "axis": [round(float(cy), 3), round(float(cz), 3)],
                      "size": [round(float(x), 2) for x in size], "layers": nl, "grams": round(grams, 1),
                      "minutes": round(minutes, 1), "metres": round(metres, 2), "overhang_mm2": round(ov),
                      "area": [round(float(x), 1) for x in area[::step]], "z": [round(float(x), 2) for x in zs[::step]]})
    with open(os.path.join(OUT, "print_plan.txt"), "w", encoding="utf-8") as f:
        f.write("TJ-100 3D PRINT PLAN: display / teaching model, PETG, 0.4 mm nozzle, 0.2 mm layers, 3 walls, 20 % gyroid\n")
        f.write("NOT a running engine: TIT 1000 K and 103 470 rpm are far beyond any printed plastic.\n\n")
        f.write(f"{'part':22}{'size (as printed) mm':>26}{'orient':>8}{'support mm2':>13}{'layers':>8}{'g':>8}{'m':>7}{'time':>9}  fits\n")
        tg = tm = tt = 0
        for n, s0, v, k, s, ov, nl, g, m, mi, fit in rows:
            f.write(f"{n:22}{s[0]:8.1f} x{s[1]:7.1f} x{s[2]:7.1f}{k:>8}{ov:13.0f}{nl:8d}{g:8.1f}{m:7.2f}{int(mi // 60):5d}h{int(mi % 60):02d}  {'yes' if fit else 'NO'}\n")
            tg += g; tm += m; tt += mi
        f.write(f"\n{'TOTAL':22}{'':59}{tg:8.1f}{tm:7.2f}{int(tt // 60):5d}h{int(tt % 60):02d}\n")
        f.write("\nEstimates from a built-in slicer model (section area and contour length per layer); a real slicer will differ by about 15 %.\n")
    os.makedirs(os.path.join(OUT, "viewer"), exist_ok=True)
    json.dump({"layer": LAYER, "parts": parts, "total": {"grams": round(tg, 1), "metres": round(tm, 1), "minutes": round(tt)}},
              open(os.path.join(OUT, "viewer", "parts.json"), "w"), indent=1)
    print(open(os.path.join(OUT, "print_plan.txt"), encoding="utf-8").read())


if __name__ == "__main__":
    main()
