"""Son tasarım panosu: SolidWorks görüntüleri + ana özellikler tek sayfada -> tasarim_panosu.png"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
G = [("son_1_dis.png", "Dış görünüş"), ("son_2_govdesiz.png", "Gövde gizli: iç yerleşim"),
     ("son_3_yan.png", "Yandan: kompresör → yanma odası → türbin"),
     ("son_4_kompresor.png", "Çark (12+12 kanat) + 17 kanatlı difüzör"),
     ("son_5_turbin.png", "Türbin blisk: 40 spline kanat, R0,5 kök, kalın göbek"),
     ("son_6_yanma.png", "Yanma odası: 6+6 delik × 3 sıra, 6 buharlaştırıcı")]


def kirp(img, esik=0.035):
    g = img[..., :3].astype(float)
    if g.max() > 1:
        g /= 255
    arka = np.median(np.concatenate([g[:5].reshape(-1, 3), g[-5:].reshape(-1, 3)]), axis=0)
    fark = np.abs(g - arka).max(axis=2) > esik
    ys, xs = np.where(fark)
    if len(xs) == 0:
        return img
    p = 12
    return img[max(ys.min() - p, 0):ys.max() + p, max(xs.min() - p, 0):xs.max() + p]


OZ = """MODEL JET v3 — ÖN TASARIM (son hâl)

Performans (tasarım noktası, deniz seviyesi statik)
  İtki 103 N · hava 0,2525 kg/s · yakıt 4,6 g/s
  TSFC 160 g/(N·h) · basınç oranı 2,54 · TIT 1000 K
  Devir 103 470 rpm · rölanti %60 (62 000 rpm, 26 N)

Kompresör: radyal çark Ø66 mm, 12 ana + 12 ara kanat,
  kamburlu inducer (28,6°–59,5°), b2 5,5 mm, σ 0,886 (CFD)
  17 kanatlı difüzör 72,7°→55°, Cp 0,54 (CFD)
  surge payı: %26 (tasarım), %20 (%70 devir, CFD)

Yanma odası: halkasal, r 16–46 mm, L 106 mm
  birincil φ ≈ 1,07 · 6+6 delik × 3 sıra · 6 buharlaştırıcı

Türbin: tek kademe eksenel, sabit girdap tasarımı
  NGV 23 kanat 66,3° · rotor 40 kanat, r 19,3–31,9 mm
  kesit kayıpları Y: göbek 0,15 · orta 0,09 · uç 0,07 (CFD)

Mukavemet (kendi FEA): çark deliği ~284 MPa (7075-T6)
  türbin (Inconel 713C, termal dahil): kök 360, delik 501 MPa
  SF 1,5–2,0 · Campbell: tasarım devrinde tüm uyarımlar ≥%10 uzak

Toplam kütle (CAD): 2,37 kg · 8 parça · 0 girişim"""


def main():
    fig = plt.figure(figsize=(20, 11.5), facecolor="white")
    gs = fig.add_gridspec(2, 4, width_ratios=[1, 1, 1, 0.95], wspace=0.04, hspace=0.12)
    for k, (f, t) in enumerate(G):
        ax = fig.add_subplot(gs[k // 3, k % 3])
        ax.imshow(kirp(plt.imread(os.path.join(HERE, "cad_v2", f))))
        ax.set_title(t, fontsize=12)
        ax.axis("off")
    ax = fig.add_subplot(gs[:, 3]); ax.axis("off")
    ax.text(0.0, 0.98, OZ, va="top", ha="left", fontsize=11.2, family="monospace", linespacing=1.45)
    fig.suptitle("Turbojet model jet — son tasarım (SolidWorks)", fontsize=17, fontweight="bold", y=0.985)
    fig.savefig(os.path.join(HERE, "tasarim_panosu.png"), dpi=110, bbox_inches="tight")


if __name__ == "__main__":
    main()
