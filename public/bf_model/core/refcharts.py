"""Reference charts: the classic diagram / law each model chart can be compared with.

Every function draws the textbook diagram from its own equations; the
Reichardt, Ergun and slag-ternary charts also overlay the result of the model.  The page
shows each one beside the model chart it is compared with.  attach() puts them on the model charts as c["ref_chart"].
"""

import math

from .muchi import h_gas, k1, k2, k3, k5, k6, mu_gas
from .schema import chart

RG = 8.314          # J/mol/K
KCAL = 4.184        # kJ per kcal

ORANGE, BLUE, GOLD, GREY, GREEN, RED = "#f08a24", "#5fa8d3", "#c9a227", "#9e9e9e", "#7CFC9A", "#ef5350"


def _eq_co(dG):
    """%CO in CO-CO2 at equilibrium for  oxide + CO = lower oxide + CO2  with ΔG°(T) in J/mol."""
    def f(T):
        K = math.exp(-dG(T) / (RG * T))          # K = pCO2 / pCO
        return 100.0 / (1.0 + K)
    return f


def _boudouard_co(T, p_tot):
    """%CO in CO-CO2 for C + CO2 = 2 CO at total CO+CO2 pressure p_tot (atm). ΔG° = 170700 − 174.5 T."""
    K = math.exp(-(170700.0 - 174.5 * T) / (RG * T))
    # x² p / (1 − x) = K  →  p x² + K x − K = 0
    x = (-K + math.sqrt(K * K + 4 * p_tot * K)) / (2 * p_tot)
    return 100.0 * x


# ----------------------------------------------------------------- Baur–Glaessner
def baur_glaessner(rows):
    mag_wus = _eq_co(lambda T: 35380.0 - 40.16 * T)        # Fe3O4 + CO = 3 FeO + CO2   (> 570 °C)
    wus_fe = _eq_co(lambda T: -22800.0 + 24.26 * T)        # FeO + CO = Fe + CO2        (> 570 °C)
    mag_fe = _eq_co(lambda T: -8255.0 + 8.155 * T)         # ¼ Fe3O4 + CO = ¾ Fe + CO2  (< 570 °C)
    hi = [570 + 10 * i for i in range(74)]                  # 570 … 1300 °C
    lo = [400 + 10 * i for i in range(18)]                  # 400 … 570 °C
    bd = [450 + 10 * i for i in range(86)]
    data = [
        {"type": "scatter", "x": hi, "y": [round(mag_wus(t + 273.15), 2) for t in hi], "mode": "lines",
         "name": "Fe₃O₄ / FeO", "line": {"color": "#e0e0e0", "width": 2}},
        {"type": "scatter", "x": hi, "y": [round(wus_fe(t + 273.15), 2) for t in hi], "mode": "lines",
         "name": "FeO / Fe", "line": {"color": BLUE, "width": 2}},
        {"type": "scatter", "x": lo, "y": [round(mag_fe(t + 273.15), 2) for t in lo], "mode": "lines",
         "name": "Fe₃O₄ / Fe", "line": {"color": "#b0b0b0", "width": 2}},
        {"type": "scatter", "x": bd, "y": [round(_boudouard_co(t + 273.15, 1.0), 2) for t in bd], "mode": "lines",
         "name": "Boudouard (1 atm)", "line": {"color": GREY, "width": 2, "dash": "dash"}},
    ]
    ann = [{"x": 1150, "y": 90, "text": "Fe", "showarrow": False, "font": {"size": 15}},
           {"x": 1150, "y": 50, "text": "FeO (wüstite)", "showarrow": False, "font": {"size": 14}},
           {"x": 1100, "y": 10, "text": "Fe₃O₄", "showarrow": False, "font": {"size": 14}},
           {"x": 470, "y": 75, "text": "Fe", "showarrow": False, "font": {"size": 14}}]
    return chart("ref_bg", "Reference: Baur–Glaessner diagram (Fe–O–C equilibria)", data,
                 {"height": 520, "xaxis": {"title": "Temperature (°C)", "range": [400, 1300]},
                  "yaxis": {"title": "CO / (CO + CO₂)  (%)", "range": [0, 100]}, "annotations": ann},
                 note="Equilibrium lines from standard Gibbs energies (Turkdogan; Biswas 1981); after Baur & Glaessner "
                      "(1903). Each line is the gas composition in equilibrium with two iron phases: above the FeO/Fe line "
                      "the gas can make metallic iron, between the lines wüstite is stable, below the Fe₃O₄/FeO line "
                      "magnetite. Compare with the phase distribution of the model on the left.")


