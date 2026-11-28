"""Kompresör çarkı — tek kanal (30°, ana + ara kanat) YAPISAL HEX ağ + SU2 RANS (k-ω SST, duvar çözümlü).

Dört yüzlü ağdaki RANS denemeleri ıraksadı (CALISMA_OZETI 17b). Burada ağ doğrudan Python'da üretilir:
  * meridyen düzlemde göbek-gövde arası TFI benzeri düz çizgiler; kanat ucu (TIP) bir ağ çizgisi -> uç boşluğu çözülür
  * teğetsel yönde H-ağı, inducer kamburuna göre kaydırılmış (θc(x)); kanat yüzeyleri θ = θc ± asin(h/r) ağ çizgileri
  * kanatların içindeki hücreler çıkarılır (blanking); kanat yüzleri 'hub' (dönen) duvarı olur
  * duvara ilk hücre D1 (y+ ~1–3), iki yönlü geometrik büyüme
Geometri: build_turbojet.ps1 'Kompresor_Carki' / colab/cark_occ.py ile aynı (ana kanat 1.2 mm, ara 1.0 mm @15°).
Kullanım: python hex_kompresor.py mesh | run [kademe] | post
"""
import math
import os
import subprocess
import sys

import numpy as np

import compressor_cfd as cc
from cycle import g_a, R, T0, P0

HERE = os.path.dirname(os.path.abspath(__file__))
CASE = os.path.join(HERE, "cfd", "kompresor_rans_hex" if os.environ.get("GOVDE_SURUM") == "v4"
                    else "kompresor_rans_hex_v5")
os.makedirs(CASE, exist_ok=True)
N_RPM = 103470.0
OMEGA = 2 * math.pi * N_RPM / 60
cc.CASE, cc.OMEGA = CASE, OMEGA
cc.MJ2 = dict(cc.MJ2, N=N_RPM)
SU2 = cc.SU2

# ------------------------------------------------------------------ geometri (mm)
HUB = [(10, 8), (18, 8), (26, 9.5), (32, 13), (36, 18), (39, 25), (41, 33), (41.5, 34.6), (41.5, 40)]
SHROUD = cc.meridyen()[1]
TIP = [(17.5, 23.383), (18, 23.4), (24, 23.6), (28, 24.5), (31, 26.2), (33.3, 28.8), (34.8, 31.5), (35.5, 33),
       (35.7, 33.4)]                       # uçlar küçük uzatma (kesişim bulmak için)
X_LE, X_SLE, R_TE = 18.0, 30.0, 33.0
H_ANA, H_ARA, A_ARA = 0.6, 0.5, 15.0      # yarı kalınlık (mm), ara kanat açısı
SEK = 30.0

# ------------------------------------------------------------------ ağ yoğunluğu
D1 = 0.010                                 # mm, duvara ilk hücre
NI = (16, 30, 44, 20)                      # giriş-LE, LE-araLE, araLE-TE, TE-çıkış
NJ = (18, 4, 36, 4, 18)                    # A, ana kanat, B, ara kanat, C
NK = (44, 16)                              # göbek-uç, uç boşluğu
DI = 0.06                                  # mm, LE/TE'de akış yönü aralığı


def theta_c(x):
    """inducer kamburu (rad): 0.242(1-ξ)^3, ξ=(x-18)/10"""
    xi = min(max((x - 18.0) / 10.0, 0.0), 1.0)
    return 0.242 * (1 - xi) ** 3


def geo1(n, L, d):
    """baştan d ile başlayan geometrik dağılım, n hücre, toplam L -> [0..1] kesirleri"""
    if d * n >= L * 0.999:
        return np.linspace(0, 1, n + 1)
    lo, hi = 1.0 + 1e-9, 3.0
    for _ in range(80):
        q = 0.5 * (lo + hi)
        if d * (q ** n - 1) / (q - 1) > L:
            hi = q
        else:
            lo = q
    s = np.concatenate([[0], np.cumsum(d * q ** np.arange(n))])
    return s / s[-1]


