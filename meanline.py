"""1D ortalama hat (meanline) ön tasarımı — CFD öncesi aşama.

0D çevrimden (cycle.py) gelen termodinamik durumları gerçek geometriye bağlar:
  * Radyal kompresör: inducer hız üçgenleri, kayma (Stanitz), çark çıkışı,
    kanatsız difüzör boyunca Mach / akış açısı, kaba disk gerilmesi
  * Eksenel türbin: ortalama çapta ve serbest girdapla göbek/uçta hız üçgenleri,
    yük (ψ), akış (φ) katsayıları, reaksiyon, Zweifel, AN² kök gerilmesi
  * Yanma odası: referans hız, kalış süresi, basınç kaybı faktörü
  * CFD için sınır koşulları, Reynolds sayıları ve y+=1 ilk hücre yüksekliği

Yalnızca Python standart kütüphanesi. Kullanım:  py -X utf8 meanline.py
Çıktılar: meanline_sonuclar.txt, cfd_sinir_kosullari.json, ucgen_wu.svg, ucgen_modeljet.svg
"""
import json
import math
import os

from cycle import analiz, cp_a, g_a, cp_g, g_g, R, T0, P0

HERE = os.path.dirname(os.path.abspath(__file__))
_out = []


def p(s=""):
    print(s)
    _out.append(s)


def row(name, val, unit=""):
    p(f"  {name:<44}{val:>16}  {unit}")


# ---------------------------------------------------------------- yardımcılar
def ses(T, g):
    return math.sqrt(g * R * T)


def mu_hava(T):
    """Sutherland viskozitesi (Pa·s)."""
    return 1.716e-5 * (T / 273.15) ** 1.5 * (273.15 + 110.4) / (T + 110.4)


def statik(Tt, Pt, C, cp, g):
    """Toplam durumdan statik T, P, ρ (izentropik)."""
    T = Tt - C * C / (2 * cp)
    if T <= 1.0:
        return 1.0, 0.0, 0.0
    P = Pt * (T / Tt) ** (g / (g - 1))
    return T, P, P / (R * T)


def coz_hiz(G, f_rho, Cmax=900.0):
    """ρ(C)·C = G sağlayan en küçük (sübsonik dal) C. Çözüm yoksa None -> boğulma."""
    step = 1.0
    C = step
    while C < Cmax:
        if f_rho(C) * C >= G:
            a, b = C - step, C
            for _ in range(40):
                m = 0.5 * (a + b)
                if f_rho(m) * m >= G:
                    b = m
                else:
                    a = m
            return b
        C += step
    return None


def ilk_hucre(rho, V, L, T):
    """Düz levha bağıntısıyla y+=1 için ilk hücre yüksekliği (m) ve Re."""
    mu = mu_hava(T)
    Re = rho * V * L / mu
    Cf = 0.026 / Re ** (1 / 7)
    u_tau = V * math.sqrt(Cf / 2)
    return Re, mu / (rho * u_tau)


