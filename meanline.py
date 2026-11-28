"""1D meanline preliminary design — the stage before CFD.

Links the thermodynamic states of the 0D cycle (cycle.py) to real geometry:
  * Radial compressor: inducer velocity triangles, slip (Stanitz), impeller exit,
    Mach / flow angle along the vaneless diffuser, rough disc stress
  * Axial turbine: velocity triangles at the mean radius and (free vortex) at hub/tip,
    loading (ψ) and flow (φ) coefficients, reaction, Zweifel, AN² root stress
  * Combustor: reference velocity, residence time, pressure-loss factor
  * Boundary conditions for CFD, Reynolds numbers and y+=1 first-cell height

Python standard library only. Usage:  py -X utf8 meanline.py
Outputs: meanline_results.txt, cfd_boundary_conditions.json, velocity_triangles_*.svg
"""
import json
import math
import os

from cycle import analyze, cp_a, g_a, cp_g, g_g, R, T0, P0

HERE = os.path.dirname(os.path.abspath(__file__))
_out = []


def p(s=""):
    print(s)
    _out.append(s)


def row(name, val, unit=""):
    p(f"  {name:<44}{val:>16}  {unit}")


# ---------------------------------------------------------------- helpers
def sound_speed(T, g):
    return math.sqrt(g * R * T)


def mu_air(T):
    """Sutherland viscosity (Pa·s)."""
    return 1.716e-5 * (T / 273.15) ** 1.5 * (273.15 + 110.4) / (T + 110.4)


def static_state(Tt, Pt, C, cp, g):
    """Static T, P, ρ from the total state (isentropic)."""
    T = Tt - C * C / (2 * cp)
    if T <= 1.0:
        return 1.0, 0.0, 0.0
    P = Pt * (T / Tt) ** (g / (g - 1))
    return T, P, P / (R * T)


def solve_velocity(G, f_rho, Cmax=900.0):
    """Smallest C (subsonic branch) with ρ(C)·C = G. None if no solution -> choked."""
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


def first_cell(rho, V, L, T):
    """First-cell height (m) for y+=1 from the flat-plate correlation, and Re."""
    mu = mu_air(T)
    Re = rho * V * L / mu
    Cf = 0.026 / Re ** (1 / 7)
    u_tau = V * math.sqrt(Cf / 2)
    return Re, mu / (rho * u_tau)