def geo2(n, L, d):
    h = geo1(n // 2, L / 2, d) * 0.5
    return np.concatenate([h, 1 - h[::-1][1:]])


def geo_end(n, L, d):
    return 1 - geo1(n, L, d)[::-1]


class Poly:
    def __init__(self, pts):
        self.p = np.array(pts, float)
        self.s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(self.p, axis=0).T))])

    def at(self, s):
        return np.stack([np.interp(s, self.s, self.p[:, 0]), np.interp(s, self.s, self.p[:, 1])], -1)

    def s_where(self, k, v):
        """ilk kesişim: koordinat k (0=x, 1=r) = v"""
        for a in range(len(self.p) - 1):
            c1, c2 = self.p[a, k], self.p[a + 1, k]
            if min(c1, c2) - 1e-9 <= v <= max(c1, c2) + 1e-9 and abs(c2 - c1) > 1e-12:
                return self.s[a] + (v - c1) / (c2 - c1) * (self.s[a + 1] - self.s[a])
        raise ValueError((k, v))


def kesisim(a, b, poly):
    """a-b doğru parçasının poly ile kesişim kesri"""
    best = None
    for p, q in zip(poly[:-1], poly[1:]):
        d1, d2 = np.subtract(b, a), np.subtract(q, p)
        den = d1[0] * d2[1] - d1[1] * d2[0]
        if abs(den) < 1e-12:
            continue
        w = np.subtract(p, a)
        t = (w[0] * d2[1] - w[1] * d2[0]) / den
        u = (w[0] * d1[1] - w[1] * d1[0]) / den
        if -1e-9 <= u <= 1 + 1e-9 and 0 <= t <= 1:
            best = t if best is None else min(best, t)
    return best


def meridyen_ag():
    hub, sh = Poly(HUB), Poly(SHROUD)
    kh = [0, hub.s_where(0, X_LE), hub.s_where(0, X_SLE), hub.s_where(1, R_TE) if False else hub.s[6], hub.s[-1]]
    ks = [0, sh.s_where(0, X_LE), sh.s_where(0, X_SLE), sh.s_where(1, R_TE), sh.s[-1]]
    # her segmentte ortalama uzunlukla dağılım (LE/TE yakınında DI)
    fr = []
    for g in range(4):
        L = 0.5 * ((kh[g + 1] - kh[g]) + (ks[g + 1] - ks[g]))
        n = NI[g]
        f = geo_end(n, L, DI) if g == 0 else (geo1(n, L, DI) if g == 3 else geo2(n, L, DI))
        fr.append(f if g == 0 else f[1:])
    seg = np.concatenate([np.full(len(f), g) for g, f in enumerate(fr)])
    fr = np.concatenate(fr)
    sH = np.array([kh[g] + f * (kh[g + 1] - kh[g]) for g, f in zip(seg, fr)])
    sS = np.array([ks[g] + f * (ks[g + 1] - ks[g]) for g, f in zip(seg, fr)])
    H, S = hub.at(sH), sh.at(sS)
    iLE, iSLE, iTE = NI[0], NI[0] + NI[1], NI[0] + NI[1] + NI[2]
    ftip = np.array([kesisim(H[i], S[i], TIP) if iLE <= i <= iTE else np.nan for i in range(len(H))])
    ftip[:iLE] = ftip[iLE]
    ftip[iTE + 1:] = ftip[iTE]
    if np.isnan(ftip).any():
        raise RuntimeError("uç çizgisi kesişimi bulunamadı: " + str(np.where(np.isnan(ftip))))
    K1, K2 = NK
    XR = np.zeros((len(H), K1 + K2 + 1, 2))
    for i in range(len(H)):
        L = np.hypot(*(S[i] - H[i]))
        f = np.concatenate([ftip[i] * geo2(K1, ftip[i] * L, D1),
                            ftip[i] + (1 - ftip[i]) * geo2(K2, (1 - ftip[i]) * L, D1)[1:]])
        XR[i] = H[i] + f[:, None] * (S[i] - H[i])
    return XR, (iLE, iSLE, iTE), ftip, H, S


