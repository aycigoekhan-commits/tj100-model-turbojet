"""Model jet v3 kanatlı difüzörü — 2B RANS (SU2, k-ω SST), tek kanat aralığı (360/17°), dönme periyodik.

Difüzör sabit genişlikli (6.7 mm) radyal kanal olduğundan düzlemsel 2B model (r-θ düzlemi) kullanılır;
yan duvar (endwall) sınır tabakaları yoktur. Giriş: r = 34 mm (kanatsız boşluk), toplam koşullar ve
noktaya göre değişen akış yönü (SU2 inlet profile dosyası). Çıkış: r = 52 mm statik basınç.
Adımlar:  py -X utf8 diffuser_cfd.py mesh | run | post   (çıkış basıncı: DIF_PCIK ortam değişkeni, Pa)
"""
import csv
import math
import os
import subprocess
import sys

from cycle import cp_a, g_a, R
from meanline import kompresor, statik, coz_hiz, ses

HERE = os.path.dirname(os.path.abspath(__file__))
SU2 = os.path.join(HERE, "tools", "su2", "bin", "SU2_CFD.exe")

# varsayılan: CAD v3 (17 kanat, 55°). Varyant: DIF_ZV, DIF_A4 ortam değişkenleri -> ayrı klasör
ZV = int(os.environ.get("DIF_ZV", 17))
A4 = float(os.environ.get("DIF_A4", 55.0))
R3, R4, A3, TMAX = 0.0355, 0.045, 72.7, 0.0010
CASE = os.path.join(HERE, "cfd", "difuzor_2b" if (ZV, A4) == (17, 55.0) else f"difuzor_2b_z{ZV}_a{A4:.0f}")
os.makedirs(CASE, exist_ok=True)
R_IN, R_OUT, B = 0.034, 0.052, 0.0067
MJ3 = dict(m=0.2525, N=103470, D2=0.066, D1t=0.0468, D1h=0.015, Z=24, b2=0.0055, eta_c=0.75,
           b_dif=0.0067, r_dif=0.046, L_mer=0.030, sigma=0.886)
P_CIK = float(os.environ.get("DIF_PCIK", 2.45e5))
PITCH = 2 * math.pi / ZV


def giris():
    """Meanline v3: r = R_IN'deki toplam koşullar ve akış açısı (kanatsız boşluk, rCθ sabit)."""
    c = kompresor(**MJ3)
    Ct = c["Ct2"] * (MJ3["D2"] / 2) / R_IN
    Cr = coz_hiz(MJ3["m"] / (2 * math.pi * R_IN * B),
                 lambda q: statik(c["T02"], c["P02i"], math.hypot(q, Ct), cp_a, g_a)[2])
    T, p, rho = statik(c["T02"], c["P02i"], math.hypot(Cr, Ct), cp_a, g_a)
    return dict(T0=c["T02"], P0=c["P02i"], alfa=math.degrees(math.atan2(Ct, Cr)), p=p, T=T,
                M=math.hypot(Cr, Ct) / ses(T, g_a), C=math.hypot(Cr, Ct), m2d=MJ3["m"] / ZV / B, c=c)


def kamber(r_a, r_b, a_a, a_b, th0=0.0, n=400):
    """dθ/dr = tan(α)/r, α doğrusal (radyalden). (r, θ, α) listesi."""
    out = [(r_a, th0, a_a)]
    th = th0
    for k in range(1, n + 1):
        u0, u1 = (k - 1) / n, k / n
        um = 0.5 * (u0 + u1)
        r = r_a + (r_b - r_a) * um
        a = math.radians(a_a + (a_b - a_a) * um)
        th += math.tan(a) / r * (r_b - r_a) / n
        out.append((r_a + (r_b - r_a) * u1, th, a_a + (a_b - a_a) * u1))
    return out


