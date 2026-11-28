"""Tasarım dışı çalışma — model jet v3 motor eşleştirmesi (çalışma çizgisi, rölanti, kendi kendini sürdürme).

Bileşen modelleri:
  Kompresör (yarı ampirik harita, CFD ile ayarlı):
    radyal kanat -> özgül iş debiden bağımsız: w = σ·μ·U2² (σ = 0.886, 3B Euler CFD)
    tasarım debisi devirle orantılı m_d(N) = m0·N/N0; verim m/m_d etrafında parabol
    boğulma debisi m_ch = 1.11·m_d (CFD: 0.281/0.2525), surge sınırı m_s = 0.80·m_d (CFD: 2.07 bar'da çöküş)
  Türbin: lüle gibi debi kapasitesi m√T03/P03 = A_t·Φ(PR_t), η_t = 0.80 sabit (iyimser)
  Nozul: yakınsak, A5 sabit, aynı kapasite denklemi
  Kapasite alanları tasarım noktasında (103 470 rpm, 0.2525 kg/s, 1000 K) çevrimden ayarlanır.
Her devirde bilinmeyenler (m, TIT, PR_t) üç denklemle çözülür: türbin kapasitesi, güç dengesi, nozul kapasitesi.
Kullanım: py -X utf8 offdesign.py  -> offdesign_sonuclar.txt, offdesign_harita.png, offdesign_performans.png
"""
import math
import os

import numpy as np
from scipy.optimize import fsolve

from cycle import analiz, cp_a, g_a, cp_g, g_g, R, T0, P0
from meanline import kompresor

HERE = os.path.dirname(os.path.abspath(__file__))
N0, M0, TIT0 = 103470.0, 0.2525, 1000.0
D2, SIGMA, MU = 0.066, 0.886, 1.04
ETA_PK, ETA_T, ETA_M, ETA_B, DP_B, LHV = float(os.environ.get("ETA_PK", 0.73)), 0.80, 0.98, 0.90, 0.05, 43e6   # v5: hex RANS η_c ≈ 0.73
# Boğulma ve surge debileri (m_d katı), 3B Euler CFD ile iki devirde ayarlı, devirle doğrusal:
#   %100 (101-103k rpm): boğulma 1.11, surge 0.80   |   %70 (72 429 rpm): boğulma ≥1.27, surge 0.74
def CH_(N):
    return 1.11 + 0.533 * (1 - N / N0)


def SU_(N):
    return 0.80 - 0.20 * (1 - N / N0)


CH, SU = 1.11, 0.80                  # tasarım devrindeki değerler (geriye uyumluluk)


# ---------------------------------------------------------------- kompresör haritası
def m_d(N):
    return M0 * N / N0


def eta_c(m, N):
    """x = m/m_d: x ≥ 1'de boğulmaya doğru hızlı düşüş (x = CH'de tepe değerin %55'i),
    x < 1'de yavaş düşüş (surge sınırında tepe değerin ~%98'i)."""
    x = m / m_d(N)
    pk = ETA_PK - 0.10 * (1 - N / N0) ** 2
    if x >= 1:
        e = pk * (1 - 0.45 * ((x - 1) / (CH_(N) - 1)) ** 2)
    else:
        e = pk * (1 - 0.5 * (1 - x) ** 2)
    return max(e, 0.05)


def is_c(m, N):
    """Radyal kanat: özgül iş debiden bağımsız, düşük debide geri akış/disk sürtünmesi ile artar."""
    x = m / m_d(N)
    U2 = math.pi * D2 * N / 60
    mu = MU * (1 + 0.30 * max(1 - x, 0))
    return SIGMA * mu * U2 ** 2


def PR_c(m, N):
    w = is_c(m, N)
    # düşük debide artan işin bir kısmı kayıp (yalnız MU kısmı basınca dönüşür)
    U2 = math.pi * D2 * N / 60
    w_yararli = SIGMA * MU * U2 ** 2 * (1 + 0.15 * max(1 - m / m_d(N), 0))
    return (1 + eta_c(m, N) * w_yararli / (cp_a * T0)) ** (g_a / (g_a - 1)), w