# ---------------------------------------------------------------- kompresör
def kompresor(m, N, D2, D1t, D1h, Z, b2, eta_c, mu=1.04, kenar=1, eta_imp=None,
              blokaj=0.90, b_dif=None, r_dif=None, ro_cark=2810.0, L_mer=None,
              T01=T0, P01=P0, sigma=None):
    om = 2 * math.pi * N / 60
    ms = m / kenar
    r = dict(m=m, N=N, D2=D2, D1t=D1t, D1h=D1h, Z=Z, b2=b2, kenar=kenar, eta_c=eta_c, mu=mu)

    # --- inducer (ön döndürme yok, eksenel giriş)
    A1 = math.pi / 4 * (D1t ** 2 - D1h ** 2)
    C1 = coz_hiz(ms / A1, lambda C: statik(T01, P01, C, cp_a, g_a)[2])
    T1, P1, rho1 = statik(T01, P01, C1, cp_a, g_a)
    a1 = ses(T1, g_a)
    ind = {}
    for ad, D in (("göbek", D1h), ("orta", math.sqrt((D1t ** 2 + D1h ** 2) / 2)), ("uç", D1t)):
        U = om * D / 2
        W = math.hypot(U, C1)
        ind[ad] = dict(D=D, U=U, W=W, beta=math.degrees(math.atan(U / C1)), M_rel=W / a1)
    r.update(C1=C1, T1=T1, P1=P1, rho1=rho1, M1=C1 / a1, ind=ind)

    # --- enerji aktarımı
    r["sigma_kaynak"] = "CFD" if sigma else "Stanitz"
    if sigma is None:
        sigma = 1 - 0.63 * math.pi / Z      # Stanitz, radyal kanat
    U2 = om * D2 / 2
    w = sigma * mu * U2 ** 2
    dT0 = w / cp_a
    T02 = T01 + dT0
    PR = (1 + eta_c * dT0 / T01) ** (g_a / (g_a - 1))
    if eta_imp is None:
        eta_imp = min(eta_c + 0.12, 0.92)
    P02i = P01 * (1 + eta_imp * dT0 / T01) ** (g_a / (g_a - 1))
    Ct2 = sigma * U2
    r.update(sigma=sigma, U2=U2, w=w, T02=T02, PR=PR, P02=P01 * PR, eta_imp=eta_imp, P02i=P02i, Ct2=Ct2)

    # --- çark çıkışı (b2 ile süreklilik)
    A2 = math.pi * D2 * b2 * blokaj
    Cr2 = coz_hiz(ms / A2, lambda c: statik(T02, P02i, math.hypot(c, Ct2), cp_a, g_a)[2])
    r["bogulma"] = Cr2 is None
    # önerilen b2: meridyen hız oranı Cr2/C1 ≈ 0.9
    Cr_h = 0.9 * C1
    rho_h = statik(T02, P02i, math.hypot(Cr_h, Ct2), cp_a, g_a)[2]
    r["b2_oneri"] = ms / (rho_h * Cr_h * math.pi * D2 * blokaj)
    if Cr2 is not None:
        C2 = math.hypot(Cr2, Ct2)
        T2, P2, rho2 = statik(T02, P02i, C2, cp_a, g_a)
        Wt2 = U2 - Ct2
        W2 = math.hypot(Wt2, Cr2)
        r.update(Cr2=Cr2, C2=C2, T2=T2, P2=P2, rho2=rho2, M2=C2 / ses(T2, g_a),
                 alfa2=math.degrees(math.atan(Ct2 / Cr2)), W2=W2,
                 beta2=math.degrees(math.atan(Wt2 / Cr2)), difuzyon=ind["uç"]["W"] / W2)

    # --- kanatsız difüzör (rCθ sabit, kayıpsız)
    if Cr2 is not None and b_dif and r_dif:
        r2 = D2 / 2
        prof = []
        for i in range(61):
            rr = r2 + (r_dif - r2) * i / 60
            Ct = Ct2 * r2 / rr
            Cr = coz_hiz(m / (2 * math.pi * rr * b_dif),
                         lambda c: statik(T02, P02i, math.hypot(c, Ct), cp_a, g_a)[2])
            if Cr is None:
                prof.append((rr, None, None))
                continue
            C = math.hypot(Cr, Ct)
            T = statik(T02, P02i, C, cp_a, g_a)[0]
            prof.append((rr, C / ses(T, g_a), math.degrees(math.atan(Ct / Cr))))
        r["dif"] = prof

    # --- kaba mekanik kontrol: düz disk merkez gerilmesi (3+ν)/8·ρU²
    r["sigma_disk"] = (3 + 0.33) / 8 * ro_cark * U2 ** 2
    if L_mer:
        r["Re"], r["y1"] = ilk_hucre(rho1, ind["uç"]["W"], L_mer, T1)
        r["L_mer"] = L_mer
    return r