def kanat(n=40):
    cam = kamber(R3, R4, A3, A4)
    step = len(cam) // n
    up, lo, cl = [], [], []
    for i in range(n + 1):
        r, th, a = cam[min(i * step, len(cam) - 1)]
        u = (r - R3) / (R4 - R3)
        w = u ** 0.75
        t = 0.3 * TMAX + 0.7 * TMAX * 4 * w * (1 - w)
        er, et = (math.cos(th), math.sin(th)), (-math.sin(th), math.cos(th))
        ar = math.radians(a)
        tx, ty = math.cos(ar) * er[0] + math.sin(ar) * et[0], math.cos(ar) * er[1] + math.sin(ar) * et[1]
        nx, ny = -ty, tx
        x, y = r * er[0], r * er[1]
        up.append((x + t / 2 * nx, y + t / 2 * ny)); lo.append((x - t / 2 * nx, y - t / 2 * ny))
        cl.append((x, y, tx, ty, t))
    return up, lo, cl


def periyodik_alt():
    """Kamburluk çizgisi yarım hatve geri döndürülür, girişe/çıkışa uç açılarla uzatılır."""
    ic = kamber(R3, R_IN, A3, A3, n=40)                  # içe doğru (θ azalır)
    orta = kamber(R3, R4, A3, A4, n=40)
    dis = kamber(R4, R_OUT, A4, A4, th0=orta[-1][1], n=60)
    pts = [(r, th) for r, th, _ in ic[::-1]] + [(r, th) for r, th, _ in orta[1:]] + [(r, th) for r, th, _ in dis[1:]]
    return [(r * math.cos(th - PITCH / 2), r * math.sin(th - PITCH / 2)) for r, th in pts]


def rot(p, a):
    return (p[0] * math.cos(a) - p[1] * math.sin(a), p[0] * math.sin(a) + p[1] * math.cos(a))


def mesh():
    import gmsh
    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    gmsh.model.add("difuzor")
    geo = gmsh.model.geo
    P = lambda q: geo.addPoint(q[0], q[1], 0.0)
    up, lo, cl = kanat()
    pu, pl = [P(q) for q in up], [P(q) for q in lo]
    (x0, y0, tx0, ty0, t0), (x1, y1, tx1, ty1, t1) = cl[0], cl[-1]
    c0, c1 = P((x0, y0)), P((x1, y1))
    le = P((x0 - t0 / 2 * tx0, y0 - t0 / 2 * ty0))
    te = P((x1 + t1 / 2 * tx1, y1 + t1 / 2 * ty1))
    kk = [geo.addSpline(pu), geo.addCircleArc(pu[-1], c1, te), geo.addCircleArc(te, c1, pl[-1]),
          geo.addSpline(pl[::-1]), geo.addCircleArc(pl[0], c0, le), geo.addCircleArc(le, c0, pu[0])]
    lk = geo.addCurveLoop(kk)

    alt = periyodik_alt()
    ust = [rot(q, PITCH) for q in alt]
    idx = list(range(0, len(alt), 4))
    if idx[-1] != len(alt) - 1:
        idx.append(len(alt) - 1)                     # son nokta iki kez eklenmesin (spline kıvrılır)
    ta, tu = [P(alt[i]) for i in idx], [P(ust[i]) for i in idx]
    k_alt, k_ust = geo.addSpline(ta), geo.addSpline(tu)
    o = geo.addPoint(0, 0, 0)
    k_in = geo.addCircleArc(ta[0], o, tu[0])
    k_out = geo.addCircleArc(ta[-1], o, tu[-1])
    ld = geo.addCurveLoop([k_alt, k_out, -k_ust, -k_in])
    s = geo.addPlaneSurface([ld, lk])
    geo.synchronize()
    a = PITCH
    gmsh.model.mesh.setPeriodic(1, [k_ust], [k_alt], [math.cos(a), -math.sin(a), 0, 0, math.sin(a), math.cos(a), 0, 0,
                                                       0, 0, 1, 0, 0, 0, 0, 1])
    fd = gmsh.model.mesh.field.add("Distance")
    gmsh.model.mesh.field.setNumbers(fd, "CurvesList", kk)
    gmsh.model.mesh.field.setNumber(fd, "Sampling", 400)
    ft = gmsh.model.mesh.field.add("Threshold")
    gmsh.model.mesh.field.setNumber(ft, "InField", fd)
    for k, v in (("SizeMin", 6e-5), ("SizeMax", 4e-4), ("DistMin", 3e-4), ("DistMax", 4e-3)):
        gmsh.model.mesh.field.setNumber(ft, k, v)
    gmsh.model.mesh.field.setAsBackgroundMesh(ft)
    gmsh.option.setNumber("Mesh.MeshSizeExtendFromBoundary", 0)
    gmsh.option.setNumber("Mesh.MeshSizeFromPoints", 0)
    bl = gmsh.model.mesh.field.add("BoundaryLayer")
    gmsh.model.mesh.field.setNumbers(bl, "CurvesList", kk)
    for k, v in (("Size", 2.5e-6), ("Ratio", 1.2), ("Thickness", 3e-4), ("Quads", 1)):
        gmsh.model.mesh.field.setNumber(bl, k, v)
    gmsh.model.mesh.field.setAsBoundaryLayer(bl)
    for nm, tags in (("inlet", [k_in]), ("outlet", [k_out]), ("per_lo", [k_alt]), ("per_up", [k_ust]), ("vane", kk)):
        gmsh.model.addPhysicalGroup(1, tags, name=nm)
    gmsh.model.addPhysicalGroup(2, [s], name="fluid")
    gmsh.model.mesh.generate(2)
    gmsh.write(os.path.join(CASE, "difuzor.su2"))
    _, el, _ = gmsh.model.mesh.getElements(2)
    print("hücre:", sum(len(e) for e in el))
    gmsh.finalize()
    ayar()