# ---------------------------------------------------------------- kapasite fonksiyonu
def Phi(pr, g):
    """m√T0/(A·P0) bir lüle için, pr = P0/p_çıkış (boğulmada sabit)."""
    kr = ((g + 1) / 2) ** (g / (g - 1))
    if pr <= 1.0:
        return 0.0
    pi = 1 / min(pr, kr)
    return math.sqrt(2 * g / (R * (g - 1)) * (pi ** (2 / g) - pi ** ((g + 1) / g)))


def yakit(T3, T4):
    return cp_g * (T4 - T3) / (ETA_B * LHV - cp_g * T4)


def tasarim_kalibre():
    c = kompresor(m=M0, N=N0, D2=D2, D1t=0.0468, D1h=0.015, Z=24, b2=0.0055, eta_c=ETA_PK, sigma=SIGMA, mu=MU)
    cyc = analiz(PR_c=c["PR"], TIT=TIT0, eta_c=ETA_PK, eta_t=ETA_T, m_air=M0, N_rpm=N0, sigma=SIGMA, mu=MU, dp_b=DP_B)
    P03 = cyc["P2"] * (1 - DP_B)
    PRt = P03 / cyc["P4"]
    mg = M0 * (1 + cyc["f"])
    At = mg * math.sqrt(TIT0) / (P03 * Phi(PRt, g_g))
    A5 = mg * math.sqrt(cyc["T4"]) / (cyc["P4"] * Phi(cyc["P4"] / P0, g_g))
    return At, A5, cyc


AT, A5, CYC0 = tasarim_kalibre()


def denklemler(xv, N):
    m, TIT, PRt = xv
    PRc, w = PR_c(m, N)
    T3 = T0 + w / cp_a
    f = yakit(T3, TIT)
    mg = m * (1 + f)
    P03 = P0 * PRc * (1 - DP_B)
    e1 = mg * math.sqrt(TIT) / P03 - AT * Phi(PRt, g_g)
    dTt = TIT * ETA_T * (1 - PRt ** (-(g_g - 1) / g_g))
    e2 = (m * w) - ETA_M * mg * cp_g * dTt
    T04, P04 = TIT - dTt, P03 / PRt
    e3 = mg * math.sqrt(T04) / P04 - A5 * Phi(P04 / P0, g_g)
    return [e1 / (AT * 1e-3 + 1e-12) * 1e-3, e2 / 1e4, e3 / (A5 * 1e-3) * 1e-3]


def nokta(N, tahmin):
    sol, info, ier, msg = fsolve(denklemler, tahmin, args=(N,), full_output=True, xtol=1e-10)
    m, TIT, PRt = sol
    PRc, w = PR_c(m, N)
    T3 = T0 + w / cp_a
    f = yakit(T3, TIT)
    mg = m * (1 + f)
    P03 = P0 * PRc * (1 - DP_B)
    dTt = TIT * ETA_T * (1 - PRt ** (-(g_g - 1) / g_g))
    T04, P04 = TIT - dTt, P03 / PRt
    # nozul
    kr = ((g_g + 1) / 2) ** (g_g / (g_g - 1))
    NPR = P04 / P0
    if NPR >= kr:
        T5 = T04 * 2 / (g_g + 1); V5 = math.sqrt(g_g * R * T5); P5 = P04 / kr
    else:
        T5 = T04 * (P0 / P04) ** ((g_g - 1) / g_g); V5 = math.sqrt(2 * cp_g * (T04 - T5)); P5 = P0
    F = mg * V5 + (P5 - P0) * A5
    # surge payı: aynı devirde surge çizgisindeki basınç oranı / debi
    ms = SU_(N) * m_d(N)
    PRs, _ = PR_c(ms, N)
    SM = (PRs / ms) / (PRc / m) - 1
    ok = ier == 1 and max(abs(v) for v in denklemler(sol, N)) < 1e-6
    return dict(N=N, m=m, TIT=TIT, PRt=PRt, PRc=PRc, eta=eta_c(m, N), x=m / m_d(N), f=f, mf=f * m, F=F,
                TSFC=f * m / F * 3.6e6 if F > 0 else float("nan"), T04=T04, SM=SM, ok=ok)