def kompresor_yazdir(c):
    p(" Kompresör — inducer (giriş)")
    row("Eksenel hız C1 / Mach", f"{c['C1']:.1f} / {c['M1']:.3f}", "m/s / -")
    for ad, d in c["ind"].items():
        row(f"  {ad:6s} Ø{d['D']*1e3:.1f}: U / W / β (eksenden)",
            f"{d['U']:.0f} / {d['W']:.0f} / {d['beta']:.1f}°", "")
    row("Uç bağıl Mach M_rel1t", f"{c['ind']['uç']['M_rel']:.3f}", "(< 0.9 iyi)")
    p(" Kompresör — çark")
    row(f"Kanat sayısı / kayma faktörü σ ({c['sigma_kaynak']})", f"{c['Z']} / {c['sigma']:.3f}", "")
    row("Uç hızı U2", f"{c['U2']:.1f}", "m/s")
    row("Özgül iş (σ·μ·U2²)", f"{c['w']/1e3:.1f}", "kJ/kg")
    row("Basınç oranı (η_c ile)", f"{c['PR']:.3f}", "")
    row("Çıkış genişliği b2 (CAD) / önerilen", f"{c['b2']*1e3:.1f} / {c['b2_oneri']*1e3:.1f}", "mm")
    if c["bogulma"]:
        p("  !! Çark çıkışı bu b2 ile BOĞULUYOR — debi geçemez, b2 büyütülmeli.")
        return
    row("Radyal hız Cr2 / teğetsel Cθ2", f"{c['Cr2']:.1f} / {c['Ct2']:.1f}", "m/s")
    row("Mutlak hız C2 / Mach M2", f"{c['C2']:.1f} / {c['M2']:.3f}", "")
    row("Mutlak akış açısı α2 (radyalden)", f"{c['alfa2']:.1f}", "°")
    row("Bağıl hız W2 / açı β2 (radyalden)", f"{c['W2']:.1f} / {c['beta2']:.1f}°", "")
    row("Difüzyon oranı W1t/W2", f"{c['difuzyon']:.2f}", "(< ~1.9)")
    if "dif" in c:
        prof = [x for x in c["dif"] if x[1] is not None]
        if len(prof) < len(c["dif"]):
            p("  !! Kanatsız difüzörde boğulma var (genişlik çok dar).")
        if prof:
            ses_alti = next((x for x in prof if x[1] < 1.0), None)
            if c["M2"] > 1:
                row("Difüzörde M<1 olduğu yarıçap",
                    f"{ses_alti[0]*1e3:.1f}" if ses_alti else "yok", "mm")
            son = prof[-1]
            row(f"Difüzör çıkışı r={son[0]*1e3:.1f} mm: Mach / α", f"{son[1]:.3f} / {son[2]:.1f}°", "")
    row("Düz disk merkez gerilmesi (kaba)", f"{c['sigma_disk']/1e6:.0f}", "MPa")
    if "Re" in c:
        row(f"Re (W1t, L={c['L_mer']*1e3:.0f} mm) / y+=1 ilk hücre", f"{c['Re']:.2e} / {c['y1']*1e6:.1f}", "- / µm")


# ---------------------------------------------------------------- kanatlı difüzör
def kanatli_difuzor(c, r3, r4, b, Zv, a4, zeta=0.12):
    """Kanatsız boşluk (r2->r3, rCθ sabit) + kanatlı difüzör (r3->r4, çıkış akış açısı a4, radyalden).
    zeta: kanatlı bölümde giriş dinamik basıncı cinsinden toplam basınç kaybı (tipik 0.08–0.15)."""
    m, r2 = c["m"], c["D2"] / 2
    T0_, P0_ = c["T02"], c["P02i"]

    def durum(r, Ct=None, alfa=None, Pt=P0_):
        if alfa is None:
            f = lambda q: statik(T0_, Pt, math.hypot(q, Ct), cp_a, g_a)[2]
            Cr = coz_hiz(m / (2 * math.pi * r * b), f)
            if Cr is None:
                return None
        else:
            ta = math.tan(math.radians(alfa))
            f = lambda q: statik(T0_, Pt, q * math.sqrt(1 + ta * ta), cp_a, g_a)[2]
            Cr = coz_hiz(m / (2 * math.pi * r * b), f)
            Ct = Cr * ta
        C = math.hypot(Cr, Ct)
        T, p, rho = statik(T0_, Pt, C, cp_a, g_a)
        return dict(r=r, Cr=Cr, Ct=Ct, C=C, p=p, T=T, M=C / ses(T, g_a), alfa=math.degrees(math.atan2(Ct, Cr)))

    g3 = durum(r3, Ct=c["Ct2"] * r2 / r3)
    Pt4 = P0_ - zeta * (P0_ - g3["p"])
    g4 = durum(r4, alfa=a4, Pt=Pt4)
    g4_kanatsiz = durum(r4, Ct=c["Ct2"] * r2 / r4)
    s3 = 2 * math.pi * r3 / Zv
    return dict(g3=g3, g4=g4, g4k=g4_kanatsiz, Cp=(g4["p"] - g3["p"]) / (P0_ - g3["p"]), Pt4=Pt4,
                bogaz=s3 * math.cos(math.radians(g3["alfa"])), Zv=Zv, a4=a4, b=b)


