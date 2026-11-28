"""SAF (sustainable aviation fuel) assessment — what changes when the TJ-100 runs on SAF instead of Jet A-1.

Fuels compared (typical literature values; for a real test take the values from the batch certificate of analysis):
  Jet A-1            fossil kerosene (ASTM D1655), reference
  50/50 HEFA blend   50 vol% Jet A-1 + 50 vol% HEFA-SPK (ASTM D7566 maximum blend ratio)
  HEFA-SPK 100 %     hydroprocessed esters and fatty acids (e.g. from used cooking oil), neat
  ATJ-SPK 100 %      alcohol-to-jet synthetic paraffinic kerosene, neat

Steps:
  1. fuel properties, stoichiometric fuel/air ratio from the hydrogen content, combustion-gas properties
  2. design point (cycle.py) and off-design points at 100 % and idle 67 % (offdesign.py, same engine geometry)
  3. combustor: primary-zone equivalence ratio, fuel flow per vaporiser stick
  4. fuel system: pump volume flow, oil premix delivery, seals, lubricity, conductivity
  5. CO2: tailpipe and life-cycle (CORSIA default values)
Usage: py -X utf8 saf_fuel.py -> saf_results.txt
"""
import math
import os

import cycle
import offdesign as od

HERE = os.path.dirname(os.path.abspath(__file__))

# name: density kg/L (15 °C), LHV MJ/kg, H mass fraction, aromatics vol%, viscosity cSt (-20 °C), flash point °C,
#       T10 / final boiling point °C, freezing point °C
FUELS = {
    "Jet A-1":          dict(rho=0.800, LHV=43.2, yH=0.138, arom=17.0, nu=3.8, flash=42, t10=170, fbp=255, freeze=-50),
    "HEFA-SPK 100 %":   dict(rho=0.757, LHV=44.1, yH=0.153, arom=0.0, nu=3.9, flash=45, t10=165, fbp=270, freeze=-55),
    "ATJ-SPK 100 %":    dict(rho=0.758, LHV=43.9, yH=0.153, arom=0.0, nu=4.8, flash=48, t10=178, fbp=250, freeze=-75),
}


def blend(a, b, xv):
    """Volume blend: xv = volume share of fuel b."""
    A, B = FUELS[a], FUELS[b]
    rho = (1 - xv) * A["rho"] + xv * B["rho"]
    xm = xv * B["rho"] / rho                                     # mass share of b
    r = dict(rho=rho)
    for k in ("LHV", "yH"):
        r[k] = (1 - xm) * A[k] + xm * B[k]
    r["arom"] = (1 - xv) * A["arom"] + xv * B["arom"]
    r["nu"] = math.exp((1 - xv) * math.log(A["nu"]) + xv * math.log(B["nu"]))
    for k in ("flash", "t10", "fbp", "freeze"):
        r[k] = round((1 - xv) * A[k] + xv * B[k])
    return r


FUELS = {"Jet A-1": FUELS["Jet A-1"], "50/50 HEFA blend": blend("Jet A-1", "HEFA-SPK 100 %", 0.5),
         "HEFA-SPK 100 %": FUELS["HEFA-SPK 100 %"], "ATJ-SPK 100 %": FUELS["ATJ-SPK 100 %"]}
REF = "Jet A-1"

# air composition (mole fractions) and molar cp at ~900 K (J/mol K, JANAF), molar masses
AIR = dict(N2=0.7808, O2=0.2095, Ar=0.0093, CO2=0.0004)
CP900 = dict(N2=32.1, O2=34.4, Ar=20.8, CO2=52.9, H2O=40.0)
MW = dict(N2=28.013, O2=31.999, Ar=39.948, CO2=44.010, H2O=18.015, C=12.011, H=1.008)
MW_AIR = sum(x * MW[k] for k, x in AIR.items())
RU = 8.314