def main():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    out = []
    def p(s=""):
        print(s); out.append(s)
    p("TASARIM DIŞI ÇALIŞMA — model jet v3 (yarı ampirik kompresör haritası, CFD ayarlı)")
    p(f"  Kapasite alanları (tasarımdan): türbin A_t = {AT*1e4:.2f} cm², nozul A5 = {A5*1e4:.2f} cm² "
      f"(çevrim A5 {CYC0['A5']*1e4:.2f})")
    p("")
    p(f"  {'N %':>5}{'rpm':>9}{'m kg/s':>9}{'m/m_d':>7}{'PR_c':>7}{'η_c':>6}{'TIT K':>8}{'EGT K':>8}"
      f"{'yakıt g/s':>10}{'itki N':>8}{'TSFC':>8}{'surge %':>9}")
    sonuc = []
    tahmin = [M0, TIT0, CYC0["P2"] * (1 - DP_B) / CYC0["P4"]]
    onceki = None
    # 105 -> 30 %, 1 % adımlarla süreklilik (yalnız 5 %'lik noktalar yazdırılır)
    for yuzde in np.arange(105, 29, -1):
        N = N0 * yuzde / 100
        if onceki:                                   # önceki iki noktadan doğrusal öngörü
            tahmin = [2 * a - b for a, b in zip(onceki[0], onceki[1])] if onceki[1] else onceki[0]
        r = nokta(N, tahmin)
        if not r["ok"]:
            r = nokta(N, onceki[0] if onceki else tahmin)
        if not r["ok"]:
            p(f"  {yuzde:5.0f}  çözüm bulunamadı (motor bu devirde dengeye gelmiyor)")
            break
        if r["TIT"] > 1700:
            p(f"  {yuzde:5.0f}  TIT > 1700 K — motor bu devirde kendini sürdüremez, tarama durdu")
            break
        x = [r["m"], r["TIT"], r["PRt"]]
        onceki = (x, onceki[0] if onceki else None)
        if yuzde % 5:
            continue
        sonuc.append((yuzde, r))
        p(f"  {yuzde:5.0f}{N:9.0f}{r['m']:9.4f}{r['x']:7.3f}{r['PRc']:7.3f}{r['eta']:6.3f}{r['TIT']:8.0f}"
          f"{r['T04']:8.0f}{r['mf']*1e3:10.2f}{r['F']:8.1f}{r['TSFC']:8.1f}{r['SM']*100:9.1f}")
    p("")
    # rölanti ve kendi kendini sürdürme
    tits = [(y, r["TIT"]) for y, r in sonuc]
    tmin = min(tits, key=lambda t: t[1])
    p(f"  En düşük TIT: %{tmin[0]:.0f} devirde {tmin[1]:.0f} K")
    lim = 1100.0
    alt = [y for y, r in sonuc if r["TIT"] <= lim]
    p(f"  TIT ≤ {lim:.0f} K kalan en düşük devir: %{min(alt):.0f}  (kendi kendini sürdürme tahmini; "
      f"η_t sabit varsayıldığı için iyimser)")
    guvenli = [y for y, r in sonuc if r["SM"] >= 0.10 and r["TIT"] <= 1000]
    rol = next(r for y, r in sonuc if y == min(guvenli))
    p(f"  Surge payı ≥ %10 ve TIT ≤ 1000 K olan en düşük devir (rölanti önerisi): %{min(guvenli):.0f} "
      f"({rol['N']:.0f} rpm), itki {rol['F']:.1f} N, yakıt {rol['mf']*1e3:.2f} g/s")
    sm0 = [y for y, r in sonuc if r["SM"] < 0]
    if sm0:
        p(f"  Çalışma çizgisi surge sınırını ~%{max(sm0):.0f} devrin altında geçiyor -> ilk çalıştırma bu bölgeden"
          f" hızlı geçilmeli (yüksek marş motoru devri) ya da kompresör çıkışında tahliye valfi gerekir")
    with open(os.path.join(HERE, "offdesign_sonuclar.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(out) + "\n")

    # ---- harita grafiği
    fig, ax = plt.subplots(figsize=(8, 6))
    for y in (50, 60, 70, 80, 90, 100, 105):
        N = N0 * y / 100
        ms = np.linspace(SU_(N) * m_d(N), CH_(N) * m_d(N), 40)
        ax.plot(ms, [PR_c(m, N)[0] for m in ms], color="0.6", lw=1)
        ax.text(ms[-1], PR_c(ms[-1], N)[0], f" %{y}", fontsize=8, color="0.4", va="center")
    Ns = np.linspace(0.45, 1.05, 30) * N0
    ax.plot([SU_(N) * m_d(N) for N in Ns], [PR_c(SU_(N) * m_d(N), N)[0] for N in Ns], "r--", label="surge sınırı (CFD ayarlı)")
    ax.plot([CH_(N) * m_d(N) for N in Ns], [PR_c(CH_(N) * m_d(N), N)[0] for N in Ns], "k:", label="boğulma (CFD ayarlı)")
    ax.plot([r["m"] for _, r in sonuc], [r["PRc"] for _, r in sonuc], "b-o", ms=4, label="motor çalışma çizgisi")
    ax.plot([M0], [PR_c(M0, N0)[0]], "k*", ms=12, label="tasarım noktası")
    # CFD noktaları (Euler: viskoz kayıp yok -> haritanın üstünde kalır)
    ax.plot([0.2757, 0.266, 0.2378], [1.441, float("nan"), 2.530], "gs", label="3B Euler CFD, 101 674 rpm")
    ax.plot([0.243], [2.645], "g^", label="3B Euler CFD, 103 470 rpm")
    ax.plot([0.2244, 0.1933, 0.1719, 0.135], [1.556, 1.603, 1.642, 1.697], "mD-", ms=5, label="3B Euler CFD, %70 hız eğrisi")
    ax.plot([0.069], [1.722], "mx", ms=9, label="%70: akış çöküşü (stall/surge)")
    ax.set_xlabel("hava debisi (kg/s)"); ax.set_ylabel("toplam basınç oranı")
    ax.set_title("Kompresör haritası (yarı ampirik) ve motor çalışma çizgisi")
    ax.grid(alpha=0.3); ax.legend(fontsize=8, loc="upper left")
    fig.tight_layout(); fig.savefig(os.path.join(HERE, "offdesign_harita.png"), dpi=130)

    fig, axs = plt.subplots(2, 2, figsize=(10, 7))
    yy = [y for y, _ in sonuc]
    for a, key, lab in ((axs[0, 0], "F", "itki (N)"), (axs[0, 1], "TIT", "türbin giriş sıcaklığı (K)"),
                        (axs[1, 0], "mf", "yakıt debisi (kg/s)"), (axs[1, 1], "SM", "surge payı (-)")):
        a.plot(yy, [r[key] for _, r in sonuc], "b-o", ms=3)
        a.set_xlabel("devir (% tasarım)"); a.set_ylabel(lab); a.grid(alpha=0.3)
    axs[1, 1].axhline(0.15, color="r", ls="--", lw=1)
    fig.suptitle("Model jet v3 — tasarım dışı performans")
    fig.tight_layout(); fig.savefig(os.path.join(HERE, "offdesign_performans.png"), dpi=130)


if __name__ == "__main__":
    main()