# ----------------------------------------------------------------- Boudouard
def boudouard(rows):
    T = [500 + 10 * i for i in range(91)]
    p_model = sum(r[3]["gas_pct"]["CO"] + r[3]["gas_pct"]["CO2"] for r in rows) / len(rows) / 100 * 3.0
    data = [
        {"type": "scatter", "x": T, "y": [round(100 - _boudouard_co(t + 273.15, 1.0), 2) for t in T], "mode": "lines",
         "name": "Equilibrium, p(CO+CO₂) = 1 atm", "line": {"color": GREY, "width": 2, "dash": "dash"}},
        {"type": "scatter", "x": T, "y": [round(100 - _boudouard_co(t + 273.15, p_model), 2) for t in T],
         "mode": "lines", "name": f"Equilibrium, p(CO+CO₂) ≈ {p_model:.1f} atm",
         "line": {"color": "#e0e0e0", "width": 2}},
    ]
    return chart("ref_boudouard", "Reference: Boudouard equilibrium C + CO₂ ⇌ 2 CO", data,
                 {"height": 520, "xaxis": {"title": "Temperature (°C)", "range": [500, 1400]},
                  "yaxis": {"title": "CO₂ / (CO + CO₂)  (%)", "range": [0, 100]}},
                 note="ΔG° = 170 700 − 174.5 T J/mol (Boudouard 1901). Above ≈ 1000 °C equilibrium leaves almost no "
                      "CO₂, so the gas low in the furnace is CO + H₂ + N₂ (compare the gas profile on the left). Below "
                      "≈ 700 °C equilibrium would favour CO₂ (carbon deposition 2 CO → C + CO₂), but the reaction is "
                      "too slow there to reach it.")


# ----------------------------------------------------------------- Reichardt
def reichardt(mb, t, hm_tph):
    sh = mb["shaft"]
    pts = []
    for r in sh["rows"]:
        Tk = r["Tg"] + 273.15
        H = sum(n * h_gas(sp, Tk) for sp, n in r["gas"].items()) * KCAL / 1e6 / hm_tph   # GJ/tHM
        pts.append((H, r["Tg"], r["Ts"]))
    pts.sort()
    x0, x1 = pts[0][0], pts[-1][0]
    T_trz = t["trz_T"]
    xp = min(pts, key=lambda p: abs(p[1] - T_trz))[0]
    data = [
        {"type": "scatter", "x": [round(p[0], 3) for p in pts], "y": [round(p[1], 1) for p in pts], "mode": "lines",
         "name": "Gas (model)", "line": {"color": "#ff5a1f", "width": 3}},
        {"type": "scatter", "x": [round(p[0], 3) for p in pts], "y": [round(p[2], 1) for p in pts], "mode": "lines",
         "name": "Solids (model)", "line": {"color": BLUE, "width": 3}},
        {"type": "scatter", "x": [x0, x1], "y": [round(pts[0][1], 1), round(pts[-1][1], 1)], "mode": "lines",
         "name": "Reichardt: gas line", "line": {"color": "#ff5a1f", "width": 1.5, "dash": "dash"}},
        {"type": "scatter", "x": [x0, xp, x1], "y": [round(pts[0][2], 1), round(T_trz, 1), round(pts[-1][2], 1)],
         "mode": "lines+markers", "name": "Reichardt: solids line (pinch)",
         "line": {"color": BLUE, "width": 1.5, "dash": "dash"}},
    ]
    return chart("ref_reichardt", "Reference: Reichardt diagram (temperature vs. heat content)", data,
                 {"height": 520, "xaxis": {"title": "Sensible heat of the ascending gas (GJ/tHM)"},
                  "yaxis": {"title": "Temperature (°C)"},
                  "annotations": [{"x": xp, "y": T_trz, "text": f"pinch ≈ {T_trz:.0f} °C (thermal reserve zone)",
                                   "showarrow": True, "ax": 70, "ay": 40}]},
                 note="Reichardt (1927) plotted gas and burden temperatures against the heat carried by the gas. The "
                      "two lines are far apart at the top, run almost together through the middle and nearly touch at "
                      "the pinch, which is the thermal reserve zone. Solid lines: this model. Dashed: Reichardt's straight-line idealisation through "
                      "the same end points and pinch.")