def ayar():
    g = giris()
    cfg = f"""% Model jet v3 kanatli difuzor, 2B RANS - diffuser_cfd.py
SOLVER= RANS
KIND_TURB_MODEL= SST
MATH_PROBLEM= DIRECT
RESTART_SOL= NO
REF_DIMENSIONALIZATION= DIMENSIONAL
INIT_OPTION= TD_CONDITIONS
MACH_NUMBER= {g['M'] * 0.5:.4f}
AOA= 45.0
FREESTREAM_PRESSURE= {g['p']:.1f}
FREESTREAM_TEMPERATURE= {g['T']:.2f}
FREESTREAM_TURBULENCEINTENSITY= 0.05
FREESTREAM_TURB2LAMVISCRATIO= 10.0
REF_LENGTH= {R4 - R3}
REF_AREA= {R4 - R3}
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
MARKER_HEATFLUX= ( vane, 0.0 )
MARKER_PERIODIC= ( per_lo, per_up, 0.0, 0.0, 0.0, 0.0, 0.0, {math.degrees(PITCH):.8f}, 0.0, 0.0, 0.0 )
INLET_TYPE= TOTAL_CONDITIONS
SPECIFIED_INLET_PROFILE= YES
INLET_FILENAME= giris_profili.dat
MARKER_INLET= ( inlet, {g['T0']:.2f}, {g['P0']:.1f}, 1.0, 0.0, 0.0 )
MARKER_OUTLET= ( outlet, {P_CIK:.1f} )
MARKER_PLOTTING= ( vane )
MARKER_MONITORING= ( vane )
MARKER_ANALYZE= ( inlet, outlet )
MARKER_ANALYZE_AVERAGE= MASSFLUX
NUM_METHOD_GRAD= WEIGHTED_LEAST_SQUARES
CFL_NUMBER= 1.0
CFL_ADAPT= YES
CFL_ADAPT_PARAM= ( 0.5, 1.1, 0.5, 30.0 )
ITER= 4000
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
MESH_FILENAME= difuzor.su2
MESH_FORMAT= SU2
SCREEN_OUTPUT= ( INNER_ITER, WALL_TIME, RMS_DENSITY, RMS_TKE, SURFACE_MASSFLOW )
SCREEN_WRT_FREQ_INNER= 100
HISTORY_OUTPUT= ( ITER, RMS_RES, FLOW_COEFF )
OUTPUT_FILES= ( RESTART_ASCII, PARAVIEW, SURFACE_CSV )
OUTPUT_WRT_FREQ= 1000
"""
    with open(os.path.join(CASE, "difuzor.cfg"), "w", encoding="ascii") as fh:
        fh.write(cfg)
    print(f"ayar yazıldı: giriş P0 {g['P0']/1e5:.3f} bar, T0 {g['T0']:.1f} K, α {g['alfa']:.1f}°, M {g['M']:.3f}; "
          f"çıkış p {P_CIK/1e5:.3f} bar")


