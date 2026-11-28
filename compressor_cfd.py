"""Model jet kompresör çarkı — 3B tek sektör CFD (SU2, dönen çerçeve, Euler).

30° periyodik sektör = 1 ana kanat + 1 ara kanat. Akış hacmi: gövde iç yüzeyi (cidar ortası 1 mm
içeri kaydırılmış), çark göbeği, kanatsız difüzör r = 40 mm'ye kadar. Kanat ucu boşluğu dahil.
Euler (sürtünmesiz): kayma faktörü, basınç oranı ve debiyi meanline'a karşı doğrulamak için.
Adımlar:  py -X utf8 compressor_cfd.py mesh | run | post
"""
import math
import os
import subprocess
import sys

from cycle import cp_a, g_a, R, T0, P0
from meanline import kompresor, statik, coz_hiz

HERE = os.path.dirname(os.path.abspath(__file__))
SU2 = os.path.join(HERE, "tools", "su2", "bin", "SU2_CFD.exe")
STEP = os.path.join(HERE, "cad_v2", "step", "Kompresor_Carki.step")
# KOMP_N ortam değişkeni: devir (v3: 103470). Varsayılan v2 devri -> cfd/kompresor_euler
N_RPM = float(os.environ.get("KOMP_N", 101674))
CASE = os.path.join(HERE, "cfd", "kompresor_euler" if N_RPM == 101674 else f"kompresor_euler_{N_RPM:.0f}")
os.makedirs(CASE, exist_ok=True)

MJ2 = dict(m=0.2525, N=N_RPM, D2=0.066, D1t=0.0468, D1h=0.015, Z=24, b2=0.0055, eta_c=0.75,
           b_dif=0.0067, r_dif=0.046, L_mer=0.030)
OMEGA = 2 * math.pi * MJ2["N"] / 60
SEKTOR, A0 = 30.0, -7.5           # derece; sektör -7.5° .. +22.5° (ana kanat 0°, ara kanat 15°)
R_OUT = 40.0                      # mm, çıkış (difüzör içinde)

# gövde cidar orta çizgisi (build_turbojet.ps1, Govde) — iç yüzey = 1 mm akış tarafına
GOVDE_V4 = [(8, 26.5), (18, 24.9), (24, 25.1), (28, 26.0), (30.4, 27.8), (32.0, 30.0), (33.2, 32.4), (33.8, 35), (33.8, 48)]
# v5: kanat ucuna her yerde 0.4 mm boşluk (RANS 17c sonrası)
GOVDE = [(8, 26.5), (17.95, 24.8), (23.82, 24.99), (27.49, 25.82), (30.11, 27.3), (32.15, 29.61), (33.55, 32.14),
         (34.1, 33.31), (34.1, 48)]
if os.environ.get("GOVDE_SURUM") == "v4":
    GOVDE = GOVDE_V4


def ic_yuzey(pts, d=1.0):
    """Çoklu çizgiyi sağ normal yönünde d kadar kaydırır (akış tarafı)."""
    nrm = []
    for (x1, y1), (x2, y2) in zip(pts[:-1], pts[1:]):
        L = math.hypot(x2 - x1, y2 - y1)
        nrm.append(((y2 - y1) / L, -(x2 - x1) / L))
    out = []
    for i, (x, y) in enumerate(pts):
        if i == 0:
            nx, ny = nrm[0]
        elif i == len(pts) - 1:
            nx, ny = nrm[-1]
        else:
            ax, ay = nrm[i - 1]; bx, by = nrm[i]
            nx, ny = ax + bx, ay + by
            k = (ax * nx + ay * ny)
            nx, ny = nx / k, ny / k          # köşe (miter) düzeltmesi
        out.append((x + d * nx, y + d * ny))
    return out