# ---------------------------------------------------------------- compressor
def compressor(m, N, D2, D1t, D1h, Z, b2, eta_c, mu=1.04, sides=1, eta_imp=None,
               blockage=0.90, b_dif=None, r_dif=None, rho_wheel=2810.0, L_mer=None,
               T01=T0, P01=P0, sigma=None):
    om = 2 * math.pi * N / 60
    ms = m / sides
    r = dict(m=m, N=N, D2=D2, D1t=D1t, D1h=D1h, Z=Z, b2=b2, sides=sides, eta_c=eta_c, mu=mu)

    # --- inducer (no pre-swirl, axial inlet)
    A1 = math.pi / 4 * (D1t ** 2 - D1h ** 2)
    C1 = solve_velocity(ms / A1, lambda C: static_state(T01, P01, C, cp_a, g_a)[2])
    T1, P1, rho1 = static_state(T01, P01, C1, cp_a, g_a)
    a1 = sound_speed(T1, g_a)
    ind = {}
    for name, D in (("hub", D1h), ("mid", math.sqrt((D1t ** 2 + D1h ** 2) / 2)), ("tip", D1t)):
        U = om * D / 2
        W = math.hypot(U, C1)
        ind[name] = dict(D=D, U=U, W=W, beta=math.degrees(math.atan(U / C1)), M_rel=W / a1)
    r.update(C1=C1, T1=T1, P1=P1, rho1=rho1, M1=C1 / a1, inducer=ind)

    # --- energy transfer
    r["sigma_source"] = "CFD" if sigma else "Stanitz"
    if sigma is None:
        sigma = 1 - 0.63 * math.pi / Z      # Stanitz, radial blades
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

    # --- impeller exit (continuity with b2)
    A2 = math.pi * D2 * b2 * blockage
    Cr2 = solve_velocity(ms / A2, lambda c: static_state(T02, P02i, math.hypot(c, Ct2), cp_a, g_a)[2])
    r["choked"] = Cr2 is None
    # suggested b2: meridional velocity ratio Cr2/C1 ≈ 0.9
    Cr_h = 0.9 * C1
    rho_h = static_state(T02, P02i, math.hypot(Cr_h, Ct2), cp_a, g_a)[2]
    r["b2_suggested"] = ms / (rho_h * Cr_h * math.pi * D2 * blockage)
    if Cr2 is not None:
        C2 = math.hypot(Cr2, Ct2)
        T2, P2, rho2 = static_state(T02, P02i, C2, cp_a, g_a)
        Wt2 = U2 - Ct2
        W2 = math.hypot(Wt2, Cr2)
        r.update(Cr2=Cr2, C2=C2, T2=T2, P2=P2, rho2=rho2, M2=C2 / sound_speed(T2, g_a),
                 alpha2=math.degrees(math.atan(Ct2 / Cr2)), W2=W2,
                 beta2=math.degrees(math.atan(Wt2 / Cr2)), diffusion=ind["tip"]["W"] / W2)

    # --- vaneless diffuser (rCθ constant, lossless)
    if Cr2 is not None and b_dif and r_dif:
        r2 = D2 / 2
        prof = []
        for i in range(61):
            rr = r2 + (r_dif - r2) * i / 60
            Ct = Ct2 * r2 / rr
            Cr = solve_velocity(m / (2 * math.pi * rr * b_dif),
                                lambda c: static_state(T02, P02i, math.hypot(c, Ct), cp_a, g_a)[2])
            if Cr is None:
                prof.append((rr, None, None))
                continue
            C = math.hypot(Cr, Ct)
            T = static_state(T02, P02i, C, cp_a, g_a)[0]
            prof.append((rr, C / sound_speed(T, g_a), math.degrees(math.atan(Ct / Cr))))
        r["vaneless"] = prof

    # --- rough mechanical check: flat-disc centre stress (3+ν)/8·ρU²
    r["sigma_disk"] = (3 + 0.33) / 8 * rho_wheel * U2 ** 2
    if L_mer:
        r["Re"], r["y1"] = first_cell(rho1, ind["tip"]["W"], L_mer, T1)
        r["L_mer"] = L_mer
    return r


def print_compressor(c):
    p(" Compressor — inducer (inlet)")
    row("Axial velocity C1 / Mach", f"{c['C1']:.1f} / {c['M1']:.3f}", "m/s / -")
    for name, d in c["inducer"].items():
        row(f"  {name:6s} Ø{d['D']*1e3:.1f}: U / W / β (from axis)",
            f"{d['U']:.0f} / {d['W']:.0f} / {d['beta']:.1f}°", "")
    row("Tip relative Mach M_rel1t", f"{c['inducer']['tip']['M_rel']:.3f}", "(< 0.9 good)")
    p(" Compressor — impeller")
    row(f"Blade count / slip factor σ ({c['sigma_source']})", f"{c['Z']} / {c['sigma']:.3f}", "")
    row("Tip speed U2", f"{c['U2']:.1f}", "m/s")
    row("Specific work (σ·μ·U2²)", f"{c['w']/1e3:.1f}", "kJ/kg")
    row("Pressure ratio (with η_c)", f"{c['PR']:.3f}", "")
    row("Exit width b2 (CAD) / suggested", f"{c['b2']*1e3:.1f} / {c['b2_suggested']*1e3:.1f}", "mm")
    if c["choked"]:
        p("  !! The impeller exit CHOKES with this b2 — the flow cannot pass, b2 must be increased.")
        return
    row("Radial velocity Cr2 / tangential Cθ2", f"{c['Cr2']:.1f} / {c['Ct2']:.1f}", "m/s")
    row("Absolute velocity C2 / Mach M2", f"{c['C2']:.1f} / {c['M2']:.3f}", "")
    row("Absolute flow angle α2 (from radial)", f"{c['alpha2']:.1f}", "°")
    row("Relative velocity W2 / angle β2 (from radial)", f"{c['W2']:.1f} / {c['beta2']:.1f}°", "")
    row("Diffusion ratio W1t/W2", f"{c['diffusion']:.2f}", "(< ~1.9)")
    if "vaneless" in c:
        prof = [x for x in c["vaneless"] if x[1] is not None]
        if len(prof) < len(c["vaneless"]):
            p("  !! The vaneless diffuser chokes (width too small).")
        if prof:
            subsonic = next((x for x in prof if x[1] < 1.0), None)
            if c["M2"] > 1:
                row("Radius where M<1 in the diffuser",
                    f"{subsonic[0]*1e3:.1f}" if subsonic else "none", "mm")
            last = prof[-1]
            row(f"Diffuser exit r={last[0]*1e3:.1f} mm: Mach / α", f"{last[1]:.3f} / {last[2]:.1f}°", "")
    row("Flat-disc centre stress (rough)", f"{c['sigma_disk']/1e6:.0f}", "MPa")
    if "Re" in c:
        row(f"Re (W1t, L={c['L_mer']*1e3:.0f} mm) / y+=1 first cell", f"{c['Re']:.2e} / {c['y1']*1e6:.1f}", "- / µm")