def profil():
    """SU2'nin ürettiği örnek giriş dosyasını yerel akış yönüyle doldurur."""
    g = giris()
    ornek = os.path.join(CASE, "example_giris_profili.dat")
    if not os.path.exists(ornek):
        ornek = os.path.join(CASE, "example_inlet_file.dat")
    lines = open(ornek).read().splitlines()
    out, a = [], math.radians(g["alfa"])
    for s in lines:
        v = s.split()
        try:
            x, y = float(v[0]), float(v[1])
        except (ValueError, IndexError):
            out.append(s); continue
        th = math.atan2(y, x)
        nx = math.cos(a) * math.cos(th) - math.sin(a) * math.sin(th)
        ny = math.cos(a) * math.sin(th) + math.sin(a) * math.cos(th)
        v[2], v[3], v[4], v[5] = f"{g['T0']:.6e}", f"{g['P0']:.6e}", f"{nx:.6e}", f"{ny:.6e}"
        out.append("\t".join(v))
    with open(os.path.join(CASE, "giris_profili.dat"), "w") as fh:
        fh.write("\n".join(out) + "\n")
    print("giriş profili yazıldı")


def run():
    n = max(1, (os.cpu_count() or 2) - 1)
    if not os.path.exists(os.path.join(CASE, "giris_profili.dat")):
        with open(os.path.join(CASE, "su2_log_ornek.txt"), "w", encoding="utf-8") as log:
            subprocess.run([SU2, "difuzor.cfg"], cwd=CASE, stdout=log, stderr=subprocess.STDOUT)
        profil()
    with open(os.path.join(CASE, "su2_log.txt"), "w", encoding="utf-8") as log:
        r = subprocess.run([SU2, "-t", str(n), "difuzor.cfg"], cwd=CASE, stdout=log, stderr=subprocess.STDOUT)
    print("SU2 bitti, çıkış kodu", r.returncode)