def difuzor_yazdir(d):
    g3, g4, gk = d["g3"], d["g4"], d["g4k"]
    p(" Kanatlı difüzör")
    row("Kanat sayısı / genişlik", f"{d['Zv']} / {d['b']*1e3:.1f}", "- / mm")
    row(f"Giriş r={g3['r']*1e3:.1f} mm: Mach / α (radyalden)", f"{g3['M']:.3f} / {g3['alfa']:.1f}°", "= kanat giriş açısı")
    row("Giriş boğazı (yaklaşık, kalınlık hariç)", f"{d['bogaz']*1e3:.2f}", "mm")
    row(f"Çıkış r={g4['r']*1e3:.1f} mm: Mach / α", f"{g4['M']:.3f} / {g4['alfa']:.1f}°", "")
    row("Statik basınç: kanatlı / kanatsız (aynı r)", f"{g4['p']/1e5:.3f} / {gk['p']/1e5:.3f}", "bar")
    row("Basınç kazanım katsayısı Cp (r3→r4)", f"{d['Cp']:.2f}", "(0.5–0.7 tipik)")


# ---------------------------------------------------------------- türbin
def turbin(m_g, N, r_h, r_t, w_t, T03, P03, Z, cx, alfa3=0.0, eta_N=0.95, ro=7900.0):
    om = 2 * math.pi * N / 60
    r_m = 0.5 * (r_h + r_t)
    U = om * r_m
    A = math.pi * (r_t ** 2 - r_h ** 2)
    t3 = math.tan(math.radians(alfa3))

    def giris(Ca):
        v3 = -Ca * t3                       # dönüşe ters çıkış girdabı negatif
        v2 = w_t / U + v3
        C2 = math.hypot(Ca, v2)
        T2 = T03 - C2 ** 2 / (2 * cp_g)
        if T2 <= 1:
            return None
        T2s = T03 - (T03 - T2) / eta_N
        P2 = P03 * (T2s / T03) ** (g_g / (g_g - 1))
        return v2, v3, C2, T2, P2, P2 / (R * T2)

    Ca = coz_hiz(m_g / A, lambda c: (giris(c) or (0,) * 6)[5])
    r = dict(r_h=r_h, r_t=r_t, r_m=r_m, U=U, A=A, Z=Z, cx=cx, alfa3=alfa3, w_t=w_t,
             T03=T03, P03=P03, m_g=m_g, N=N, bogulma=Ca is None)
    if Ca is None:
        return r
    v2, v3, C2, T2, P2, rho2 = giris(Ca)
    a2 = ses(T2, g_g)
    W2 = math.hypot(Ca, v2 - U)
    T03c = T03 - w_t / cp_g
    C3 = math.hypot(Ca, v3)
    T3 = T03c - C3 ** 2 / (2 * cp_g)
    W3 = math.hypot(Ca, U - v3)
    r.update(Ca=Ca, v2=v2, v3=v3, C2=C2, T2=T2, P2=P2, rho2=rho2, M2=C2 / a2, W2=W2,
             M_rel2=W2 / a2, M_rel3=W3 / ses(T3, g_g), C3=C3, T03c=T03c,
             alfa2=math.degrees(math.atan(v2 / Ca)),
             psi=w_t / U ** 2, phi=Ca / U)
    # serbest girdap: göbek / orta / uç
    kes = {}
    for ad, rr in (("göbek", r_h), ("orta", r_m), ("uç", r_t)):
        Ur = om * rr
        v2r, v3r = v2 * r_m / rr, v3 * r_m / rr
        kes[ad] = dict(r=rr, U=Ur, alfa2=math.degrees(math.atan(v2r / Ca)),
                       beta2=math.degrees(math.atan((v2r - Ur) / Ca)),
                       beta3=math.degrees(math.atan((Ur - v3r) / Ca)),
                       reaksiyon=1 - (v2r + v3r) / (2 * Ur))
    r["kes"] = kes
    b2r, b3r = math.radians(kes["orta"]["beta2"]), math.radians(kes["orta"]["beta3"])
    s = 2 * math.pi * r_m / Z
    r["s"] = s
    yuk = 2 * math.cos(b3r) ** 2 * (math.tan(b2r) + math.tan(b3r))
    r["zweifel"] = (s / cx) * yuk
    r["cx_oneri"] = s * yuk / 0.8
    r["sigma_kok"] = ro * om ** 2 * A / (2 * math.pi) * 0.67     # konik kanat ~2/3
    r["AN2"] = A * N ** 2
    r["Re"], r["y1"] = ilk_hucre(rho2, W2, cx, T2)
    return r