def meridyen():
    s = ic_yuzey(GOVDE)
    # x = 10'dan başla, r = R_OUT'ta bitir
    (xa, ya), (xb, yb) = s[0], s[1]
    r10 = ya + (10 - xa) * (yb - ya) / (xb - xa)
    shroud = [(10.0, r10)] + [p for p in s[1:] if p[1] < R_OUT]
    shroud.append((s[-1][0], R_OUT))
    alt = [(10, 8), (17.8, 8), (18.5, 7), (44.5, 7), (44.5, 33.6), (41.5, 34.6), (41.5, R_OUT)]
    return alt + shroud[::-1], shroud


def cikis_basinci():
    """Meanline kanatsız difüzörde r = R_OUT'taki statik basınç (kayıpsız, rCθ sabit)."""
    c = kompresor(**MJ2)
    r2, r = MJ2["D2"] / 2, R_OUT / 1e3
    Ct = c["Ct2"] * r2 / r
    Cr = coz_hiz(MJ2["m"] / (2 * math.pi * r * MJ2["b_dif"]),
                 lambda q: statik(c["T02"], c["P02i"], math.hypot(q, Ct), cp_a, g_a)[2])
    T, p, rho = statik(c["T02"], c["P02i"], math.hypot(Cr, Ct), cp_a, g_a)
    return p, c


def mesh():
    import gmsh
    poly, shroud = meridyen()
    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    gmsh.option.setString("Geometry.OCCTargetUnit", "MM")
    gmsh.model.add("kompresor")
    occ = gmsh.model.occ
    pts = [occ.addPoint(x, r, 0) for x, r in poly]
    lines = [occ.addLine(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))]
    surf = occ.addPlaneSurface([occ.addCurveLoop(lines)])
    occ.rotate([(2, surf)], 0, 0, 0, 1, 0, 0, math.radians(A0))
    vol = [e for e in occ.revolve([(2, surf)], 0, 0, 0, 1, 0, 0, math.radians(SEKTOR)) if e[0] == 3]
    imp = occ.importShapes(STEP)
    occ.synchronize()
    imp_v = [e for e in imp if e[0] == 3]
    fl, _ = occ.cut(vol, imp_v)
    occ.synchronize()
    vols = [e for e in fl if e[0] == 3]
    print("akış hacmi sayısı:", len(vols))

    # yüzey sınıflandırma (yüzey üzerindeki orta noktadan)
    grp = {"inlet": [], "outlet": [], "per_a": [], "per_b": [], "wall": []}
    for dim, tag in gmsh.model.getBoundary(vols, oriented=False):
        lo, hi = gmsh.model.getParametrizationBounds(2, tag)
        x, y, z = gmsh.model.getValue(2, tag, [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2])
        r, phi = math.hypot(y, z), math.degrees(math.atan2(z, y))
        bb = gmsh.model.getBoundingBox(2, tag)
        if abs(bb[0] - 10) < 1e-3 and abs(bb[3] - 10) < 1e-3:
            grp["inlet"].append(tag)
        elif abs(r - R_OUT) < 0.05 and bb[0] > 34 and bb[3] < 42:
            grp["outlet"].append(tag)
        elif abs(phi - A0) < 0.01:
            grp["per_a"].append(tag)
        elif abs(phi - (A0 + SEKTOR)) < 0.01:
            grp["per_b"].append(tag)
        else:
            grp["wall"].append(tag)
    print({k: len(v) for k, v in grp.items()})
    a = math.radians(SEKTOR)
    T = [1, 0, 0, 0, 0, math.cos(a), -math.sin(a), 0, 0, math.sin(a), math.cos(a), 0, 0, 0, 0, 1]
    gmsh.model.mesh.setPeriodic(2, grp["per_b"], grp["per_a"], T)

    # boyut: kanat/göbek yakınında 0.22 mm, uzakta 0.7 mm; uç boşluğu için gövdede 0.25 mm
    f_d = gmsh.model.mesh.field.add("Distance")
    gmsh.model.mesh.field.setNumbers(f_d, "SurfacesList", grp["wall"])
    gmsh.model.mesh.field.setNumber(f_d, "Sampling", 60)
    f_t = gmsh.model.mesh.field.add("Threshold")
    gmsh.model.mesh.field.setNumber(f_t, "InField", f_d)
    gmsh.model.mesh.field.setNumber(f_t, "SizeMin", 0.22)
    gmsh.model.mesh.field.setNumber(f_t, "SizeMax", 0.7)
    gmsh.model.mesh.field.setNumber(f_t, "DistMin", 0.3)
    gmsh.model.mesh.field.setNumber(f_t, "DistMax", 3.0)
    gmsh.model.mesh.field.setAsBackgroundMesh(f_t)
    gmsh.option.setNumber("Mesh.MeshSizeExtendFromBoundary", 0)
    gmsh.option.setNumber("Mesh.MeshSizeFromPoints", 0)
    gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", 12)
    gmsh.option.setNumber("Mesh.Algorithm3D", 10)
    gmsh.option.setNumber("General.NumThreads", max(1, (os.cpu_count() or 2) - 1))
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