def ag_uret():
    XR, (iLE, iSLE, iTE), ftip, H, S = meridyen_ag()
    ni, nk = XR.shape[0], XR.shape[1]
    nA, nBm, nB, nBs, nC = NJ
    nj = sum(NJ) + 1
    P = np.zeros((ni, nj, nk, 3))
    for i in range(ni):
        for k in range(nk):
            x, r = XR[i, k]
            tc = theta_c(x)
            dm, ds = math.asin(H_ANA / r), math.asin(H_ARA / r)
            b = [tc - math.radians(SEK / 4), tc - dm, tc + dm, tc + math.radians(A_ARA) - ds,
                 tc + math.radians(A_ARA) + ds, tc + math.radians(SEK * 0.75)]
            th = [b[0] + geo_end(nA, r * (b[1] - b[0]), D1) * (b[1] - b[0]),
                  (b[1] + np.linspace(0, 1, nBm + 1) * (b[2] - b[1]))[1:],
                  (b[2] + geo2(nB, r * (b[3] - b[2]), D1) * (b[3] - b[2]))[1:],
                  (b[3] + np.linspace(0, 1, nBs + 1) * (b[4] - b[3]))[1:],
                  (b[4] + geo1(nC, r * (b[5] - b[4]), D1) * (b[5] - b[4]))[1:]]
            th = np.concatenate(th)
            P[i, :, k] = np.stack([np.full(nj, x), r * np.cos(th), r * np.sin(th)], 1)
    # aktif hücreler
    A = np.ones((ni - 1, nj - 1, nk - 1), bool)
    K1 = NK[0]
    A[iLE:iTE, nA:nA + nBm, :K1] = False
    j0 = nA + nBm + nB
    A[iSLE:iTE, j0:j0 + nBs, :K1] = False
    return P, A, (iLE, iSLE, iTE), XR


