"""2B türbin kanat kafesi CFD'si (SU2, RANS k-ω SST) — model jet v2 türbininin orta kesiti.

Adımlar:  py -X utf8 cascade.py mesh   -> geometri + periyodik ağ (gmsh) + SU2 ayar dosyası
          py -X utf8 cascade.py run    -> SU2_CFD çözümü
          py -X utf8 cascade.py post   -> çıkış açısı, kayıp, debi; meanline ile karşılaştırma + Mach haritası
Rotor bağıl çerçevede çözülür: girişte bağıl toplam koşullar ve bağıl akış açısı, çıkışta statik basınç.
Kesit, build_turbojet.ps1'deki orta kesitle aynıdır (Blade-Pts ile aynı formül).
"""
import math
import os
import subprocess
import sys

from cycle import analiz, cp_g, g_g, R
from meanline import kompresor, turbin

HERE = os.path.dirname(os.path.abspath(__file__))
CASE = os.path.join(HERE, "cfd", "turbin_kafes")
SU2 = os.path.join(HERE, "tools", "su2", "bin", "SU2_CFD.exe")
os.makedirs(CASE, exist_ok=True)

# ---------------------------------------------------------------- tasarım noktası (meanline, CAD v2)
MJ2 = dict(m=0.2525, N=101674, D2=0.066, D1t=0.0468, D1h=0.015, Z=24, b2=0.0055, eta_c=0.75,
           b_dif=0.0067, r_dif=0.046, L_mer=0.030)
Z_ROTOR, CX, T_MAX = 40, 0.0076, 0.0010
# KAFES_KESIT = gobek | orta | uc  -> v3 çalışma noktası (103 470 rpm, σ_CFD 0.886), CAD v3 kesit açıları
# (build_turbojet.ps1 Loft-Blade: gövde kesiti y=19.0, orta 25.6, uç 31.9; akış hesabı göbek için r=19.3)
KESITLER = {"gobek": (0.0193, 60.3, -49.7), "orta": (0.0256, 37.3, -57.7), "uc": (0.0319, 2.2, -63.6)}
# v4: sabit girdap (Cθ2 açıklık boyunca sabit, n = 0) - göbek reaksiyonu ~0; uçta sapma payı 3°
KESITLER_V4 = {"gobek": (0.0193, 46.1, -51.7), "orta": (0.0256, 37.3, -57.7), "uc": (0.0319, 21.0, -61.9)}
# v5: v4 CFD sapmalarıyla düzeltilmiş çıkış açıları (göbek 2.5°, uç 5.9°)
KESITLER_V5 = {"gobek": (0.0193, 46.1, -47.7), "orta": (0.0256, 37.3, -57.7), "uc": (0.0319, 21.0, -64.9)}
KESIT = os.environ.get("KAFES_KESIT")
SURUM = os.environ.get("KAFES_SURUM", "v3")
GIRDAP_N = -1.0 if SURUM == "v3" else 0.0          # Cθ2 ∝ r^n  (-1 serbest girdap, 0 sabit girdap)
if KESIT:
    MJ2 = dict(MJ2, N=103470, sigma=0.886)
    R_M, A_IN, A_OUT = {"v3": KESITLER, "v4": KESITLER_V4, "v5": KESITLER_V5}[SURUM][KESIT]
    CASE = os.path.join(HERE, "cfd", f"turbin_kafes_{SURUM}_{KESIT}")
else:                                             # eski çalıştırmalar (v2, orta kesit, 101 674 rpm)
    R_M, A_IN = 0.0256, 37.3
    A_OUT = float(os.environ.get("KAFES_A_OUT", -57.7))  # v1 -55.3 -> CFD sapması 5.4° -> v2 -57.7
    CASE = os.path.join(HERE, "cfd", os.environ.get("KAFES_DIR", "turbin_kafes_v2"))