# Kademeli başlatma: (ad, çıkış basıncı oranı [hedefe göre], iterasyon, ek ayarlar)
# 1) devir 0 -> tam devir rampası, düşük arka basınç, 1. mertebe
# 2) arka basınç ara değer, 1. mertebe   3) hedef arka basınç, 2. mertebeye (MUSCL) rampa
KADEMELER = [
    ("s1", 0.40, 1500, "RESTART_SOL= NO\nRAMP_MOTION_FRAME= YES\nRAMP_MOTION_FRAME_COEFF= ( 0.0, 20.0, 1000.0 )\nMUSCL_FLOW= NO\n"),
] + [(f"s{k + 2}", o, 500, "RESTART_SOL= YES\nMUSCL_FLOW= NO\n")          # arka basınç ~0.25 bar adımlar
      for k, o in enumerate((0.50, 0.62, 0.74, 0.86, 1.00))] + [
    ("s7", 1.00, 2500, "RESTART_SOL= YES\nMUSCL_FLOW= YES\nRAMP_MUSCL= YES\nRAMP_MUSCL_COEFF= ( 0.0, 10.0, 800.0 )\n"),
    # s6 (2.07 bar) ıraksadı: debi düşüp stall bölgesine girdi. Tasarım debisi (0.2525 kg/s) ~1.60 bar'da:
    # oran > 10 ise mutlak basınç (Pa) olarak alınır
    ("s8", float(os.environ.get("KOMP_PS8", 1.60e5)), 2500,
     "RESTART_SOL= YES\nMUSCL_FLOW= YES\nRAMP_MUSCL= YES\nRAMP_MUSCL_COEFF= ( 0.0, 10.0, 800.0 )\n"),
]


def ayar():
    p_out, c = cikis_basinci()
    for ad, oran, it, ek in KADEMELER:
        _ayar_yaz(ad, oran if oran > 10 else (p_out * oran if oran < 1 else p_out), it, ek, c)
    print(f"SU2 ayar dosyaları yazıldı (hedef çıkış statik basıncı {p_out/1e5:.3f} bar)")