def yaz_su2(P, A, iTE, yol):
    ni, nj, nk = P.shape[:3]
    used = np.zeros((ni, nj, nk), bool)
    ci, cj, ck = np.nonzero(A)
    for di in (0, 1):
        for dj in (0, 1):
            for dk in (0, 1):
                used[ci + di, cj + dj, ck + dk] = True
    idx = -np.ones((ni, nj, nk), int)
    idx[used] = np.arange(used.sum())
    X = P[used] / 1000.0
    hexa = np.stack([idx[ci, cj, ck], idx[ci + 1, cj, ck], idx[ci + 1, cj + 1, ck], idx[ci, cj + 1, ck],
                     idx[ci, cj, ck + 1], idx[ci + 1, cj, ck + 1], idx[ci + 1, cj + 1, ck + 1],
                     idx[ci, cj + 1, ck + 1]], 1)
    # hacim işareti (pozitif olmalı)
    a, b, d, e = X[hexa[:, 0]], X[hexa[:, 1]], X[hexa[:, 3]], X[hexa[:, 4]]
    vol = np.einsum("ij,ij->i", np.cross(b - a, d - a), e - a)
    if (vol < 0).mean() > 0.5:
        hexa = hexa[:, [0, 3, 2, 1, 4, 7, 6, 5]]
        vol = -vol
    cen = X[hexa].mean(1)
    print(f"hücre: {len(hexa)}  düğüm: {len(X)}  negatif hacim: {(vol <= 0).sum()}")

    mark = {m: [] for m in ("inlet", "outlet", "per_a", "per_b", "hub", "shroud")}
    Ap = np.pad(A, 1, constant_values=False)          # sınır dışı = pasif

    def yuz(dirn, lo_side):
        # dirn ekseni boyunca A[c] aktif ve komşu pasif/sınır olan yüzler
        sh = [0, 0, 0]
        sh[dirn] = -1 if lo_side else 1
        nb = np.roll(Ap, shift=[-s for s in sh], axis=(0, 1, 2))[1:-1, 1:-1, 1:-1]
        c = np.argwhere(A & ~nb)
        return c

    cell_id = -np.ones(A.shape, int)
    cell_id[A] = np.arange(A.sum())
    # cell_id sırası np.nonzero ile aynı (C sırası) -> hexa satırları ile eşleşir
    for dirn in range(3):
        for lo in (True, False):
            c = yuz(dirn, lo)
            ii, jj, kk = c.T
            o = [ii, jj, kk]
            o[dirn] = o[dirn] + (0 if lo else 1)
            fi, fj, fk = o
            if dirn == 0:
                q = [idx[fi, fj, fk], idx[fi, fj + 1, fk], idx[fi, fj + 1, fk + 1], idx[fi, fj, fk + 1]]
            elif dirn == 1:
                q = [idx[fi, fj, fk], idx[fi + 1, fj, fk], idx[fi + 1, fj, fk + 1], idx[fi, fj, fk + 1]]
            else:
                q = [idx[fi, fj, fk], idx[fi + 1, fj, fk], idx[fi + 1, fj + 1, fk], idx[fi, fj + 1, fk]]
            q = np.stack(q, 1)
            # dışa dönük normal
            fc = X[q].mean(1)
            nrm = np.cross(X[q[:, 1]] - X[q[:, 0]], X[q[:, 3]] - X[q[:, 0]])
            out = fc - cen[cell_id[ii, jj, kk]]
            flip = np.einsum("ij,ij->i", nrm, out) < 0
            q[flip] = q[flip][:, ::-1]
            # sınıflandırma
            if dirn == 0 and lo:
                dom = ii == 0
            elif dirn == 0:
                dom = ii == A.shape[0] - 1
            elif dirn == 1 and lo:
                dom = jj == 0
            elif dirn == 1:
                dom = jj == A.shape[1] - 1
            elif dirn == 2 and lo:
                dom = kk == 0
            else:
                dom = kk == A.shape[2] - 1
            ad_dom = {(0, True): "inlet", (0, False): "outlet", (1, True): "per_a", (1, False): "per_b",
                      (2, False): "shroud"}.get((dirn, lo))
            if ad_dom:
                mark[ad_dom].append(q[dom])
            else:   # k=0: çark göbeği (dönen) TE'ye kadar, sonra duran arka difüzör duvarı
                mark["hub"].append(q[dom & (ii < iTE)])
                mark["shroud"].append(q[dom & (ii >= iTE)])
            mark["hub"].append(q[~dom])          # kanat yüzleri (iç sınırlar)
    with open(yol, "w") as fh:
        fh.write("NDIME= 3\n")
        fh.write(f"NELEM= {len(hexa)}\n")
        np.savetxt(fh, np.column_stack([np.full(len(hexa), 12), hexa, np.arange(len(hexa))]), fmt="%d")
        fh.write(f"NPOIN= {len(X)}\n")
        np.savetxt(fh, np.column_stack([X, np.arange(len(X))]), fmt="%.9e %.9e %.9e %d")
        fh.write(f"NMARK= {len(mark)}\n")
        for m, L in mark.items():
            q = np.concatenate(L) if L else np.zeros((0, 4), int)
            fh.write(f"MARKER_TAG= {m}\nMARKER_ELEMS= {len(q)}\n")
            np.savetxt(fh, np.column_stack([np.full(len(q), 9), q]), fmt="%d")
            print(f"  {m:<7} {len(q)} yüz")
    return X, hexa, vol


def kalite(X, hexa, vol):
    e = X[hexa]
    kenar = np.stack([np.linalg.norm(e[:, a] - e[:, b], axis=1) for a, b in
                      ((0, 1), (1, 2), (2, 3), (3, 0), (4, 5), (5, 6), (6, 7), (7, 4), (0, 4), (1, 5), (2, 6), (3, 7))], 1)
    ar = kenar.max(1) / kenar.min(1)
    s = (f"en küçük hacim {vol.min():.3e} m³, en-boy oranı medyan {np.median(ar):.1f} / %99 {np.percentile(ar, 99):.0f}"
         f" / maks {ar.max():.0f}")
    print(s)
    return s


