"""Mechanical calculations for the v5 manufacturing model -> manufacturing_calcs.txt
  1) Rotor clamp load and nut torque (friction torque transmission)
  2) Preload change with thermal expansion
  3) O-ring bearing mounts: groove size, squeeze, stiffness limit (with rotordynamics.py)
  4) Impeller tip-clearance axial tolerance chain and shim selection
  5) Centrifugal growth of the impeller bore and centring
  6) Balance limits (ISO 21940 G2.5)
  7) Combustor wall cooling air
Usage: py -X utf8 manufacturing_calcs.py
"""
import math
import os

import cycle
import rotordynamics as rd

HERE = os.path.dirname(os.path.abspath(__file__))
N = 103470.0
W = 2 * math.pi * N / 60
lines = []


def out(s=""):
    lines.append(s)
    print(s)


# ------------------------------------------------------------------ 1) clamp load
a = cycle.analyze(2.49, 1000, 0.73, 0.80, m_air=0.2525)
P_t = a["P_turb"]
T_t = P_t / W
mu = 0.15                                   # steel/nickel, dry faces (conservative)
ri, ro = 4.0, 6.5                           # mm, nut/spacer contact ring
r_m = 2 / 3 * (ro ** 3 - ri ** 3) / (ro ** 2 - ri ** 2) / 1e3
SF = 2.0
F_req = SF * T_t / (mu * r_m * 2)           # two friction faces (nut + spacer)
K_nut = 0.20                                # thread torque coefficient (dry)
d = 0.008
F_sel = math.ceil(F_req / 500) * 500
T_nut = K_nut * F_sel * d
A_s = 41.0e-6                               # M8x0.75 stress area, m²
out("1) ROTOR CLAMPING (friction torque transmission)")
out(f"   Turbine power {P_t/1e3:.1f} kW, torque {T_t:.2f} N·m @ {N:,.0f} rpm")
out(f"   Contact ring Ø{2*ri:.0f}/Ø{2*ro:.0f} mm, effective radius {r_m*1e3:.2f} mm, μ = {mu}, 2 faces, safety {SF}")
out(f"   Required clamp load {F_req:,.0f} N -> selected {F_sel:,.0f} N")
out(f"   Nut torque (K = {K_nut}) ≈ {T_nut:.1f} N·m; shaft thread stress {F_sel/A_s/1e6:.0f} MPa "
    f"(4340 Q&T yield ~900 MPa, ~700 MPa at 400 °C)")
out("   Rear nut: Inconel 718 or A-286 (relaxation resistance at 400 °C); front nut 4340. Thread locking: staked lock")
out("   washer at the nut instead of a liquid locker (temperature > 250 °C).")

# ------------------------------------------------------------------ 2) thermal preload change (rear stack)
out("\n2) PRELOAD CHANGE WITH THERMAL EXPANSION (rear stack: shoulder x176 -> nut x197.5)")
items = [  # (name, length mm, α 1/K, ΔT shaft K, ΔT part K)
    ("bearing inner ring + spacer", 7.5, 12.5e-6, 130, 130),
    ("turbine hub (713C)", 14.0, 12.4e-6, 380, 430),
]
a_shaft = 13.5e-6
dL = 0.0
for name, L, al, dts, dtp in items:
    d_sh = a_shaft * L * dts
    d_pa = al * L * dtp
    dL += d_pa - d_sh
    out(f"   {name:<30} shaft +{d_sh*1e3:.1f} µm, part +{d_pa*1e3:.1f} µm")
E_s = 200e9 * 0.85                          # hot modulus
k_shaft = E_s * math.pi * 0.004 ** 2 / 0.0215
k_stack = 3 * k_shaft
k_eff = 1 / (1 / k_shaft + 1 / k_stack)
dF = dL / 1e3 * k_eff
out(f"   Net stack growth − shaft growth = {dL*1e3:+.1f} µm -> preload change {dF:+,.0f} N "
    f"(k_eff {k_eff/1e6:.0f} N/µm)")
out(f"   With the hot modulus (−15 %) the preload is ~{F_sel*0.85:,.0f} N + {dF:,.0f} N = {F_sel*0.85+dF:,.0f} N "
    f"(required {F_req:,.0f} N) -> {'SUFFICIENT' if F_sel*0.85+dF >= F_req else 'INSUFFICIENT'}")

# ------------------------------------------------------------------ 3) O-ring
out("\n3) O-RING BEARING MOUNTS")
D_b, D_seat, D_groove, cord = 22.0, 22.1, 23.7, 1.0
depth = (D_groove - D_b) / 2
squeeze = (cord - depth) / cord
out(f"   Seat Ø{D_seat} ({(D_seat-D_b)/2*1e3:.0f} µm radial clearance to the Ø{D_b} bearing), groove bottom Ø{D_groove}, width 1.4 mm")
out(f"   O-ring 22 × 1 FKM (Viton) 75 ShA: gland depth {depth:.2f} mm -> squeeze {squeeze*100:.0f} % (target 10–20 %)")
for k in (5e5, 1e6, 2e6, 3e6, 6e6):
    cr = [r / N * 100 for r in rd.scan_critical_speeds(rd.V5_PROFILE, k, x_bearings=rd.V5_BEARINGS)]
    out(f"   k = {k:.0e} N/m: critical speeds " + ", ".join(f"{v:.0f} %" for v in cr))
