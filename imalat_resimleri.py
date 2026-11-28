"""TJ-100 v5 ölçülü imalat resimleri -> cad_v5/imalat/TJ-100_imalat_resimleri.pdf (A3, her parça bir sayfa)

Geometri doğrudan build_turbojet_v5.ps1'den okunur (Rev-Profile nokta listeleri, Radial-/Axial-Holes, Tube-Ang kesimleri),
böylece CAD ile resim arasında elle aktarım hatası olmaz. Döner parçalar yarım kesit + koordinat tablosu
(ISO 129-1 tablolu ölçülendirme) ile verilir; serbest biçimli yüzeyler (kanatlar) için STEP esas alınır.
Kullanım: py -X utf8 imalat_resimleri.py
"""
import math
import os
import re
from datetime import date

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Polygon, Rectangle

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "build_turbojet_v5.ps1")
OUT = os.path.join(HERE, "cad_v5", "imalat")
os.makedirs(OUT, exist_ok=True)
GENEL = "Genel toleranslar ISO 2768-mK · Ölçüler mm · Keskin kenarlar 0.2×45° kırılır · Yüzey Ra 3.2 (aksi belirtilmedikçe)"

# ------------------------------------------------------------------ parça bilgileri (imalat malzemesi, yöntem, kritikler)
P = {
    "Mil": dict(no="01", mal="AISI 4340 ıslah 40–44 HRC (kaynaklı: Ø20/Ø14 boru + 2 uç tapası)", yon="Torna, EB kaynak, ıslah, silindirik taşlama",
        datum="A–B: rulman muyluları (x 50.5–57.5 ve 176–183)",
        krit=[("Rulman muyluları Ø8", "k5 (+0.007/+0.001), Ra 0.2"), ("Çark ve türbin oturma yeri Ø8", "k5, Ra 0.4"),
              ("Muylu ve oturma yerleri salgısı", "≤ 0.003 (A–B)"), ("Omuz yüzleri x 57.5 ve x 176", "dikeylik 0.005 (A–B)"),
              ("Dişler x 4–15 ve x 199–206", "M8×0.75-6g; yön: marş ve hava sürtünmesi torku somunu sıkar"),
              ("Boru iç Ø14, kaynak bölgeleri x≈61 ve x≈171", "EB kaynak, MPI çatlak muayenesi")],
        notlar=["Kaynak sonrası ıslah, ardından taşlama; düzeltme (doğrultma) yapılmaz.", "Komple rotor dinamik balansında referans parça."]),
    "Burun_Somunu": dict(no="02", mal="AISI 4340 ıslah", yon="Torna",
        datum="A: diş ekseni", krit=[("İç diş", "M8×0.75-6H, kör (dip x 3.5)"), ("Arka yüz x 18 (çarka dayanma)", "dikeylik 0.005 (A)"),
                                     ("Dış konik yüz", "salgı 0.01 (A); marş konisi teması")],
        notlar=["Arka yüzü taşlanır; sıkma torku 6.4 N·m (somun + kilit pulu).", "Devir sensörü mıknatısı için Ø2×1 yuva (isteğe bağlı)."]),
    "Arka_Somun": dict(no="03", mal="Inconel 718 yaşlandırılmış (ya da A-286)", yon="Torna",
        datum="A: diş ekseni", krit=[("İç diş", "M8×0.75-6H"), ("Ön yüz x 197.5", "dikeylik 0.005 (A)"), ("Altıgen", "AA 11 (Ø13 köşe)")],
        notlar=["Sıkma torku 6.4 N·m; ~400 °C'de çalışır, kilitleme ezme pulu ile."]),
    "Ayar_Pulu_On": dict(no="04", mal="AISI 4340 ıslah ya da 1.4122 sertleştirilmiş", yon="Taşlama (takım: 0.30–0.70 mm, 0.02 adım)",
        datum="—", krit=[("Kalınlık", "nominal 0.50, takım 0.30–0.70 ±0.003"), ("Paralellik", "0.002"), ("Ø8 / Ø13", "Ø8 +0.02/+0.01")],
        notlar=["Montajda çark uç boşluğu 0.40 ±0.03 mm olacak şekilde seçilir (bkz. imalat_hesaplari.txt §4)."]),
    "Ara_Burc_Arka": dict(no="05", mal="AISI 4340 ıslah", yon="Taşlama", datum="—",
        krit=[("Kalınlık", "0.50 ±0.005"), ("Paralellik", "0.002")], notlar=[]),
    "Kompresor_Carki": dict(no="06", mal="7075-T7351 dövme çubuk (alternatif 7075-T6)", yon="5 eksen frezeleme, delik honlama",
        datum="A: mil deliği Ø8, B: arka göbek yüzü x 50",
        krit=[("Mil deliği Ø8", "H5 (+0.006/0), Ra 0.4, giriş kenarı R0.3"), ("Arka göbek yüzü x 50 / ön yüz x 18", "dikeylik 0.005 (A), paralellik 0.005"),
              ("Kanat ucu konturu (TIP)", "profil 0.03 (A, B)"), ("Kanat kalınlığı", "ana 1.20 ±0.03, ara 1.00 ±0.03"),
              ("Akış yüzeyleri", "Ra 0.8"), ("Balans", "G2.5: ≤ 0.026 g·mm (montajlı rotorda iki düzlem)")],
        notlar=["Kanat yüzeyleri STEP (cad_v5/step/Kompresor_Carki.step) esas alınır.", "Spin testi: 124 000 d/dk (%120), önce/sonra çap ölçümü.",
                "Penetrant muayenesi (kanat kökleri)."]),
    "Turbin": dict(no="07", mal="Inconel 713C hassas döküm + HIP (alternatif: Inconel 718 çubuktan 5 eksen)", yon="Döküm, HIP, torna, delik honlama",
        datum="A: mil deliği Ø8, B: ön göbek yüzü x 183.5",
        krit=[("Mil deliği Ø8", "H5, Ra 0.4"), ("Göbek yüzleri x 183.5 / 197.5", "dikeylik 0.005 (A), paralellik 0.005"),
              ("Kanat ucu çapı", "Ø63.8 −0.02 (ortu halkası ile 0.6 mm radyal boşluk)"), ("Kök radyüsü", "R0.5 ±0.1"),
              ("Firar kenarı", "R0.2 yuvarlatılır"), ("Balans", "G2.5: ≤ 0.030 g·mm")],
        notlar=["Kanat yüzeyleri STEP (Turbin.step) esas alınır.", "Röntgen (döküm boşluğu) + penetrant; spin testi %120.",
                "Kanat açıları göbek/orta/uç: giriş 46.1/37.3/21.0°, çıkış −51.7/−57.7/−64.9°."]),
    "Kompresor_Kapagi": dict(no="08", mal="6061-T6", yon="CNC torna (tek bağlama: örtü konturu + manşon)",
        datum="A: manşon iç çapı Ø103.2, B: ön duvar iç yüzü x 35.1",
        krit=[("Manşon iç çapı Ø103.2 (difüzör kol pilotu)", "H7 (+0.035/0)"), ("Örtü konturu", "profil 0.05 (A, B), Ra 0.8"),
              ("Ön duvar iç yüzü x 35.1", "düzlemsellik 0.01, dikeylik 0.01 (A)"), ("Manşon dış çapı Ø109.2 (dış gövde)", "g6"),
              ("Montaj flanşı", "4×M3 x 6 derin, Ø72 bölüm dairesi")],
        notlar=["Örtü konturu ile manşon tek bağlamada işlenir (eş eksenlilik ≤ 0.01).", "Kanat ucu ile boşluk 0.40 mm (montajda ayar pulu ile)."]),
    "Difuzor": dict(no="09", mal="6061-T6", yon="CNC freze (kanatlar prizmatik, 3 eksen) + torna",
        datum="A: merkez deliği Ø27.4, B: arka yüz x 49",
        krit=[("Merkez deliği Ø27.4 (tünel pilotu)", "H7 (+0.021/0)"), ("Kol uçları R51.6 (Ø103.2)", "g6 (−0.012/−0.034), eş eksenlilik 0.01 (A)"),
              ("Kanat uç düzlemi x 35.10", "düzlemsellik 0.01, paralellik 0.01 (B)"), ("Kanat yüksekliği", "6.45 ±0.02"),
              ("Kanat açıları", "giriş 72.7°, çıkış 55° (radyalden), 17 kanat, kalınlık 1.0")],
        notlar=["Kanat profilleri STEP esas (logaritmik sarmal kamburluk).", "Kol uçlarında M3 dişli delik (4 adet, radyal)."]),
    "Mil_Tuneli": dict(no="10", mal="AISI 321 (alternatif 17-4PH H1150)", yon="CNC torna (iki yuva tek bağlamada / hat delme)",
        datum="A: ön yuva Ø22.1, B: arka yuva Ø22.1",
        krit=[("Rulman yuvaları Ø22.1", "+0.013/0 (rulmanla 0.05 mm radyal boşluk)"), ("Yuvaların eş eksenliliği", "≤ 0.010 (A–B)"),
              ("Ön pilot Ø27.4", "g6, eş eksenlilik 0.01 (A–B)"), ("Ön flanş yüzü x 49", "dikeylik 0.01 (A–B)"),
              ("O-halka kanalları Ø23.7 × 1.4", "Ø +0.05/0, genişlik +0.1/0, Ra 0.8 (22×1 FKM)"),
              ("Segman kanalları Ø23.0 × 1.1", "DIN 472 (22)")],
        notlar=["Yağ delikleri Ø0.8 (x 54 ve x 172.5, 210°) çapaksız.", "Arka flanş 4×M2.5 dişli (NGV vidaları arkadan)."]),
    "Yanma_Odasi": dict(no="11", mal="Hastelloy X sac 0.8 mm (alternatif Inconel 600)", yon="Sac kıvırma, sıvama, TIG kaynak, lazer delik",
        datum="A: dış arka dudak Ø64.0, B: iç arka dudak Ø39.0",
        krit=[("Dış arka dudak (NGV soketi)", "Ø64.0 −0.05/−0.15 kayar geçme"), ("İç arka dudak (NGV iç halkası)", "Ø39.0 +0.15/+0.05 kayar geçme"),
              ("Ana delikler", "±0.1, yanma_delikler.json"), ("Soğutma delikleri", "dış 3×24×Ø1.9 (x 115/150/160), iç 2×22×Ø1.4 (x 115/150)"),
              ("Buharlaştırıcı çubuklar", "6 × Ø4×0.5 boru, x 57–95, r 31; kubbeye kaynaklı")],
        notlar=["Kızdırma bujisi deliği Ø5.2 (x 86, üst), 3 konum pimi deliği Ø3.2 (x 80, 0/120/240°)."]),
    "NGV_Stator": dict(no="12", mal="Inconel 718 halkalar + Inconel 625 sac kanatlar (vakum lehim) / 713C döküm", yon="Torna + kanat bükme + vakum lehim",
        datum="A: dış pilot Ø68.0, B: iç ağ arka yüzü",
        krit=[("Türbin örtü halkası iç çapı", "Ø65.0 +0.03/0 (A); uç boşluğu 0.6 mm"), ("Dış pilot Ø68.0 / Ø70.0", "h7"),
              ("Kanatlar", "23 adet, eksenel kord 8.0, kalınlık 0.8; çıkış metal açısı göbek/orta/uç 70/71/73° ±0.3° (burulmalı)"), ("Boğaz alanı", "STEP ile ±%2; akış çıkış açısı 64.3° (2B RANS doğrulandı)"),
              ("Ön soketler (x 173–177)", "dış Ø64.0 H8, iç Ø39.0 h8 (yanma odası dudakları)")],
        notlar=["Tünel bağlantısı 4×M2.5 (Ø2.7 geçiş, Ø30.8 bölüm dairesi); dış gövde 6×M2.5, nozul 6×M2.5 kör dişli."]),
    "Dis_Govde": dict(no="13", mal="AISI 321 sac 0.8 mm", yon="Kıvırma + boyuna TIG kaynak, koni sıvama, delik",
        datum="A: ön iç çap Ø109.2",
        krit=[("Ön iç çap (kapak manşonu üzerine)", "Ø109.2 +0.1/0"), ("Arka iç çap (NGV üzerine)", "Ø68.0 +0.05/0"),
              ("Vida delikleri", "4×Ø3.2 (x 48.25), 6×Ø2.7 (x 183)")],
        notlar=["Yakıt girişi Ø3.4 (x 51.8, üst), kızdırma bujisi Ø5.2 + kaynaklı M6 yuva (x 86, üst), yağ girişleri Ø1.4 (x 54/57.6, 210°)."]),
    "Nozul": dict(no="14", mal="AISI 321 sac 0.8 mm", yon="Sıvama", datum="A: ön iç çap Ø70.0",
        krit=[("Ön iç çap (örtü halkası üzerine)", "Ø70.0 +0.05/0"), ("Çıkış iç çapı x 235", "Ø49.0 ±0.1 (nozul alanı 14.98 cm² ile kuyruk konisi)")],
        notlar=["6×Ø2.7 vida deliği (x 194), EGT termokupl deliği Ø1.6 (x 225, üst). Kuyruk konisi kolları iç yüzeye kaynaklı."]),
    "Kuyruk_Konisi": dict(no="15", mal="AISI 321 sac 0.8 mm + 1.5 mm kollar", yon="Sıvama + TIG kaynak", datum="—",
        krit=[("Koni", "x 199.5–239.5, ön ucu açık (arka somun boşluğu)"), ("3 kol", "nozula kaynak, 120°")], notlar=[]),
    "Rulmanlar": dict(no="16", mal="SATIN ALMA: 2 × 608 hibrit seramik açısal temaslı, P4/ABEC-7, poliamid/PEEK kafes", yon="—",
        datum="—", krit=[("Düzen", "sırt sırta; arka dış bilezik dalga yay ile 20 N ön yük"), ("Hız", "n·dm 1.55×10⁶ (yüksek hız sınıfı)")],
        notlar=["Yağlama: yakıt + %5 türbin yağı sisi, ön ve arka ayrı Ø1.2 hat."]),
    "Segman_Yay": dict(no="17", mal="SATIN ALMA: 2 × DIN 472 – 22×1 iç segman; 1 × dalga yay Ø22/Ø17, 20 N @ 1.0 mm", yon="—",
        datum="—", krit=[("Ön segman", "ön rulman önünde, eksenel itkiyi taşır (~40–80 N)")], notlar=[]),
    "Yakit_Yag_Hatlari": dict(no="18", mal="AISI 304 kapiler boru", yon="Bükme + sert lehim", datum="—",
        krit=[("Yakıt halkası", "Ø3×0.5 boru, ortalama Ø62, x 51.8"), ("İğneler", "6 × Ø1.2×0.3, çubuk ağızlarına 1 mm girer"),
              ("Yağ hatları", "Ø1.2×0.3; ön: x 54 radyal, arka: x 57.6 radyal + r 14.75 eksenel, 210°")],
        notlar=["Dış bağlantılar gövde deliklerinden O-halkalı rakorla (gövde takıldıktan sonra)."]),
    "Kizdirma_Bujisi": dict(no="19", mal="SATIN ALMA: model jet kızdırma bujisi (Ø5 gövde, M6 yuva)", yon="—", datum="—",
        krit=[("Uç konumu", "r 43.5 (gömlek iç yüzünden 2 mm içeride), x 86")], notlar=["Marş: propan + kızdırma bujisi, sonra kerosen."]),
}


