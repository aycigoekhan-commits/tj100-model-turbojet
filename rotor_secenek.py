"""Rotor tasarım seçenekleri: rulman konumu × mil profili × rulman rijitliği
-> çalışma aralığında (%55–115) senkron ileri kritik var mı?"""
import rotordinamik as rd

N0 = rd.N0
SECENEK = {
    "A: rulman 50/168, düz Ø8 (mevcut)": ((50.0, 168.0), []),
    "F: rulman 49/179.5, düz Ø8": ((49.0, 179.5), []),
    "G: rulman 49/179.5, Ø8 muylu + arası Ø14": ((49.0, 179.5), [(53, 175, 14.0, 0.0)]),
    "H: rulman 49/179.5, Ø8 muylu + arası Ø16/Ø10 boru": ((49.0, 179.5), [(53, 175, 16.0, 10.0)]),
    "I: rulman 49/179.5, düz Ø10": ((49.0, 179.5), [(0, 300, 10.0, 0.0)]),
}
RUL = [("O-halka çok yumuşak 3e5", 3e5), ("O-halka yumuşak 1e6", 1e6), ("O-halka orta 3e6", 3e6),
       ("sert 1e7", 1e7), ("çok sert 3e7", 3e7)]


def main():
    sat = ["ROTOR SEÇENEKLERİ — senkron ileri kritikler (% tasarım devri); yasak bölge %55–115"]
    for ad, (xr, prof) in SECENEK.items():
        sat.append(f"\n{ad}")
        for rn, k in RUL:
            kr = [r / N0 * 100 for r in rd.ozdeger_tara(prof, k, x_rul=xr)]
            yasak = [x for x in kr if 55 <= x <= 115]
            sat.append(f"  {rn:<26}: " + ", ".join(f"%{x:.0f}" for x in kr if x < 140)
                       + ("   <- ARALIKTA KRİTİK" if yasak else "   UYGUN"))
    print("\n".join(sat))
    with open("rotor_secenekler.txt", "w", encoding="utf-8") as fh:
        fh.write("\n".join(sat) + "\n")


if __name__ == "__main__":
    main()
