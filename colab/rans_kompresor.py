"""Kompresör çarkı 3B RANS (SU2, k-ω SST + duvar fonksiyonu) — Colab/Linux için.

compressor_cfd.py'nin geometrisini ve son işlemini kullanır; farklar:
  * SOLVER= RANS, SST (duvar fonksiyonu SU2 8.6 + bu ağda ıraksadı -> kullanılmadı; dört yüzlü ağda y+ ~20–60,
    bu yüzden duvar sürtünmesi ve verim yaklaşık: sonuç eğilim içindir, kesin verim için prizma sınır tabakası ağı gerekir)
  * duvarlar ikiye ayrılır: 'hub' (çark: dönen) ve 'shroud' (gövde + difüzör duvarları: mutlak çerçevede duran,
    MARKER_SHROUD ile dönen çerçevede ters hızla verilir)
  * kademeli başlatma: devir rampası -> arka basınç adımları -> 2. mertebe (Euler çözümündeki gibi)
Kullanım:  python rans_kompresor.py mesh [kaba]   |   python rans_kompresor.py run   |   python rans_kompresor.py post
Ortam: SU2_CFD PATH'te veya SU2_BIN değişkeninde; ÇEKİRDEK sayısı otomatik.
"""
import math
import os
import shutil
import subprocess
import sys

import compressor_cfd as cc
from cycle import g_a, R, T0, P0

HERE = os.path.dirname(os.path.abspath(__file__))
CASE = os.path.join(HERE, "rans_kompresor")
os.makedirs(CASE, exist_ok=True)
cc.CASE = CASE
SU2 = os.environ.get("SU2_BIN", shutil.which("SU2_CFD") or "SU2_CFD")
N_RPM = 103470.0
OMEGA = 2 * math.pi * N_RPM / 60
cc.MJ2 = dict(cc.MJ2, N=N_RPM)
cc.OMEGA = OMEGA


def mesh(kaba=False):
    import gmsh
    if not os.path.exists(os.path.join(HERE, "Kompresor_Carki.step")):
        import cark_occ                       # STEP yoksa çarkı aynı parametrelerden üret (SolidWorks ile %0.2 aynı)
        cark_occ.main(os.path.join(HERE, "Kompresor_Carki.step"))
    poly, shroud = cc.meridyen()
    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 1)
    gmsh.option.setString("Geometry.OCCTargetUnit", "MM")
    occ = gmsh.model.occ
    pts = [occ.addPoint(x, r, 0) for x, r in poly]
    lines = [occ.addLine(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))]
    surf = occ.addPlaneSurface([occ.addCurveLoop(lines)])
    occ.rotate([(2, surf)], 0, 0, 0, 1, 0, 0, math.radians(cc.A0))
    vol = [e for e in occ.revolve([(2, surf)], 0, 0, 0, 1, 0, 0, math.radians(cc.SEKTOR)) if e[0] == 3]
    imp = occ.importShapes(os.path.join(HERE, "Kompresor_Carki.step"))
    occ.synchronize()
    fl, _ = occ.cut(vol, [e for e in imp if e[0] == 3])
    occ.synchronize()
    vols = [e for e in fl if e[0] == 3]
    sx = [p[0] for p in shroud]; sr = [p[1] for p in shroud]

    def r_shroud(x):
        for (x1, r1), (x2, r2) in zip(shroud[:-1], shroud[1:]):
            if min(x1, x2) - 1e-6 <= x <= max(x1, x2) + 1e-6 and abs(x2 - x1) > 1e-9:
                return r1 + (r2 - r1) * (x - x1) / (x2 - x1)
        return None

    grp = {"inlet": [], "outlet": [], "per_a": [], "per_b": [], "hub": [], "shroud": []}
    for _, tag in gmsh.model.getBoundary(vols, oriented=False):
        lo, hi = gmsh.model.getParametrizationBounds(2, tag)
        x, y, z = gmsh.model.getValue(2, tag, [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2])
        r, phi = math.hypot(y, z), math.degrees(math.atan2(z, y))
        bb = gmsh.model.getBoundingBox(2, tag)
        rs = r_shroud(x)
        if abs(bb[0] - 10) < 1e-3 and abs(bb[3] - 10) < 1e-3:
            grp["inlet"].append(tag)
        elif abs(r - cc.R_OUT) < 0.05 and bb[0] > 34 and bb[3] < 42:
            grp["outlet"].append(tag)
        elif abs(phi - cc.A0) < 0.01:
            grp["per_a"].append(tag)
        elif abs(phi - (cc.A0 + cc.SEKTOR)) < 0.01:
            grp["per_b"].append(tag)
        elif (rs is not None and abs(r - rs) < 0.15) or (abs(x - 33.8 - 1.0) < 0.2 and r > 34) or \
                (x >= 41.4 and r > 34.0):
            grp["shroud"].append(tag)            # gövde, ön difüzör duvarı, tünel (arka difüzör) duvarı
        else:
            grp["hub"].append(tag)
    print({k: len(v) for k, v in grp.items()})
    a = math.radians(cc.SEKTOR)
    T = [1, 0, 0, 0, 0, math.cos(a), -math.sin(a), 0, 0, math.sin(a), math.cos(a), 0, 0, 0, 0, 1]
    gmsh.model.mesh.setPeriodic(2, grp["per_b"], grp["per_a"], T)
    hmin, hmax = (0.25, 0.8) if kaba else (0.09, 0.55)
    fd = gmsh.model.mesh.field.add("Distance")
    gmsh.model.mesh.field.setNumbers(fd, "SurfacesList", grp["hub"] + grp["shroud"])
    gmsh.model.mesh.field.setNumber(fd, "Sampling", 60)
    ft = gmsh.model.mesh.field.add("Threshold")
    for k, v in (("InField", fd), ("SizeMin", hmin), ("SizeMax", hmax), ("DistMin", 0.15), ("DistMax", 2.5)):
        gmsh.model.mesh.field.setNumber(ft, k, v)
    gmsh.model.mesh.field.setAsBackgroundMesh(ft)
    gmsh.option.setNumber("Mesh.MeshSizeExtendFromBoundary", 0)
    gmsh.option.setNumber("Mesh.MeshSizeFromPoints", 0)
    gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", 12)
    gmsh.option.setNumber("Mesh.Algorithm3D", 10)
    gmsh.option.setNumber("General.NumThreads", os.cpu_count() or 2)
    for k, v in grp.items():
        gmsh.model.addPhysicalGroup(2, v, name=k)
    gmsh.model.addPhysicalGroup(3, [t for _, t in vols], name="fluid")
    gmsh.model.mesh.generate(3)
    gmsh.option.setNumber("Mesh.ScalingFactor", 0.001)
    gmsh.write(os.path.join(CASE, "kompresor.su2"))
    _, el, _ = gmsh.model.mesh.getElements(3)
    print("hücre sayısı:", sum(len(e) for e in el))
    gmsh.finalize()
    ayar()


