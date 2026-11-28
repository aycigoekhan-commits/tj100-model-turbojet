"""Basit tek şaftlı turbojet - ön tasarım (0D çevrim + ana ölçüler).

Konfigürasyon: radyal (santrifüj) kompresör -> yanma odası ->
tek kademe eksenel türbin -> yakınsak nozul.
Standart dışı paket gerektirmez (yalnızca Python standart kütüphanesi).

Kullanım:
    py -X utf8 cycle.py            -> model jet (100 N) tasarımı
    from cycle import analiz       -> başka motorlar için (ör. wu_cycle.py)
"""
import math

cp_a, g_a = 1005.0, 1.40   # soğuk hava
cp_g, g_g = 1150.0, 1.33   # sıcak gaz
R = 287.0
T0, P0 = 288.15, 101325.0  # ISA deniz seviyesi, statik


def analiz(PR_c, TIT, eta_c, eta_t, F_target=None, m_air=None,
           eta_b=0.90, eta_m=0.98, eta_n=0.95, dp_b=0.05, LHV=43.0e6,
           D2=None, N_rpm=None, sigma=0.90, mu=1.04):
    """Çevrimi çözer. F_target ya da m_air verilmeli.
    D2 (m) verilirse devir, N_rpm verilirse çark çapı hesaplanır."""
    T2 = T0 * (1 + (PR_c ** ((g_a - 1) / g_a) - 1) / eta_c)
    P2 = P0 * PR_c
    w_c = cp_a * (T2 - T0)

    P3 = P2 * (1 - dp_b)
    T3 = TIT
    f = cp_g * (T3 - T2) / (eta_b * LHV - cp_g * T3)

    w_t = w_c / eta_m / (1 + f)
    T4 = T3 - w_t / cp_g
    T4s = T3 - (T3 - T4) / eta_t
    P4 = P3 * (T4s / T3) ** (g_g / (g_g - 1))

    crit = ((g_g + 1) / 2) ** (g_g / (g_g - 1))
    NPR = P4 / P0
    if NPR < crit:
        T5s = T4 * (P0 / P4) ** ((g_g - 1) / g_g)
        T5 = T4 - eta_n * (T4 - T5s)
        V5 = math.sqrt(2 * cp_g * (T4 - T5))
        P5 = P0
        choked = False
    else:
        T5 = T4 * 2 / (g_g + 1)
        V5 = math.sqrt(g_g * R * T5)
        P5 = P4 / crit
        choked = True
    rho5 = P5 / (R * T5)

    F_sp = (1 + f) * V5 + (P5 - P0) * (1 + f) / (rho5 * V5)
    if m_air is None:
        m_air = F_target / F_sp
    F = F_sp * m_air
    m_fuel = f * m_air
    TSFC = m_fuel / F * 3600 * 1000          # g/(N·h)
    eta_th = ((1 + f) * V5 ** 2 / 2) / (f * LHV)

    U2 = math.sqrt(w_c / (sigma * mu))
    if D2 is not None:
        N_rpm = U2 / (math.pi * D2) * 60
    elif N_rpm is not None:
        D2 = U2 * 60 / (math.pi * N_rpm)

    A5 = m_air * (1 + f) / (rho5 * V5)
    P_turb = w_t * m_air * (1 + f)

    return dict(T2=T2, P2=P2, w_c=w_c, f=f, T4=T4, P4=P4, NPR=NPR, choked=choked,
                V5=V5, T5=T5, F_sp=F_sp, m_air=m_air, m_fuel=m_fuel, F=F, TSFC=TSFC,
                eta_th=eta_th, U2=U2, D2=D2, N_rpm=N_rpm, A5=A5, P_turb=P_turb, w_t=w_t)


def row(name, val, unit=""):
    print(f"  {name:<38}{val:>14}  {unit}")


def yazdir(r, baslik):
    print("=" * 66)
    print(f" {baslik}")
    print("=" * 66)
    print(" Çevrim")
    row("Kompresör çıkış sıcaklığı T2", f"{r['T2']:.1f}", "K")
    row("Kompresör çıkış basıncı P2", f"{r['P2']/1e5:.3f}", "bar")
    row("Kompresör işi", f"{r['w_c']/1e3:.1f}", "kJ/kg")
    row("Yakıt/hava oranı f", f"{r['f']:.4f}", "")
    row("Türbin çıkış sıcaklığı T4", f"{r['T4']:.1f}", "K")
    row("Türbin çıkış basıncı P4", f"{r['P4']/1e5:.3f}", "bar")
    row("Nozul basınç oranı (boğulma?)", f"{r['NPR']:.3f} ({'evet' if r['choked'] else 'hayır'})", "")
    row("Egzoz hızı V5", f"{r['V5']:.1f}", "m/s")
    print(" Performans")
    row("Özgül itki", f"{r['F_sp']:.1f}", "N/(kg/s)")
    row("Hava debisi", f"{r['m_air']:.4f}", "kg/s")
    row("İtki", f"{r['F']:.1f}", "N")
    row("Yakıt debisi", f"{r['m_fuel']*1e3*60:.1f}", "g/dk")
    row("TSFC", f"{r['TSFC']:.1f}", "g/(N·h)")
    row("Isıl verim", f"{r['eta_th']*100:.1f}", "%")
    row("Türbin gücü", f"{r['P_turb']/1e3:.1f}", "kW")
    print(" Ana ölçüler")
    row("Kompresör uç hızı U2", f"{r['U2']:.1f}", "m/s")
    if r['D2']:
        row("Kompresör çark çapı D2", f"{r['D2']*1e3:.1f}", "mm")
    if r['N_rpm']:
        row("Devir", f"{r['N_rpm']:,.0f}", "rpm")
    row("Nozul çıkış alanı", f"{r['A5']*1e4:.1f}", "cm²")
    print("=" * 66)


if __name__ == "__main__":
    # Model jet (100 N) tasarımı
    r = analiz(PR_c=2.5, TIT=1000.0, eta_c=0.75, eta_t=0.80, F_target=100.0, D2=0.066)
    yazdir(r, "BASİT TURBOJET - ÖN TASARIM SONUÇLARI")
    # Ek boyutlar (model jet için)
    m_air, f = r['m_air'], r['f']
    D1h = 0.016
    Ca1 = 150.0
    T1 = T0 - Ca1 ** 2 / (2 * cp_a)
    rho1 = P0 * (T1 / T0) ** (g_a / (g_a - 1)) / (R * T1)
    D1t = math.sqrt(4 * m_air / (rho1 * Ca1) / math.pi + D1h ** 2)
    U_t = math.sqrt(r['w_t'] / 1.6)
    D_t = U_t * 60 / (math.pi * r['N_rpm'])
    D5 = math.sqrt(4 * r['A5'] / math.pi + 0.020 ** 2)
    row("Inducer uç çapı D1t", f"{D1t*1e3:.1f}", "mm")
    row("Türbin ortalama çapı", f"{D_t*1e3:.1f}", "mm")
    row("Nozul çıkış çapı (koni ile)", f"{D5*1e3:.1f}", "mm")
