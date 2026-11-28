"""Kompresör çarkı geometrisi (build_turbojet.ps1 'Kompresor_Carki' ile aynı tanım) -> Kompresor_Carki.step (gmsh OCC).
Göbek dönel profili, 12 ana kanat (1.2 mm), 12 ara kanat (1.0 mm, 15°), kamburlu inducer (loft)."""
import math
import sys

import gmsh

TIP = [(18, 23.4), (24, 23.6), (28, 24.5), (31, 26.2), (33.3, 28.8), (34.8, 31.5), (35.5, 33)]
ROOT = [(41, 33), (39, 24.5), (36, 17.5), (32, 12.5), (26, 9)]


def poly_xy(pts, z):
    p = [gmsh.model.occ.addPoint(x, y, z) for x, y in pts]
    l = [gmsh.model.occ.addLine(p[i], p[(i + 1) % len(p)]) for i in range(len(p))]
    return gmsh.model.occ.addPlaneSurface([gmsh.model.occ.addCurveLoop(l)])


def kanat(pts, t, aci):
    occ = gmsh.model.occ
    s = poly_xy(pts, -t / 2)
    v = [e for e in occ.extrude([(2, s)], 0, 0, t) if e[0] == 3]
    if aci:
        occ.rotate(v, 0, 0, 0, 1, 0, 0, math.radians(aci))
    return v


def main(out="Kompresor_Carki.step"):
    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    occ = gmsh.model.occ
    hub = poly_xy([(18, 4), (18, 8), (26, 9.5), (32, 13), (36, 18), (39, 25), (41, 33), (45, 33), (45, 4)], 0)
    govde = [e for e in occ.revolve([(2, hub)], 0, 0, 0, 1, 0, 0, 2 * math.pi) if e[0] == 3]
    ana = [(27.5, 9.875), (27.5, 24.27)] + [p for p in TIP if p[0] >= 28] + ROOT[:4]
    ara = [(30, 11.4), (30, 25.6)] + [p for p in TIP if p[0] > 30] + ROOT[:4]
    # inducer kesitleri (x = 18..28): theta = 0.242(1-ξ)^3
    tel = []
    for x in (18, 20, 22, 24, 26, 28):
        th = 0.242 * (1 - (x - 18) / 10.0) ** 3
        rt = 23.4 + (x - 18) * 0.2 / 6 if x <= 24 else 23.6 + (x - 24) * 0.225
        rr = 7.5 + (x - 18) * 1.5 / 8 if x <= 26 else 9 + (x - 26) * 3.5 / 6
        c, s, h = math.cos(th), math.sin(th), 0.6
        q = [(rr * c - h * s, rr * s + h * c), (rt * c - h * s, rt * s + h * c),
             (rt * c + h * s, rt * s - h * c), (rr * c + h * s, rr * s - h * c)]
        p = [occ.addPoint(x, a, b) for a, b in q]
        l = [occ.addLine(p[i], p[(i + 1) % 4]) for i in range(4)]
        tel.append(occ.addWire(l, checkClosed=True))
    ind = [e for e in occ.addThruSections(tel, makeSolid=True, makeRuled=True) if e[0] == 3]
    if not ind:
        raise RuntimeError("inducer loft katı oluşmadı")
    # tek seferde çok parçalı fuse bazı gövdeleri düşürüyordu -> gruplar halinde, sırayla birleştir
    inds = []
    for k in range(12):
        cp = occ.copy(ind)
        occ.rotate(cp, 0, 0, 0, 1, 0, 0, math.radians(30.0 * k))
        inds += cp
    occ.remove(ind, recursive=True)
    gruplar = [[v for k in range(12) for v in kanat(ana, 1.2, 30.0 * k)],
               [v for k in range(12) for v in kanat(ara, 1.0, 30.0 * k + 15.0)],
               inds]
    for grp in gruplar:
        govde, _ = occ.fuse(govde, grp)
        occ.synchronize()
        print(f"  ara hacim: {sum(occ.getMass(3, t) for _, t in govde)/1e3:.2f} cm³")
    vols = gmsh.model.getEntities(3)
    hacim = sum(occ.getMass(3, t) for _, t in vols)
    print(f"çark: {len(vols)} hacim, {hacim/1e3:.2f} cm³ (SolidWorks: 35.2 cm³ = 0.099 kg / 2810 kg/m³)")
    gmsh.write(out)
    gmsh.finalize()


if __name__ == "__main__":
    main(*sys.argv[1:])
