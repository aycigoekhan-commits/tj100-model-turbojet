# TJ-100: 100 N class model turbojet

Clean-sheet design of a model turbojet with a radial compressor, annular combustor and single-stage axial turbine:
0D cycle → 1D meanline → CFD (SU2) → FEA and vibration → rotordynamics → manufacturing model with dimensioned drawings.
Also includes a reconstruction of the historical **Power Jets Whittle WU (1937)** engine.

![Engine](cad_v5/v5_1_outside.png)

> **Status:** design and manufacturing package complete; **the engine has not been built or tested.** All results come
> from calculation and simulation. A real turbojet spins above 100 000 rpm; rotor burst and fire can cause serious injury.
> Before manufacturing, the drawings should be approved by a qualified mechanical engineer, the impeller and turbine
> should be spin-tested, and the engine should be run remotely on a guarded test stand.
> This repository is provided **as is**; any use is at your own risk.

## Key figures (design point)

| Quantity | Value | Source |
|---|---|---|
| Thrust | ≈ 100 N at 1000 K turbine inlet temperature | off-design matching, η_c 0.73 |
| Speed | 103 470 rpm | meanline + 3D Euler (slip factor) |
| Air mass flow | 0.2525 kg/s | cycle |
| Compressor pressure ratio / efficiency | 2.47 / ≈ 0.73 | structured hex RANS (SU2, k-ω SST) |
| Specific fuel consumption | 166 g/(N·h) | off-design model |
| Idle | 67 % (≈ 34 N), surge margin ≈ 18 % | off-design + Campbell |
| Mass | 1.81 kg (19 parts) | SolidWorks |
| Impeller / turbine safety factor to yield | 1.93 / 1.48 (incl. thermal) | in-house FE solver |
| Bending critical speed | 126 % | Timoshenko beam rotor model |

## Repository layout

| Path | Content |
|---|---|
| [`WORK_SUMMARY.md`](WORK_SUMMARY.md) | Step-by-step log of the whole project (most complete document) |
| [`design_review.html`](design_review.html) | Manufacturing-readiness design review (Rev D), download and open in a browser |
| [`cad_v5/`](cad_v5) | **Current manufacturing model**: SolidWorks parts and assembly, `step/` (STEP AP214), `drawings/TJ-100_manufacturing_drawings.pdf` (20 A3 sheets) |
| `cad_v2/` | STEP files and images of the v4 layout model (before the manufacturing redesign) |
| `cad_wu/` | Whittle WU reconstruction (STEP, images) |
| `cfd/` | CFD result summaries, solver configs and plots (raw meshes/solutions not included) |
| `fea/` | Stress and Campbell results |
| [`print_v5/`](print_v5) | **3D-printed display model**: `stl/` (14 printable parts), `print_plan.txt`, and an interactive print and assembly simulation in `viewer/` |

### Scripts

