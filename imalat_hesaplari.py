"""v5 imalat modeli için mekanik hesaplar -> imalat_hesaplari.txt
  1) Rotor sıkma kuvveti ve somun torku (sürtünmeyle tork aktarımı, E3)
  2) Isıl genleşmede ön yük değişimi
  3) O-halka yataklama (E5): kanal ölçüleri, sıkıştırma, rijitlik sınırı (rotordinamik.py ile)
  4) Çark uç boşluğu eksenel tolerans zinciri ve ayar pulu seçimi (E8)
  5) Çark mil deliğinde merkezkaç büyüme ve merkezleme
  6) Balans sınırları (ISO 21940 G2.5)
  7) Yanma odası duvar soğutma delikleri hava payı
Kullanım: py -X utf8 imalat_hesaplari.py
"""
import math
import os

import cycle
import rotordinamik as rd

HERE = os.path.dirname(os.path.abspath(__file__))
N = 103470.0
W = 2 * math.pi * N / 60
sat = []


def yaz(s=""):
    sat.append(s)
    print(s)


# ------------------------------------------------------------------ 1) sıkma kuvveti
a = cycle.analiz(2.49, 1000, 0.73, 0.80, m_air=0.2525)
P_t = a["P_turb"]
T_t = P_t / W
mu = 0.15                                   # çelik/nikel, kuru yüzey (temkinli)
ri, ro = 4.0, 6.5                           # mm, somun/burç temas halkası
r_m = 2 / 3 * (ro ** 3 - ri ** 3) / (ro ** 2 - ri ** 2) / 1e3
SF = 2.0
F_req = SF * T_t / (mu * r_m * 2)           # iki sürtünme yüzeyi (somun + ara burç)
K_nut = 0.20                                # dişli bağlantı tork katsayısı (yağsız)
d = 0.008
F_sec = math.ceil(F_req / 500) * 500
T_nut = K_nut * F_sec * d
A_s = 41.0e-6                               # M8x0.75 gerilme kesiti, m²
yaz("1) ROTOR SIKMA (sürtünmeyle tork aktarımı)")
yaz(f"   Türbin gücü {P_t/1e3:.1f} kW, tork {T_t:.2f} N·m @ {N:,.0f} d/dk")
yaz(f"   Temas halkası Ø{2*ri:.0f}/Ø{2*ro:.0f} mm, etkin yarıçap {r_m*1e3:.2f} mm, μ = {mu}, 2 yüzey, emniyet {SF}")
yaz(f"   Gerekli sıkma kuvveti {F_req:,.0f} N -> seçilen {F_sec:,.0f} N")
yaz(f"   Somun torku (K = {K_nut}) ≈ {T_nut:.1f} N·m; mil diş kesitinde gerilme {F_sec/A_s/1e6:.0f} MPa "
    f"(4340 ıslah akma ~900 MPa, 400 °C'de ~700 MPa)")
yaz("   Arka somun: Inconel 718 ya da A-286 (400 °C'de gevşeme direnci); ön somun 4340. Diş kilidi: yüksek sıcaklık")
yaz("   sıvısı yerine somun ucunda ezme/kilit pulu (sıcaklık > 250 °C).")

# ------------------------------------------------------------------ 2) ısıl ön yük değişimi (arka yığın)
yaz("\n2) ISIL GENLEŞME İLE ÖN YÜK DEĞİŞİMİ (arka yığın: omuz x176 -> somun x197.5)")
kalem = [  # (ad, uzunluk mm, α 1/K, ΔT mil K, ΔT parça K)
    ("rulman iç bileziği + burç", 7.5, 12.5e-6, 130, 130),
    ("türbin göbeği (713C)", 14.0, 12.4e-6, 380, 430),
]
a_mil = 13.5e-6
dL = 0.0
for ad, L, al, dtm, dtp in kalem:
    d_mil = a_mil * L * dtm
    d_par = al * L * dtp
    dL += d_par - d_mil
    yaz(f"   {ad:<28} mil +{d_mil*1e3:.1f} µm, parça +{d_par*1e3:.1f} µm")