def resim(P, A, XR, it):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(1, 2, figsize=(13, 6))
    for k in range(0, XR.shape[1], 2):
        ax[0].plot(XR[:, k, 0], XR[:, k, 1], "b-", lw=0.3)
    for i in range(0, XR.shape[0], 2):
        ax[0].plot(XR[i, :, 0], XR[i, :, 1], "b-", lw=0.3)
    ax[0].plot(*np.array(TIP).T, "r-", lw=1.2, label="kanat ucu")
    ax[0].plot(*np.array(HUB).T, "k-", lw=1.5)
    ax[0].plot(*np.array(SHROUD).T, "k-", lw=1.5)
    ax[0].set_aspect("equal"); ax[0].set_title("Meridyen ağ (her 2. çizgi)"); ax[0].legend()
    k = NK[0] // 2
    for i in range(P.shape[0]):
        x, r = XR[i, k]
        ax[1].plot(np.full(P.shape[1], i), np.degrees(np.arctan2(P[i, :, k, 2], P[i, :, k, 1])), "b.", ms=0.6)
    ii, jj = np.nonzero(~A[:, :, k])
    ax[1].plot(ii + 0.5, np.degrees(np.arctan2(P[ii, jj, k, 2], P[ii, jj, k, 1])), "rs", ms=2, label="kanat (çıkarılan)")
    ax[1].set_xlabel("i (akış yönü)"); ax[1].set_ylabel("θ [°]"); ax[1].set_title("Kanattan kanada (orta açıklık)")
    ax[1].legend()
    fig.tight_layout()
    fig.savefig(os.path.join(CASE, "hex_ag.png"), dpi=130)


def mesh():
    P, A, (iLE, iSLE, iTE), XR = ag_uret()
    X, hexa, vol = yaz_su2(P, A, iTE, os.path.join(CASE, "kompresor.su2"))
    s = kalite(X, hexa, vol)
    with open(os.path.join(CASE, "ag_kalite.txt"), "w", encoding="utf-8") as fh:
        fh.write(f"hücre {len(hexa)}, düğüm {len(X)}, D1 = {D1*1000:.0f} µm\n{s}\n")
    resim(P, A, XR, iTE)
    ayar()


# ------------------------------------------------------------------ SU2 ayarları
P_SON = float(os.environ.get("HEX_POUT", 1.50e5))
KADEMELER = [("h1", 1.05e5, 2500, "RESTART_SOL= NO\nRAMP_MOTION_FRAME= YES\n"
                                  "RAMP_MOTION_FRAME_COEFF= ( 0.0, 20.0, 2000.0 )\nMUSCL_FLOW= NO\n", False),
             ("h2", 1.25e5, 1000, "RESTART_SOL= YES\nMUSCL_FLOW= NO\n", True),
             ("h3", 1.40e5, 1000, "RESTART_SOL= YES\nMUSCL_FLOW= NO\n", True),
             ("h4", P_SON, 3000, "RESTART_SOL= YES\nMUSCL_FLOW= YES\nRAMP_MUSCL= YES\n"
                                 "RAMP_MUSCL_COEFF= ( 0.0, 10.0, 800.0 )\n", True)]


