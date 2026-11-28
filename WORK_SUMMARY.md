# TJ-100 Turbojet Design — Work Log

Chronological record of the design work, from the first cycle estimate to the manufacturing package.
(File names in this log are the current English names; the earlier Turkish-named versions are not part of the repository.)

---

## 1. Tools
- **SolidWorks 2027 Student** for CAD and assemblies, driven by the SolidWorks API through **PowerShell + COM (late binding)**.
  SolidWorks Simulation and Flow Simulation were not available, so all FEA and CFD were done with open tools.
- **Python 3.14**, **gmsh 4.15**, NumPy, SciPy, Matplotlib; **SU2 v8.6.0** (Windows, OpenMP) as the CFD solver.
- Real F135 design data is export-controlled (ITAR), so the project started from a simple turbojet instead.

## 2. Model jet: 0D cycle
- [cycle.py](cycle.py): Brayton cycle, radial compressor → combustor → single-stage axial turbine → convergent nozzle,
  including slip factor and power-input factor.
- Target: **100 N thrust**, pressure ratio 2.5, turbine inlet temperature (TIT) 1000 K, η_c = 0.75, η_t = 0.80.
- Result: 0.2525 kg/s air, 101 674 rpm, Ø66 mm impeller, exhaust velocity 389 m/s, TSFC 166 g/(N·h).

## 3. Model jet: first CAD (v1)
- [build_turbojet_v1.ps1](build_turbojet_v1.ps1): 8 parts (shaft, 12-blade impeller, casing, shaft tunnel, combustor,
  21-vane NGV, 27-blade turbine, tail cone). 0 interferences, 2.33 kg.

## 4. Historical reconstruction: Whittle WU (1937)
- Power Jets WU chosen because it is the best documented engine of the period.
- [wu_cycle.py](wu_cycle.py): 5 879 N with design efficiencies vs. 6 180 N in the sources (~5 %); about 4 070 N with
  efficiencies realistic for 1937 technology.
- [build_wu.ps1](build_wu.ps1): 10 parts (double-sided Ø482.6 mm impeller with 30 vanes per side, single combustor,
  volute, 66-blade turbine without NGV, exhaust). 0 interferences, 440 kg (solid shaft, 5 mm sheet).
  Internal layout is representative; the dimension table marks which values come from sources and which are estimates.

## 5. 1D meanline design
- [meanline.py](meanline.py): inducer velocity triangles, Stanitz slip, impeller exit, vaneless diffuser, disc stress;
  turbine mean-line and free-vortex sections (ψ, φ, reaction, Zweifel, AN²); combustor loading; CFD boundary conditions.
- Problems found in v1: 2 mm impeller exit width chokes; 12 blades give slip 0.835 (PR 2.36, 98 N);
  turbine Zweifel 1.68 (too few blades).
- Whittle WU shows its historical problems: impeller exit Mach 1.12, diffuser exit flow at 84°, turbine loading ψ = 2.0.

## 6. Model jet v2 CAD
- Impeller exit width 2 → 5.5 mm, **12 main + 12 splitter blades**; shroud redrawn (0.4–0.7 mm tip gap);
  cambered NGV (0 → 66°); 40 cambered turbine blades (chord 7.6 mm, Zweifel 0.81), twisted by lofting hub/mid/tip sections;
  cambered inducer θ(x) = 0.242·(1−ξ)³ matching the meanline inlet angles (28.6° hub, 59.5° tip).
- v2 meanline: PR 2.54, **101 N**, TSFC 165 g/(N·h).

## 7. Turbine mid-section 2D cascade CFD
- [cascade.py](cascade.py): periodic gmsh cascade (~28 500 cells, 4 µm first cell, y+ ≈ 1), SU2 RANS k-ω SST, rotating frame.
- Round 1: mass flow 0.52 vs. 0.51 kg/(s·m) meanline (confirmed); loss Y = 0.096; deviation 5.4° instead of the assumed 3°.
- Trailing-edge angles increased by 2.4°; round 2 exit angle −52.5° vs. target −52.3°, Y = 0.093.