out("   Estimated stiffness (2 O-rings): 0.5–2×10⁶ N/m. Rigid-body criticals ≤ 35 % (passed during start), bending ≥ 125 %.")
out("   Limit: k ≤ 3×10⁶ N/m (above it the rigid-body modes approach the idle region). Static check at first assembly:")
out("   20 N radial load on the bearing, deflection by dial gauge; k = 20 N / deflection (expected 10–40 µm).")

# ------------------------------------------------------------------ 4) tip-clearance chain
out("\n4) IMPELLER TIP CLEARANCE (exit, axial) TOLERANCE CHAIN — nominal 0.40 mm")
chain = [  # (link, tolerance ± mm)
    ("Diffuser plate rear face -> vane tip (41.5 + 6.45 + 1.0 thickness)", 0.02),
    ("Tunnel flange face -> circlip groove front face", 0.02),
    ("Circlip thickness (DIN 472, 1.0 mm)", 0.03),
    ("608 bearing width (0/−0.12 -> ±0.06)", 0.06),
    ("Bearing axial play (under preload)", 0.01),
    ("Impeller hub face -> blade exit edge (14.5 mm)", 0.02),
    ("Flatness of the cover front-wall inner face", 0.02),
]
wc = sum(t for _, t in chain)
rss = math.sqrt(sum(t * t for _, t in chain))
for name, t in chain:
    out(f"   ±{t:.2f}  {name}")
out(f"   Worst case ±{wc:.2f} mm, statistical (RSS) ±{rss:.2f} mm -> without a shim the clearance is "
    f"{0.40-wc:.2f}–{0.40+wc:.2f} mm (not acceptable)")
out("   Shim (front, nominal 0.50 mm, set 0.30–0.70 mm in 0.02 mm steps): fit the impeller without torquing the nut,")
out("   measure the clearance at the impeller exit at 4 points with feeler / depth micrometer, shim = 0.50 + (measured − 0.40).")
out("   Remaining uncertainty ±0.03 mm (measurement + shim step).")
out("   Radial centring chain: bearing seats ↔ tunnel front pilot (one setup, ≤ 0.01) ↔ diffuser bore (H7/g6)")
out("   ↔ diffuser arm ends R51.6 ↔ cover sleeve (H7/g6) ↔ shroud contour (one setup, ≤ 0.01) -> total ≤ 0.05 mm.")

# ------------------------------------------------------------------ 5) impeller bore growth
out("\n5) CENTRIFUGAL GROWTH OF THE IMPELLER BORE")
s_th = 200e6                                 # FEA v5: 99.5 % von Mises in the bore region ≈ hoop stress
u = s_th / 71.7e9 * 4.0
F_unb = 0.104 * u / 1e3 * W ** 2
out(f"   Bore hoop stress ~{s_th/1e6:.0f} MPa -> radial growth {u*1e3:.0f} µm ({2*u*1e3:.0f} µm on diameter): the k5/H5 fit")
out(f"   opens at speed. Centring is held by the friction of the clamp faces: the centrifugal force of a {u*1e3:.0f} µm offset")
out(f"   is {F_unb:.0f} N < friction {mu*F_sel:.0f} N (μ·F) -> the impeller does not slip. Balance on the assembled rotor and")
out("   re-assemble the parts at their marked angular positions.")

# ------------------------------------------------------------------ 6) balance
out("\n6) BALANCE (ISO 21940-11, G2.5)")
e = 2.5e-3 / W
for name, m in (("compressor impeller + spinner nut", 0.112), ("turbine + rear nut", 0.131), ("complete rotor", 0.43)):
    out(f"   {name:<34} m = {m:.3f} kg -> permissible residual unbalance {m*e*1e6:.3f} g·mm (e = {e*1e9:.0f} nm)")
out("   Practical target: ≤ 0.02 g·mm per part, two-plane dynamic balance (impeller and turbine planes).")

# ------------------------------------------------------------------ 7) combustor cooling
out("\n7) COMBUSTOR WALL COOLING HOLES")
n_d = 3 * 24 + 2 * 22
A = 3 * 24 * math.pi * 0.95 ** 2 + 2 * 22 * math.pi * 0.7 ** 2
rho, V, Cd = 2.3, 97.0, 0.62
m_c = Cd * A * 1e-6 * rho * V
out(f"   {n_d} holes (outer 3×24×Ø1.9, inner 2×22×Ø1.4) = {A:.0f} mm² -> flow ≈ {m_c*1e3:.1f} g/s = {m_c/0.2525*100:.0f} % "
    f"of the total air (design share 15 %; Cd {Cd}, jet velocity {V} m/s)")
out("   Adjust the number of rows after the first runs from the liner colour / hot-streak marks.")

with open(os.path.join(HERE, "manufacturing_calcs.txt"), "w", encoding="utf-8") as fh:
    fh.write("\n".join(lines) + "\n")