# ----------------------------------------------------------------- Ergun
def ergun(mb, geo, t):
    sh = mb["shaft"]
    p = sh["params"]
    rows = sh["rows"]
    z_target = sum(t["trz_range"]) / 2
    i = min(range(1, len(rows) - 1), key=lambda k: abs(rows[k]["z"] - z_target))
    r = rows[i]
    Tk = r["Tg"] + 273.15
    Mw = dict(CO=28.01, CO2=44.01, H2=2.016, H2O=18.015, N2=28.013)
    mass = sum(n * Mw[s] for s, n in r["gas"].items())
    Mmix = mass / sum(r["gas"].values())
    rho = Mmix / (22.414 * Tk / 273.15) * r["P"]
    mu = mu_gas(Tk) / 3600.0
    eps, dp = p["eps"], p["dp"]
    u_op = mass / 3600.0 / geo.area(r["z"]) / rho
    dpdz_op = abs(rows[i + 1]["P"] - rows[i - 1]["P"]) / abs(rows[i + 1]["z"] - rows[i - 1]["z"]) * 101.325  # kPa/m

    def erg(u):
        return (150 * mu * (1 - eps) ** 2 * u / (eps ** 3 * dp ** 2) + 1.75 * rho * (1 - eps) * u ** 2 / (eps ** 3 * dp)) / 1000

    us = [0.05 * k for k in range(1, int(max(3.0, 2 * u_op) / 0.05) + 1)]
    lam = [150 * mu * (1 - eps) ** 2 * u / (eps ** 3 * dp ** 2) / 1000 for u in us]
    data = [
        {"type": "scatter", "x": [round(u, 3) for u in us], "y": [round(erg(u), 4) for u in us], "mode": "lines",
         "name": "Ergun equation", "line": {"color": GOLD, "width": 3}},
        {"type": "scatter", "x": [round(u, 3) for u in us], "y": [round(v, 4) for v in lam], "mode": "lines",
         "name": "Viscous term only (Blake–Kozeny)", "line": {"color": GREY, "width": 1.5, "dash": "dot"}},
        {"type": "scatter", "x": [round(u_op, 3)], "y": [round(dpdz_op, 4)], "mode": "markers+text",
         "text": [f"  model at z = {r['z']:.1f} m"], "textposition": "middle right", "name": "This model",
         "marker": {"size": 12, "color": ORANGE}},
    ]
    return chart("ref_ergun", "Reference: Ergun equation for a packed bed", data,
                 {"height": 420, "xaxis": {"title": "Superficial gas velocity u (m/s, actual T and p)"},
                  "yaxis": {"title": "−dP/dz (kPa/m)"}},
                 note=f"Ergun (1952): −dP/dz = 150 μ(1−ε)²u/(ε³d²) + 1.75 ρ(1−ε)u²/(ε³d), with the bed of the model "
                      f"(ε = {eps:.2f}, d = {dp * 1000:.1f} mm, gas at {r['Tg']:.0f} °C, {r['P']:.2f} atm). The model "
                      f"point lies on the curve: the pressure profile is integrated from this equation.")