E_s = 200e9 * 0.85                          # sıcakta E
k_mil = E_s * math.pi * 0.004 ** 2 / 0.0215
k_yig = 3 * k_mil
k_ef = 1 / (1 / k_mil + 1 / k_yig)
dF = dL / 1e3 * k_ef
yaz(f"   Net yığın uzaması − mil uzaması = {dL*1e3:+.1f} µm -> ön yük değişimi {dF:+,.0f} N "
    f"(k_ef {k_ef/1e6:.0f} N/µm)")
yaz(f"   Sıcakta E düşüşü (%15) ile ön yük ~{F_sec*0.85:,.0f} N + {dF:,.0f} N = {F_sec*0.85+dF:,.0f} N "
    f"(gerekli {F_req:,.0f} N) -> {'YETERLİ' if F_sec*0.85+dF >= F_req else 'YETERSİZ'}")

# ------------------------------------------------------------------ 3) O-halka
yaz("\n3) O-HALKALI RULMAN YATAKLAMASI")
D_b, D_yuva, D_kanal, kord = 22.0, 22.1, 23.7, 1.0
derin = (D_kanal - D_b) / 2
sik = (kord - derin) / kord
yaz(f"   Yuva Ø{D_yuva} (rulman Ø{D_b} ile {(D_yuva-D_b)/2*1e3:.0f} µm radyal boşluk), kanal dip Ø{D_kanal}, genişlik 1.4 mm")
yaz(f"   O-halka 22 × 1 FKM (Viton) 75 ShA: kanal derinliği {derin:.2f} mm -> sıkıştırma %{sik*100:.0f} (hedef %10–20)")
P = [(58.5, 174, 20.0, 14.0)]
tab = []
for k in (5e5, 1e6, 2e6, 3e6, 6e6):
    kr = [r / N * 100 for r in rd.ozdeger_tara(P, k, x_rul=(54.0, 179.5))]
    tab.append((k, kr))
    yaz(f"   k = {k:.0e} N/m: kritikler " + ", ".join(f"%{v:.0f}" for v in kr))
yaz("   Tahmini rijitlik (2 O-halka): 0.5–2×10⁶ N/m. Rijit gövde kritikleri ≤ %35 (marşta geçilir), bükülme ≥ %125.")
yaz("   Sınır: k ≤ 3×10⁶ N/m (üstünde rijit gövde modları rölanti bölgesine yaklaşır). İlk montajda statik ölçüm:")
yaz("   rulmana 20 N radyal yük, komparatörle sehim ölçülür; k = 20 N / sehim (beklenen 10–40 µm).")

# ------------------------------------------------------------------ 4) uç boşluğu tolerans zinciri
yaz("\n4) ÇARK UÇ BOŞLUĞU (çıkış, eksenel) TOLERANS ZİNCİRİ — nominal 0.40 mm")
zincir = [  # (halka, tolerans ± mm)
    ("Difüzör plakası arka yüz -> kanat ucu (41.5 + 6.45 + 1.0 kalınlık)", 0.02),
    ("Tünel flanş yüzü -> segman kanalı ön yüzü", 0.02),
    ("Segman kalınlığı (DIN 472, 1.0 mm)", 0.03),
    ("608 rulman genişliği (0/−0.12 -> ±0.06)", 0.06),
    ("Rulman eksenel boşluğu (ön yük altında)", 0.01),
    ("Çark göbek yüzü -> kanat çıkış kenarı (14.5 mm)", 0.02),
    ("Kapak ön duvar iç yüzü düzlemselliği", 0.02),
]
wc = sum(t for _, t in zincir)
rss = math.sqrt(sum(t * t for _, t in zincir))
for ad, t in zincir:
    yaz(f"   ±{t:.2f}  {ad}")