KADEMELER = [("r1", 0.40, 3500, "RESTART_SOL= NO\nRAMP_MOTION_FRAME= YES\nRAMP_MOTION_FRAME_COEFF= ( 0.0, 20.0, 3000.0 )\nMUSCL_FLOW= NO\n")] + \
    [(f"r{k + 2}", o, 800, "RESTART_SOL= YES\nMUSCL_FLOW= NO\n") for k, o in enumerate((0.50, 0.62, 0.74))] + \
    [("r5", 1.60e5, 3000, "RESTART_SOL= YES\nMUSCL_FLOW= YES\nRAMP_MUSCL= YES\nRAMP_MUSCL_COEFF= ( 0.0, 10.0, 1000.0 )\n")]


def ayar():
    p_hedef, c = cc.cikis_basinci()
    for ad, oran, it, ek in KADEMELER:
        p = oran if oran > 10 else p_hedef * oran
        shroud = "" if ad == "r1" else "MARKER_SHROUD= ( shroud )\n"   # r1: devir rampası sırasında kapalı (ıraksıyor)
        cfg = f"""% Model jet kompresor carki, 30 deg sektor, RANS SST + duvar fonksiyonu, donen cerceve ({ad})
SOLVER= RANS
KIND_TURB_MODEL= SST
MATH_PROBLEM= DIRECT
{ek}SOLUTION_FILENAME= restart
RESTART_FILENAME= restart
GRID_MOVEMENT= ROTATING_FRAME
MOTION_ORIGIN= 0.0 0.0 0.0
ROTATION_RATE= {OMEGA:.3f} 0.0 0.0
REF_DIMENSIONALIZATION= DIMENSIONAL
INIT_OPTION= TD_CONDITIONS
MACH_NUMBER= {c['M1']:.4f}
AOA= 0.0
SIDESLIP_ANGLE= 0.0
FREESTREAM_PRESSURE= {c['P1']:.1f}
FREESTREAM_TEMPERATURE= {c['T1']:.2f}
FREESTREAM_TURBULENCEINTENSITY= 0.03
FREESTREAM_TURB2LAMVISCRATIO= 10.0
FLUID_MODEL= IDEAL_GAS
GAMMA_VALUE= {g_a}
GAS_CONSTANT= {R}
VISCOSITY_MODEL= SUTHERLAND
MU_REF= 1.716E-5
MU_T_REF= 273.15
SUTHERLAND_CONSTANT= 110.4
CONDUCTIVITY_MODEL= CONSTANT_PRANDTL
PRANDTL_LAM= 0.72
PRANDTL_TURB= 0.90
REF_LENGTH= 0.066
REF_AREA= 1.0
MARKER_HEATFLUX= ( hub, 0.0, shroud, 0.0 )
{shroud}MARKER_PERIODIC= ( per_a, per_b, 0.0, 0.0, 0.0, {cc.SEKTOR}, 0.0, 0.0, 0.0, 0.0, 0.0 )
INLET_TYPE= TOTAL_CONDITIONS
MARKER_INLET= ( inlet, {T0}, {P0}, 1.0, 0.0, 0.0 )
MARKER_OUTLET= ( outlet, {p:.1f} )
MARKER_ANALYZE= ( inlet, outlet )
MARKER_ANALYZE_AVERAGE= MASSFLUX
NUM_METHOD_GRAD= WEIGHTED_LEAST_SQUARES
CFL_NUMBER= 0.3
CFL_ADAPT= YES
CFL_ADAPT_PARAM= ( 0.5, 1.05, 0.2, 3.0 )
ITER= {it}
LINEAR_SOLVER= FGMRES
LINEAR_SOLVER_PREC= ILU
LINEAR_SOLVER_ERROR= 1E-3
LINEAR_SOLVER_ITER= 15
CONV_NUM_METHOD_FLOW= ROE
SLOPE_LIMITER_FLOW= VENKATAKRISHNAN
VENKAT_LIMITER_COEFF= 0.05
TIME_DISCRE_FLOW= EULER_IMPLICIT
CONV_NUM_METHOD_TURB= SCALAR_UPWIND
MUSCL_TURB= NO
TIME_DISCRE_TURB= EULER_IMPLICIT
CONV_FIELD= RMS_DENSITY
CONV_RESIDUAL_MINVAL= -9
CONV_STARTITER= 50
MESH_FILENAME= kompresor.su2
MESH_FORMAT= SU2
SCREEN_OUTPUT= ( INNER_ITER, WALL_TIME, RMS_DENSITY, RMS_TKE, SURFACE_MASSFLOW )
SCREEN_WRT_FREQ_INNER= 50
HISTORY_OUTPUT= ( ITER, RMS_RES, FLOW_COEFF )
OUTPUT_FILES= ( RESTART, RESTART_ASCII, PARAVIEW )
OUTPUT_WRT_FREQ= 500
"""
        with open(os.path.join(CASE, f"rans_{ad}.cfg"), "w", encoding="ascii") as fh:
            fh.write(cfg)
    print(f"RANS ayar dosyaları yazıldı (son kademe çıkış basıncı {KADEMELER[-1][1]/1e5:.2f} bar)")


