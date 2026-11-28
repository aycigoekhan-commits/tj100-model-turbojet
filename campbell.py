"""Campbell diyagramı — çark ve türbin (fem_rotor.py modal_analiz, döngüsel simetri ND0).

Uyarım kaynakları (motor devri katları, EO):
  çark: 17 (kanatlı difüzör kanatları — potansiyel akış etkileşimi), 1–4 (düşük katlar: dengesizlik, giriş bozulması)
  türbin: 21 (NGV kanat izleri), 3 (kuyruk konisi destek kolları), 6 (buharlaştırıcı / sıcak nokta), 1–4
Çalışma aralığı: %40–105 devir. Rezonans: frekans çizgisi bir EO çizgisini bu aralıkta keserse (±%5 pay).
Kısıt: yalnız ND0 (eş fazlı) modlar; diğer düğüm çaplarında kanat modları genelde birkaç % içinde kümelenir.
Kullanım: py -X utf8 campbell.py  -> fea/campbell.txt, fea/campbell_carki.png, fea/campbell_turbin.png
"""
import os

import numpy as np

import sys
import fem_rotor as fr

OUT = fr.OUT
N0 = fr.RPM
DEVIRLER = [0, 0.4 * N0, 0.7 * N0, 1.0 * N0, 1.05 * N0]
# yalnız SABİT kaynaklar (rotor kendi kanat sayısıyla kendini uyarmaz)
# türbin: yanma odası 5'li düzen (5 çubuk, 15 dış + 5 iç delik) -> EO5, EO15; NGV 21; kuyruk kolları 3
UYARIM = {"carki": [1, 2, 3, 4, 17], "turbin_in713c": [1, 2, 3, 4, 5, 15, 21]}
UYARIM["carki_v5"] = UYARIM["carki"] + [6]          # v5: difüzör 6 bağlantı kolu (EO6) -> 4 kola geçildi
# v5 son düzen: 6 buharlaştırıcı + 6/6 delik (EO6), soğutma delikleri 12/24, NGV 23, kuyruk kolları + pimler 3
UYARIM["turbin_v5"] = [1, 2, 3, 4, 6, 22, 23, 24]   # iç soğutma 12 -> 22 delik (EO12 rölantide mod 2 idi)
AD = {"carki": "Kompresör çarkı (7075-T6)", "turbin_in713c": "Türbin (Inconel 713C)",
      "carki_v5": "Kompresör çarkı v5, arka göbekli (7075-T6)", "turbin_v5": "Türbin v5 (Inconel 713C), son stator düzeni"}


def main():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    sat = ["CAMPBELL ANALİZİ (ND0 modları, merkezkaç sertleşmesi + spin yumuşaması dahil)"]
    adlar = sys.argv[1:] or ("carki", "turbin_in713c")
    for ad in adlar:
        res = fr.coz(ad, modal=True, rpms=DEVIRLER)
        rp = np.array([x[0] for x in res])
        F = np.array([x[1] for x in res])                 # (n_devir, n_mod)
        tip = res[-2][2]
        sat.append(f"\n{AD[ad]}")
        sat.append("  mod  " + "".join(f"{r/1e3:>9.0f}k" for r in rp) + "  tip (tasarım devrinde)")
        for j in range(F.shape[1]):
            sat.append(f"  {j+1:>3}  " + "".join(f"{F[i, j]/1e3:>9.1f}k" for i in range(len(rp))) + f"  {tip[j]}")
        # kesişimler
        kes = []
        for eo in UYARIM[ad]:
            for j in range(F.shape[1]):
                g = F[:, j] - eo * rp / 60
                for i in range(len(rp) - 1):
                    if g[i] * g[i + 1] < 0:
                        rr = rp[i] + (rp[i + 1] - rp[i]) * g[i] / (g[i] - g[i + 1])
                        if 0.35 * N0 <= rr <= 1.10 * N0:
                            kes.append((eo, j + 1, rr))
        if kes:
            for eo, j, rr in kes:
                durum = "ÇALIŞMA ARALIĞINDA" if 0.40 * N0 <= rr <= 1.05 * N0 else "aralık kenarında"
                sat.append(f"  ! EO{eo} × mod {j}: {rr:,.0f} rpm (%{rr/N0*100:.0f}) — {durum}")
        else:
            sat.append("  Çalışma aralığında (%40–105) hiçbir uyarım çizgisi bir doğal frekansı kesmiyor.")
        # pay: en yakın EO çizgisine tasarım devrinde uzaklık
        i0 = list(rp).index(1.0 * N0)
        for eo in UYARIM[ad]:
            fe = eo * N0 / 60
            j = int(np.argmin(np.abs(F[i0] - fe)))
            sat.append(f"  EO{eo:<3} tasarım devrinde {fe/1e3:6.1f} kHz; en yakın mod {j+1} {F[i0, j]/1e3:6.1f} kHz "
                       f"(fark %{(F[i0, j]/fe - 1)*100:+.0f})")
        fig, ax = plt.subplots(figsize=(8, 6))
        x = rp / N0 * 100
        for j in range(F.shape[1]):
            ax.plot(x, F[:, j] / 1e3, "-o", ms=3, color="tab:blue" if tip[j] == "kanat" else "tab:green", lw=1.2)
        xs = np.linspace(0, 110, 50)
        for eo in UYARIM[ad]:
            ax.plot(xs, eo * xs / 100 * N0 / 60 / 1e3, "--", color="tab:red", lw=0.8)
            yy = eo * 110 / 100 * N0 / 60 / 1e3
            if yy < F.max() / 1e3 * 1.15:
                ax.text(110, yy, f" EO{eo}", fontsize=8, color="tab:red", va="center")
        ax.axvspan(40, 105, color="0.9", zorder=0)
        ax.set_ylim(0, F.max() / 1e3 * 1.15)
        ax.set_xlim(0, 118)
        ax.set_xlabel("devir (% tasarım, 100 % = 103 470 rpm)"); ax.set_ylabel("frekans (kHz)")
        ax.set_title(f"Campbell — {AD[ad]}  (mavi: kanat modu, yeşil: disk modu; gri: çalışma aralığı)")
        ax.grid(alpha=0.3)
        fig.tight_layout(); fig.savefig(os.path.join(OUT, f"campbell_{ad}.png"), dpi=130)
    print("\n".join(sat))
    with open(os.path.join(OUT, "campbell" + ("_" + "_".join(sys.argv[1:]) if sys.argv[1:] else "") + ".txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(sat) + "\n")


if __name__ == "__main__":
    main()