NGV = os.environ.get("KAFES_NGV")                 # gobek | orta | uc -> NGV (stator) kafesi, v5 çalışma noktası
NGV_R = {"gobek": 0.0195, "orta": 0.02525, "uc": 0.0310}
NGV_A_OUT = float(os.environ.get("NGV_A_OUT", 66.3))
NGV_Z = int(os.environ.get("NGV_Z", 23))
NGV_CX = float(os.environ.get("NGV_CX", 0.0052))
if NGV:
    Z_ROTOR, CX, T_MAX = NGV_Z, NGV_CX, 0.0008
    R_M, A_IN, A_OUT = NGV_R[NGV], 0.0, NGV_A_OUT
    KESIT = f"NGV_{NGV}"
    CASE = os.path.join(HERE, "cfd", f"ngv_kafes_{NGV}_a{NGV_A_OUT:.1f}_z{NGV_Z}_c{NGV_CX*1e3:.1f}")
os.makedirs(CASE, exist_ok=True)


def tasarim_ngv():
    """NGV kesiti: giriş T0 1000 K, P03 (η_c 0.73 çevrimi), eksenel giriş; çıkış statik basıncı sabit lüle açısı
    (α 64.3°) radyal dengesiyle: Cθ ∝ r^(-sin²α), ρ sabit."""
    from meanline import turbin
    cyc = analiz(PR_c=2.49, TIT=1000.0, eta_c=0.73, eta_t=0.80, m_air=0.2525, dp_b=0.05)
    mg = 0.2525 * (1 + cyc["f"])
    P03 = cyc["P2"] * 0.95
    import io as _io, contextlib as _cl
    with _cl.redirect_stdout(_io.StringIO()):
        t = turbin(mg, 103470, 0.0193, 0.0319, cyc["w_t"], 1000.0, P03, 40, 0.0076)
    a = math.radians(64.3)
    rm = t["r_m"]; rho2 = t["rho2"]
    ct_m = t["v2"]
    n = -math.sin(a) ** 2
    ct = lambda r: ct_m * (r / rm) ** n
    # dp/dr = ρ Cθ²/r  -> p(r) = p_m + ρ ct_m² /(2n) ((r/rm)^(2n) - 1)
    p2 = t["P2"] + rho2 * ct_m ** 2 / (2 * n) * ((R_M / rm) ** (2 * n) - 1)
    Ca = ct(R_M) / math.tan(a)
    s = 2 * math.pi * R_M / Z_ROTOR
    # giriş: annulus 19.5–31.0 mm, eksenel
    A_in = math.pi * (0.031 ** 2 - 0.0195 ** 2)
    rho_in = P03 / (R * 1000.0)
    V_in = mg / (rho_in * A_in)
    T_in = 1000.0 - V_in ** 2 / (2 * cp_g)
    P_in = P03 * (T_in / 1000.0) ** (g_g / (g_g - 1))
    return dict(M_rel2=V_in / math.sqrt(g_g * R * T_in), beta2=0.0, P2=P_in, T2=T_in, T0r=1000.0, P0r=P03, P3=p2,
                s=s, beta3=-64.3, m_pasaj=rho2 * Ca * s, reaksiyon=float("nan"))


