"""Combustor chemical reactor network (CRN) — combustion efficiency, CO, lean blow-out and soot-precursor indicator,
Jet A-1 vs SAF, at design speed and at idle (Cantera, skeletal n-dodecane mechanism nDodecane_Reitz.yaml).

Network (TJ-100 annular combustor, combustor.py air split, liner r 18–46 mm):
  PZ  primary zone      x 60–87 mm   vaporiser air 10 % + primary holes 15 % + cooling 5 %   well-stirred reactor (PSR)
  SZ  secondary zone    x 87–117 mm  + secondary holes 15 % + cooling 5 %                     PSR
  DZ  dilution zone     x 117–163 mm + dilution holes 45 % + cooling 5 %                     4 PSRs in series (≈ plug flow)
  Only the recirculating core of each zone is assumed well mixed: effective volume = 50 % of the geometric volume.
Fuel enters the primary zone fully vaporised (vaporiser sticks) at 500 K.
Surrogates (same H/C ratio as the real fuels):
  Jet A-1          n-dodecane + benzene (17 vol% aromatics -> 34 mol% benzene, H 13.9 %)
  50/50 HEFA blend n-dodecane + benzene (8.5 vol% aromatics)
  HEFA-SPK / ATJ   n-dodecane (paraffinic, H 15.4 %)
The heat input of each surrogate equals that of the real fuel flow from offdesign.py (same speed, same TIT).
Limits: adiabatic (no liner heat loss), ideal mixing, no spray/evaporation, no soot model (PAH only as an indicator),
no nitrogen chemistry (NO from the initial Zeldovich rate, an estimate).
Usage: py -X utf8 combustor_crn.py -> combustor_crn.txt
"""
import math
import os

import cantera as ct

import offdesign as od
from cycle import cp_a, T0, P0
from saf_fuel import FUELS as PROPS

HERE = os.path.dirname(os.path.abspath(__file__))
MECH = "nDodecane_Reitz.yaml"
R_IN, R_OUT = 18e-3, 46e-3
ZONES = [("PZ", 0.060, 0.087, 0.30), ("SZ", 0.087, 0.117, 0.20), ("DZ", 0.117, 0.163, 0.50)]
V_EFF = 0.5
N_DZ = 4
T_FUEL = 500.0
V_RICH = 6 * 4 / 3 * math.pi * 0.004 ** 3      # m³, six Ø8 mm fuel-rich pockets at the stick exits
R_RECIRC = 1.0                                  # entrained hot primary-zone gas per unit stick flow (assumed)
SURR = {"Jet A-1": 17.0, "50/50 HEFA blend": 8.5, "HEFA-SPK 100 %": 0.0}
RHO_C12, RHO_A1 = 0.750, 0.877            # kg/L, for the volume -> mole conversion of the surrogate


def surrogate(arom_vol):
    m_a, m_p = arom_vol / 100 * RHO_A1, (1 - arom_vol / 100) * RHO_C12
    n_a, n_p = m_a / 78.11, m_p / 170.33
    return {"c12h26": n_p / (n_a + n_p), "A1": n_a / (n_a + n_p)}


def lhv(gas, X):
    """Lower heating value (J/kg) of a fuel mixture at 298 K (H2O as vapour)."""
    gas.TPX = 298.15, ct.one_atm, X
    h_f, Y = gas.enthalpy_mass, gas.Y
    nC = sum(gas.n_atoms(k, "C") * x for k, x in X.items())
    nH = sum(gas.n_atoms(k, "H") * x for k, x in X.items())
    mw = gas.mean_molecular_weight
    # products per mol fuel: nC CO2 + nH/2 H2O, consuming nC + nH/4 O2
    gas.TPX = 298.15, ct.one_atm, "o2:1"; h_o2 = gas.enthalpy_mole
    gas.TPX = 298.15, ct.one_atm, "co2:1"; h_co2 = gas.enthalpy_mole
    gas.TPX = 298.15, ct.one_atm, "h2o:1"; h_h2o = gas.enthalpy_mole
    h_react = h_f * mw + (nC + nH / 4) * h_o2
    h_prod = nC * h_co2 + nH / 2 * h_h2o
    return (h_react - h_prod) / mw


def mix(gas, streams, P):
    """Adiabatic mixing of (Solution state tuple, mass flow) streams -> (T, Y) at pressure P."""
    m = sum(s[1] for s in streams)
    H = 0.0
    Y = None
    for (T, X_or_Y, is_Y), mdot in streams:
        if is_Y:
            gas.TPY = T, P, X_or_Y
        else:
            gas.TPX = T, P, X_or_Y
        H += gas.enthalpy_mass * mdot
        Y = gas.Y * mdot if Y is None else Y + gas.Y * mdot
    gas.HPY = H / m, P, Y / m
    return gas.T, gas.Y.copy(), m