# ---------------------------------------------------------------- vaned diffuser
def vaned_diffuser(c, r3, r4, b, Zv, a4, zeta=0.12):
    """Vaneless gap (r2->r3, rCθ constant) + vaned diffuser (r3->r4, exit flow angle a4 from radial).
    zeta: total-pressure loss of the vaned part in inlet dynamic heads (typically 0.08–0.15)."""
    m, r2 = c["m"], c["D2"] / 2
    T0_, P0_ = c["T02"], c["P02i"]

    def state(r, Ct=None, alpha=None, Pt=P0_):
        if alpha is None:
            f = lambda q: static_state(T0_, Pt, math.hypot(q, Ct), cp_a, g_a)[2]
            Cr = solve_velocity(m / (2 * math.pi * r * b), f)
            if Cr is None:
                return None
        else:
            ta = math.tan(math.radians(alpha))
            f = lambda q: static_state(T0_, Pt, q * math.sqrt(1 + ta * ta), cp_a, g_a)[2]
            Cr = solve_velocity(m / (2 * math.pi * r * b), f)
            Ct = Cr * ta
        C = math.hypot(Cr, Ct)
        T, p_, rho = static_state(T0_, Pt, C, cp_a, g_a)
        return dict(r=r, Cr=Cr, Ct=Ct, C=C, p=p_, T=T, M=C / sound_speed(T, g_a),
                    alpha=math.degrees(math.atan2(Ct, Cr)))

    g3 = state(r3, Ct=c["Ct2"] * r2 / r3)
    Pt4 = P0_ - zeta * (P0_ - g3["p"])
    g4 = state(r4, alpha=a4, Pt=Pt4)
    g4_vaneless = state(r4, Ct=c["Ct2"] * r2 / r4)
    s3 = 2 * math.pi * r3 / Zv
    return dict(g3=g3, g4=g4, g4v=g4_vaneless, Cp=(g4["p"] - g3["p"]) / (P0_ - g3["p"]), Pt4=Pt4,
                throat=s3 * math.cos(math.radians(g3["alpha"])), Zv=Zv, a4=a4, b=b)


def print_diffuser(d):
    g3, g4, gv = d["g3"], d["g4"], d["g4v"]
    p(" Vaned diffuser")
    row("Vane count / width", f"{d['Zv']} / {d['b']*1e3:.1f}", "- / mm")
    row(f"Inlet r={g3['r']*1e3:.1f} mm: Mach / α (from radial)", f"{g3['M']:.3f} / {g3['alpha']:.1f}°", "= vane inlet angle")
    row("Inlet throat (approx., excl. thickness)", f"{d['throat']*1e3:.2f}", "mm")
    row(f"Exit r={g4['r']*1e3:.1f} mm: Mach / α", f"{g4['M']:.3f} / {g4['alpha']:.1f}°", "")
    row("Static pressure: vaned / vaneless (same r)", f"{g4['p']/1e5:.3f} / {gv['p']/1e5:.3f}", "bar")
    row("Pressure recovery coefficient Cp (r3→r4)", f"{d['Cp']:.2f}", "(0.5–0.7 typical)")