# ----------------------------------------------------------------- Arrhenius
def arrhenius(mb):
    k20 = mb["shaft"]["params"]["k20"]
    fns = [("R1 indirect red. (CO), k₁", lambda T: k1(T), ORANGE),
           ("R2 solution loss, k₂", lambda T: k2(T, k20), GREY),
           ("R3 direct red., k₃", lambda T: k3(T), "#ff5a1f"),
           ("R5 indirect red. (H₂), k₅", lambda T: k5(T), BLUE),
           ("R6 C + H₂O, k₆", lambda T: k6(T), "#3f6e9a")]
    Ts = [700 + 25 * i for i in range(49)]               # 700 … 1900 K
    data = []
    for name, f, col in fns:
        ref = f(1273.0)
        data.append({"type": "scatter", "x": [round(1e4 / T, 3) for T in Ts],
                     "y": [round(math.log10(float(f(T)) / float(ref)), 4) for T in Ts], "mode": "lines",
                     "name": name, "line": {"color": col, "width": 2.5}})
    return chart("ref_arrhenius", "Reference: Arrhenius plot of the Muchi rate constants", data,
                 {"height": 520, "xaxis": {"title": "10⁴ / T  (1/K)", "autorange": "reversed"},
                  "yaxis": {"title": "log₁₀ (k / k at 1000 °C)"}},
                 note="Arrhenius (1889): k = k₀ exp(−E/RT) is a straight line of slope −E/R in this plot. Rate constants "
                      "as used by the model (Muchi 1967, Eqs. 13, 25, 32, 51/53, 61), each scaled to its value at "
                      "1000 °C. The steepest line, solution loss, only becomes fast at high temperature, which is why R2 "
                      "appears low in the furnace in the rate chart.")


# ----------------------------------------------------------------- shrinking core
def shrinking_core(mb, geo):
    xs = [i / 50 for i in range(51)]
    chem = [min(1.0, 1 - (1 - x) ** 3) for x in xs]                          # 1 − (1−f)^{1/3} = t/τ
    film = xs                                                                 # f = t/τ

    def diff_f(x):                                                            # 1 − 3(1−f)^{2/3} + 2(1−f) = t/τ
        lo, hi = 0.0, 1.0
        for _ in range(50):
            m = (lo + hi) / 2
            g = 1 - 3 * (1 - m) ** (2 / 3) + 2 * (1 - m)
            lo, hi = (m, hi) if g < x else (lo, m)
        return (lo + hi) / 2
    diff = [diff_f(x) for x in xs]
    data = [
        {"type": "scatter", "x": xs, "y": [round(100 * f, 2) for f in film], "mode": "lines",
         "name": "Gas-film control", "line": {"color": GREY, "width": 2, "dash": "dot"}},
        {"type": "scatter", "x": xs, "y": [round(100 * f, 2) for f in chem], "mode": "lines",
         "name": "Chemical-reaction control", "line": {"color": "#e0e0e0", "width": 2, "dash": "dash"}},
        {"type": "scatter", "x": xs, "y": [round(100 * f, 2) for f in diff], "mode": "lines",
         "name": "Pore-diffusion control", "line": {"color": BLUE, "width": 2, "dash": "dash"}},
    ]
    return chart("ref_core", "Reference: Unreacted-core model of a reducing pellet", data,
                 {"height": 520, "xaxis": {"title": "t / τ  (time ÷ time to complete reduction)", "range": [0, 1]},
                  "yaxis": {"title": "Fractional reduction (%)", "range": [0, 102]}},
                 note="Yagi & Kunii (1955): fractional reduction of a sphere against time when one resistance controls "
                      "(isothermal). Muchi's rate (Eq. 6), used by the model, adds the three resistances in series.")


# ----------------------------------------------------------------- Rist
def rist_ideal(mb):
    nFe = mb["n_Fe_HM"]
    yb = mb["C_tuyere"] / nFe
    xW, yW = 1.29, 1.05
    mu_min = (yW + yb) / xW
    x_top_i = min(2.0, (yW + yb + 0.4) / mu_min)
    data = [
        {"type": "scatter", "x": [0, x_top_i], "y": [-yb, mu_min * x_top_i - yb], "mode": "lines",
         "name": f"Ideal line through W, μ_min = {mu_min:.2f}", "line": {"color": GREEN, "width": 2, "dash": "dash"}},
        {"type": "scatter", "x": [xW], "y": [yW], "mode": "markers+text", "text": ["  W (wüstite / iron eq.)"],
         "textposition": "middle right", "name": "W point", "marker": {"size": 11, "symbol": "x", "color": GREEN}},
    ]
    return chart("ref_rist", "Reference: Rist diagram, ideal operating line through W", data,
                 {"height": 440, "xaxis": {"title": "x = O / (C + H₂) of gas", "range": [0, 2]},
                  "yaxis": {"title": "y = O / Fe"},
                  "shapes": [{"type": "line", "x0": 0, "x1": 2, "y0": 0, "y1": 0, "line": {"color": "#777", "width": 1}},
                             {"type": "line", "x0": 1, "x1": 1, "y0": -yb - 0.3, "y1": 2, "line": {"color": "#777", "dash": "dot"}}]},
                 note=f"Rist & Meysson (1967): the ideal furnace's line starts at the same tuyere point and touches W, "
                      f"the wüstite–iron equilibrium in the thermal reserve zone; its slope μ_min = {mu_min:.2f} mol "
                      f"reductant/mol Fe is the minimum. Compare with the operating line of the model on the left.")