CORSIA_FOSSIL = 89.0          # g CO2e/MJ, fossil jet fuel baseline (ICAO CORSIA)
CORSIA_HEFA_UCO = 13.9        # g CO2e/MJ, HEFA from used cooking oil (CORSIA default core LCA value)
OIL_VOL = 0.05                # turbine oil premix share by volume (bearings.py)
STICKS = 6
NEEDLE_ID = 0.8e-3            # m, inner diameter of the Ø1.2 feed needles (assumed)
PRIMARY_SHARE = 0.25          # cumulative air share up to the primary holes (vaporisers 10 % + primary 15 %)


def stoich(yH):
    """Stoichiometric fuel/air mass ratio of a C/H fuel with hydrogen mass fraction yH."""
    n_o2 = (1 - yH) / MW["C"] + yH / MW["H"] / 4               # kmol O2 per kg fuel
    air = n_o2 / AIR["O2"] * MW_AIR                            # kg air per kg fuel
    return 1 / air


def gas(fuel, f):
    """cp (J/kg K), R (J/kg K) and γ of the complete-combustion products at fuel/air ratio f."""
    n_air = 1000 / MW_AIR                                      # mol per kg air
    mol = {k: x * n_air for k, x in AIR.items()}
    mC, mH = f * 1000 * (1 - fuel["yH"]), f * 1000 * fuel["yH"]  # g per kg air
    nC, nH = mC / MW["C"], mH / MW["H"]
    mol["CO2"] += nC
    mol["H2O"] = nH / 2
    mol["O2"] -= nC + nH / 4
    mass = sum(n * MW[k] for k, n in mol.items())              # g
    cp = sum(n * CP900[k] for k, n in mol.items()) / mass * 1000
    R = RU * sum(mol.values()) / mass * 1000
    return cp, R, cp / (cp - R)