def tasarim():
    if NGV:
        return tasarim_ngv()
    """Serbest girdap: R_M yarıçapındaki rotor giriş/çıkış durumu (mutlak toplam koşullar açıklık boyunca sabit)."""
    c = kompresor(**MJ2)
    cyc = analiz(PR_c=c["PR"], TIT=1000.0, eta_c=0.75, eta_t=0.80, m_air=MJ2["m"], N_rpm=MJ2["N"],
                 sigma=c["sigma"], mu=1.04, dp_b=0.05)
    t = turbin(MJ2["m"] * (1 + cyc["f"]), MJ2["N"], 0.0193, 0.0319, cyc["w_t"], 1000.0,
               cyc["P2"] * 0.95, Z_ROTOR, CX)
    om = 2 * math.pi * MJ2["N"] / 60
    U = om * R_M
    k = (R_M / t["r_m"]) ** GIRDAP_N
    v2, v3, Ca = t["v2"] * k, t["v3"] * k, t["Ca"]
    C2 = math.hypot(Ca, v2)
    T2 = 1000.0 - C2 ** 2 / (2 * cp_g)
    T2s = 1000.0 - (1000.0 - T2) / 0.95
    P2 = t["P03"] * (T2s / 1000.0) ** (g_g / (g_g - 1))
    W2 = math.hypot(Ca, v2 - U)
    beta2 = math.degrees(math.atan((v2 - U) / Ca))
    T0r = T2 + W2 ** 2 / (2 * cp_g)
    P0r = P2 * (T0r / T2) ** (g_g / (g_g - 1))
    T3 = t["T03c"] - t["C3"] ** 2 / (2 * cp_g)
    P3 = cyc["P4"] * (T3 / t["T03c"]) ** (g_g / (g_g - 1))
    beta3 = math.degrees(math.atan((U - v3) / Ca))
    s = 2 * math.pi * R_M / Z_ROTOR
    rho2 = P2 / (R * T2)
    return dict(T2=T2, P2=P2, M_rel2=W2 / math.sqrt(g_g * R * T2), beta2=beta2, T0r=T0r, P0r=P0r, P3=P3,
                beta3=beta3, s=s, Ca=Ca, rho2=rho2, m_pasaj=rho2 * Ca * s,
                reaksiyon=1 - (v2 + v3) / (2 * U))


# ---------------------------------------------------------------- kesit geometrisi (sw_lib.ps1 Blade-Pts ile aynı)
def kanat(x0, cx, a_in, a_out, t_max, n=60):
    sub = 20
    nt = n * sub
    zs = [0.0]
    for k in range(1, nt + 1):
        u = (k - 0.5) / nt
        th = math.radians(a_in + (a_out - a_in) * u)
        zs.append(zs[-1] + math.tan(th) * cx / nt)
    zm = sum(zs) / len(zs)
    up, lo, cam, th_l, t_l = [], [], [], [], []
    for i in range(n + 1):
        u = i / n
        th = math.radians(a_in + (a_out - a_in) * u)
        x, z = x0 + u * cx, zs[i * sub] - zm
        w = u ** 0.75
        t = 0.15 * t_max + 0.85 * t_max * 4 * w * (1 - w)
        up.append((x - t / 2 * math.sin(th), z + t / 2 * math.cos(th)))
        lo.append((x + t / 2 * math.sin(th), z - t / 2 * math.cos(th)))
        cam.append((x, z)); th_l.append(th); t_l.append(t)
    return up, lo, cam, th_l, t_l


def periyodik_cizgi(cam, th_l, L_in, L_out, dy):
    """Kamburluk çizgisini dy kadar kaydırıp giriş/çıkış metal açısı boyunca uzatır."""
    (xl, yl), (xt, yt) = cam[0], cam[-1]
    p_in = (xl - L_in, yl - L_in * math.tan(th_l[0]) + dy)
    p_out = (xt + L_out, yt + L_out * math.tan(th_l[-1]) + dy)
    orta = [(x, y + dy) for x, y in cam[::6]]
    if orta[-1][0] != cam[-1][0]:
        orta.append((cam[-1][0], cam[-1][1] + dy))
    return [p_in] + orta + [p_out]


