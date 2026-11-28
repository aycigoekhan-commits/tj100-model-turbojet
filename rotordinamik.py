"""Rotor dinamiği — model jet v3 mil + çark + türbin, iki rulman (kritik devirler, Campbell, rijitlik haritası).

Model: Timoshenko kiriş sonlu elemanları (düğüm başına 4 sd: y, z, θy, θz), rijit diskler (m, Id, Ip, jiroskopik),
izotropik rulman yayları. Hareket denklemi  M q'' + (C + Ω·G) q' + K q = 0  -> durum uzayı özdeğer.
Kritik devir: ileri girdap frekansı = 1× devir (senkron).
Geometri (cad_v2): mil Ø8, x 10–197 mm; çark CG x≈33 mm; türbin CG x≈190.5 mm; rulmanlar x = 50 ve 168 mm (608).
Kullanım: py -X utf8 rotordinamik.py [mil_çapı_mm]  -> rotordinamik.txt, rotordinamik_*.png
"""
import math
import os
import sys

import numpy as np
import scipy.linalg as sl

HERE = os.path.dirname(os.path.abspath(__file__))
E, G_, RHO = 205e9, 80e9, 7850.0
N0 = 103470.0
PROFIL = []


def ozdeger_tara(profil, k_rul, x_rul=(50.0, 168.0), nmod=8):
    """Senkron ileri girdap kritiklerini (0–140 %) döndürür."""
    global PROFIL
    PROFIL = profil
    M, K, Gm, xs = kurgu(8.0, k_rul, x_rul=x_rul)
    oms = np.linspace(0, 1.4 * N0, 36) * 2 * math.pi / 60
    tab = [[f for f, yon, _ in girdap(M, K, Gm, om) if yon == "ileri"][:nmod] for om in oms]
    kr = []
    for mod in range(nmod):
        fw = np.array([t[mod] if len(t) > mod else np.nan for t in tab])
        g = fw - oms / (2 * math.pi)
        for i in range(len(oms) - 1):
            if g[i] > 0 and g[i + 1] <= 0:
                kr.append(float((oms[i] + (oms[i + 1] - oms[i]) * g[i] / (g[i] - g[i + 1])) * 60 / (2 * math.pi)))
    return sorted(kr)