DIL = os.environ.get("RESIM_DIL", "tr")             # tr | en
UI = []
if DIL == "en":
    from imalat_metin_en import P_EN, ADIM_EN, UI_EN, GENEL_EN
    P, GENEL, UI = P_EN, GENEL_EN, UI_EN


def cevir(fig):
    """İngilizce modda sayfadaki sabit Türkçe ifadeleri çevirir."""
    if not UI:
        return
    import matplotlib.text as mtext
    for t in fig.findobj(mtext.Text):
        s = t.get_text()
        for a, b in UI:
            s = s.replace(a, b)
        t.set_text(s)


# ------------------------------------------------------------------ CAD betiğinden geometri
def parcalar_oku():
    s = open(SRC, encoding="ascii", errors="ignore").read()
    bloklar = {}
    for m in re.finditer(r"\$Parts\['(\w+)'\] = \{(.*?)\n\}", s, re.S):
        ad, govde = m.group(1), m.group(2)
        prof = []
        for pm in re.finditer(r"Rev-Profile \$d @\((.*?)\)\s*`?\s*@\(([-\d.,]+)\)(.*?)\)\n", govde, re.S):
            pts = [(float(a), float(b)) for a, b in re.findall(r"@\(([-\d.]+),\s*([-\d.]+)\)", pm.group(1))]
            ince = re.search(r"\$true ([\d.]+) \$false", pm.group(3))
            prof.append((pts, float(ince.group(1)) if ince else None))
        delik = []
        for hm in re.finditer(r"Radial-Holes \$d \$ax (\S+) (\S+) (\S+) (\d+)", govde):
            if hm.group(1).startswith("$"):
                continue
            delik.append(("radyal", float(hm.group(1)), float(hm.group(2)), float(hm.group(3)), int(hm.group(4)), "0°'den eşit aralık"))
        for hm in re.finditer(r"Axial-Holes \$d \$ax (\S+) (\S+) (\S+) (\d+)", govde):
            delik.append(("eksenel", float(hm.group(1)), float(hm.group(2)), float(hm.group(3)), int(hm.group(4)), "0°'den eşit aralık"))
        for hm in re.finditer(r"Tube-Ang \$d \$ax (\S+) @\(([-\d.]+), ([-\d.]+)\) @\(([-\d.]+), ([-\d.]+)\) 0 (\S+) \$true", govde):
            delik.append(("açılı", float(hm.group(2)), float(hm.group(3)), 2 * float(hm.group(6)), 1, f"{hm.group(1)}° radyal"))
        bloklar[ad] = (prof, delik)
    return bloklar