def run(bas=None, iter_sinir=None):
    n = os.cpu_count() or 2
    adlar = [k[0] for k in KADEMELER]
    if bas:
        adlar = adlar[adlar.index(bas):]
    for ad in adlar:
        cfg = f"rans_{ad}.cfg"
        if iter_sinir:                                   # yalnız deneme için
            s = open(os.path.join(CASE, cfg)).read()
            import re
            s = re.sub(r"(?m)^ITER= \d+", f"ITER= {iter_sinir}", s)
            cfg = f"deneme_{ad}.cfg"
            open(os.path.join(CASE, cfg), "w").write(s)
        with open(os.path.join(CASE, f"log_{ad}.txt"), "w") as log:
            r = subprocess.run([SU2, "-t", str(n), cfg], cwd=CASE, stdout=log, stderr=subprocess.STDOUT)
        if r.returncode != 0 and "MARKER_SHROUD" in open(os.path.join(CASE, cfg)).read():
            # yedek: duran gövde duvarı ıraksatırsa gövde duvarını rotorla dönen duvar kabul et (uç kaybı biraz düşük çıkar)
            s = open(os.path.join(CASE, cfg)).read()
            s = "\n".join(l for l in s.splitlines() if not l.startswith("MARKER_SHROUD"))
            cfg2 = "yedek_" + cfg
            open(os.path.join(CASE, cfg2), "w").write(s)
            with open(os.path.join(CASE, f"log_{ad}_yedek.txt"), "w") as log:
                r = subprocess.run([SU2, "-t", str(n), cfg2], cwd=CASE, stdout=log, stderr=subprocess.STDOUT)
            print(f"kademe {ad}: MARKER_SHROUD ıraksadı -> gövde duvarı dönen kabul edildi (yedek)", flush=True)
        print(f"kademe {ad}: çıkış kodu {r.returncode}", flush=True)
        if r.returncode != 0 or iter_sinir:
            break


if __name__ == "__main__":
    a = sys.argv[1] if len(sys.argv) > 1 else "mesh"
    if a == "mesh":
        mesh(kaba=len(sys.argv) > 2)
    elif a == "run":
        run(sys.argv[2] if len(sys.argv) > 2 else None)
    elif a == "deneme":
        run(None, iter_sinir=int(sys.argv[2]) if len(sys.argv) > 2 else 20)
    elif a == "post":
        cc.post()