def kurgu(d_mil=8.0, k_rul=1.0e7, x_rul=(49.0, 179.5), dugum=None, ic_cap=0.0):
    """dugum: eleman sınırları (mm). Diskler ve rulmanlar düğümlere oturur."""
    xs = sorted(set(list(x_rul) + (dugum or [10, 18, 26, 33, 40, 45, 50, 60, 75, 90, 105, 120, 135, 150, 160, 168, 175, 183.5,
                               190.5, 197])))
    disk = {33.0: (0.099, 2.0e-5, 3.6e-5),          # çark: m kg, Id, Ip kg·m² (CAD kütlesi, ~disk eylemsizliği)
            190.5: (0.128, 2.4e-5, 4.4e-5)}          # türbin (kalın göbekli blisk)
    n = len(xs); nd = 4 * n
    M = np.zeros((nd, nd)); K = np.zeros((nd, nd)); Gm = np.zeros((nd, nd))
    kap = 0.9
    for e in range(n - 1):
        L = (xs[e + 1] - xs[e]) / 1e3
        xm = 0.5 * (xs[e] + xs[e + 1])
        # kademeli mil: PROFIL [(x0, x1, dış Ø, iç Ø)], yoksa düz d_mil
        dd, di = d_mil, ic_cap
        for (a, b, do_, di_) in PROFIL:
            if a <= xm <= b:
                dd, di = do_, di_
        ro, ri = dd / 2e3, di / 2e3
        A = math.pi * (ro ** 2 - ri ** 2); I = math.pi / 4 * (ro ** 4 - ri ** 4)
        phi = 12 * E * I / (kap * G_ * A * L ** 2)
        # tek düzlem eğilme rijitliği (Timoshenko), sd: [w1, θ1, w2, θ2]
        k = E * I / ((1 + phi) * L ** 3) * np.array([[12, 6 * L, -12, 6 * L],
                                                     [6 * L, (4 + phi) * L ** 2, -6 * L, (2 - phi) * L ** 2],
                                                     [-12, -6 * L, 12, -6 * L],
                                                     [6 * L, (2 - phi) * L ** 2, -6 * L, (4 + phi) * L ** 2]])
        m = RHO * A * L / 420 * np.array([[156, 22 * L, 54, -13 * L], [22 * L, 4 * L ** 2, 13 * L, -3 * L ** 2],
                                          [54, 13 * L, 156, -22 * L], [-13 * L, -3 * L ** 2, -22 * L, 4 * L ** 2]])
        mr = RHO * I / (30 * L) * np.array([[36, 3 * L, -36, 3 * L], [3 * L, 4 * L ** 2, -3 * L, -L ** 2],
                                            [-36, -3 * L, 36, -3 * L], [3 * L, -L ** 2, -3 * L, 4 * L ** 2]])
        i0 = 4 * e
        # düzlem y (w=y, θ=θz) ve düzlem z (w=z, θ=-θy) -> sd sırası [y, z, θy, θz]
        iy = [i0 + 0, i0 + 3, i0 + 4, i0 + 7]
        iz = [i0 + 1, i0 + 2, i0 + 5, i0 + 6]
        sz = np.array([1, -1, 1, -1])
        for idx, sgn in ((iy, np.ones(4)), (iz, sz)):
            S = np.outer(sgn, sgn)
            K[np.ix_(idx, idx)] += k * S
            M[np.ix_(idx, idx)] += (m + mr) * S
        # mil jiroskopik (yayılı): G = 2·ρI·∫N'θ … basitleştirilmiş: düğüm başına toplanmış Ip
        Ip_e = RHO * 2 * I * L
        for j in (e, e + 1):
            Gm[4 * j + 2, 4 * j + 3] += Ip_e / 2; Gm[4 * j + 3, 4 * j + 2] -= Ip_e / 2
    for xd, (md, Id, Ip) in disk.items():
        j = xs.index(xd)
        M[4 * j, 4 * j] += md; M[4 * j + 1, 4 * j + 1] += md
        M[4 * j + 2, 4 * j + 2] += Id; M[4 * j + 3, 4 * j + 3] += Id
        Gm[4 * j + 2, 4 * j + 3] += Ip; Gm[4 * j + 3, 4 * j + 2] -= Ip
    for xb in x_rul:
        j = xs.index(xb)
        K[4 * j, 4 * j] += k_rul; K[4 * j + 1, 4 * j + 1] += k_rul
    return M, K, Gm, xs


def girdap(M, K, Gm, Om, c_rul=0.0):
    nd = len(M)
    Z, Iden = np.zeros((nd, nd)), np.eye(nd)
    A = np.block([[Z, Iden], [-np.linalg.solve(M, K), -np.linalg.solve(M, Om * Gm)]])
    lam, V = np.linalg.eig(A)
    out = []
    for l, v in zip(lam, V.T):
        if l.imag <= 1e-6:
            continue
        x = v[:nd]
        y_, z_ = x[0::4], x[1::4]
        # ileri girdap: z, y'den 90° geride (e^{iωt}: z = -i·y için ileri)
        yon = np.sum((y_.conj() * z_).imag)
        out.append((l.imag / (2 * math.pi), "ileri" if yon < 0 else "geri", np.abs(y_) + np.abs(z_)))
    out.sort(key=lambda t: t[0])
    return out


def kritikler(d_mil, k_rul, ic_cap=0.0):
    M, K, Gm, xs = kurgu(d_mil, k_rul, ic_cap=ic_cap)
    oms = np.linspace(0, 1.3 * N0, 27) * 2 * math.pi / 60
    tablo = [girdap(M, K, Gm, om) for om in oms]
    sonuc = []
    for mod in range(4):
        fw = [ [f for f, yon, _ in t if yon == "ileri"][mod] if len([1 for _, yon, _ in t if yon == "ileri"]) > mod else np.nan for t in tablo]
        fw = np.array(fw)
        g = fw - oms / (2 * math.pi)
        for i in range(len(oms) - 1):
            if g[i] > 0 and g[i + 1] <= 0:
                om_c = oms[i] + (oms[i + 1] - oms[i]) * g[i] / (g[i] - g[i + 1])
                sonuc.append((mod + 1, om_c * 60 / (2 * math.pi)))
    return sonuc, oms, tablo, xs