def turbin_yazdir(t):
    p(" Türbin — ortalama çap")
    if t["bogulma"]:
        p("  !! Türbin halkasında debi geçmiyor (boğulma) — halka alanı büyütülmeli.")
        return
    row("Göbek / orta / uç yarıçapı", f"{t['r_h']*1e3:.1f} / {t['r_m']*1e3:.1f} / {t['r_t']*1e3:.1f}", "mm")
    row("Ortalama çevresel hız U", f"{t['U']:.1f}", "m/s")
    row("Yük katsayısı ψ = Δh/U²", f"{t['psi']:.2f}", "(tek kademe ≤ ~2)")
    row("Akış katsayısı φ = Ca/U", f"{t['phi']:.2f}", "(0.4–1.0)")
    row("Eksenel hız Ca", f"{t['Ca']:.1f}", "m/s")
    row("Rotor girişi Cθ2 / α2 (eksenden)", f"{t['v2']:.1f} / {t['alfa2']:.1f}°", "")
    row("Rotor girişi M2 / M_rel2", f"{t['M2']:.3f} / {t['M_rel2']:.3f}", "")
    row("Rotor çıkışı α3 / M_rel3", f"{t['alfa3']:.1f}° / {t['M_rel3']:.3f}", "")
    row("Rotor giriş statik P / T", f"{t['P2']/1e5:.3f} / {t['T2']:.1f}", "bar / K")
    p(" Türbin — serbest girdap kesitleri (açılar eksenden)")
    p(f"  {'kesit':<8}{'r mm':>8}{'α2':>9}{'β2 (gir.)':>12}{'β3 (çık.)':>12}{'sapma':>9}{'reaksiyon':>11}")
    for ad, k in t["kes"].items():
        p(f"  {ad:<8}{k['r']*1e3:>8.1f}{k['alfa2']:>8.1f}°{k['beta2']:>11.1f}°{k['beta3']:>11.1f}°"
          f"{k['beta2']+k['beta3']:>8.1f}°{k['reaksiyon']:>11.3f}")
    if t["kes"]["göbek"]["reaksiyon"] < 0:
        p("  !! Göbekte reaksiyon negatif: göbekte akış kanat arasında yavaşlar (difüzyon), kayıp artar.")
    row("Hatve s / eksenel kord cx", f"{t['s']*1e3:.1f} / {t['cx']*1e3:.1f}", "mm")
    row("Zweifel katsayısı (0.8 hedef)", f"{t['zweifel']:.2f}", "")
    row("Zweifel=0.8 için önerilen cx", f"{t['cx_oneri']*1e3:.1f}", "mm")
    row("Kanat kök gerilmesi (AN², konik)", f"{t['sigma_kok']/1e6:.0f}", "MPa")
    row("AN²", f"{t['AN2']:.2e}", "m²·rpm²")
    row("Re (W2, cx) / y+=1 ilk hücre", f"{t['Re']:.2e} / {t['y1']*1e6:.1f}", "- / µm")


# ---------------------------------------------------------------- yanma odası
def yanma(m, f, T_in, P_in, T_out, A_ref, L, dp):
    rho = P_in / (R * T_in)
    V = m / (rho * A_ref)
    q = 0.5 * rho * V ** 2
    T_ort = 0.5 * (T_in + T_out)
    V_ort = m * (1 + f) / (P_in / (R * T_ort) * A_ref)
    return dict(V=V, PLF=dp * P_in / q, tau=L / V_ort, A=A_ref, L=L)


def yanma_yazdir(y):
    p(" Yanma odası")
    row("Referans kesit / uzunluk", f"{y['A']*1e4:.1f} / {y['L']*1e3:.0f}", "cm² / mm")
    row("Referans hız (giriş yoğunluğu)", f"{y['V']:.1f}", "m/s (10–25 tipik)")
    row("Ortalama kalış süresi", f"{y['tau']*1e3:.1f}", "ms (>3–5 ms iyi)")
    row("Basınç kaybı faktörü ΔP/q_ref", f"{y['PLF']:.1f}", "(20–40 tipik)")


# ---------------------------------------------------------------- SVG hız üçgenleri
RENK = {"C": "#1f6fd1", "W": "#d9822b", "U": "#555555"}