| Script | Purpose |
|---|---|
| `cycle.py` | 0D Brayton cycle |
| `meanline.py` | Compressor, vaned diffuser and turbine meanline design |
| `compressor_cfd.py`, `compressor_lowspeed.py` | Impeller 3D Euler (gmsh + SU2, rotating frame) |
| `hex_compressor.py` | Structured hex mesh generator for the impeller + 3D RANS |
| `diffuser_cfd.py`, `cascade.py` | Diffuser, turbine rotor and NGV 2D RANS cascades |
| `turbine_throat.py` | NGV / rotor throat area and flow capacity check |
| `fem_rotor.py`, `campbell.py` | Rotating-part FEA (cyclic symmetry), modal analysis and Campbell diagrams |
| `rotordynamics.py`, `rotor_options.py`, `bearings.py` | Rotordynamics, shaft options, bearing life |
| `offdesign.py` | Engine matching and off-design performance |
| `combustor.py` | Combustor air split and hole sizing |
| `saf_fuel.py` | Sustainable aviation fuel (SAF) assessment: Jet A-1 vs HEFA/ATJ blends → `saf_results.txt` |
| `combustor_crn.py` | Combustor chemical reactor network (Cantera): combustion efficiency, CO, NO, lean blow-out, soot precursors, Jet A-1 vs SAF → `combustor_crn.txt` |
| `ngv3d.py` | 3D NGV passage CFD (gmsh + SU2 Euler, rotational periodicity): spanwise exit angle, capacity → `cfd/ngv_3d*/` |
| `ngv_capacity_effect.py` | Engine re-matching with reduced NGV capacity (thrust, surge margin) |
| `manufacturing_calcs.py` | Rotor clamping, O-ring mounts, tolerance chain, balancing |
| `manufacturing_drawings.py` | Dimensioned manufacturing drawings (PDF) generated from the CAD script (set `DRAWING_PNG=1` for PNG previews) |
| `build_turbojet_v5.ps1` + `sw_lib.ps1` | CAD v5 via SolidWorks COM automation (PowerShell) |
| `build_turbojet.ps1` | v4 layout model (cad_v2) |
| `build_wu.ps1` | Whittle WU CAD |
| `export_stl.ps1` | STL export of the printable v5 parts via SolidWorks COM → `print_v5/stl/` |
| `print_plan.py` | Built-in slicing model: print orientation, supports, layers, filament and time per part → `print_v5/print_plan.txt`, `print_v5/viewer/parts.json` |
| `dashboard.py`, `package_for_github.py` | design dashboard image, repository packaging |

All code, comments, outputs, file names and documents are in English (only the SolidWorks material names come from the Turkish-language SolidWorks material library).
## Reproducing