def main():
    global PROFIL
    PROFIL = [(53, 175, 20.0, 14.0)]          # secilen tasarim (CAD v4): rulmanlar arasi O20/O14 boru
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    d = float(sys.argv[1]) if len(sys.argv) > 1 else 8.0
    ic = float(sys.argv[2]) if len(sys.argv) > 2 else 0.0
    sat = [f"ROTOR DİNAMİĞİ — mil Ø{d:.1f}" + (f" (iç Ø{ic:.1f})" if ic else "") + " mm muylular, arası Ø20/Ø14 boru, rulmanlar x = 49 / 179.5 mm"]
    sat.append(f"  {'rulman rijitliği':>18}  ileri girdap kritik devirleri (rpm, % tasarım)")
    harita = {}
    for k in (2e5, 5e5, 1e6, 2e6, 5e6, 1e7, 3e7, 1e8):
        kr, oms, tablo, xs = kritikler(d, k, ic)
        harita[k] = kr
        sat.append(f"  {k:>14.0e} N/m  " + ", ".join(f"mod{m}: {r:,.0f} (%{r/N0*100:.0f})" for m, r in kr if r < 1.3 * N0))
    # serbest-serbest bükülme (rulman çok yumuşak -> rijit gövde modları ~0, ilk bükülme)
    M, K, Gm, xs = kurgu(d, 1.0, ic_cap=ic)
    w = girdap(M, K, Gm, N0 * 2 * math.pi / 60)
    bukulme = [f for f, yon, _ in w if yon == "ileri" and f > 50][:2]
    sat.append(f"  serbest-serbest ilk bükülme (ileri, tasarım devrinde): {bukulme[0]:,.0f} Hz = "
               f"{bukulme[0]*60:,.0f} rpm (%{bukulme[0]*60/N0*100:.0f})")
    print("\n".join(sat))
    ad = f"d{d:.0f}" + (f"i{ic:.0f}" if ic else "")
    with open(os.path.join(HERE, f"rotordinamik_{ad}.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(sat) + "\n")
    # Campbell (k = 2e6: O-halkalı yumuşak yatak) ve kritik devir haritası
    fig, axs = plt.subplots(1, 2, figsize=(13, 5))
    for k, ax in ((1e6, axs[0]),):
        kr, oms, tablo, xs = kritikler(d, k, ic)
        rpm = oms * 60 / (2 * math.pi)
        for mod in range(4):
            for yon, st in (("ileri", "-"), ("geri", "--")):
                y = [([f for f, yy, _ in t if yy == yon] + [np.nan] * 8)[mod] * 60 for t in tablo]
                ax.plot(rpm / N0 * 100, np.array(y) / 1e3, st, color=f"C{mod}", lw=1.3, label=f"mod {mod+1} {yon}" if mod < 3 else None)
        ax.plot([0, 130], [0, 1.3 * N0 / 1e3], "k-", lw=1.5, label="1× devir")
        ax.axvspan(60, 105, color="0.9", zorder=0)
        ax.set_ylim(0, 2.5 * N0 / 1e3); ax.set_xlim(0, 130)
        ax.set_xlabel("devir (%)"); ax.set_ylabel("girdap frekansı (krpm)")
        ax.set_title(f"Rotor Campbell — rulman k = {k:.0e} N/m (O-halka yataklı)")
        ax.legend(fontsize=7); ax.grid(alpha=0.3)
    ax = axs[1]
    ks = sorted(harita)
    for mod in (1, 2, 3):
        ax.semilogx(ks, [next((r / N0 * 100 for m, r in harita[k] if m == mod), np.nan) for k in ks], "-o", label=f"kritik {mod}")
    ax.axhspan(60, 105, color="0.9", zorder=0)
    ax.set_xlabel("rulman radyal rijitliği (N/m)"); ax.set_ylabel("kritik devir (% tasarım)")
    ax.set_title("Kritik devir haritası (gri: çalışma aralığı)"); ax.grid(alpha=0.3, which="both"); ax.legend()
    ax.set_ylim(0, 160)
    fig.tight_layout(); fig.savefig(os.path.join(HERE, f"rotordinamik_{ad}.png"), dpi=130)


if __name__ == "__main__":
    main()