def mesh():
    import gmsh
    d = tasarim()
    s = d["s"]
    up, lo, cam, th_l, t_l = kanat(0.0, CX, A_IN, A_OUT, T_MAX)
    L_in, L_out = 1.5 * CX, 2.0 * CX
    per_lo = periyodik_cizgi(cam, th_l, L_in, L_out, -s / 2)

    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    gmsh.model.add("kafes")
    geo = gmsh.model.geo
    P = lambda x, y: geo.addPoint(x, y, 0.0)

    # kanat: yuvarlatılmış hücum/firar kenarı
    pu = [P(*q) for q in up]
    pl = [P(*q) for q in lo]
    c0, cn = cam[0], cam[-1]
    pc0, pcn = P(*c0), P(*cn)
    r0, rn = t_l[0] / 2, t_l[-1] / 2
    ple = P(c0[0] - r0 * math.cos(th_l[0]), c0[1] - r0 * math.sin(th_l[0]))
    pte = P(cn[0] + rn * math.cos(th_l[-1]), cn[1] + rn * math.sin(th_l[-1]))
    k_ust = geo.addSpline(pu)
    k_te1 = geo.addCircleArc(pu[-1], pcn, pte)
    k_te2 = geo.addCircleArc(pte, pcn, pl[-1])
    k_alt = geo.addSpline(pl[::-1])
    k_le1 = geo.addCircleArc(pl[0], pc0, ple)
    k_le2 = geo.addCircleArc(ple, pc0, pu[0])
    kanat_k = [k_ust, k_te1, k_te2, k_alt, k_le1, k_le2]
    loop_kanat = geo.addCurveLoop(kanat_k)

    def cizgi(pts):
        t = [P(*q) for q in pts]
        return t, [geo.addLine(t[0], t[1]), geo.addSpline(t[1:-1]), geo.addLine(t[-2], t[-1])]

    tlo, klo = cizgi(per_lo)
    tup, kup = cizgi([(x, y + s) for x, y in per_lo])
    k_in = geo.addLine(tlo[0], tup[0])
    k_out = geo.addLine(tlo[-1], tup[-1])
    loop_dis = geo.addCurveLoop([klo[0], klo[1], klo[2], k_out, -kup[2], -kup[1], -kup[0], -k_in])
    yuzey = geo.addPlaneSurface([loop_dis, loop_kanat])
    geo.synchronize()

    gmsh.model.mesh.setPeriodic(1, kup, klo, [1, 0, 0, 0, 0, 1, 0, s, 0, 0, 1, 0, 0, 0, 0, 1])

    # boyut alanları: kanat yakınında ince, uzakta kaba; iz bölgesi için ek inceltme
    f_d = gmsh.model.mesh.field.add("Distance")
    gmsh.model.mesh.field.setNumbers(f_d, "CurvesList", kanat_k)
    gmsh.model.mesh.field.setNumber(f_d, "Sampling", 400)
    f_t = gmsh.model.mesh.field.add("Threshold")
    gmsh.model.mesh.field.setNumber(f_t, "InField", f_d)
    gmsh.model.mesh.field.setNumber(f_t, "SizeMin", 4e-5)
    gmsh.model.mesh.field.setNumber(f_t, "SizeMax", 1.6e-4)
    gmsh.model.mesh.field.setNumber(f_t, "DistMin", 2e-4)
    gmsh.model.mesh.field.setNumber(f_t, "DistMax", 2e-3)
    gmsh.model.mesh.field.setAsBackgroundMesh(f_t)
    gmsh.option.setNumber("Mesh.MeshSizeExtendFromBoundary", 0)
    gmsh.option.setNumber("Mesh.MeshSizeFromPoints", 0)

    f_bl = gmsh.model.mesh.field.add("BoundaryLayer")
    gmsh.model.mesh.field.setNumbers(f_bl, "CurvesList", kanat_k)
    gmsh.model.mesh.field.setNumber(f_bl, "Size", 4e-6)        # y+ ~ 1 (meanline: 4.3 µm)
    gmsh.model.mesh.field.setNumber(f_bl, "Ratio", 1.2)
    gmsh.model.mesh.field.setNumber(f_bl, "Thickness", 2.0e-4)
    gmsh.model.mesh.field.setNumber(f_bl, "Quads", 1)
    gmsh.model.mesh.field.setAsBoundaryLayer(f_bl)

    gmsh.model.addPhysicalGroup(1, [k_in], name="inlet")
    gmsh.model.addPhysicalGroup(1, [k_out], name="outlet")
    gmsh.model.addPhysicalGroup(1, klo, name="per_lo")
    gmsh.model.addPhysicalGroup(1, kup, name="per_up")
    gmsh.model.addPhysicalGroup(1, kanat_k, name="blade")
    gmsh.model.addPhysicalGroup(2, [yuzey], name="fluid")
    gmsh.model.mesh.generate(2)
    gmsh.write(os.path.join(CASE, "cascade.su2"))
    _, elem, _ = gmsh.model.mesh.getElements(2)
    n_el = sum(len(e) for e in elem)
    gmsh.finalize()
    print(f"ağ yazıldı: {n_el} hücre, hatve {s*1e3:.3f} mm")
    ayar(d)