def _ayar_yaz(ad, p_out, it, ek, c):
    cfg = f"""% Model jet kompresor carki, 30 deg sektor, Euler, donen cerceve - compressor_cfd.py ({ad})
SOLVER= EULER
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
FLUID_MODEL= IDEAL_GAS
GAMMA_VALUE= {g_a}
GAS_CONSTANT= {R}
REF_LENGTH= 0.066
REF_AREA= 1.0
MARKER_EULER= ( wall )
MARKER_PERIODIC= ( per_a, per_b, 0.0, 0.0, 0.0, {SEKTOR}, 0.0, 0.0, 0.0, 0.0, 0.0 )
INLET_TYPE= TOTAL_CONDITIONS
MARKER_INLET= ( inlet, {T0}, {P0}, 1.0, 0.0, 0.0 )
MARKER_OUTLET= ( outlet, {p_out:.1f} )
MARKER_ANALYZE= ( inlet, outlet )
MARKER_ANALYZE_AVERAGE= MASSFLUX
NUM_METHOD_GRAD= WEIGHTED_LEAST_SQUARES
CFL_NUMBER= 1.0
CFL_ADAPT= YES
CFL_ADAPT_PARAM= ( 0.5, 1.1, 0.5, 8.0 )
ITER= {it}
LINEAR_SOLVER= FGMRES
LINEAR_SOLVER_PREC= ILU
LINEAR_SOLVER_ERROR= 1E-3
LINEAR_SOLVER_ITER= 15
CONV_NUM_METHOD_FLOW= ROE
SLOPE_LIMITER_FLOW= VENKATAKRISHNAN
VENKAT_LIMITER_COEFF= 0.05
TIME_DISCRE_FLOW= EULER_IMPLICIT
CONV_FIELD= RMS_DENSITY
CONV_RESIDUAL_MINVAL= -9
CONV_STARTITER= 50
MESH_FILENAME= kompresor.su2
MESH_FORMAT= SU2
SCREEN_OUTPUT= ( INNER_ITER, WALL_TIME, RMS_DENSITY, SURFACE_MASSFLOW )
SCREEN_WRT_FREQ_INNER= 50
HISTORY_OUTPUT= ( ITER, RMS_RES, FLOW_COEFF )
OUTPUT_FILES= ( RESTART, RESTART_ASCII, PARAVIEW )
OUTPUT_WRT_FREQ= 500
"""
    with open(os.path.join(CASE, f"kompresor_{ad}.cfg"), "w", encoding="ascii") as fh:
        fh.write(cfg)


def run(bas=None):
    n = max(1, (os.cpu_count() or 2) - 1)
    adlar = [k[0] for k in KADEMELER]
    if bas and "," in bas:
        adlar = bas.split(",")                    # açık liste, ör. s1,s2,s3,s4,s8
    elif bas:
        adlar = adlar[adlar.index(bas):]
    for ad in adlar:
        with open(os.path.join(CASE, f"su2_log_{ad}.txt"), "w", encoding="utf-8") as log:
            r = subprocess.run([SU2, "-t", str(n), f"kompresor_{ad}.cfg"], cwd=CASE, stdout=log, stderr=subprocess.STDOUT)
        print(f"kademe {ad}: çıkış kodu {r.returncode}", flush=True)
        if r.returncode != 0:
            break


# ---------------------------------------------------------------- son işlem
def su2_oku(yol):
    import numpy as np
    with open(yol) as fh:
        L = fh.read().splitlines()
    i, mark = 0, {}
    while i < len(L):
        s = L[i]
        if s.startswith("NELEM"):
            i += int(s.split("=")[1]) + 1; continue
        if s.startswith("NPOIN"):
            n = int(s.split("=")[1].split()[0])
            xyz = np.array([[float(v) for v in L[i + 1 + k].split()[:3]] for k in range(n)])
            i += n + 1; continue
        if s.startswith("MARKER_TAG"):
            tag = s.split("=")[1].strip()
            ne = int(L[i + 1].split("=")[1])
            faces = []
            for k in range(ne):
                v = list(map(int, L[i + 2 + k].split()))
                if v[0] == 5:
                    faces.append(v[1:4])
                elif v[0] == 9:
                    faces += [[v[1], v[2], v[3]], [v[1], v[3], v[4]]]
            mark[tag] = faces
            i += ne + 2; continue
        i += 1
    return xyz, mark