# ---------------------------------------------------------------- turbine
def turbine(m_g, N, r_h, r_t, w_t, T03, P03, Z, cx, alpha3=0.0, eta_N=0.95, ro=7900.0):
    om = 2 * math.pi * N / 60
    r_m = 0.5 * (r_h + r_t)
    U = om * r_m
    A = math.pi * (r_t ** 2 - r_h ** 2)
    t3 = math.tan(math.radians(alpha3))

    def inlet(Ca):
        v3 = -Ca * t3                       # exit swirl against rotation is negative
        v2 = w_t / U + v3
        C2 = math.hypot(Ca, v2)
        T2 = T03 - C2 ** 2 / (2 * cp_g)
        if T2 <= 1:
            return None
        T2s = T03 - (T03 - T2) / eta_N
        P2 = P03 * (T2s / T03) ** (g_g / (g_g - 1))
        return v2, v3, C2, T2, P2, P2 / (R * T2)

    Ca = solve_velocity(m_g / A, lambda c: (inlet(c) or (0,) * 6)[5])
    r = dict(r_h=r_h, r_t=r_t, r_m=r_m, U=U, A=A, Z=Z, cx=cx, alpha3=alpha3, w_t=w_t,
             T03=T03, P03=P03, m_g=m_g, N=N, choked=Ca is None)
    if Ca is None:
        return r
    v2, v3, C2, T2, P2, rho2 = inlet(Ca)
    a2 = sound_speed(T2, g_g)
    W2 = math.hypot(Ca, v2 - U)
    T03c = T03 - w_t / cp_g
    C3 = math.hypot(Ca, v3)
    T3 = T03c - C3 ** 2 / (2 * cp_g)
    W3 = math.hypot(Ca, U - v3)
    r.update(Ca=Ca, v2=v2, v3=v3, C2=C2, T2=T2, P2=P2, rho2=rho2, M2=C2 / a2, W2=W2,
             M_rel2=W2 / a2, M_rel3=W3 / sound_speed(T3, g_g), C3=C3, T03c=T03c,
             alpha2=math.degrees(math.atan(v2 / Ca)),
             psi=w_t / U ** 2, phi=Ca / U)
    # free vortex: hub / mid / tip
    sec = {}
    for name, rr in (("hub", r_h), ("mid", r_m), ("tip", r_t)):
        Ur = om * rr
        v2r, v3r = v2 * r_m / rr, v3 * r_m / rr
        sec[name] = dict(r=rr, U=Ur, alpha2=math.degrees(math.atan(v2r / Ca)),
                         beta2=math.degrees(math.atan((v2r - Ur) / Ca)),
                         beta3=math.degrees(math.atan((Ur - v3r) / Ca)),
                         reaction=1 - (v2r + v3r) / (2 * Ur))
    r["sections"] = sec
    b2r, b3r = math.radians(sec["mid"]["beta2"]), math.radians(sec["mid"]["beta3"])
    s = 2 * math.pi * r_m / Z
    r["s"] = s
    load = 2 * math.cos(b3r) ** 2 * (math.tan(b2r) + math.tan(b3r))
    r["zweifel"] = (s / cx) * load
    r["cx_suggested"] = s * load / 0.8
    r["sigma_root"] = ro * om ** 2 * A / (2 * math.pi) * 0.67     # tapered blade ~2/3
    r["AN2"] = A * N ** 2
    r["Re"], r["y1"] = first_cell(rho2, W2, cx, T2)
    return r