def ayar(d):
    b = math.radians(d["beta2"])
    cfg = f"""% Model jet turbini orta kesit kafesi - cascade.py tarafindan uretildi
SOLVER= RANS
KIND_TURB_MODEL= SST
MATH_PROBLEM= DIRECT
RESTART_SOL= NO
REF_DIMENSIONALIZATION= DIMENSIONAL
INIT_OPTION= TD_CONDITIONS
FREESTREAM_OPTION= TEMPERATURE_FS
MACH_NUMBER= {d['M_rel2']:.4f}
AOA= {d['beta2']:.3f}
FREESTREAM_PRESSURE= {d['P2']:.1f}
FREESTREAM_TEMPERATURE= {d['T2']:.2f}
FREESTREAM_TURBULENCEINTENSITY= 0.05
FREESTREAM_TURB2LAMVISCRATIO= 10.0
REF_LENGTH= {CX}
REF_AREA= {CX}
FLUID_MODEL= IDEAL_GAS
GAMMA_VALUE= {g_g}
GAS_CONSTANT= {R}
VISCOSITY_MODEL= SUTHERLAND
MU_REF= 1.716E-5
MU_T_REF= 273.15
SUTHERLAND_CONSTANT= 110.4
CONDUCTIVITY_MODEL= CONSTANT_PRANDTL
PRANDTL_LAM= 0.72
PRANDTL_TURB= 0.90
MARKER_HEATFLUX= ( blade, 0.0 )
MARKER_PERIODIC= ( per_lo, per_up, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, {d['s']:.8f}, 0.0 )
INLET_TYPE= TOTAL_CONDITIONS
MARKER_INLET= ( inlet, {d['T0r']:.2f}, {d['P0r']:.1f}, {math.cos(b):.6f}, {math.sin(b):.6f}, 0.0 )
MARKER_OUTLET= ( outlet, {d['P3']:.1f} )
MARKER_PLOTTING= ( blade )
MARKER_MONITORING= ( blade )
MARKER_ANALYZE= ( inlet, outlet )
MARKER_ANALYZE_AVERAGE= MASSFLUX
NUM_METHOD_GRAD= WEIGHTED_LEAST_SQUARES
CFL_NUMBER= 2.0
CFL_ADAPT= YES
CFL_ADAPT_PARAM= ( 0.5, 1.2, 1.0, 50.0 )
ITER= 3000
LINEAR_SOLVER= FGMRES
LINEAR_SOLVER_PREC= ILU
LINEAR_SOLVER_ERROR= 1E-3
LINEAR_SOLVER_ITER= 20
CONV_NUM_METHOD_FLOW= ROE
MUSCL_FLOW= YES
SLOPE_LIMITER_FLOW= VENKATAKRISHNAN
VENKAT_LIMITER_COEFF= 0.05
TIME_DISCRE_FLOW= EULER_IMPLICIT
CONV_NUM_METHOD_TURB= SCALAR_UPWIND
MUSCL_TURB= NO
TIME_DISCRE_TURB= EULER_IMPLICIT
CONV_FIELD= RMS_DENSITY
CONV_RESIDUAL_MINVAL= -9
CONV_STARTITER= 50
MESH_FILENAME= cascade.su2
MESH_FORMAT= SU2
SCREEN_OUTPUT= ( INNER_ITER, WALL_TIME, RMS_DENSITY, RMS_TKE, SURFACE_MASSFLOW )
SCREEN_WRT_FREQ_INNER= 100
HISTORY_OUTPUT= ( ITER, RMS_RES, FLOW_COEFF )
OUTPUT_FILES= ( RESTART_ASCII, PARAVIEW, SURFACE_CSV )
VOLUME_OUTPUT= ( COORDINATES, SOLUTION, PRIMITIVE )
OUTPUT_WRT_FREQ= 1000
"""
    with open(os.path.join(CASE, "kafes.cfg"), "w", encoding="ascii") as fh:
        fh.write(cfg)
    print("SU2 ayar dosyası yazıldı: kafes.cfg")