def main():
    out = []

    def p(s=""):
        print(s); out.append(s)

    names = list(FUELS)
    w = 18

    def table(title, rows):
        p(f"  {title:<34}" + "".join(f"{n:>{w}}" for n in names))
        for lab, vals in rows:
            p(f"  {lab:<34}" + "".join(f"{v:>{w}}" for v in vals))
        p("")

    p("SAF ASSESSMENT — TJ-100 model turbojet (Jet A-1 vs SAF), same engine geometry")
    p("=" * (36 + w * len(names)))
    p("1. Fuel properties (typical values; use the batch certificate for a real test)")
    for n, F in FUELS.items():
        F["fst"] = stoich(F["yH"])
    table("", [
        ("density at 15 °C (kg/L)", [f"{F['rho']:.3f}" for F in FUELS.values()]),
        ("lower heating value (MJ/kg)", [f"{F['LHV']:.2f}" for F in FUELS.values()]),
        ("energy per litre (MJ/L)", [f"{F['LHV']*F['rho']:.2f}" for F in FUELS.values()]),
        ("hydrogen mass fraction (%)", [f"{F['yH']*100:.1f}" for F in FUELS.values()]),
        ("stoichiometric f/a ratio", [f"{F['fst']:.4f}" for F in FUELS.values()]),
        ("aromatics (vol %)", [f"{F['arom']:.1f}" for F in FUELS.values()]),
        ("viscosity at -20 °C (cSt)", [f"{F['nu']:.1f}" for F in FUELS.values()]),
        ("flash point (°C)", [f"{F['flash']}" for F in FUELS.values()]),
        ("T10 / final boiling point (°C)", [f"{F['t10']}/{F['fbp']}" for F in FUELS.values()]),
        ("freezing point (°C)", [f"{F['freeze']}" for F in FUELS.values()]),
    ])

    # ---- 2. design point (cycle.py, model jet design inputs) and operating points (offdesign.py)
    des, op100, opidle = {}, {}, {}
    lhv0 = od.LHV
    for n, F in FUELS.items():
        des[n] = cycle.analyze(PR_c=2.5, TIT=1000.0, eta_c=0.75, eta_t=0.80, F_target=100.0, D2=0.066, LHV=F["LHV"] * 1e6)
        od.LHV = F["LHV"] * 1e6
        g100 = [od.M0, od.TIT0, od.CYC0["P2"] * (1 - od.DP_B) / od.CYC0["P4"]]
        op100[n] = od.operating_point(od.N0, g100)
        opidle[n] = od.operating_point(od.N0 * od.IDLE_PCT / 100, [od.M0 * od.IDLE_PCT / 100, 900.0, 1.4])
        assert op100[n]["ok"] and opidle[n]["ok"], n
    od.LHV = lhv0
    for n, F in FUELS.items():
        F["gas"] = gas(F, op100[n]["f"])
    g0 = FUELS[REF]["gas"]

    def rel(v, v0):
        return f"{(v / v0 - 1) * 100:+.1f} %"

    p("2. Engine performance")
    p("  a) cycle design point (cycle.py inputs: PR 2.5, TIT 1000 K, F = 100 N)")
    table("", [
        ("fuel/air ratio f", [f"{des[n]['f']:.5f}" for n in names]),
        ("fuel flow (g/s)", [f"{des[n]['m_fuel']*1e3:.3f}" for n in names]),
        ("TSFC (g/(N·h))", [f"{des[n]['TSFC']:.1f}" for n in names]),
        ("TSFC change", [rel(des[n]["TSFC"], des[REF]["TSFC"]) for n in names]),
    ])
    p(f"  b) operating line, same geometry, η_c peak {od.ETA_PK} (offdesign.py) — ECU holds the speed")
    for lab, op in ((f"100 % ({od.N0:.0f} rpm)", op100), (f"idle {od.IDLE_PCT} % ({od.N0*od.IDLE_PCT/100:.0f} rpm)", opidle)):
        table(lab, [
            ("thrust (N)", [f"{op[n]['F']:.1f}" for n in names]),
            ("TIT (K)", [f"{op[n]['TIT']:.0f}" for n in names]),
            ("EGT (K)", [f"{op[n]['T04']:.0f}" for n in names]),
            ("fuel mass flow (g/s)", [f"{op[n]['mf']*1e3:.3f}" for n in names]),
            ("fuel volume flow (mL/min)", [f"{op[n]['mf']/FUELS[n]['rho']*6e4:.1f}" for n in names]),
            ("volume flow change", [rel(op[n]['mf'] / FUELS[n]['rho'], op[REF]['mf'] / FUELS[REF]['rho']) for n in names]),
            ("TSFC (g/(N·h))", [f"{op[n]['TSFC']:.1f}" for n in names]),
            ("surge margin (%)", [f"{op[n]['SM']*100:.1f}" for n in names]),
        ])
    table("c) combustion gas at 100 %, ~900 K", [
        ("cp (J/kg K)", [f"{FUELS[n]['gas'][0]:.1f}" for n in names]),
        ("R (J/kg K)", [f"{FUELS[n]['gas'][1]:.2f}" for n in names]),
        ("γ", [f"{FUELS[n]['gas'][2]:.4f}" for n in names]),
        ("cp·T·(1-π^-R/cp) change*", [rel(FUELS[n]['gas'][0] * (1 - 1.87 ** (-FUELS[n]['gas'][1] / FUELS[n]['gas'][0])),
                                          g0[0] * (1 - 1.87 ** (-g0[1] / g0[0]))) for n in names]),
    ])
    p("  * turbine specific work at the same expansion ratio (~1.87): the water-richer SAF exhaust gives slightly more")
    p("    work per kg gas, so the real SAF engine runs at a marginally lower TIT for the same speed. The effect is")
    p("    below 0.5 % and is not included in the operating-line numbers above (cycle uses fixed cp_g, γ_g).")
    p("")

    # ---- 3. combustor
    p("3. Combustor (combustor.py air split, primary zone = vaporiser air 10 % + primary holes 15 %)")
    rows_phi = []
    for lab, op in (("100 %", op100), (f"idle {od.IDLE_PCT} %", opidle)):
        rows_phi.append((f"primary-zone φ at {lab}", [f"{op[n]['f']/(FUELS[n]['fst']*PRIMARY_SHARE):.3f}" for n in names]))
        rows_phi.append((f"overall φ at {lab}", [f"{op[n]['f']/FUELS[n]['fst']:.3f}" for n in names]))
    q = {n: op100[n]["mf"] / (FUELS[n]["rho"] * 1000) / STICKS for n in names}       # m³/s per stick
    rows_phi.append(("fuel per stick at 100 % (mL/min)", [f"{q[n]*6e7:.2f}" for n in names]))
    rows_phi.append(("needle velocity Ø0.8 at 100 % (m/s)", [f"{q[n]/(math.pi*NEEDLE_ID**2/4):.2f}" for n in names]))
    qi = {n: opidle[n]["mf"] / (FUELS[n]["rho"] * 1000) / STICKS for n in names}
    rows_phi.append(("needle velocity Ø0.8 at idle (m/s)", [f"{qi[n]/(math.pi*NEEDLE_ID**2/4):.2f}" for n in names]))
    table("", rows_phi)
    dphi = (opidle["HEFA-SPK 100 %"]["f"] / FUELS["HEFA-SPK 100 %"]["fst"]) / (opidle[REF]["f"] / FUELS[REF]["fst"]) - 1
    p(f"  - Equivalence ratios are practically unchanged ({dphi*100:+.1f} % at idle): SAF needs ~2 % less fuel mass, but its")
    p("    higher hydrogen content also needs ~2 % more air per kg fuel (heat released per kg of air is nearly the same).")
    p("    Primary zone stays near stoichiometric (φ ≈ 1.0–1.07); lean blow-out margin is unchanged in this model.")
    p("    Check on the test stand: lowest stable speed with each fuel.")
    p("  - Paraffinic SAF burns with far fewer soot particles (no aromatics): less carbon on the liner, the vaporiser")
    p("    sticks and the turbine; flame radiation to the liner walls is lower, so liner temperatures fall slightly.")
    p("  - Boiling range is similar (T10 165–178 °C vs 170 °C), so vaporisation in the sticks is unchanged. HEFA ends")
    p("    a little higher (FBP ~270 °C): watch for carbon deposits at the stick exits after the first runs.")
    p("  - The hole sizes of combustor.py do not need to change; air split and geometry are fuel-independent.")
    p("")

    # ---- 4. fuel system
    p("4. Fuel system")
    v0 = op100[REF]["mf"] / FUELS[REF]["rho"]
    for n in names:
        v = op100[n]["mf"] / FUELS[n]["rho"]
        p(f"  {n:<18} pump volume flow at 100 %: {v*6e4:6.1f} mL/min ({rel(v, v0)}), "
          f"oil delivered with {OIL_VOL*100:.0f} % premix: {v*6e4*OIL_VOL:5.2f} mL/min")
    p("  - Volume flow rises only ~3–4 % with neat SAF: the gear pump and the ECU pump-voltage range are sufficient.")
    p("    The ECU holds the speed in closed loop; only the open-loop start ramp and the acceleration limit (pump")
    p("    voltage vs. speed) need a new calibration run, otherwise starts and accelerations are ~3 % leaner.")
    p("  - Seals: low-aromatic fuel makes nitrile (NBR) seals shrink and leak, especially after they had swollen in")
    p("    Jet A-1. TJ-100 already uses FKM (Viton) O-rings in the bearing seats; the pump, solenoid valves, filter")
    p("    and tank clunk must also be FKM or PTFE. Use PTFE or fuel-rated tubing (e.g. Tygon F-4040-A), not PVC/NBR.")
    p("  - Lubricity: neat paraffinic SAF has noticeably poorer lubricity than Jet A-1 (no sulphur/polar compounds).")
    p("    The 5 % turbine-oil premix (synthetic ester, MIL-PRF-23699 type) restores it for the pump gears and the")
    p("    bearings. Keep 5 %; do not reduce the oil share with SAF.")
    p("  - Miscibility check before the first run: mix the oil and the SAF in a glass jar, keep it 24 h at 0–5 °C and")
    p("    look for haze or separation.")
    p("  - Electrical conductivity of neat SAF is very low: ground the tank and the refuelling can when transferring fuel.")
    p("  - Approval context: ASTM D7566 currently allows up to 50 % SAF in aviation turbine fuel; 100 % SAF is in")
    p("    testing for manned aviation. For an experimental model engine no fuel approval is needed, but the 50/50")
    p(f"    blend must keep ≥ 8 vol% aromatics (blend here: {FUELS['50/50 HEFA blend']['arom']:.1f} %).")
    p("")

    # ---- 5. CO2
    p("5. CO2 emissions at 100 % (one hour of running)")
    for n in names:
        F = FUELS[n]
        mf = op100[n]["mf"] * 3600                                         # kg/h
        tail = mf * (1 - F["yH"]) * MW["CO2"] / MW["C"]
        p(f"  {n:<18} fuel {mf:5.2f} kg/h, tailpipe CO2 {tail:5.1f} kg/h ({rel(tail, op100[REF]['mf']*3600*(1-FUELS[REF]['yH'])*MW['CO2']/MW['C'])})")
    E = {n: op100[n]["mf"] * 3600 * FUELS[n]["LHV"] for n in names}       # MJ/h
    p(f"  Life-cycle (well-to-wake, CORSIA defaults): fossil {CORSIA_FOSSIL} g CO2e/MJ, HEFA from used cooking oil "
      f"{CORSIA_HEFA_UCO} g CO2e/MJ")
    lc_f = E[REF] * CORSIA_FOSSIL / 1000
    lc_h = E["HEFA-SPK 100 %"] * CORSIA_HEFA_UCO / 1000
    lc_b = (0.5 * E["50/50 HEFA blend"] * CORSIA_FOSSIL + 0.5 * E["50/50 HEFA blend"] * CORSIA_HEFA_UCO) / 1000
    p(f"    Jet A-1 {lc_f:.1f} kg CO2e/h | 50/50 blend ≈ {lc_b:.1f} kg CO2e/h ({rel(lc_b, lc_f)}) | "
      f"HEFA-UCO 100 % {lc_h:.1f} kg CO2e/h ({rel(lc_h, lc_f)})")
    p("  The life-cycle saving depends on the feedstock and the producer's certified value (ATJ and other HEFA")
    p("  feedstocks are typically between these numbers); the tailpipe CO2 is almost the same for all fuels.")
    p("")

    # ---- 6. conclusion and test plan
    p("6. Conclusion")
    h = "HEFA-SPK 100 %"
    p(f"  - TJ-100 can run on SAF without geometry changes. At design speed: thrust {op100[h]['F']:.1f} N vs "
      f"{op100[REF]['F']:.1f} N, fuel mass {rel(op100[h]['mf'], op100[REF]['mf'])}, volume "
      f"{rel(op100[h]['mf']/FUELS[h]['rho'], op100[REF]['mf']/FUELS[REF]['rho'])}, TIT/EGT unchanged.")
    p("  - Required changes: FKM/PTFE in the whole fuel path, ECU start/acceleration recalibration, keep 5 % oil.")
    p("  - Benefits: less soot and carbon deposits, cleaner exhaust, lower life-cycle CO2.")
    p("")
    p("  Test plan (after the Jet A-1 baseline runs of the new engine):")
    p("   1. Jet A-1 baseline: thrust, speed, EGT, fuel mass flow (scale), pump voltage, idle stability, start count.")
    p("   2. 50/50 HEFA blend: same points; then lowest stable speed (lean blow-out) and 3 cold starts.")
    p("   3. 100 % HEFA (or ATJ): same points; recalibrate the ECU start ramp and acceleration limit.")
    p("   4. After 1 h and 5 h on SAF: inspect O-rings, pump and tubing for leaks/shrinkage; liner, sticks and")
    p("      turbine for carbon; bearing condition.")
    p("   Expected: thrust within ±1 %, fuel mass flow ~-2 %, volume flow ~+3 %, EGT within ±10 K.")
    with open(os.path.join(HERE, "saf_results.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