def svg_ucgenler(paneller, yol, baslik):
    pw, ph = 360, 400
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{pw*len(paneller)}" height="{ph}" '
           f'font-family="Segoe UI, Arial" font-size="12">',
           f'<rect width="100%" height="100%" fill="white"/>', "<defs>"]
    for k, col in RENK.items():
        out.append(f'<marker id="ok{k}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" '
                   f'markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{col}"/></marker>')
    out.append("</defs>")
    out.append(f'<text x="12" y="20" font-size="15" font-weight="bold">{baslik}</text>')
    for i, (tit, alt, vek) in enumerate(paneller):
        xs = [v for e in vek for v in (e[1], e[3])]
        ys = [v for e in vek for v in (e[2], e[4])]
        mnx, mxx, mny, mxy = min(xs), max(xs), min(ys), max(ys)
        s = min((pw - 90) / max(mxx - mnx, 1), (ph - 130) / max(mxy - mny, 1))
        ox = i * pw + 45 - mnx * s + ((pw - 90) - (mxx - mnx) * s) / 2
        oy = 80 + mxy * s
        X = lambda x: ox + x * s
        Y = lambda y: oy - y * s
        out.append(f'<text x="{i*pw+14}" y="46" font-size="13" font-weight="bold">{tit}</text>')
        out.append(f'<text x="{i*pw+14}" y="63" fill="#666">{alt}</text>')
        if i:
            out.append(f'<line x1="{i*pw}" y1="34" x2="{i*pw}" y2="{ph-10}" stroke="#ddd"/>')
        for lab, x0, y0, x1, y1, tip, kesik in vek:
            col = RENK[tip]
            d = ' stroke-dasharray="6 4"' if kesik else ""
            out.append(f'<line x1="{X(x0):.1f}" y1="{Y(y0):.1f}" x2="{X(x1):.1f}" y2="{Y(y1):.1f}" '
                       f'stroke="{col}" stroke-width="2.2"{d} marker-end="url(#ok{tip})"/>')
            mx, my = (X(x0) + X(x1)) / 2, (Y(y0) + Y(y1)) / 2
            dx, dy = X(x1) - X(x0), Y(y1) - Y(y0)
            n = math.hypot(dx, dy) or 1
            out.append(f'<text x="{mx - dy/n*14:.1f}" y="{my + dx/n*14 + 4:.1f}" fill="{col}" '
                       f'text-anchor="middle">{lab}</text>')
        out.append(f'<text x="{i*pw+14}" y="{ph-14}" fill="#888" font-size="11">'
                   f'yatay: çevresel (dönüş →), dikey: ana akış ↑</text>')
    out.append("</svg>")
    with open(yol, "w", encoding="utf-8") as fh:
        fh.write("\n".join(out))


def ucgen_paneli(c, t):
    ind = c["ind"]["uç"]
    pan = [("Inducer ucu", f"Ø{ind['D']*1e3:.0f} mm, β1={ind['beta']:.0f}°",
            [(f"C1 {c['C1']:.0f}", 0, 0, 0, c["C1"], "C", False),
             (f"W1 {ind['W']:.0f}", 0, 0, -ind["U"], c["C1"], "W", False),
             (f"U1 {ind['U']:.0f}", -ind["U"], c["C1"], 0, c["C1"], "U", False)])]
    if not c["bogulma"]:
        pan.append(("Çark çıkışı", f"M2={c['M2']:.2f}, α2={c['alfa2']:.0f}° (radyalden)",
                    [(f"C2 {c['C2']:.0f}", 0, 0, c["Ct2"], c["Cr2"], "C", False),
                     (f"W2 {c['W2']:.0f}", 0, 0, c["Ct2"] - c["U2"], c["Cr2"], "W", False),
                     (f"U2 {c['U2']:.0f}", c["Ct2"] - c["U2"], c["Cr2"], c["Ct2"], c["Cr2"], "U", False)]))
    if not t["bogulma"]:
        Ca, U, v2, v3 = t["Ca"], t["U"], t["v2"], t["v3"]
        pan.append(("Türbin (ortalama çap)", "düz: giriş (2), kesik: çıkış (3)",
                    [(f"C2 {t['C2']:.0f}", 0, 0, v2, Ca, "C", False),
                     (f"W2 {t['W2']:.0f}", 0, 0, v2 - U, Ca, "W", False),
                     (f"U {U:.0f}", v2 - U, Ca, v2, Ca, "U", False),
                     (f"C3 {t['C3']:.0f}", 0, 0, v3, Ca, "C", True),
                     (f"W3", 0, 0, v3 - U, Ca, "W", True)]))
    return pan