def print_turbine(t):
    p(" Turbine — mean radius")
    if t["choked"]:
        p("  !! The flow does not pass the turbine annulus (choked) — the annulus area must be increased.")
        return
    row("Hub / mid / tip radius", f"{t['r_h']*1e3:.1f} / {t['r_m']*1e3:.1f} / {t['r_t']*1e3:.1f}", "mm")
    row("Mean blade speed U", f"{t['U']:.1f}", "m/s")
    row("Loading coefficient ψ = Δh/U²", f"{t['psi']:.2f}", "(single stage ≤ ~2)")
    row("Flow coefficient φ = Ca/U", f"{t['phi']:.2f}", "(0.4–1.0)")
    row("Axial velocity Ca", f"{t['Ca']:.1f}", "m/s")
    row("Rotor inlet Cθ2 / α2 (from axis)", f"{t['v2']:.1f} / {t['alpha2']:.1f}°", "")
    row("Rotor inlet M2 / M_rel2", f"{t['M2']:.3f} / {t['M_rel2']:.3f}", "")
    row("Rotor exit α3 / M_rel3", f"{t['alpha3']:.1f}° / {t['M_rel3']:.3f}", "")
    row("Rotor inlet static P / T", f"{t['P2']/1e5:.3f} / {t['T2']:.1f}", "bar / K")
    p(" Turbine — free-vortex sections (angles from axis)")
    p(f"  {'section':<8}{'r mm':>8}{'α2':>9}{'β2 (in)':>12}{'β3 (out)':>12}{'turning':>9}{'reaction':>11}")
    for name, k in t["sections"].items():
        p(f"  {name:<8}{k['r']*1e3:>8.1f}{k['alpha2']:>8.1f}°{k['beta2']:>11.1f}°{k['beta3']:>11.1f}°"
          f"{k['beta2']+k['beta3']:>8.1f}°{k['reaction']:>11.3f}")
    if t["sections"]["hub"]["reaction"] < 0:
        p("  !! Negative reaction at the hub: the flow decelerates in the hub passage (diffusion), losses rise.")
    row("Pitch s / axial chord cx", f"{t['s']*1e3:.1f} / {t['cx']*1e3:.1f}", "mm")
    row("Zweifel coefficient (target 0.8)", f"{t['zweifel']:.2f}", "")
    row("Suggested cx for Zweifel = 0.8", f"{t['cx_suggested']*1e3:.1f}", "mm")
    row("Blade root stress (AN², tapered)", f"{t['sigma_root']/1e6:.0f}", "MPa")
    row("AN²", f"{t['AN2']:.2e}", "m²·rpm²")
    row("Re (W2, cx) / y+=1 first cell", f"{t['Re']:.2e} / {t['y1']*1e6:.1f}", "- / µm")


# ---------------------------------------------------------------- combustor
def combustor_loading(m, f, T_in, P_in, T_out, A_ref, L, dp):
    rho = P_in / (R * T_in)
    V = m / (rho * A_ref)
    q = 0.5 * rho * V ** 2
    T_mean = 0.5 * (T_in + T_out)
    V_mean = m * (1 + f) / (P_in / (R * T_mean) * A_ref)
    return dict(V=V, PLF=dp * P_in / q, tau=L / V_mean, A=A_ref, L=L)


def print_combustor(y):
    p(" Combustor")
    row("Reference area / length", f"{y['A']*1e4:.1f} / {y['L']*1e3:.0f}", "cm² / mm")
    row("Reference velocity (inlet density)", f"{y['V']:.1f}", "m/s (10–25 typical)")
    row("Mean residence time", f"{y['tau']*1e3:.1f}", "ms (>3–5 ms good)")
    row("Pressure-loss factor ΔP/q_ref", f"{y['PLF']:.1f}", "(20–40 typical)")


# ---------------------------------------------------------------- SVG velocity triangles
COLOR = {"C": "#1f6fd1", "W": "#d9822b", "U": "#555555"}