- **Python 3.11+**: `pip install numpy scipy matplotlib gmsh cantera`
- **SU2 8.6.0** (CFD): [github.com/su2code/SU2/releases](https://github.com/su2code/SU2/releases) → `tools/su2/bin/SU2_CFD.exe`
  (not included).
- **SolidWorks** (CAD scripts; tested with 2027 Student): `powershell -File build_turbojet_v5.ps1`
- Examples:
  ```
  python -X utf8 cycle.py
  python -X utf8 meanline.py
  python -X utf8 hex_compressor.py mesh   # then: run, post
  python -X utf8 fem_rotor.py impeller_v5
  python -X utf8 manufacturing_drawings.py
  python -X utf8 saf_fuel.py
  ```
- CFD runs take hours (compressor RANS ≈ 3-4 h on 10 cores).

## Running on SAF

`saf_fuel.py` compares Jet A-1 with a 50/50 HEFA blend, neat HEFA-SPK and neat ATJ-SPK at the same engine geometry
(cycle + off-design operating line + combustor + fuel system). Results ([`saf_results.txt`](saf_results.txt)):

| at 100 % speed | Jet A-1 | 50/50 HEFA | HEFA 100 % | ATJ 100 % |
|---|---|---|---|---|
| Thrust (N) | 99.8 | 99.8 | 99.8 | 99.8 |
| Fuel mass flow | ref. | -1.0 % | -2.0 % | -1.6 % |
| Fuel volume flow (pump) | 343 mL/min | +1.7 % | +3.5 % | +3.9 % |
| TSFC (g/(N·h)) | 165.2 | 163.5 | 161.8 | 162.6 |
| Life-cycle CO2 (CORSIA defaults, HEFA from used cooking oil) | ref. | ≈ -42 % | ≈ -84 % | feedstock dependent |

- No geometry change is needed; TIT, EGT, surge margin and combustor equivalence ratios are practically unchanged.
- Required: FKM/PTFE in the whole fuel path (low-aromatic fuel shrinks NBR seals), keep the 5 % oil premix
  (SAF lubricity is lower), recalibrate the ECU start ramp and acceleration limit, ground the tank when refuelling.
- Fuel properties are typical literature values; the test plan in `saf_results.txt` (Jet A-1 → 50/50 → 100 %) has to
  confirm them on the test stand.
- Chemical kinetics (`combustor_crn.py`, n-dodecane/benzene surrogates with the real H/C ratio): combustion efficiency
  97-98 % for all fuels, CO and lean blow-out margin unchanged, soot precursors (PAH) in the fuel-rich vaporiser-exit
  pockets drop from ≈ 17 ppm (Jet A-1) to ≈ 5 ppm (50/50) and ≈ 0 (neat paraffinic SAF).

## 3D-printed display model

![TJ-100 print and assembly simulation (2x speed)](print_v5/TJ-100_print_simulation_preview.gif)

**Live interactive simulation:** https://raw.githack.com/aycigoekhan-commits/tj100-model-turbojet/main/print_v5/viewer/index.html (served from this repository by raw.githack.com; confirm its one-time notice with *Open the page*)

A 1:1 PETG display and teaching model of CAD v5. **It is not a running engine**: turbine inlet 1000 K and 103,470 rpm
are far beyond any printed plastic (PETG softens near 80 °C).

- `export_stl.ps1` writes 14 parts as fine binary STL in millimetres (`print_v5/stl/`). Shaft, bearings, circlips,
  glow plug and fuel lines are bought parts; the two 0.5 mm shims (`Front_Shim`, `Rear_Spacer`) are metal shims.
- `print_plan.py` stands every part on its engine axis (least support), slices it at 0.2 mm (3 walls, 20 % gyroid)
  and estimates filament and time: **≈ 311 g PETG, ≈ 9 h, 3 plates** on a 250 × 210 mm bed
  ([`print_v5/print_plan.txt`](print_v5/print_plan.txt)). A real slicer will differ by about ±15 %; slice the STLs in
  PrusaSlicer / Bambu Studio / Cura before printing.
- **Video**: [`print_v5/TJ-100_print_simulation.mp4`](print_v5/TJ-100_print_simulation.mp4) (46 s): printing, assembly, section view with the spinning rotor. GitHub does not preview a file this size: use the download button on the file page.
- **Simulation** (`print_v5/viewer/index.html`, three.js): the plates print layer by layer (hot layer, nozzle, time and
  filament counters), then the parts leave the bed and assemble into the engine, with a section view and a spinning
  rotor. It loads `parts.json` and the STLs, so serve the folder instead of opening the file directly:
  ```
  python -m http.server 8765 --directory print_v5
  ```
  and open http://localhost:8765/viewer/ (the same layout works on GitHub Pages). `viewer/index.html?capture=1&w=1920&h=1080` is the deterministic frame mode used to render the video.

## Known limitations

- NGV capacity: the 3D Euler check (`ngv3d.py`) found a 20 % capacity deficit of the 70/71/73° NGV (annulus 10 % smaller
  than the meanline turbine annulus); the vanes were retwisted to 64/66/68° (Rev d, geometric throat +18 %). With a
  radial-equilibrium outlet the 3D capacity is -1.0 … +0.2 % (inviscid); boundary-layer blockage is not included, so
  the capacity has to be confirmed by measured thrust, speed and EGT in the first test (`ngv_capacity_effect.py`).
- The compressor RANS did not fully converge (mass-flow balance 2-7 %); efficiency is consistent at 0.72-0.74 over three
  operating points.
- O-ring bearing-mount stiffness is estimated (0.5-2×10⁶ N/m) and should be measured at assembly.
- No combustion CFD or full-engine 3D CFD; the combustor is checked with a chemical reactor network
  (`combustor_crn.py`) and the NGV with an inviscid 3D passage model.

## How it was made

The design was carried out together with Claude (Anthropic), an AI assistant. Calculations use open-source tools
(SU2, gmsh, NumPy/SciPy) and solvers written for this project; the CAD was generated by scripts through the SolidWorks API.

## License

[CC BY-NC-SA 4.0](LICENSE): share and adapt with attribution; no commercial use.