# ---------------------------------------------------------------- motor sürücüsü
def motor(ad, kisa, comp_kw, TIT, eta_t, dp_b, turb_kw, yanma_kw, eta_m=0.98):
    p("=" * 78)
    p(f" {ad}")
    p("=" * 78)
    c = kompresor(**comp_kw)
    cyc = analiz(PR_c=c["PR"], TIT=TIT, eta_c=comp_kw["eta_c"], eta_t=eta_t, m_air=comp_kw["m"],
                 N_rpm=comp_kw["N"], sigma=c["sigma"], mu=comp_kw.get("mu", 1.04), dp_b=dp_b, eta_m=eta_m)
    p(" Çevrim (geometriden gelen basınç oranıyla yeniden çözüldü)")
    row("Basınç oranı / itki / TSFC", f"{c['PR']:.2f} / {cyc['F']:.0f} / {cyc['TSFC']:.1f}", "- / N / g/(N·h)")
    row("Tutarlılık: çevrimin D2'si / CAD D2", f"{cyc['D2']*1e3:.1f} / {comp_kw['D2']*1e3:.1f}", "mm")
    kompresor_yazdir(c)
    P03 = cyc["P2"] * (1 - dp_b)
    yk = yanma(comp_kw["m"], cyc["f"], cyc["T2"], cyc["P2"], TIT, dp=dp_b, **yanma_kw)
    yanma_yazdir(yk)
    t = turbin(comp_kw["m"] * (1 + cyc["f"]), comp_kw["N"], w_t=cyc["w_t"], T03=TIT, P03=P03, **turb_kw)
    turbin_yazdir(t)
    p(" Nozul")
    row("Basınç oranı / boğulma / çıkış alanı",
        f"{cyc['NPR']:.2f} / {'evet' if cyc['choked'] else 'hayır'} / {cyc['A5']*1e4:.1f}", "- / - / cm²")
    svg_ucgenler(ucgen_paneli(c, t), os.path.join(HERE, f"ucgen_{kisa}.svg"), f"{ad} — hız üçgenleri (m/s)")
    return c, cyc, t, yk


def cfd_sinir(c, cyc, t, ad):
    """Bileşen bazlı CFD sınır koşulları (tek kanat aralığı, periyodik)."""
    d = {"motor": ad, "gaz": {"hava_cp": cp_a, "hava_gamma": g_a, "sicak_cp": cp_g, "sicak_gamma": g_g, "R": R}}
    d["kompresor"] = {
        "alan": f"tek kanat aralığı, {360 / c['Z']:.2f}° periyodik" + (", çift taraflı: tek yüz modellenir" if c["kenar"] > 1 else ""),
        "giris_toplam_basinc_Pa": P0, "giris_toplam_sicaklik_K": T0, "giris_akis_yonu": "eksenel",
        "devir_rpm": c["N"], "cikis_kutle_debisi_kg_s": c["m"] / c["kenar"],
        "cikis_statik_basinc_tahmini_Pa": round(c.get("P2", float("nan"))),
        "ilk_hucre_yuksekligi_um": round(c.get("y1", float("nan")) * 1e6, 2),
        "turbulans_modeli": "k-omega SST", "kontrol_degerleri": {
            "basinc_orani": round(c["PR"], 3), "M2": round(c.get("M2", float("nan")), 3),
            "alfa2_radyalden_deg": round(c.get("alfa2", float("nan")), 1)}}
    if not t["bogulma"]:
        d["turbin"] = {
            "alan": f"tek kanat aralığı, {360 / t['Z']:.2f}° periyodik",
            "giris_toplam_basinc_Pa": round(t["P03"]), "giris_toplam_sicaklik_K": t["T03"],
            "giris_akis_acisi_eksenden_deg (NGV yoksa rotor önü)": round(t["alfa2"], 1),
            "devir_rpm": t["N"], "cikis_statik_basinc_tahmini_Pa": round(cyc["P4"]),
            "kutle_debisi_kg_s": round(t["m_g"], 4),
            "ilk_hucre_yuksekligi_um": round(t["y1"] * 1e6, 2), "turbulans_modeli": "k-omega SST",
            "kontrol_degerleri": {"psi": round(t["psi"], 3), "phi": round(t["phi"], 3),
                                  "M_rel2": round(t["M_rel2"], 3)}}
    return d