def svg_triangles(panels, path, title):
    pw, ph = 360, 400
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{pw*len(panels)}" height="{ph}" '
           f'font-family="Segoe UI, Arial" font-size="12">',
           f'<rect width="100%" height="100%" fill="white"/>', "<defs>"]
    for k, col in COLOR.items():
        out.append(f'<marker id="arr{k}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" '
                   f'markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{col}"/></marker>')
    out.append("</defs>")
    out.append(f'<text x="12" y="20" font-size="15" font-weight="bold">{title}</text>')
    for i, (tit, sub, vecs) in enumerate(panels):
        xs = [v for e in vecs for v in (e[1], e[3])]
        ys = [v for e in vecs for v in (e[2], e[4])]
        mnx, mxx, mny, mxy = min(xs), max(xs), min(ys), max(ys)
        s = min((pw - 90) / max(mxx - mnx, 1), (ph - 130) / max(mxy - mny, 1))
        ox = i * pw + 45 - mnx * s + ((pw - 90) - (mxx - mnx) * s) / 2
        oy = 80 + mxy * s
        X = lambda x: ox + x * s
        Y = lambda y: oy - y * s
        out.append(f'<text x="{i*pw+14}" y="46" font-size="13" font-weight="bold">{tit}</text>')
        out.append(f'<text x="{i*pw+14}" y="63" fill="#666">{sub}</text>')
        if i:
            out.append(f'<line x1="{i*pw}" y1="34" x2="{i*pw}" y2="{ph-10}" stroke="#ddd"/>')
        for lab, x0, y0, x1, y1, kind, dashed in vecs:
            col = COLOR[kind]
            d = ' stroke-dasharray="6 4"' if dashed else ""
            out.append(f'<line x1="{X(x0):.1f}" y1="{Y(y0):.1f}" x2="{X(x1):.1f}" y2="{Y(y1):.1f}" '
                       f'stroke="{col}" stroke-width="2.2"{d} marker-end="url(#arr{kind})"/>')
            mx, my = (X(x0) + X(x1)) / 2, (Y(y0) + Y(y1)) / 2
            dx, dy = X(x1) - X(x0), Y(y1) - Y(y0)
            n = math.hypot(dx, dy) or 1
            out.append(f'<text x="{mx - dy/n*14:.1f}" y="{my + dx/n*14 + 4:.1f}" fill="{col}" '
                       f'text-anchor="middle">{lab}</text>')
        out.append(f'<text x="{i*pw+14}" y="{ph-14}" fill="#888" font-size="11">'
                   f'horizontal: circumferential (rotation →), vertical: main flow ↑</text>')
    out.append("</svg>")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(out))


def triangle_panels(c, t):
    ind = c["inducer"]["tip"]
    pan = [("Inducer tip", f"Ø{ind['D']*1e3:.0f} mm, β1={ind['beta']:.0f}°",
            [(f"C1 {c['C1']:.0f}", 0, 0, 0, c["C1"], "C", False),
             (f"W1 {ind['W']:.0f}", 0, 0, -ind["U"], c["C1"], "W", False),
             (f"U1 {ind['U']:.0f}", -ind["U"], c["C1"], 0, c["C1"], "U", False)])]
    if not c["choked"]:
        pan.append(("Impeller exit", f"M2={c['M2']:.2f}, α2={c['alpha2']:.0f}° (from radial)",
                    [(f"C2 {c['C2']:.0f}", 0, 0, c["Ct2"], c["Cr2"], "C", False),
                     (f"W2 {c['W2']:.0f}", 0, 0, c["Ct2"] - c["U2"], c["Cr2"], "W", False),
                     (f"U2 {c['U2']:.0f}", c["Ct2"] - c["U2"], c["Cr2"], c["Ct2"], c["Cr2"], "U", False)]))
    if not t["choked"]:
        Ca, U, v2, v3 = t["Ca"], t["U"], t["v2"], t["v3"]
        pan.append(("Turbine (mean radius)", "solid: inlet (2), dashed: exit (3)",
                    [(f"C2 {t['C2']:.0f}", 0, 0, v2, Ca, "C", False),
                     (f"W2 {t['W2']:.0f}", 0, 0, v2 - U, Ca, "W", False),
                     (f"U {U:.0f}", v2 - U, Ca, v2, Ca, "U", False),
                     (f"C3 {t['C3']:.0f}", 0, 0, v3, Ca, "C", True),
                     (f"W3", 0, 0, v3 - U, Ca, "W", True)]))
    return pan