def kalin(pts, t):
    """açık orta çizgiyi ±t/2 ofsetle kapalı çokgene çevirir"""
    def ofs(d):
        out = []
        for i, (x, y) in enumerate(pts):
            if i == 0:
                (x1, y1), (x2, y2) = pts[0], pts[1]
            elif i == len(pts) - 1:
                (x1, y1), (x2, y2) = pts[-2], pts[-1]
            else:
                (x1, y1), (x2, y2) = pts[i - 1], pts[i + 1]
            L = math.hypot(x2 - x1, y2 - y1)
            out.append((x + d * (y2 - y1) / L, y - d * (x2 - x1) / L))
        return out
    return ofs(t / 2) + ofs(-t / 2)[::-1]


# ------------------------------------------------------------------ sayfa
def antet(fig, ad, info, sayfa, toplam):
    ax = fig.add_axes([0.0, 0.0, 1, 1], frameon=False)
    ax.set_xlim(0, 420); ax.set_ylim(0, 297); ax.axis("off")
    ax.add_patch(Rectangle((10, 10), 400, 277, fill=False, lw=1.2))
    ax.add_patch(Rectangle((230, 10), 180, 42, fill=False, lw=1.0))
    for y in (24, 38):
        ax.plot([230, 410], [y, y], "k-", lw=0.6)
    ax.plot([320, 320], [10, 52], "k-", lw=0.6)
    ax.text(233, 45, f"TJ-100 MODEL TURBOJET · {info.get('baslik', ad.replace('_', ' '))}", fontsize=10, weight="bold", va="center")
    ax.text(233, 31, f"Malzeme: {info['mal'][:58]}", fontsize=6.3, va="center")
    ax.text(233, 17, f"Yöntem: {info['yon'][:58]}", fontsize=6.3, va="center")
    ax.text(323, 31, f"Resim no: TJ-100-{info['no']}   Rev. A", fontsize=7, va="center")
    ax.text(323, 17, f"{date.today():%d.%m.%Y} · Sayfa {sayfa}/{toplam} · A3", fontsize=7, va="center")
    ax.text(12, 13, GENEL, fontsize=6.5, color="0.25")
    return ax