if __name__ == "__main__":
    sonuc = {}
    # ---------------- Whittle WU (1937): CAD'deki ölçüler (build_wu.ps1)
    c, cyc, t, y = motor(
        "WHITTLE WU (1937) — temsili model", "wu",
        dict(m=11.7, N=17750, D2=0.4826, D1t=0.260, D1h=0.152, Z=30, b2=0.014, eta_c=0.80,
             kenar=2, b_dif=0.050, r_dif=0.3915, ro_cark=2810.0, L_mer=0.18),
        TIT=1052.0, eta_t=0.80, dp_b=0.05,
        turb_kw=dict(r_h=0.134, r_t=0.202, Z=66, cx=0.038),   # cx: CAD v2 (kamburlu kanat)
        yanma_kw=dict(A_ref=math.pi * 0.205 ** 2, L=0.66))
    sonuc["whittle_wu"] = cfd_sinir(c, cyc, t, "Whittle WU")

    # ---------------- Model jet: önce CAD'deki haliyle (12 kanat, b2 = 2 mm)
    mj = dict(m=0.2525, N=101674, D2=0.066, D1t=0.0468, D1h=0.015, Z=12, b2=0.002, eta_c=0.75,
              b_dif=0.005, r_dif=0.046, L_mer=0.030)
    mj_t = dict(turb_kw=dict(r_h=0.0193, r_t=0.0319, Z=27, cx=0.005),
                yanma_kw=dict(A_ref=math.pi * (0.046 ** 2 - 0.016 ** 2), L=0.106))
    motor("MODEL JET — CAD v1 (12 kanat, b2 = 2 mm, 27 türbin kanadı)", "modeljet_v1", mj,
          TIT=1000.0, eta_t=0.80, dp_b=0.05, **mj_t)

    # ---------------- Model jet: CAD v2 (build_turbojet.ps1 -> cad_v2)
    mj2 = dict(mj, Z=24, b2=0.0055, b_dif=0.0067)
    mj2_t = dict(turb_kw=dict(r_h=0.0193, r_t=0.0319, Z=40, cx=0.0076), yanma_kw=mj_t["yanma_kw"])
    c, cyc, t, y = motor("MODEL JET — CAD v2 (12+12 ara kanat, b2 = 5.5 mm, 40 kamburlu türbin kanadı)",
                         "modeljet", mj2, TIT=1000.0, eta_t=0.80, dp_b=0.05, **mj2_t)
    sonuc["model_jet"] = cfd_sinir(c, cyc, t, "Model jet (düzeltilmiş)")

    # ---------------- Model jet v3: CFD kalibrasyonu (σ = 0.886, 3B Euler) + kanatlı difüzör
    # Gerekli özgül işi (v2 tasarımı: σ_Stanitz·μ·U2²) σ_CFD ile sağlayan devir:
    N3 = round(mj2["N"] * math.sqrt(c["sigma"] / 0.886), -1)
    mj3 = dict(mj2, N=N3, sigma=0.886)
    c3, cyc3, t3, y3 = motor(f"MODEL JET — v3 (σ = 0.886 CFD, {N3:,.0f} rpm, kanatlı difüzör)", "modeljet_v3",
                             mj3, TIT=1000.0, eta_t=0.80, dp_b=0.05, **mj2_t)
    dif = kanatli_difuzor(c3, r3=0.0355, r4=0.0450, b=0.0067, Zv=17, a4=55.0)
    difuzor_yazdir(dif)
    sonuc["model_jet_v3"] = cfd_sinir(c3, cyc3, t3, "Model jet v3")
    sonuc["model_jet_v3"]["difuzor"] = {
        "kanat_sayisi": 17, "r3_m": 0.0355, "r4_m": 0.045, "genislik_m": 0.0067,
        "giris_toplam_basinc_Pa": round(c3["P02i"]), "giris_toplam_sicaklik_K": round(c3["T02"], 2),
        "giris_akis_acisi_radyalden_deg": round(dif["g3"]["alfa"], 2),
        "cikis_statik_basinc_tahmini_Pa": round(dif["g4"]["p"]), "kutle_debisi_kg_s": c3["m"]}

    with open(os.path.join(HERE, "cfd_sinir_kosullari.json"), "w", encoding="utf-8") as fh:
        json.dump(sonuc, fh, ensure_ascii=False, indent=2)
    with open(os.path.join(HERE, "meanline_sonuclar.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(_out) + "\n")