def ayar():
    _, c = cc.cikis_basinci()
    for ad, p, it, ek, sh in KADEMELER:
        cfg = f"""% Model jet kompresor, yapisal hex tek kanal, RANS SST ({ad})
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
{"MARKER_SHROUD= ( shroud )" if sh else ""}
MARKER_PERIODIC= ( per_a, per_b, 0.0, 0.0, 0.0, {SEK}, 0.0, 0.0, 0.0, 0.0, 0.0 )
INLET_TYPE= TOTAL_CONDITIONS
MARKER_INLET= ( inlet, {T0}, {P0}, 1.0, 0.0, 0.0 )
MARKER_OUTLET= ( outlet, {p:.1f} )
MARKER_ANALYZE= ( inlet, outlet )
MARKER_ANALYZE_AVERAGE= MASSFLUX
NUM_METHOD_GRAD= GREEN_GAUSS
CFL_NUMBER= 1.0
CFL_ADAPT= YES
CFL_ADAPT_PARAM= ( 0.5, 1.03, 0.5, 20.0 )
ITER= {it}
LINEAR_SOLVER= FGMRES
LINEAR_SOLVER_PREC= ILU
LINEAR_SOLVER_ERROR= 1E-3
LINEAR_SOLVER_ITER= 20
CONV_NUM_METHOD_FLOW= ROE
ENTROPY_FIX_COEFF= 0.05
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
SCREEN_OUTPUT= ( INNER_ITER, WALL_TIME, RMS_DENSITY, RMS_TKE, AVG_CFL, SURFACE_MASSFLOW )
SCREEN_WRT_FREQ_INNER= 25
HISTORY_OUTPUT= ( ITER, RMS_RES, FLOW_COEFF, CFL_NUMBER )
VOLUME_OUTPUT= ( SOLUTION, PRIMITIVE )
OUTPUT_FILES= ( RESTART, RESTART_ASCII, PARAVIEW )
OUTPUT_WRT_FREQ= 500
"""
        with open(os.path.join(CASE, f"hex_{ad}.cfg"), "w", encoding="ascii") as fh:
            fh.write(cfg)
    print("ayar dosyaları yazıldı:", [k[0] for k in KADEMELER])


def run(bas=None):
    n = os.cpu_count() or 2
    adlar = [k[0] for k in KADEMELER]
    if bas:
        adlar = adlar[adlar.index(bas):]
    for ad in adlar:
        with open(os.path.join(CASE, f"log_{ad}.txt"), "w") as log:
            r = subprocess.run([SU2, "-t", str(n), f"hex_{ad}.cfg"], cwd=CASE, stdout=log, stderr=subprocess.STDOUT)
        print(f"kademe {ad}: çıkış kodu {r.returncode}", flush=True)
        if r.returncode != 0:
            break


def tara(basinclar, it=2000):
    """son çözümden başlayarak çıkış basıncı taraması (hız çizgisi); her noktada sonuç kopyalanır"""
    import re
    import shutil
    n = os.cpu_count() or 2
    s0 = open(os.path.join(CASE, "hex_h4.cfg")).read()
    for p in basinclar:
        s = re.sub(r"MARKER_OUTLET= \( outlet, [0-9.]+ \)", f"MARKER_OUTLET= ( outlet, {p:.1f} )", s0)
        s = re.sub(r"(?m)^ITER= \d+", f"ITER= {it}", s)
        s = re.sub(r"(?m)^RAMP_MUSCL.*\n", "", s)
        cfg = f"hex_p{p/1e3:.0f}.cfg"
        open(os.path.join(CASE, cfg), "w").write(s)
        with open(os.path.join(CASE, f"log_p{p/1e3:.0f}.txt"), "w") as log:
            r = subprocess.run([SU2, "-t", str(n), cfg], cwd=CASE, stdout=log, stderr=subprocess.STDOUT)
        print(f"p = {p/1e5:.2f} bar: çıkış kodu {r.returncode}", flush=True)
        if r.returncode != 0:
            break
        cc.post()
        for f in ("kompresor_sonuc.txt", "restart.csv", "history.csv"):
            shutil.copy(os.path.join(CASE, f), os.path.join(CASE, f"p{p/1e3:.0f}_{f}"))


if __name__ == "__main__":
    a = sys.argv[1] if len(sys.argv) > 1 else "mesh"
    if a == "tara":
        tara([float(v) for v in sys.argv[2].split(",")], int(sys.argv[3]) if len(sys.argv) > 3 else 2000)
    if a == "mesh":
        mesh()
    elif a == "ayar":
        ayar()
    elif a == "run":
        run(sys.argv[2] if len(sys.argv) > 2 else None)
    elif a == "post":
        cc.post()