def parca_sayfasi(pdf, ad, prof, delik, info, sayfa, toplam):
    fig = plt.figure(figsize=(16.54, 11.69))
    antet(fig, ad, info, sayfa, toplam)
    # kesit: uzun parçada üstte genel görünüş + altta nokta kümelerinin detay görünüşleri
    xs_all = [x for pts, _ in prof for x, _ in pts]
    ys_all = [y for pts, _ in prof for _, y in pts]
    detaylar = []
    if xs_all and (max(xs_all) - min(xs_all)) > 3.5 * max(ys_all):
        sx = sorted(set(xs_all))
        grup = [[sx[0]]]
        for x in sx[1:]:
            (grup[-1].append(x) if x - grup[-1][-1] < 15 else grup.append([x]))
        detaylar = [g for g in grup if len(g) >= 2][:3]
    if detaylar:
        ax = fig.add_axes([0.04, 0.74, 0.52, 0.19])
        w = 0.52 / len(detaylar)
        dax = [fig.add_axes([0.04 + i * w + 0.01, 0.36, w - 0.02, 0.34]) for i in range(len(detaylar))]
    else:
        ax = fig.add_axes([0.04, 0.37, 0.52, 0.56])
        dax = []
    tum = []
    noktalar = []
    for pts, t in prof:
        poly = kalin(pts, t) if t else pts
        tum += poly
        ax.add_patch(Polygon(poly, closed=True, fc="#c9d3dc", ec="k", lw=0.9, hatch="////" if not t else None))
        ax.add_patch(Polygon([(x, -y) for x, y in poly], closed=True, fc="none", ec="0.6", lw=0.5, ls="--"))
        noktalar.append((pts, t))
    if tum:
        xs = [p[0] for p in tum]; ys = [p[1] for p in tum]
        x0, x1 = min(xs), max(xs)
        ax.plot([x0 - 4, x1 + 4], [0, 0], "-.", color="0.3", lw=0.8)
        ax.text(x1 + 4, 0.5, "eksen A", fontsize=7, color="0.3")
        k = 0
        tablo = []
        for pts, t in noktalar:
            for (x, y) in pts:
                k += 1
                tablo.append((k, x, 2 * y, "orta çizgi" if t else ""))
                if len(pts) <= 30:
                    ax.plot(x, y, "o", ms=2.2, color="tab:red")
                    ax.annotate(str(k), (x, y), xytext=(3, 3), textcoords="offset points", fontsize=6.2, color="tab:red")
        for typ, x, r, dd, n, aci in delik:
            ax.plot(x, r, "x", color="tab:blue", ms=5)
        span = max(x1 - x0, max(ys) * 1.1)
        ax.set_xlim(x0 - 0.08 * span, x0 + 1.08 * span)
        ax.set_ylim(-0.25 * max(ys), max(ys) * 1.15)
        ax.set_aspect("equal")
        ax.set_xlabel("x (mm, motor ekseni boyunca, giriş düzlemi x = 0)", fontsize=8)
        ax.set_ylabel("r (mm)", fontsize=8)
        ax.tick_params(labelsize=7)
        ax.grid(alpha=0.25, lw=0.4)
        ax.set_title("Yarım kesit (taralı: talaşlı parça; içi boş: sac, orta çizgi ölçülü) — kırmızı: tablo noktaları, mavi ×: delikler",
                     fontsize=8)
        for i, (g, dx) in enumerate(zip(detaylar, dax)):
            gx0, gx1 = min(g) - 2.5, max(g) + 2.5
            yy = [y for pts, _ in noktalar for x, y in pts if gx0 <= x <= gx1]
            gy0, gy1 = max(0, min(yy) - 2.5), max(yy) + 2.5
            for pts, t in noktalar:
                poly = kalin(pts, t) if t else pts
                dx.add_patch(Polygon(poly, closed=True, fc="#c9d3dc", ec="k", lw=0.9, hatch="////" if not t else None))
            k = 0
            for pts, t in noktalar:
                for (x, y) in pts:
                    k += 1
                    if gx0 <= x <= gx1:
                        dx.plot(x, y, "o", ms=2.5, color="tab:red")
                        dx.annotate(str(k), (x, y), xytext=(3, 3), textcoords="offset points", fontsize=6.5, color="tab:red")
            for typ, x, r, dd, n, aci in delik:
                if gx0 <= x <= gx1:
                    dx.plot(x, r, "x", color="tab:blue", ms=6)
            span = max(gx1 - gx0, gy1 - gy0)
            dx.set_xlim(gx0, gx0 + span); dx.set_ylim(gy0, gy0 + span)
            dx.set_aspect("equal"); dx.grid(alpha=0.25, lw=0.4); dx.tick_params(labelsize=6.5)
            dx.set_title(f"Detay {chr(65 + i)}  (x {gx0:.0f}–{gx1:.0f})", fontsize=8)
            ax.add_patch(Rectangle((gx0, gy0), gx1 - gx0, gy1 - gy0, fill=False, ec="tab:green", lw=0.8))
            ax.text(gx0, gy1 + 0.5, chr(65 + i), color="tab:green", fontsize=8)
    else:
        tablo = []
        ax.axis("off")
        ax.text(0.5, 0.5, "Satın alma / standart parça — geometri STEP'te zarf olarak", ha="center", fontsize=11)
    # koordinat tablosu
    tx = fig.add_axes([0.58, 0.33, 0.4, 0.6]); tx.axis("off")
    y = 0.98
    tx.text(0, y, "KOORDİNAT TABLOSU (x, Ø)", fontsize=9, weight="bold"); y -= 0.035
    if tablo:
        sut = 2 if len(tablo) > 26 else 1
        per = math.ceil(len(tablo) / sut)
        for c in range(sut):
            yy = y
            tx.text(c * 0.5, yy, "No      x          Ø", fontsize=7.2, family="monospace", weight="bold"); yy -= 0.028
            for k, x, D, nt in tablo[c * per:(c + 1) * per]:
                tx.text(c * 0.5, yy, f"{k:>2}  {x:8.2f}  {D:8.2f} {nt[:5]}", fontsize=7.2, family="monospace"); yy -= 0.026
        y = y - 0.028 - 0.026 * per - 0.03
    if delik:
        tx.text(0, y, "DELİK TABLOSU", fontsize=9, weight="bold"); y -= 0.03
        for typ, x, r, dd, n, aci in delik:
            tx.text(0, y, f"{n:>2} × Ø{dd:.1f} {typ:<8} x {x:7.2f}  r {r:6.2f}  ({aci})", fontsize=7.2, family="monospace"); y -= 0.026
    # kritikler + notlar
    bx = fig.add_axes([0.04, 0.19, 0.52, 0.13]); bx.axis("off")
    bx.text(0, 0.98, f"KRİTİK ÖLÇÜLER VE TOLERANSLAR   (referans: {info['datum']})", fontsize=8.5, weight="bold", va="top")
    yy = 0.82
    for a, b in info["krit"]:
        bx.text(0, yy, f"• {a}", fontsize=7.4, va="top"); bx.text(0.52, yy, b, fontsize=7.4, va="top"); yy -= 0.14
    nx = fig.add_axes([0.04, 0.07, 0.52, 0.11]); nx.axis("off")
    nx.text(0, 0.98, "NOTLAR", fontsize=8.5, weight="bold", va="top")
    yy = 0.8
    for n in info["notlar"]:
        nx.text(0, yy, f"• {n}", fontsize=7.4, va="top"); yy -= 0.2
    cevir(fig)
    if ad in os.environ.get("RESIM_PNG", "").split(","):
        fig.savefig(os.path.join(OUT, f"onizleme_{ad}.png"), dpi=70)
    cevir(fig)
    pdf.savefig(fig); plt.close(fig)


