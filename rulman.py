"""Rulman seçimi ve yük/ömür tahmini — model jet v3 (2 × 608 hibrit seramik, O-halka yataklı).

Eksenel itki: çark ön yüzü (giriş/göz bölgesi düşük basınç) ile arka disk yüzü (difüzör basıncı) farkı öne çeker;
türbin rotor basınç düşümü geriye iter. Basitleştirilmiş tahmin (labirent conta, disk arkası havalandırma yok).
Kullanım: py -X utf8 rulman.py -> rulman.txt
"""
import math

N = 103470.0
d, D, B = 8.0, 22.0, 7.0                 # 608
C_din, C_stat = 3300.0, 1370.0           # N, katalog (çelik bilyalı derin oluklu; hibrit açısal temas benzer)
m_rotor = 0.181 + 0.099 + 0.128          # kg (CAD: mil + çark + türbin)


def main():
    om = 2 * math.pi * N / 60
    s = ["RULMAN SEÇİMİ — 2 × 608 (Ø8 × Ø22 × 7) hibrit seramik açısal temaslı, ön yüklü, O-halka yataklı"]
    dm = (d + D) / 2
    s.append(f"  n·dm = {N*dm/1e6:.2f}×10⁶ mm·rpm  (çelik bilya sınırı ~0.6×10⁶; hibrit Si3N4 + yakıt-yağ ile katalog ~1.2×10⁶)")
    s.append("  -> HİBRİT ŞART ve katalog sınırının ÜZERİNDE. Model jetlerde 608 hibrit bu seviyede (~1.6×10⁶) kullanılır")
    s.append("     ama ömür kısalır. Alternatif: 606 hibrit (Ø6×Ø17×6, n·dm 1.19×10⁶) — Ø6 muylu gerektirir (mil gerilmesi")
    s.append("     ve rotor dinamiği yeniden kontrol edilmeli). Bu tasarımda 608 korunup kısa bakım aralığı kabul edildi.")
    # radyal yükler: ağırlık + G2.5 artık dengesizlik
    W = m_rotor * 9.81
    F_unb = sum(m * 2.5e-3 * om for m in (0.099, 0.128))       # e·ω = 2.5 mm/s (G2.5)
    s.append(f"  radyal: ağırlık {W:.1f} N + artık dengesizlik (G2.5) {F_unb:.1f} N -> rulman başına ~{(W+F_unb)/2:.1f} N")
    # eksenel itki (öne pozitif)
    A_c = math.pi * (0.033 ** 2 - 0.006 ** 2)
    F_c = (1.75e5 - 1.35e5) * A_c           # arka disk 1.75 bar, ön yüz ortalama ~1.35 bar
    A_t = math.pi * (0.0319 ** 2 - 0.0193 ** 2)
    F_t = (1.55e5 - 1.29e5) * A_t           # türbin rotor basınç düşümü (geriye)
    F_net = F_c - F_t
    on_yuk = 20.0
    s.append(f"  eksenel: çark {F_c:.0f} N öne, türbin {F_t:.0f} N geriye -> net {F_net:.0f} N öne (+ yay ön yükü {on_yuk:.0f} N)")
    Fa = abs(F_net) + on_yuk
    Fr = (W + F_unb) / 2
    P = 0.44 * Fr + 1.0 * max(Fa, 0)       # açısal temas ~15°, e < Fa/Fr
    L10 = (C_din / P) ** 3 * 1e6 / (N * 60)
    s.append(f"  eşdeğer yük P ≈ {P:.0f} N (öndeki itki rulmanı)  ->  katalog L10 ≈ {L10:,.0f} saat")
    s.append(f"  statik emniyet C0/P = {C_stat/P:.1f}")
    s.append("  Gerçek ömür yağlama ve sıcaklıkla sınırlı: arka rulman ~150–200 °C, yakıt + %5 türbin yağı sisi ile")
    s.append("  pratik bakım aralığı ~25–50 çalışma saati (model jet uygulaması).")
    s.append("  Öneriler: arka rulmana yakıt-yağ beslemesi ve ısı kalkanı; çark arkasına labirent conta + havalandırma")
    s.append(f"  deliği (eksenel itkiyi ~{F_net/2:.0f} N'a düşürür); ön yük yayı 15–25 N; O-halka (Viton) yatak, k ≈ 1×10⁶ N/m.")
    s.append("  Rotor dinamiği (rotordinamik.py): O-halka k ≤ 2×10⁶ N/m şart — sert yataklamada (1–3×10⁷) rijit gövde")
    s.append("  kritikleri %61–99 devire, yani çalışma aralığına kayar.")
    print("\n".join(s))
    with open("rulman.txt", "w", encoding="utf-8") as fh:
        fh.write("\n".join(s) + "\n")


if __name__ == "__main__":
    main()