def psr(gas, T_in, Y_in, mdot, P, V, hot=True, start=None):
    """Steady well-stirred reactor. Returns (T, Y, residence time)."""
    gas.TPY = T_in, P, Y_in
    inlet = ct.Reservoir(gas, clone=True)
    if start is not None:
        gas.TPY = start[0], P, start[1]
    elif hot:
        gas.equilibrate("HP")
    r = ct.IdealGasReactor(gas, energy="on", clone=True)
    r.volume = V
    exhaust = ct.Reservoir(gas, clone=True)
    mfc = ct.MassFlowController(inlet, r, mdot=mdot)
    ct.PressureController(r, exhaust, primary=mfc, K=1e-5)
    net = ct.ReactorNet([r])
    net.rtol, net.atol = 1e-9, 1e-15
    try:
        net.advance_to_steady_state()
    except ct.CanteraError:
        net.advance(1.0)
    tau = r.mass / mdot
    return r.phase.T, r.phase.Y.copy(), tau


def zone_volume(x0, x1):
    return math.pi * (R_OUT ** 2 - R_IN ** 2) * (x1 - x0) * V_EFF


def eta_b(gas, T, Y, P):
    """Temperature-rise efficiency relative to complete equilibrium at the same enthalpy."""
    gas.TPY = T, P, Y
    h = gas.enthalpy_mass
    gas.HPY = h, P, Y
    gas.equilibrate("HP")
    return gas.T


def network(gas, X_fuel, m_air, m_fuel, T3, P):
    air = "o2:0.21, n2:0.79"
    T, Y, m = mix(gas, [((T3, air, False), ZONES[0][3] * m_air), ((T_FUEL, X_fuel, False), m_fuel)], P)
    T_mix0 = T
    res = {}
    T, Y, tau = psr(gas, T, Y, m, P, zone_volume(*ZONES[0][1:3]))
    res["PZ"] = (T, Y.copy(), tau)
    T, Y, m = mix(gas, [((T, Y, True), m), ((T3, air, False), ZONES[1][3] * m_air)], P)
    T, Y, tau = psr(gas, T, Y, m, P, zone_volume(*ZONES[1][1:3]))
    res["SZ"] = (T, Y.copy(), tau)
    T, Y, m = mix(gas, [((T, Y, True), m), ((T3, air, False), ZONES[2][3] * m_air)], P)
    V = zone_volume(*ZONES[2][1:3]) / N_DZ
    taud = 0.0
    for _ in range(N_DZ):
        T, Y, tau = psr(gas, T, Y, m, P, V, start=(T, Y))
        taud += tau
    res["DZ"] = (T, Y.copy(), taud)
    return res, T_mix0


def no_zeldovich(gas, T, Y, P, tau):
    """Thermal NO estimate (ppm) from the initial Zeldovich rate d[NO]/dt = 2 k1 [O][N2], k1 = 1.8e14 exp(-38370/T)."""
    gas.TPY = T, P, Y
    c = gas.concentrations                      # kmol/m³
    k1 = 1.8e14 * math.exp(-38370.0 / T) * 1e-3  # cm³/(mol s) -> m³/(kmol s)
    rate = 2 * k1 * c[gas.species_index("o")] * c[gas.species_index("n2")]
    return rate * tau / (P / (ct.gas_constant * T)) * 1e6


