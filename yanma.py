"""Yanma odası ön tasarımı (model jet v3) — hava dağılımı ve iç gömlek (liner) delik boyutları.

Halkasal (annular) yanma odası, CAD: iç gömlek r 16–46 mm, x 60–166 mm (build_turbojet.ps1, Yanma_Odasi).
Yöntem (Lefebvre tipi ön boyutlandırma): delik jet hızı gömlek basınç düşümünden, Cd = 0.6.
Kullanım: py -X utf8 yanma.py   -> yanma_tasarim.txt, yanma_delikler.json (CAD betiği okur)
"""
import json
import math
import os

from cycle import analiz, R
from meanline import kompresor

HERE = os.path.dirname(os.path.abspath(__file__))
MJ3 = dict(m=0.2525, N=103470, D2=0.066, D1t=0.0468, D1h=0.015, Z=24, b2=0.0055, eta_c=0.75,
           b_dif=0.0067, r_dif=0.046, L_mer=0.030, sigma=0.886)
F_STOK = 0.068           # kerosen stokiyometrik yakıt/hava oranı
CD = 0.60
DP_LINER = 0.04          # gömlek basınç düşümü / P3 (toplam 0.05'in çoğu)
R_DIS, R_IC = 46.0, 18.0 # mm, gömlek duvarları

# (bölge, hava payı, x konumu mm, dış delik sayısı, iç delik sayısı)
BOLGELER = [
    ("buharlaştırıcı çubuklar (6 adet, kubbe)", 0.10, 60.0, 0, 0),
    ("birincil delikler", 0.15, 74.0, 6, 6),
    ("ikincil delikler", 0.15, 100.0, 6, 6),
    ("seyreltme delikleri", 0.45, 135.0, 6, 6),
    ("duvar soğutma (küçük delikler, CAD'de yok)", 0.15, None, 0, 0),
]


def main():
    c = kompresor(**MJ3)
    cyc = analiz(PR_c=c["PR"], TIT=1000.0, eta_c=0.75, eta_t=0.80, m_air=MJ3["m"], N_rpm=MJ3["N"],
                 sigma=c["sigma"], mu=1.04, dp_b=0.05)
    m, f, T3, P3 = MJ3["m"], cyc["f"], cyc["T2"], cyc["P2"]
    rho3 = P3 / (R * T3)
    dP = DP_LINER * P3
    Vj = math.sqrt(2 * dP / rho3)
    phi = f / F_STOK
    out = []
    def p(s=""):
        print(s); out.append(s)
    p("YANMA ODASI ÖN TASARIMI — model jet v3")
    p(f"  Hava debisi {m:.4f} kg/s, yakıt {f*m*1e3:.2f} g/s (f = {f:.4f}, genel φ = {phi:.3f})")
    p(f"  Giriş T3 = {T3:.1f} K, P3 = {P3/1e5:.3f} bar, ρ3 = {rho3:.3f} kg/m³")
    p(f"  Gömlek basınç düşümü %{DP_LINER*100:.0f} → delik jet hızı {Vj:.1f} m/s (Cd = {CD})")
    p("")
    p(f"  {'bölge':<44}{'pay':>6}{'x mm':>7}{'kümülatif φ':>13}{'dış delik':>16}{'iç delik':>16}")
    kum = 0.0
    delikler = []
    for ad, pay, x, nd, ni in BOLGELER:
        kum += pay
        phi_yerel = f / (F_STOK * kum)
        dis = ic = ""
        if nd or ni:
            A = pay * m / (CD * rho3 * Vj)                        # toplam delik alanı
            pd = R_DIS / (R_DIS + R_IC)                           # çevre oranında dağıt
            dd = math.sqrt(4 * A * pd / (math.pi * nd)) * 1e3
            di = math.sqrt(4 * A * (1 - pd) / (math.pi * ni)) * 1e3
            dis, ic = f"{nd} × Ø{dd:.2f}", f"{ni} × Ø{di:.2f}"
            delikler.append(dict(bolge=ad, x=x, dis_n=nd, dis_d=round(dd, 2), ic_n=ni, ic_d=round(di, 2)))
        p(f"  {ad:<44}{pay*100:>5.0f}%{(f'{x:.0f}' if x else '-'):>7}{phi_yerel:>13.2f}{dis:>16}{ic:>16}")
    p("")
    p("  Notlar:")
    p("  - Birincil bölge φ ≈ 1 (kararlı alev); seyreltme sonunda φ = genel değer, çıkış 1000 K.")
    p("  - Buharlaştırıcı çubuklar: 6 adet, iç çap ~3 mm (6-katlı düzen: EO6 kanat modlarından %20+ uzak; 12/15 delik EO12/EO15 kanat modlarına çok yakındı, campbell.py), yakıt çubuğa püskürtülür ve hava ile ısınarak buharlaşır.")
    p("  - Duvar soğutma havası (%15) için gömleğe Ø0.8–1.0 mm sıra delikler gerekir (üretimde lazer/EDM).")
    with open(os.path.join(HERE, "yanma_tasarim.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(out) + "\n")
    with open(os.path.join(HERE, "yanma_delikler.json"), "w", encoding="utf-8") as fh:
        json.dump(delikler, fh, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