# ---------------------------------------------------------------- engine driver
def engine(name, short, comp_kw, TIT, eta_t, dp_b, turb_kw, comb_kw, eta_m=0.98):
    p("=" * 78)
    p(f" {name}")
    p("=" * 78)
    c = compressor(**comp_kw)
    cyc = analyze(PR_c=c["PR"], TIT=TIT, eta_c=comp_kw["eta_c"], eta_t=eta_t, m_air=comp_kw["m"],
                  N_rpm=comp_kw["N"], sigma=c["sigma"], mu=comp_kw.get("mu", 1.04), dp_b=dp_b, eta_m=eta_m)
    p(" Cycle (re-solved with the pressure ratio from the geometry)")
    row("Pressure ratio / thrust / TSFC", f"{c['PR']:.2f} / {cyc['F']:.0f} / {cyc['TSFC']:.1f}", "- / N / g/(N·h)")
    row("Consistency: cycle D2 / CAD D2", f"{cyc['D2']*1e3:.1f} / {comp_kw['D2']*1e3:.1f}", "mm")
    print_compressor(c)
    P03 = cyc["P2"] * (1 - dp_b)
    yk = combustor_loading(comp_kw["m"], cyc["f"], cyc["T2"], cyc["P2"], TIT, dp=dp_b, **comb_kw)
    print_combustor(yk)
    t = turbine(comp_kw["m"] * (1 + cyc["f"]), comp_kw["N"], w_t=cyc["w_t"], T03=TIT, P03=P03, **turb_kw)
    print_turbine(t)
    p(" Nozzle")
    row("Pressure ratio / choked / exit area",
        f"{cyc['NPR']:.2f} / {'yes' if cyc['choked'] else 'no'} / {cyc['A5']*1e4:.1f}", "- / - / cm²")
    svg_triangles(triangle_panels(c, t), os.path.join(HERE, f"velocity_triangles_{short}.svg"),
                  f"{name} — velocity triangles (m/s)")
    return c, cyc, t, yk


def cfd_bc(c, cyc, t, name):
    """Component CFD boundary conditions (single blade passage, periodic)."""
    d = {"engine": name, "gas": {"air_cp": cp_a, "air_gamma": g_a, "hot_cp": cp_g, "hot_gamma": g_g, "R": R}}
    d["compressor"] = {
        "domain": f"single blade passage, {360 / c['Z']:.2f}° periodic" + (", double-sided: one face modelled" if c["sides"] > 1 else ""),
        "inlet_total_pressure_Pa": P0, "inlet_total_temperature_K": T0, "inlet_flow_direction": "axial",
        "speed_rpm": c["N"], "outlet_mass_flow_kg_s": c["m"] / c["sides"],
        "outlet_static_pressure_estimate_Pa": round(c.get("P2", float("nan"))),
        "first_cell_height_um": round(c.get("y1", float("nan")) * 1e6, 2),
        "turbulence_model": "k-omega SST", "check_values": {
            "pressure_ratio": round(c["PR"], 3), "M2": round(c.get("M2", float("nan")), 3),
            "alpha2_from_radial_deg": round(c.get("alpha2", float("nan")), 1)}}
    if not t["choked"]:
        d["turbine"] = {
            "domain": f"single blade passage, {360 / t['Z']:.2f}° periodic",
            "inlet_total_pressure_Pa": round(t["P03"]), "inlet_total_temperature_K": t["T03"],
            "inlet_flow_angle_from_axis_deg (rotor inlet if no NGV)": round(t["alpha2"], 1),
            "speed_rpm": t["N"], "outlet_static_pressure_estimate_Pa": round(cyc["P4"]),
            "mass_flow_kg_s": round(t["m_g"], 4),
            "first_cell_height_um": round(t["y1"] * 1e6, 2), "turbulence_model": "k-omega SST",
            "check_values": {"psi": round(t["psi"], 3), "phi": round(t["phi"], 3),
                             "M_rel2": round(t["M_rel2"], 3)}}
    return d


