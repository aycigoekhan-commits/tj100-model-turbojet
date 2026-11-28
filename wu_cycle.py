"""Power Jets WU (Whittle Unit, 1. model, 1937) - çevrim doğrulaması.

Kaynak (tasarım varsayımları, Wikipedia 'Power Jets WU'):
  basınç oranı ~4.4, hava debisi ~11.7 kg/s, devir 17 750 rpm,
  TIT ~779 °C (1052 K), itki ~6.18 kN, SFC 0.942 lb/(lbf·h),
  çark Ø19 in (483 mm) / tasarım verisi Ø500 mm, uç hızı ~465 m/s.
Not: Bu değerler tasarım hedefidir; 1937 testlerinde motor en fazla ~13 600 rpm'e çıktı.
"""
from cycle import analiz, yazdir, row

KAYNAK = dict(F=6180.0, SFC_g_Nh=0.942 * 0.4536 / 4.448 * 1000, U2=465.0, N=17750)

# 1) Whittle'ın tasarım varsayımlarına yakın verimler (iyimser, ~%80)
r1 = analiz(PR_c=4.4, TIT=1052.0, eta_c=0.80, eta_t=0.80, m_air=11.7, N_rpm=17750,
            dp_b=0.05, eta_n=0.95)
yazdir(r1, "WHITTLE WU - TASARIM VARSAYIMI (eta_c = eta_t = 0.80)")

# 2) 1937 teknolojisi için gerçekçi verimler (kompresör ~%65-70)
r2 = analiz(PR_c=4.0, TIT=1052.0, eta_c=0.68, eta_t=0.75, m_air=11.7, N_rpm=17750,
            dp_b=0.08, eta_n=0.95)
yazdir(r2, "WHITTLE WU - GERÇEKÇİ 1937 VERİMLERİ (eta_c 0.68, eta_t 0.75)")

print(" Kaynak ile karşılaştırma (tasarım hedefi)")
row("Kaynak itki", f"{KAYNAK['F']:.0f}", "N")
row("Hesap itki (varsayım / gerçekçi)", f"{r1['F']:.0f} / {r2['F']:.0f}", "N")
row("Kaynak TSFC", f"{KAYNAK['SFC_g_Nh']:.1f}", "g/(N·h)")
row("Hesap TSFC (varsayım / gerçekçi)", f"{r1['TSFC']:.1f} / {r2['TSFC']:.1f}", "g/(N·h)")
row("Kaynak çark uç hızı", f"{KAYNAK['U2']:.0f}", "m/s")
row("Hesap çark uç hızı (varsayım)", f"{r1['U2']:.0f}", "m/s")
row("Hesap çark çapı @17 750 rpm", f"{r1['D2']*1e3:.0f}", "mm (kaynak 483-500)")