## 8. Impeller 3D CFD (Euler, rotating frame)
- [compressor_cfd.py](compressor_cfd.py): 30° periodic sector, 598 k tetrahedra, tip gap and diffuser to r = 40 mm.
  Needed a speed ramp and 0.25 bar back-pressure steps to converge.
- Characteristic: choke 0.276 kg/s; stall/surge at the meanline target back pressure (2.07 bar).
- At 1.60 bar (2nd order): 0.238 kg/s, PR **2.53**, slip **σ = 0.886** (Stanitz 0.918). Splitters reduce slip less than
  Stanitz predicts; a vaned diffuser is required.

## 9. Compressor update (v3) and vaned diffuser
- Meanline recalibrated with σ = 0.886 → design speed **103 470 rpm** (+1.8 %), PR 2.54, 101 N.
- Vaned diffuser: 17 vanes, r 35.5 → 45 mm, vane angle 72.7° → 55° from radial (a 40° exit gave area ratio 3.3, rejected).
- [diffuser_cfd.py](diffuser_cfd.py) 2D RANS: static pressure 1.76 → 2.37 bar, Cp 0.54, ζ 0.094, exit angle 64.7°
  (9.7° deviation), peak Mach 1.04. A 21-vane / 60° variant choked (Cp 0.37), so 17 / 55° was kept.
- Impeller re-solved at 103 470 rpm: σ 0.890, PR 2.65 at 1.65 bar → design point met at Euler level.

## 10. Turbine hub/tip sections and v4 redesign
- Free-vortex v3: hub reaction −0.35 and loss Y = 0.726 (separation); tip mass flow −17 %.
- v4 constant-nozzle-angle design (NGV exit 66.3° across the span): hub Y **0.726 → 0.153**, tip Y 0.073.
- Final rotor angles: inlet 46.1 / 37.3 / 21.0°, exit −51.7 / −57.7 / −64.9° (hub / mid / tip); tip exit angle on target
  (−59.2° vs. −59.0°, Y 0.074).

## 11. Structural analysis (in-house FE solver)
- [fem_rotor.py](fem_rotor.py): one periodic sector, linear tetrahedra, centrifugal load, cyclic symmetry, optional
  thermal load and modal analysis with stress stiffening and spin softening.
- Impeller (7075-T6): bore 284 MPa (99.5 %), peak 397 MPa → safety factor ~1.3 (later fixed, §17).
- Turbine: AISI 304 is inadequate at ~650 °C → **Inconel 713C cast blisk** with R0.5 root fillet. Root ≈ 355 MPa,
  bore 429 MPa; with a thickened hub and thermal stresses: bore 501 MPa, SF 1.48 to yield (1.28 at 110 % speed).

## 12. Combustor preliminary design
- [combustor.py](combustor.py): fuel 4.6 g/s, overall φ 0.27, liner Δp 4 % (97 m/s jets); air split: vaporisers 10 %,
  primary 15 % (φ ≈ 1.07), secondary 15 %, dilution 45 %, wall cooling 15 %. Six vaporiser sticks.

## 13. Off-design (engine matching)
- [offdesign.py](offdesign.py): CFD-calibrated semi-empirical compressor map, turbine and nozzle as choked/unchoked nozzles;
  for each speed, mass flow, TIT and turbine pressure ratio are solved from capacity, power balance and nozzle capacity.
- A 70 % speed CFD line ([compressor_lowspeed.py](compressor_lowspeed.py)) fixed the low-speed surge line
  (surge at 0.74 × design flow, choke ≥ 1.27 ×).