# ----------------------------------------------------------------- slag ternary
def slag_ternary(mb):
    sl = mb["slag"]
    tot = sl["CaO"] + sl["SiO2"] + sl["Al2O3"]
    a, b, c = (sl["CaO"] / tot * 100, sl["SiO2"] / tot * 100, sl["Al2O3"] / tot * 100)
    win = [(43.6, 48.4, 8.0), (52.9, 39.1, 8.0), (46.0, 34.0, 20.0), (37.9, 42.1, 20.0), (43.6, 48.4, 8.0)]  # B2 0.9–1.35, Al2O3 8–20 %
    data = [
        {"type": "scatterternary", "a": [w[0] for w in win], "b": [w[1] for w in win], "c": [w[2] for w in win],
         "mode": "lines", "fill": "toself", "fillcolor": "rgba(95,168,211,0.18)", "line": {"color": BLUE},
         "name": "Blast furnace slag window"},
        {"type": "scatterternary", "a": [round(a, 2)], "b": [round(b, 2)], "c": [round(c, 2)],
         "mode": "markers+text", "text": ["  this model"], "textposition": "middle right", "name": "This model",
         "marker": {"size": 13, "color": ORANGE, "symbol": "diamond"}},
    ]
    return chart("ref_ternary", "Reference: CaO–SiO₂–Al₂O₃ ternary (slag)", data,
                 {"height": 460, "ternary": {"sum": 100, "aaxis": {"title": {"text": "CaO"}},
                                             "baxis": {"title": {"text": "SiO₂"}},
                                             "caxis": {"title": {"text": "Al₂O₃"}},
                                             "bgcolor": "rgba(0,0,0,0)"},
                  "showlegend": True},
                 note="Composition normalised to CaO + SiO₂ + Al₂O₃ = 100 (MgO and minor oxides left out). The shaded "
                      "window is the range of blast-furnace slags, B2 ≈ 0.9–1.35 and Al₂O₃ ≈ 8–20 %, which lies "
                      "in the low-liquidus valley of the ternary (Osborn et al. 1954; Slag Atlas 1995).")


# ----------------------------------------------------------------- attach
def attach(sid, res, inp, ctx):
    """Put the reference chart next to each model chart of section sid."""
    if res.get("error"):
        return
    makers = {}
    mb = ctx.get("mass_balance")
    if sid == "mass_balance":
        makers = {"slag": lambda: slag_ternary(mb)}
    elif sid == "temperature":
        makers = {"axial": lambda: reichardt(mb, ctx["temperature"], mb["hm"] / 1000),
                  "pressure": lambda: ergun(mb, ctx["geometry"]["geo"], ctx["temperature"])}
    elif sid == "composition":
        rows = ctx["composition"]["rows"]
        makers = {"fe_phase": lambda: baur_glaessner(rows), "gas_profile": lambda: boudouard(rows),
                  "progress": lambda: shrinking_core(mb, ctx["geometry"]["geo"]),
                  "rates": lambda: arrhenius(mb), "rist": lambda: rist_ideal(mb)}
    for c in res.get("charts", []):
        if c["id"] in makers:
            try:
                c["ref_chart"] = makers[c["id"]]()
            except Exception as exc:  # a reference must never break the model page
                c["ref_chart"] = chart("ref_error", "Reference chart unavailable", [], {}, note=str(exc))