def post():
    import numpy as np
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.tri as mtri
    from cascade import su2_ag
    g = giris()
    with open(os.path.join(CASE, "restart.csv")) as fh:
        rd = csv.reader(fh)
        hdr = [h.strip().strip('"') for h in next(rd)]
        D = np.array([[float(v) for v in r] for r in rd])
    col = {h: k for k, h in enumerate(hdr)}
    x, y, rho = D[:, col["x"]], D[:, col["y"]], D[:, col["Density"]]
    u, v = D[:, col["Momentum_x"]] / rho, D[:, col["Momentum_y"]] / rho
    V2 = u * u + v * v
    p = (g_a - 1) * (D[:, col["Energy"]] - 0.5 * rho * V2)
    T = p / (rho * R)
    M = np.sqrt(V2 / (g_a * R * T))
    P0 = p * (1 + (g_a - 1) / 2 * M ** 2) ** (g_a / (g_a - 1))
    tri = mtri.Triangulation(x, y, np.array(su2_ag(os.path.join(CASE, "difuzor.su2"))))
    alt = periyodik_alt()
    ra = np.hypot(*zip(*alt)); ta = np.arctan2([q[1] for q in alt], [q[0] for q in alt])
    ta = np.unwrap(ta)

    def yay(r, n=400):
        th0 = float(np.interp(r, ra, ta))
        th = th0 + (np.arange(n) + 0.5) / n * PITCH
        xs, ys = r * np.cos(th), r * np.sin(th)
        f = lambda a: np.asarray(mtri.LinearTriInterpolator(tri, a)(xs, ys))
        rr, uu, vv, pp, p0 = f(rho), f(u), f(v), f(p), f(P0)
        cr = uu * np.cos(th) + vv * np.sin(th)
        ct = -uu * np.sin(th) + vv * np.cos(th)
        m = rr * cr
        ds = r * PITCH / n
        return dict(m=float(m.sum() * ds) * ZV * B, p=float(pp.mean()), P0=float((m * p0).sum() / m.sum()),
                    alfa=math.degrees(math.atan2(float((m * ct).sum()), float((m * cr).sum()))))

    gi, ka, ck = yay(R3 - 0.0007), yay(R4 + 0.001), yay(R_OUT - 0.001)
    Cp = (ka["p"] - gi["p"]) / (gi["P0"] - gi["p"])
    zeta = (gi["P0"] - ka["P0"]) / (gi["P0"] - gi["p"])
    sat = []
    def yaz(a, b, c=""):
        sat.append(f"  {a:<44}{b:>18}  {c}"); print(sat[-1])
    yaz("", "CFD (2B RANS)", "meanline")
    yaz("Debi (17 aralık × 6.7 mm)", f"{gi['m']:.4f} kg/s", f"{MJ3['m']}")
    yaz("Kanat girişi akış açısı α3 (radyalden)", f"{gi['alfa']:.1f}°", f"{A3}° (kanat)")
    yaz("Kanat çıkışı akış açısı α4", f"{ka['alfa']:.1f}°", f"{A4}° (kanat)")
    yaz("Statik basınç r3 → r4", f"{gi['p']/1e5:.3f} → {ka['p']/1e5:.3f} bar", "")
    yaz("Basınç kazanım katsayısı Cp", f"{Cp:.2f}", "0.77 (ζ=0.12 varsayımıyla)")
    yaz("Toplam basınç kayıp katsayısı ζ", f"{zeta:.3f}", "0.12 varsayım")
    yaz("Maks. Mach", f"{M.max():.2f}", "")
    with open(os.path.join(CASE, "difuzor_sonuc.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(sat) + "\n")
    fig, ax = plt.subplots(figsize=(8, 8))
    up, lo, _ = kanat()
    for k in range(ZV):
        a = k * PITCH
        xr, yr = x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)
        cs = ax.tricontourf(mtri.Triangulation(xr * 1e3, yr * 1e3, tri.triangles), M,
                            levels=np.linspace(0, max(1.0, M.max()), 31), cmap="turbo")
        pr = [rot(q, a) for q in up + lo[::-1]]
        ax.fill([q[0] * 1e3 for q in pr], [q[1] * 1e3 for q in pr], color="0.3", zorder=3)
    ax.add_patch(plt.Circle((0, 0), 33, color="0.85", zorder=2))
    ax.set_aspect("equal"); ax.set_xlabel("y (mm)"); ax.set_ylabel("z (mm)")
    ax.set_title(f"Kanatlı difüzör (2B RANS) — Mach; Cp = {Cp:.2f}, ζ = {zeta:.3f}")
    fig.colorbar(cs, ax=ax, shrink=0.75, label="Mach")
    fig.tight_layout(); fig.savefig(os.path.join(CASE, "difuzor_mach.png"), dpi=130)
    print("görsel:", os.path.relpath(os.path.join(CASE, "difuzor_mach.png"), HERE))


if __name__ == "__main__":
    {"mesh": mesh, "run": run, "post": post, "profil": profil}[sys.argv[1] if len(sys.argv) > 1 else "mesh"]()