## 14. Detail design: vibration, thermal stress, CAD, drawings
- Spline turbine sections and R0.5 root fillets applied after patterning (`Root-Fillet-Body`, selection by ray).
- Campbell ([campbell.py](campbell.py)): combustor 5- vs. 6-fold patterns and NGV 21 vs. 23 vanes compared; final 6-fold
  combustor and 23 NGV vanes.

## 15. Rotordynamics and bearings
- [rotordynamics.py](rotordynamics.py): Timoshenko beam FE, rigid discs with gyroscopics, state-space eigenvalues.
- A plain Ø8 shaft puts the bending critical inside the operating range. Selected: Ø20/Ø14 tube shaft between bearings,
  O-ring mounted bearings (k ≈ 1×10⁶ N/m).
- [bearings.py](bearings.py): 2 × 608 hybrid ceramic angular-contact bearings, 20 N spring preload; n·dm 1.55×10⁶
  (above catalogue limit, usual for model jets); L10 ≈ 5 500 h, practical service interval 25–50 h.

## 16. Compressor RANS
- Tetrahedral-mesh RANS (local and Google Colab) diverged after 150–400 iterations.
- [hex_compressor.py](hex_compressor.py): structured hexahedral single-passage mesh generated directly in Python
  (507 k cells, 10 µm first cell, tip gap resolved, 7 s to generate). SU2 SST converged far enough to read efficiency.
- With the original shroud (tip gap 0.5–1.1 mm): **η_c ≈ 0.69**, PR 2.25.
- Shroud redrawn for a constant **0.4 mm** tip gap: **η_c ≈ 0.73**, PR 2.47 (mass-flow balance within 2–7 %;
  efficiency consistent at three back pressures). Running clearance estimate: ~0.14 mm closure, ~0.25 mm margin.

## 17. Prototype review and manufacturing model v5
- Review ([design_review.html](design_review.html)) found 8 blockers: one-piece casing could not be assembled, no load
  path for stator parts, no torque transmission, impeller bore SF 1.3, no O-ring seats, no fuel/oil/ignition, drawings
  without dimensions, undefined tip-clearance chain.
- **CAD v5** ([build_turbojet_v5.ps1](build_turbojet_v5.ps1), `cad_v5/`): 19 parts, 0 interferences, **1.81 kg**.
  - Casing split into a machined aluminium compressor cover, 0.8 mm AISI 321 outer casing and nozzle.
  - Separate aluminium diffuser with 4 arms piloting into the cover; AISI 321 shaft tunnel with O-ring grooves,
    DIN 472 circlip grooves and a front pilot.
  - Rotor stack: M8×0.75 threads, spinner nut, Inconel 718 rear nut, front shim, rear spacer.
  - Impeller hub boss (x 45 → 50 mm), front bearing moved 5 mm aft.
  - NGV with integrated turbine shroud ring; Hastelloy X combustor with spigot joints, wall cooling holes.
  - Fuel manifold + 6 needles, oil lines, glow plug, locating pins, EGT port, test-stand flange.
  - A 12-step assembly sequence was checked; three more clashes were found and fixed.
- Analyses: impeller peak stress 397 → **261 MPa** (SF 1.93; 1.34 at 120 % spin test). Six diffuser arms excited impeller
  mode 2 exactly at 100 % speed (EO6) → **4 arms**. Idle moved to **67 %** (EO17 crossing at 62 %).
  Rotordynamics with k = 0.5–3×10⁶ N/m: rigid-body criticals 14–35 %, bending critical 125–128 % (a solid shaft drops it to
  106 %, so the welded tube shaft is required).
- [manufacturing_calcs.py](manufacturing_calcs.py): clamp load 4 000 N (6.4 N·m nut torque, +550 N when hot), O-ring 22×1 FKM
  at 15 % squeeze, tip-clearance chain ±0.18 mm → set to 0.40 ± 0.03 mm with a shim, balance G2.5 (impeller ≤ 0.026 g·mm).