def post():
    import csv
    import numpy as np
    xyz, mark = su2_oku(os.path.join(CASE, "kompresor.su2"))
    with open(os.path.join(CASE, "restart.csv")) as fh:
        rd = csv.reader(fh)
        hdr = [h.strip().strip('"') for h in next(rd)]
        D = np.array([[float(v) for v in r] for r in rd])
    col = {h: k for k, h in enumerate(hdr)}
    rho = D[:, col["Density"]]
    V = np.stack([D[:, col["Momentum_x"]], D[:, col["Momentum_y"]], D[:, col["Momentum_z"]]], 1) / rho[:, None]
    p = (g_a - 1) * (D[:, col["Energy"]] - 0.5 * rho * (V ** 2).sum(1))

    def akı(tag, dis_yon):
        f = np.array(mark[tag])
        a, b, c = xyz[f[:, 0]], xyz[f[:, 1]], xyz[f[:, 2]]
        n = 0.5 * np.cross(b - a, c - a)
        cen = (a + b + c) / 3
        sgn = np.sign((n * dis_yon(cen)).sum(1))
        n = n * sgn[:, None]
        r_, V_, p_ = rho[f].mean(1), V[f].mean(1), p[f].mean(1)
        m = r_ * (V_ * n).sum(1)
        T = p_ / (r_ * R)
        V2 = (V_ ** 2).sum(1)
        T0_ = T + V2 / (2 * cp_a)
        P0_ = p_ * (T0_ / T) ** (g_a / (g_a - 1))
        phi = np.arctan2(cen[:, 2], cen[:, 1])
        Vt = -V_[:, 1] * np.sin(phi) + V_[:, 2] * np.cos(phi)
        rr = np.hypot(cen[:, 1], cen[:, 2])
        M = m.sum()
        return dict(m=M, T0=(m * T0_).sum() / M, P0=(m * P0_).sum() / M, rVt=(m * rr * Vt).sum() / M,
                    p=(p_ * np.linalg.norm(n, axis=1)).sum() / np.linalg.norm(n, axis=1).sum())

    gir = akı("inlet", lambda c: np.tile([-1.0, 0, 0], (len(c), 1)))
    cik = akı("outlet", lambda c: np.stack([np.zeros(len(c)), c[:, 1], c[:, 2]], 1))
    n_sek = 360 / SEKTOR
    PR = cik["P0"] / gir["P0"]
    tau = cik["T0"] / gir["T0"]
    eta = (PR ** ((g_a - 1) / g_a) - 1) / (tau - 1)
    r2, U2 = MJ2["D2"] / 2, OMEGA * MJ2["D2"] / 2
    sigma = (cik["rVt"] - gir["rVt"]) / (r2 * U2)
    w = cp_a * (cik["T0"] - gir["T0"])
    _, c = cikis_basinci()
    sat = []
    def yaz(a, b, d=""):
        sat.append(f"  {a:<42}{b:>18}  {d}"); print(sat[-1])
    yaz("", "CFD (Euler)", "meanline")
    yaz("Debi (12 sektör)", f"{-gir['m']*n_sek:.4f} / {cik['m']*n_sek:.4f}", f"{MJ2['m']} kg/s (giriş / çıkış)")
    yaz("Giriş girdabı r·Cθ (≈0 olmalı)", f"{gir['rVt']:.3f}", "m²/s")
    yaz("Kayma faktörü σ = ΔrCθ/(r2·U2)", f"{sigma:.3f}", f"{c['sigma']:.3f} (Stanitz, 24 kanat)")
    yaz("Özgül iş cp·ΔT0", f"{w/1e3:.1f}", f"{c['w']/1e3:.1f} kJ/kg (μ=1.04 dahil)")
    yaz("Toplam basınç oranı (r=40 mm)", f"{PR:.3f}", f"{c['PR']:.3f} (η_c=0.75 ile)")
    yaz("İzentropik verim (Euler: yalnız sayısal kayıp)", f"{eta:.3f}", "")
    yaz("Çıkış statik basıncı", f"{cik['p']/1e5:.3f} bar", "sınır koşulu")
    with open(os.path.join(CASE, "kompresor_sonuc.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(sat) + "\n")


if __name__ == "__main__":
    adim = sys.argv[1] if len(sys.argv) > 1 else "mesh"
    if adim == "run":
        run(sys.argv[2] if len(sys.argv) > 2 else None)
    else:
        {"mesh": mesh, "post": post, "ayar": ayar}[adim]()