def run():
    n = max(1, (os.cpu_count() or 2) - 1)
    with open(os.path.join(CASE, "su2_log.txt"), "w", encoding="utf-8") as log:
        r = subprocess.run([SU2, "-t", str(n), "kafes.cfg"], cwd=CASE, stdout=log, stderr=subprocess.STDOUT)
    print("SU2 bitti, çıkış kodu", r.returncode)


# ---------------------------------------------------------------- son işlem
def su2_ag(yol):
    """SU2 ağından üçgenler (dörtgenler ikiye bölünür)."""
    tri = []
    with open(yol) as fh:
        lines = fh.read().splitlines()
    i = 0
    while i < len(lines):
        if lines[i].startswith("NELEM"):
            n = int(lines[i].split("=")[1]); i += 1
            for k in range(n):
                v = lines[i + k].split()
                t, nd = int(v[0]), list(map(int, v[1:]))
                if t == 5:
                    tri.append(nd[:3])
                elif t == 9:
                    tri.append([nd[0], nd[1], nd[2]]); tri.append([nd[0], nd[2], nd[3]])
            break
        i += 1
    return tri


def post():
    import csv
    import numpy as np
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.tri as mtri

    d = tasarim()
    s = d["s"]
    with open(os.path.join(CASE, "restart.csv")) as fh:
        rd = csv.reader(fh)
        hdr = [h.strip().strip('"') for h in next(rd)]
        data = np.array([[float(v) for v in r] for r in rd])
    col = {h: k for k, h in enumerate(hdr)}
    x, y = data[:, col["x"]], data[:, col["y"]]
    rho = data[:, col["Density"]]
    u, v = data[:, col["Momentum_x"]] / rho, data[:, col["Momentum_y"]] / rho
    # restart dosyası korunumlu değişkenleri içerir: p = (γ-1)·ρ·(E - V²/2)  (k ihmal, E'nin ~%0.03'ü)
    V2 = u ** 2 + v ** 2
    p = (g_g - 1) * (data[:, col["Energy"]] - 0.5 * rho * V2)
    T = p / (rho * R)
    M = np.sqrt(V2 / (g_g * R * T))
    P0 = p * (1 + (g_g - 1) / 2 * M ** 2) ** (g_g / (g_g - 1))

    tri = mtri.Triangulation(x, y, np.array(su2_ag(os.path.join(CASE, "cascade.su2"))))
    up, lo, cam, th_l, t_l = kanat(0.0, CX, A_IN, A_OUT, T_MAX)
    per_lo = periyodik_cizgi(cam, th_l, 1.5 * CX, 2.0 * CX, -s / 2)
    px, py = zip(*per_lo)

    def duzlem(xm, n=400):
        y0 = float(np.interp(xm, px, py))
        ys = y0 + (np.arange(n) + 0.5) / n * s
        xs = np.full(n, xm)
        f = lambda a: mtri.LinearTriInterpolator(tri, a)(xs, ys)
        rr, uu, vv, pp, p0 = f(rho), f(u), f(v), f(p), f(P0)
        m = rr * uu
        return dict(m=float(m.sum() / n * s), beta=math.degrees(math.atan2(float((m * vv).sum()), float((m * uu).sum()))),
                    P0=float((m * p0).sum() / m.sum()), p=float(pp.mean()))

    gir = duzlem(-0.5 * CX)
    cik = duzlem(1.5 * CX)
    Y = (gir["P0"] - cik["P0"]) / (cik["P0"] - cik["p"])

    sat = []
    def yaz(a, b, c=""):
        sat.append(f"  {a:<42}{b:>22}  {c}"); print(sat[-1])
    yaz("", "CFD (SU2 RANS)", "meanline / tasarım")
    yaz("Giriş bağıl akış açısı β2", f"{gir['beta']:.1f}°", f"{d['beta2']:.1f}° (sınır koşulu)")
    yaz(f"Hücum açısı (metal {A_IN:.1f}°'ye göre)", f"{d['beta2'] - A_IN:+.1f}°", "")
    yaz("Meanline reaksiyonu (bu yarıçapta)", f"{d['reaksiyon']:.3f}", "")
    yaz("Çıkış bağıl akış açısı β3 (0.5 cx sonra)", f"{cik['beta']:.1f}°", f"{-d['beta3']:.1f}°")
    yaz(f"Sapma (metal {A_OUT:.1f}° ile fark)", f"{cik['beta'] - A_OUT:+.1f}°", "")
    yaz("Pasaj debisi (birim yükseklik)", f"{cik['m']:.2f} kg/(s·m)", f"{d['m_pasaj']:.2f}")
    yaz("Toplam basınç kayıp katsayısı Y", f"{Y:.3f}", "tipik 0.05–0.15")
    yaz("Çıkış statik basıncı", f"{cik['p']/1e5:.3f} bar", f"{d['P3']/1e5:.3f} (sınır koşulu)")
    yaz("Maks. Mach", f"{M.max():.2f}", "")
    with open(os.path.join(CASE, "kafes_sonuc.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(sat) + "\n")

    fig, ax = plt.subplots(figsize=(9, 6.5))
    lev = np.linspace(0, max(1.2, M.max()), 41)
    for k in (-1, 0, 1):
        tk = mtri.Triangulation(x * 1e3, (y + k * s) * 1e3, tri.triangles)
        cs = ax.tricontourf(tk, M, levels=lev, cmap="turbo")
        ax.fill([q[0] * 1e3 for q in up + lo[::-1]], [(q[1] + k * s) * 1e3 for q in up + lo[::-1]],
                color="0.35", zorder=3)
    for xm in (-0.5 * CX, 1.5 * CX):
        ax.axvline(xm * 1e3, color="w", lw=0.8, ls="--")
    ax.set_aspect("equal")
    ax.set_xlabel("eksenel x (mm)"); ax.set_ylabel("çevresel y (mm)")
    ax.set_title(f"Model jet türbini, {KESIT or 'orta'} kesit (r = {R_M*1e3:.1f} mm), bağıl Mach  —  "
                 f"β3 = {cik['beta']:.1f}°, Y = {Y:.3f}")
    fig.colorbar(cs, ax=ax, label="bağıl Mach", shrink=0.8)
    fig.tight_layout()
    fig.savefig(os.path.join(CASE, "kafes_mach.png"), dpi=140)
    print("görsel:", os.path.relpath(os.path.join(CASE, "kafes_mach.png"), HERE))

    # yakınsama grafiği
    hist = os.path.join(CASE, "history.csv")
    if os.path.exists(hist):
        with open(hist) as fh:
            rd = csv.reader(fh)
            h = [q.strip().strip('"') for q in next(rd)]
            hd = np.array([[float(v) for v in r] for r in rd])
        fig, ax = plt.subplots(figsize=(7, 3.5))
        for nm in ("rms[Rho]", "rms[k]"):
            if nm in h:
                ax.plot(hd[:, h.index("Inner_Iter")], hd[:, h.index(nm)], label=nm)
        ax.set_xlabel("iterasyon"); ax.set_ylabel("log10 artık"); ax.legend(); ax.grid(alpha=0.3)
        fig.tight_layout(); fig.savefig(os.path.join(CASE, "kafes_yakinsama.png"), dpi=120)


if __name__ == "__main__":
    adim = sys.argv[1] if len(sys.argv) > 1 else "mesh"
    {"mesh": mesh, "run": run, "post": post}[adim]()
