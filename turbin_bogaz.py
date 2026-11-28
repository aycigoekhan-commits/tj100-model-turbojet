"""NGV ve türbin rotoru: CAD kanat geometrisinden boğaz alanı ve debi kapasitesi -> turbin_bogaz.txt

Kanat kesitleri sw_lib.ps1 Blade-Pts ile birebir aynı (kamber açısı aIn -> aOut doğrusal, kalınlık dağılımı aynı).
Her yarıçapta komşu kanat çevresel yönde s = 2πr/Z kaydırılır; boğaz = iki kanat yüzeyi arasındaki en kısa mesafe.
Kapasite: m = Cd · A_boğaz · P0/√(R T0) · Φ(P0/p) (izentropik lüle, boğazda ortalama koşul).
"""
import math
import os

import numpy as np

import cycle
import meanline as ml
import io
import contextlib

HERE = os.path.dirname(os.path.abspath(__file__))
g, R = cycle.g_g, cycle.R
sat = []


def yaz(s=""):
    sat.append(s); print(s)


def blade(x0, cx, a_in, a_out, t_max, n=200):
    nT = n * 20
    u = (np.arange(1, nT + 1) - 0.5) / nT
    th = np.radians(a_in + (a_out - a_in) * u)
    zs = np.concatenate([[0], np.cumsum(np.tan(th) * cx / nT)])
    zm = zs.mean()
    uu = np.linspace(0, 1, n + 1)
    th = np.radians(a_in + (a_out - a_in) * uu)
    x = x0 + uu * cx
    z = zs[::20] - zm
    w = uu ** 0.75
    t = 0.15 * t_max + 0.85 * t_max * 4 * w * (1 - w)
    ust = np.stack([x - t / 2 * np.sin(th), z + t / 2 * np.cos(th)], 1)
    alt = np.stack([x + t / 2 * np.sin(th), z - t / 2 * np.cos(th)], 1)
    return ust, alt


def bogaz(ust, alt, s):
    """kanat A üst yüzü ile kanat B (z + s) alt yüzü arasındaki en kısa mesafe"""
    b = alt + np.array([0, s])
    d = np.sqrt(((ust[:, None, :] - b[None, :, :]) ** 2).sum(-1))
    i, j = np.unravel_index(np.argmin(d), d.shape)
    return d[i, j], ust[i, 0]


def Phi(pr):
    """m√T0/(A P0) izentropik, pr = P0/p (boğulmada kritik)"""
    prc = ((g + 1) / 2) ** (g / (g - 1))
    pr = min(pr, prc)
    M = math.sqrt(2 / (g - 1) * (pr ** ((g - 1) / g) - 1))
    return math.sqrt(g / R) * M * (1 + (g - 1) / 2 * M * M) ** (-(g + 1) / (2 * (g - 1)))