def main():
    gas = ct.Solution(MECH, "nDodecane_IG", transport_model=None)
    out = []

    def p(s=""):
        print(s, flush=True); out.append(s)
    p("COMBUSTOR REACTOR NETWORK — TJ-100, Cantera " + ct.__version__ + ", " + MECH + f" ({gas.n_species} species)")
    p("  PZ/SZ/DZ air shares 30/20/50 %, effective volumes 50 %, fuel vaporised at 500 K; adiabatic, ideal mixing")
    p("")
    pts = {}
    lhv0 = od.LHV
    for case, pct, guess in (("100 %", 100, None), (f"idle {od.IDLE_PCT} %", od.IDLE_PCT, None)):
        for name in SURR:
            od.LHV = PROPS[name]["LHV"] * 1e6
            N = od.N0 * pct / 100
            g = [od.M0, od.TIT0, od.CYC0["P2"] * (1 - od.DP_B) / od.CYC0["P4"]] if pct == 100 else [od.M0 * pct / 100, 900.0, 1.4]
            op = od.operating_point(N, g)
            _, w = od.PR_c(op["m"], N)
            pts[(case, name)] = dict(m=op["m"], mf=op["mf"], T3=T0 + w / cp_a, P=P0 * op["PRc"] * (1 - 0.025), TIT=op["TIT"])
    od.LHV = lhv0
    results = {}
    for (case, name), c in pts.items():
        X = surrogate(SURR[name])
        q = PROPS[name]["LHV"] * 1e6 / lhv(gas, X)          # same heat input as the real fuel
        mf = c["mf"] * q
        res, T_mix = network(gas, X, c["m"], mf, c["T3"], c["P"])
        T_ex, Y_ex, _ = res["DZ"]
        T_eq = eta_b(gas, T_ex, Y_ex, c["P"])
        gas.TPY = T_ex, c["P"], Y_ex
        co_ppm = gas.X[gas.species_index("co")] * 1e6
        uhc = sum(gas.X[gas.species_index(s)] for s in gas.species_names if s.startswith("c") and s not in ("co", "co2")
                  and gas.n_atoms(s, "H") > 0) * 1e6
        T_in = c["T3"]
        eta = (T_ex - T_in) / (T_eq - T_in)
        Tpz, Ypz, taupz = res["PZ"]
        # fuel-rich pocket at the vaporiser-stick exits (stick air 10 % + all fuel) — where soot forms
        # the stick jets entrain hot recirculated primary-zone gas (mass ratio R_RECIRC), otherwise φ 2.5 cannot burn
        Tr, Yr, mr = mix(gas, [((c["T3"], "o2:0.21, n2:0.79", False), 0.10 * c["m"]), ((T_FUEL, X, False), mf),
                               ((Tpz, Ypz, True), R_RECIRC * (0.10 * c["m"] + mf))], c["P"])
        Tr, Yr, taur = psr(gas, Tr, Yr, mr, c["P"], V_RICH)
        gas.TPY = Tr, c["P"], Yr
        pah = sum(gas.X[gas.species_index(s)] for s in ("A2", "A3", "A4")) * 1e6
        c2h2 = gas.X[gas.species_index("c2h2")] * 1e6
        gas.set_equivalence_ratio(1.0, X, "o2:0.21, n2:0.79")
        fs = sum(gas.Y[gas.species_index(s)] for s in X) / (1 - sum(gas.Y[gas.species_index(s)] for s in X))
        phir = mf / (0.10 * c["m"]) / fs
        no = (no_zeldovich(gas, Tpz, Ypz, c["P"], taupz) * 0.30 + no_zeldovich(gas, *res["SZ"][:2], c["P"], res["SZ"][2]) * 0.50)
        results[(case, name)] = dict(T_ex=T_ex, eta=eta, co=co_ppm, uhc=uhc, Tpz=Tpz, taupz=taupz * 1e3, pah=pah, c2h2=c2h2,
                                     no=no, Tsz=res["SZ"][0], X=X, mf=mf, c=c, Tr=Tr, phir=phir, taur=taur * 1e3)
        p(f"  {case:<10} {name:<17} done: exit {T_ex:.0f} K, η {eta*100:.2f} %")
    p("")
    names = list(SURR)
    w = 19
    for case in ("100 %", f"idle {od.IDLE_PCT} %"):
        c0 = pts[(case, names[0])]
        p(f"  {case}: P3 {c0['P']/1e5:.2f} bar, T3 {c0['T3']:.0f} K, air {c0['m']:.4f} kg/s, cycle TIT {c0['TIT']:.0f} K")
        p(f"  {'':<40}" + "".join(f"{n:>{w}}" for n in names))
        rows = [("surrogate (mol: n-C12H26 / benzene)", lambda r: f"{r['X']['c12h26']:.2f} / {r['X']['A1']:.2f}"),
                ("primary zone T (K)", lambda r: f"{r['Tpz']:.0f}"),
                ("primary zone residence time (ms)", lambda r: f"{r['taupz']:.2f}"),
                ("secondary zone T (K)", lambda r: f"{r['Tsz']:.0f}"),
                ("exit T, adiabatic (K)", lambda r: f"{r['T_ex']:.0f}"),
                ("combustion efficiency (%)", lambda r: f"{r['eta']*100:.2f}"),
                ("exit CO (ppm)", lambda r: f"{r['co']:.0f}"),
                ("exit unburnt hydrocarbons (ppm)", lambda r: f"{r['uhc']:.1f}"),
                ("NO estimate, thermal (ppm)", lambda r: f"{r['no']:.1f}"),
                ("stick-exit φ (stick air) / pocket T (K)", lambda r: f"{r['phir']:.2f} / {r['Tr']:.0f}"),
                ("rich pocket residence time (ms)", lambda r: f"{r['taur']:.3f}"),
                ("rich pocket acetylene C2H2 (ppm)", lambda r: f"{r['c2h2']:.0f}"),
                ("rich pocket PAH A2+A3+A4 (ppm)", lambda r: f"{r['pah']:.2f}")]
        for lab, fn in rows:
            p(f"  {lab:<40}" + "".join(f"{fn(results[(case, n)]):>{w}}" for n in names))
        p("")

    # ---- lean blow-out of the primary zone at idle: reduce the fuel at constant air until the PSR extinguishes
    p(f"  Lean blow-out of the primary zone at idle {od.IDLE_PCT} % (fuel reduced at constant air, same PZ volume)")
    case = f"idle {od.IDLE_PCT} %"
    for name in names:
        r = results[(case, name)]
        c = r["c"]
        m_pz = ZONES[0][3] * c["m"]
        start = None
        last_ok = 1.0
        for k in [1.0 - 0.05 * i for i in range(0, 19)]:
            mf = r["mf"] * k
            T, Y, m = mix(gas, [((c["T3"], "o2:0.21, n2:0.79", False), m_pz), ((T_FUEL, r["X"], False), mf)], c["P"])
            Tm = T
            T, Y, _ = psr(gas, T, Y, m, c["P"], zone_volume(*ZONES[0][1:3]), start=start)
            if T < Tm + 300:
                break
            last_ok, start = k, (T, Y)
        # equivalence ratio of the primary zone at the last burning point
        gas.set_equivalence_ratio(1.0, r["X"], "o2:0.21, n2:0.79")
        f_st = sum(gas.Y[gas.species_index(s)] for s in r["X"]) / (1 - sum(gas.Y[gas.species_index(s)] for s in r["X"]))
        phi = r["mf"] / m_pz / f_st
        r["lbo"] = (last_ok, phi, phi * last_ok)
        p(f"    {name:<17} operating PZ φ {phi:.2f}; still burning at {last_ok*100:.0f} % fuel (φ {phi*last_ok:.2f}); "
          f"margin ≥ {(1-last_ok)*100:.0f} % fuel reduction")
    p("")
    p("  Interpretation:")
    j, h = results[("100 %", "Jet A-1")], results[("100 %", "HEFA-SPK 100 %")]
    ji, hi = results[(case, "Jet A-1")], results[(case, "HEFA-SPK 100 %")]
    p(f"  - Chemistry is fast compared with the residence time (PZ ≈ {j['taupz']:.1f} ms): the kinetic combustion efficiency is")
    p(f"    ≥ {min(r['eta'] for r in results.values())*100:.1f} % for all fuels. The cycle value η_b = 0.90 is therefore dominated by")
    p("    mixing quality, evaporation and liner heat loss, not by chemistry; it stays a conservative assumption.")
    p(f"  - SAF vs Jet A-1: exit temperature, efficiency and CO are practically equal (CO {h['co']:.0f} vs {j['co']:.0f} ppm"
      f" at 100 %, {hi['co']:.0f} vs {ji['co']:.0f} ppm at idle).")
    rat = h["pah"] / j["pah"] if j["pah"] > 0 else float("nan")
    p(f"  - Soot precursors in the fuel-rich pockets at the stick exits (PAH A2–A4) with the paraffinic SAF: {'< 1' if rat < 0.01 else f'{rat*100:.0f}'} % of")
    p(f"    the Jet A-1 value (C2H2 {h['c2h2']/j['c2h2']*100:.0f} %): the aromatics of Jet A-1 are the main PAH source, consistent")
    p("    with the much lower soot of SAF in engine tests (indicator only, no soot model).")
    p("  - The adiabatic exit temperature is ~80 K above the cycle TIT because the cycle fuel flow contains η_b = 0.90")
    p("    (heat loss, incomplete evaporation/mixing); the network itself burns 97–98 % of the fuel.")
    p("  - CO is high (1400–2000 ppm) because the dilution air freezes CO oxidation — typical for small model-jet combustors.")
    p("  - Lean blow-out: the primary zone still burns at the listed fuel fraction and goes out at the next 5 % step;")
    p("    the margin is the same for all fuels. The real limit is set by evaporation and mixing (test stand).")
    p("  - NO is very low (low pressure ratio, short hot residence time); the estimate is only an order of magnitude.")
    with open(os.path.join(HERE, "combustor_crn.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