if __name__ == "__main__":
    result = {}
    # ---------------- Whittle WU (1937): dimensions as in CAD (build_wu.ps1)
    c, cyc, t, y = engine(
        "WHITTLE WU (1937) — representative model", "wu",
        dict(m=11.7, N=17750, D2=0.4826, D1t=0.260, D1h=0.152, Z=30, b2=0.014, eta_c=0.80,
             sides=2, b_dif=0.050, r_dif=0.3915, rho_wheel=2810.0, L_mer=0.18),
        TIT=1052.0, eta_t=0.80, dp_b=0.05,
        turb_kw=dict(r_h=0.134, r_t=0.202, Z=66, cx=0.038),   # cx: CAD v2 (cambered blade)
        comb_kw=dict(A_ref=math.pi * 0.205 ** 2, L=0.66))
    result["whittle_wu"] = cfd_bc(c, cyc, t, "Whittle WU")

    # ---------------- Model jet: first as in CAD v1 (12 blades, b2 = 2 mm)
    mj = dict(m=0.2525, N=101674, D2=0.066, D1t=0.0468, D1h=0.015, Z=12, b2=0.002, eta_c=0.75,
              b_dif=0.005, r_dif=0.046, L_mer=0.030)
    mj_t = dict(turb_kw=dict(r_h=0.0193, r_t=0.0319, Z=27, cx=0.005),
                comb_kw=dict(A_ref=math.pi * (0.046 ** 2 - 0.016 ** 2), L=0.106))
    engine("MODEL JET — CAD v1 (12 blades, b2 = 2 mm, 27 turbine blades)", "modeljet_v1", mj,
           TIT=1000.0, eta_t=0.80, dp_b=0.05, **mj_t)

    # ---------------- Model jet: CAD v2 (build_turbojet.ps1 -> cad_v2)
    mj2 = dict(mj, Z=24, b2=0.0055, b_dif=0.0067)
    mj2_t = dict(turb_kw=dict(r_h=0.0193, r_t=0.0319, Z=40, cx=0.0076), comb_kw=mj_t["comb_kw"])
    c, cyc, t, y = engine("MODEL JET — CAD v2 (12+12 splitter blades, b2 = 5.5 mm, 40 cambered turbine blades)",
                          "modeljet", mj2, TIT=1000.0, eta_t=0.80, dp_b=0.05, **mj2_t)
    result["model_jet"] = cfd_bc(c, cyc, t, "Model jet (corrected)")

    # ---------------- Model jet v3: CFD calibration (σ = 0.886, 3D Euler) + vaned diffuser
    # speed that delivers the required specific work (v2 design: σ_Stanitz·μ·U2²) with σ_CFD:
    N3 = round(mj2["N"] * math.sqrt(c["sigma"] / 0.886), -1)
    mj3 = dict(mj2, N=N3, sigma=0.886)
    c3, cyc3, t3, y3 = engine(f"MODEL JET — v3 (σ = 0.886 CFD, {N3:,.0f} rpm, vaned diffuser)", "modeljet_v3",
                              mj3, TIT=1000.0, eta_t=0.80, dp_b=0.05, **mj2_t)
    dif = vaned_diffuser(c3, r3=0.0355, r4=0.0450, b=0.0067, Zv=17, a4=55.0)
    print_diffuser(dif)
    result["model_jet_v3"] = cfd_bc(c3, cyc3, t3, "Model jet v3")
    result["model_jet_v3"]["diffuser"] = {
        "vane_count": 17, "r3_m": 0.0355, "r4_m": 0.045, "width_m": 0.0067,
        "inlet_total_pressure_Pa": round(c3["P02i"]), "inlet_total_temperature_K": round(c3["T02"], 2),
        "inlet_flow_angle_from_radial_deg": round(dif["g3"]["alpha"], 2),
        "outlet_static_pressure_estimate_Pa": round(dif["g4"]["p"]), "mass_flow_kg_s": c3["m"]}

    with open(os.path.join(HERE, "cfd_boundary_conditions.json"), "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)
    with open(os.path.join(HERE, "meanline_results.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(_out) + "\n")