def main():
    a = cycle.analiz(2.49, 1000, 0.73, 0.80, m_air=0.2525)
    mg = 0.2525 * (1 + a["f"])
    P03 = a["P2"] * 0.95
    with contextlib.redirect_stdout(io.StringIO()):
        tr = ml.turbin(mg, 103470, 0.0193, 0.0319, a["w_t"], 1000.0, P03, 40, 0.0076)
    p2 = tr["P2"]
    yaz(f"Tasarım noktası: m_g {mg:.4f} kg/s, P03 {P03/1e5:.3f} bar, T03 1000 K, NGV çıkış statik p2 {p2/1e5:.3f} bar "
        f"(meanline), türbin çıkış T03 {tr['T03c']:.0f} K")

    # ---------------- NGV: 23 kanat, sabit açı 0 -> 66.3, cx 5.2, t 0.8, kanal r 19.5–31.0
    rr = np.linspace(19.5, 31.0, 47)
    ust, alt = blade(180.4, 5.2, 0.0, 66.3, 0.8)
    o = np.array([bogaz(ust, alt, 2 * math.pi * r / 23)[0] for r in rr])
    A_ngv = 23 * np.trapezoid(o, rr) * 1e-6
    Cd = 0.97
    m_ngv = Cd * A_ngv * P03 / math.sqrt(1000.0) * Phi(P03 / p2)
    s_m = 2 * math.pi * 25.25 / 23
    yaz("\nNGV (23 kanat, çıkış metal açısı 66.3°)")
    yaz(f"  boğaz o: göbek {o[0]:.3f}, orta {np.interp(25.25, rr, o):.3f}, uç {o[-1]:.3f} mm; o/s ortada "
        f"{np.interp(25.25, rr, o)/s_m:.3f} (cos 66.3° = {math.cos(math.radians(66.3)):.3f})")
    yaz(f"  geometrik boğaz alanı {A_ngv*1e4:.3f} cm² -> kapasite (Cd {Cd}) {m_ngv:.4f} kg/s; gereken {mg:.4f} kg/s "
        f"-> oran {m_ngv/mg:.3f}")
    gerek_A = mg / (Cd * P03 / math.sqrt(1000.0) * Phi(P03 / p2))
    yaz(f"  gereken geometrik boğaz alanı {gerek_A*1e4:.3f} cm²")
    # çıkış açısı taraması: hangi açı gereken alanı verir
    sonuc = []
    for ac in np.arange(60.0, 67.01, 0.5):
        u2, a2 = blade(180.4, 5.2, 0.0, ac, 0.8)
        oo = np.array([bogaz(u2, a2, 2 * math.pi * r / 23)[0] for r in rr])
        sonuc.append((ac, 23 * np.trapezoid(oo, rr) * 1e-6))
    ac_g = np.interp(gerek_A, [x[1] for x in sonuc][::-1], [x[0] for x in sonuc][::-1])
    yaz(f"  gereken alanı veren çıkış metal açısı ≈ {ac_g:.1f}°")

    # ---------------- rotor: 40 kanat, kesitler göbek/orta/uç, cx 7.6, t 1.0, kanal r 20.0–31.9
    kes = [(19.0, 46.1, -51.7), (25.6, 37.3, -57.7), (31.9, 21.0, -64.9)]
    rr2 = np.linspace(20.0, 31.9, 41)
    o2 = []
    for r in rr2:
        ai = np.interp(r, [k[0] for k in kes], [k[1] for k in kes])
        ao = np.interp(r, [k[0] for k in kes], [k[2] for k in kes])
        u3, a3 = blade(187.4, 7.6, ai, ao, 1.0)
        # açı negatif: geçiş kanadın alt yüzü ile komşunun üst yüzü arasında da olabilir -> iki yönü dene
        s = 2 * math.pi * r / 40
        o2.append(min(bogaz(u3, a3, s)[0], bogaz(a3, u3, -s)[0]))
    o2 = np.array(o2)
    A_rot = 40 * np.trapezoid(o2, rr2) * 1e-6
    # rotor göreli kapasite: göreli toplam koşullar (orta yarıçapta) ve rotor çıkış statiği
    U = tr["U"]
    T2, W2 = tr["T2"], tr["W2"]
    T02r = T2 + W2 ** 2 / (2 * cycle.cp_g)
    P02r = p2 * (T02r / T2) ** (g / (g - 1))
    T3 = tr["T03c"] - tr["C3"] ** 2 / (2 * cycle.cp_g)
    p3 = P03 * (1 - (1 - tr["T03c"] / 1000.0) / 0.80) ** (g / (g - 1)) * (T3 / tr["T03c"]) ** (g / (g - 1))
    m_rot = Cd * A_rot * P02r / math.sqrt(T02r) * Phi(P02r / p3)
    yaz("\nRotor (40 kanat)")
    yaz(f"  boğaz o: göbek {o2[0]:.3f}, orta {np.interp(25.6, rr2, o2):.3f}, uç {o2[-1]:.3f} mm")
    yaz(f"  geometrik boğaz alanı {A_rot*1e4:.3f} cm²; göreli toplam P {P02r/1e5:.3f} bar, T {T02r:.0f} K, çıkış p3 {p3/1e5:.3f} bar")
    yaz(f"  kapasite {m_rot:.4f} kg/s; gereken {mg:.4f} -> oran {m_rot/mg:.3f} (uç boşluğu kaçağı hariç, ~%2–3 ek)")
    with open(os.path.join(HERE, "turbin_bogaz.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(sat) + "\n")


if __name__ == "__main__":
    main()