def kapak_ve_liste(pdf, toplam, kutle):
    fig = plt.figure(figsize=(16.54, 11.69))
    antet(fig, "PARÇA LİSTESİ VE MONTAJ SIRASI", dict(mal="—", yon="—", no="00"), 1, toplam)
    ax = fig.add_axes([0.04, 0.2, 0.92, 0.72]); ax.axis("off")
    ax.text(0, 1.0, "PARÇA LİSTESİ (BOM)", fontsize=11, weight="bold", va="top")
    y = 0.95
    ax.text(0, y, f"{'No':<4}{'Parça':<22}{'Adet':<6}{'Malzeme / tedarik':<70}{'Kütle (CAD)':>12}", family="monospace", fontsize=7.6, weight="bold")
    y -= 0.03
    for ad, info in P.items():
        ax.text(0, y, f"{info['no']:<4}{info.get('baslik', ad)[:21]:<22}{1:<6}{info['mal'][:68]:<70}{kutle.get(ad, ''):>12}", family="monospace", fontsize=7.4)
        y -= 0.027
    y -= 0.02
    ax.text(0, y, "MONTAJ SIRASI", fontsize=11, weight="bold", va="top"); y -= 0.04
    adim = [
        "Mili tünele önden geçir (segmanlar takılı değilken; mil Ø20 < yuva Ø22.1).",
        "Difüzörü tünel ön pilotuna geçir, 4×M3 vidayı tünel flanşının arkasından sık (2.0 N·m).",
        "Yağ hatlarını tünele tak. Yanma odasını arkadan tünel üzerine geçir (iç gömlek Ø35.2 > tünel arka flanşı Ø34.4).",
        "NGV'yi arkadan yerleştir: yanma odası dudakları NGV soketlerine girer; 4×M2.5 vidayı NGV ağının arkasından sık (1.0 N·m).",
        "Arka: segman (x 174), dalga yay, arka rulman, ara burç, türbin, arka somun (6.4 N·m, kilit pulu).",
        "Ön: ön rulman, ön segman (x 49.5), ayar pulu (ilk deneme 0.50), çark, burun somunu (el sıkılığı).",
        "Kapağı (örtü) difüzör kol uçlarına geçir; uç boşluğunu 4 noktada ölç, ayar pulunu seç, burun somununu 6.4 N·m sık.",
        "Yakıt halkasını iğneler çubuk ağızlarına girecek şekilde yerleştir.",
        "Dış gövdeyi önden geçir (ön ucu kapak manşonuna, arkası NGV pilotuna); 4×M3 (x 48.25) ve 6×M2.5 (x 183) vidaları tak.",
        "3 konum pimini (x 80) tak; nozul+kuyruk konisini arkadan geçir, 6×M2.5 (x 194).",
        "Kızdırma bujisi, yakıt ve yağ rakorları, EGT termokuplu. Rotoru elle çevir: sürtme yok, eksenel boşluk ~0.",
        "Montajlı rotor iki düzlemde dinamik balans (G2.5); parçaları işaretle.",
    ]
    if DIL == "en":
        adim = ADIM_EN
    for i, a in enumerate(adim, 1):
        ax.text(0, y, f"{i:>2}. {a}", fontsize=8, va="top"); y -= 0.032
    cevir(fig)
    pdf.savefig(fig); plt.close(fig)


def main():
    bl = parcalar_oku()
    kutle = {}
    log = os.path.join(HERE, "cad_v5")
    for f in os.listdir(log):
        if f.endswith(".txt") or f.endswith(".log"):
            for line in open(os.path.join(log, f), encoding="utf-8", errors="ignore"):
                m = re.search(r"\s(\w+) -> govde sayisi.*kutle: ([\d,]+) kg", line)
                if m:
                    kutle[m.group(1)] = m.group(2).replace(",", ".") + " kg"
    adlar = list(P)
    toplam = len(adlar) + 1
    yol = os.path.join(OUT, "TJ-100_manufacturing_drawings.pdf" if DIL == "en" else "TJ-100_imalat_resimleri.pdf")
    with PdfPages(yol) as pdf:
        kapak_ve_liste(pdf, toplam, kutle)
        for i, ad in enumerate(adlar, 2):
            prof, delik = bl.get(ad, ([], []))
            parca_sayfasi(pdf, ad, prof, delik, P[ad], i, toplam)
    print(f"{yol}: {toplam} sayfa; okunan parça: {len(bl)}, profilli: {sum(1 for v in bl.values() if v[0])}")


if __name__ == "__main__":
    main()