- [manufacturing_drawings.py](manufacturing_drawings.py): 20-sheet A3 drawing set generated from the CAD script
  (half sections with coordinate tables per ISO 129, detail views, hole tables, critical tolerances, notes).

## 18. Final check round
- **NGV under-turning (major).** The NGV had never been analysed with CFD. Throat geometry gave o/s = 0.58 (target ≈ 0.43).
  2D RANS: 5.2 mm chord, 23 vanes, 66.3° metal angle → flow leaves at **52.5°** instead of 64.3°, +36 % mass flow.
  New NGV: **8.0 mm chord, twisted metal angles 70 / 71 / 73°** → flow 65.1 / 64.6 / 64.4°, capacity −1.4 %,
  loss Y 0.05–0.08. NGV moved 3 mm forward, combustor shortened accordingly.
- **Turbine Campbell with the final stator layout:** 12 inner cooling holes (EO12) crossed blade mode 2 at 66 % (idle)
  → changed to **22 × Ø1.4**. All stationary excitations are ≥ 12 % away at design speed.
- Rotor capacity from the section CFDs ≈ −2 % of the requirement (tip deficit balanced by the hub); accepted.
- **Spinner nut:** its first profile intersected itself, so the part silently failed to build in CAD v5 (the drawing was correct);
  the nose was blunted (x 0.5) and the part now builds; assembly 1.81 kg, 0 interferences.
- Off-design model with η_c = 0.73: **99.8 N at 1000 K**, TSFC 166 g/(N·h); idle 67 % gives 34 N with ~18 % surge margin.

## 19. Sustainable aviation fuel (SAF)
- `saf_fuel.py`: Jet A-1 vs 50/50 HEFA blend, neat HEFA-SPK and neat ATJ-SPK, same geometry; cycle, off-design
  operating line (100 % and idle), combustion-gas properties, combustor equivalence ratios, fuel system, CO2.
- Result: thrust unchanged (99.8 N), fuel mass −2 %, fuel **volume +3.5 %** (lower density), TSFC 161.8 vs 165.2 g/(N·h);
  TIT, EGT, surge margin and primary-zone φ practically unchanged (less fuel but higher stoichiometric air need).
- Changes: FKM/PTFE in the whole fuel path (NBR shrinks in aromatic-free fuel), keep 5 % oil (lower lubricity),
  ECU start/acceleration recalibration, grounding when refuelling. Life-cycle CO2 ≈ −84 % with HEFA from used cooking oil.
- Test plan: Jet A-1 baseline → 50/50 → 100 %, lean blow-out and cold starts, seal and carbon inspection after 1 h / 5 h.

---

## Status
The design and manufacturing package is complete (CAD v5, STEP, dimensioned drawings, calculations). Remaining work cannot
be done on a computer:
1. Engineering sign-off of the drawings and procurement (turbine casting 713C + HIP or 5-axis Inconel 718,
   608 hybrid P4 bearings, ECU, pump, glow plug, propane start kit).
2. Post-manufacture verification: CMM, dye-penetrant / X-ray, 120 % spin test of impeller and turbine,
   O-ring stiffness measurement, tip-clearance setting, assembled-rotor balancing.
3. First-run programme: cold motoring → ignition → idle 67 % → stepwise to 100 % (dwell-free bands in the ECU);
   afterwards the SAF programme of `saf_results.txt`.
4. Optional analyses: 3D turbine stage CFD, compressor URANS, combustion CFD.

## Sources (Whittle WU)
- [Power Jets WU — Wikipedia](https://en.wikipedia.org/wiki/Power_Jets_WU)
- [This Day in Aviation: Power Jets W.U.](https://www.thisdayinaviation.com/tag/power-jets-w-u/)
- [University of Cambridge: Whittle](https://www-g.eng.cam.ac.uk/millennium/achievements/whittle/whitt-r.htm)
- [Smithsonian NASM: Whittle W.1X](https://www.si.edu/object/nasm_A19500082000)