yaz(f"   En kötü durum ±{wc:.2f} mm, istatistiksel (RSS) ±{rss:.2f} mm -> ayar pulu olmadan boşluk "
    f"{0.40-wc:.2f}–{0.40+wc:.2f} mm (kabul edilemez)")
yaz("   Ayar pulu (ön, nominal 0.50 mm, 0.30–0.70 mm takım, 0.02 mm adım): çark somun torku verilmeden takılır,")
yaz("   boşluk çark çıkışında 4 noktadan sentil/derinlik mikrometresiyle ölçülür, pul = 0.50 + (ölçülen − 0.40).")
yaz("   Kalan belirsizlik ±0.03 mm (ölçüm + pul adımı).")
yaz("   Radyal merkezleme zinciri: rulman yuvaları ↔ tünel ön pilotu (tek bağlama, ≤ 0.01) ↔ difüzör deliği (H7/g6)")
yaz("   ↔ difüzör kol uçları R51.6 ↔ kapak manşonu (H7/g6) ↔ örtü konturu (tek bağlama, ≤ 0.01) -> toplam ≤ 0.05 mm.")

# ------------------------------------------------------------------ 5) çark deliği büyümesi
yaz("\n5) ÇARK MİL DELİĞİ MERKEZKAÇ BÜYÜMESİ")
s_th = 200e6                                 # FEA v5: delik bölgesi %99.5 von Mises ≈ çevresel gerilme
u = s_th / 71.7e9 * 4.0
F_unb = 0.104 * u / 1e3 * W ** 2
yaz(f"   Delik çevresel gerilmesi ~{s_th/1e6:.0f} MPa -> radyal büyüme {u*1e3:.0f} µm (çapta {2*u*1e3:.0f} µm): k5/H5 sıkı geçme")
yaz(f"   devirde açılır. Merkezleme sıkma yüzeylerinin sürtünmesiyle korunur: {u*1e3:.0f} µm kaçıklığın merkezkaç kuvveti")
yaz(f"   {F_unb:.0f} N < sürtünme {mu*F_sec:.0f} N (μ·F) -> çark kaymaz. Balans montajlı rotor üzerinde yapılmalı ve parçalar")
yaz("   işaretli açısal konumda sökülüp takılmalı.")

# ------------------------------------------------------------------ 6) balans
yaz("\n6) BALANS (ISO 21940-11, G2.5)")
e = 2.5e-3 / W
for ad, m in (("kompresör çarkı + burun somunu", 0.112), ("türbin + arka somun", 0.131), ("komple rotor", 0.43)):
    yaz(f"   {ad:<32} m = {m:.3f} kg -> izin verilen artık dengesizlik {m*e*1e6:.3f} g·mm (e = {e*1e9:.0f} nm)")
yaz("   Pratik hedef: parça başına ≤ 0.02 g·mm, iki düzlemli dinamik balans (çark ve türbin düzlemleri).")

# ------------------------------------------------------------------ 7) yanma odası soğutma
yaz("\n7) YANMA ODASI DUVAR SOĞUTMA DELİKLERİ")
n_d = 3 * 24 + 2 * 22
A = 3 * 24 * math.pi * 0.95 ** 2 + 2 * 22 * math.pi * 0.7 ** 2
rho, V, Cd = 2.3, 97.0, 0.62
m_c = Cd * A * 1e-6 * rho * V
yaz(f"   {n_d} delik (dış 3×24×Ø1.9, iç 2×22×Ø1.4) = {A:.0f} mm² -> debi ≈ {m_c*1e3:.1f} g/s = toplam havanın %{m_c/0.2525*100:.0f} "
    f"(tasarım payı %15; Cd {Cd}, jet hızı {V} m/s)")
yaz("   İlk ateşlemelerde gömlek renk/sıcak çizgi izine göre sıra sayısı ayarlanır.")

with open(os.path.join(HERE, "imalat_hesaplari.txt"), "w", encoding="utf-8") as fh:
    fh.write("\n".join(sat) + "\n")
