"""Solid, gas and product composition — 2-D (r, z) shaft model with Muchi (1967) kinetics.

Gas composition, fractional reduction f_s and limestone decomposition f_l are
fields of the 2-D model (core/model2d.py); the reaction rates in every cell are
Muchi's (core/muchi.py):

    R1  indirect reduction by CO   (unreacted-core model, Eq. 6, Eqs. 13-18)
    R2  solution loss C + CO2      (Eq. 23, effectiveness factor Eq. 26)
    R3  direct reduction of molten wüstite by coke (Eq. 31)
    R4  limestone decomposition    (Eq. 41)
    R5  indirect reduction by H2   (Eq. 48)
    R6  C + H2O                    (Eq. 56)
    R7  water-gas shift near equilibrium (Eq. 63)

The iron-phase split assumes the sequential path Fe2O3 -> Fe3O4 -> FeO -> Fe
with the stage limits f_s = 1/9 and 1/3 that Muchi uses for K1.
"""

from ..core.constants import M, NM3_PER_KMOL
from ..core.fields2d import contour_chart, flow_arrows, isotherm_lines
from ..core.schema import Field, Group, Section, kpi, table, chart
from ..core.shaft import fe_phases, interp_row

INPUTS = [
    Group("kinetics", "Reaction Kinetics (Muchi model)", [
        Field("eps_ore", "Ore particle porosity ε_p", "–", 0.25, 0.05, 0.5, 0.01,
              "Sets the intraparticle diffusivity, Muchi Eqs. 9-11"),
        Field("k2_pre", "Solution-loss pre-exponential factor k₂,₀", "×10¹⁴ m³/kg·h", 2.99, 0.01, 30, 0.01,
              "Muchi Eq. 25 prints 2.99×10³, which makes C + CO₂ negligible; 2.99×10¹⁴ is the calibrated default"),
        Field("kin_mult", "Kinetic rate multiplier", "×", 1.0, 0.2, 5, 0.05,
              "Calibration factor applied to R1-R6 (1 = Muchi's rate constants)"),
        Field("rate_basis_p", "Gas concentration at local pressure (1) or 1 atm (0)", "–", 1.0, 0, 1, 1,
              "Muchi used 1 atm (273/22.4t); 1 = use the local gas pressure (physically consistent)"),
    ], "Rate parameters of the overall reaction rates R1-R6.", True),
]

# BF (A), Muchi 1967 Tables 1, 4, 6 vs the previous 1-D implementation and this 2-D model
# (tests/validate_bfa_2d.py: whole site model, BF (A) inputs, uniform radial burden)
VALIDATION = [
    # quantity, measured, Muchi 1967 (1-D), previous 1-D implementation, this 2-D model
    ["Top gas CO (vol %, dry)", 23.6, 23.9, 22.9, 25.7],
    ["Top gas CO₂ (vol %, dry)", 18.4, 18.4, 19.4, 17.2],
    ["Top gas H₂ (vol %, dry)", 4.4, 5.6, 4.7, 4.1],
    ["Top gas volume (10⁵ Nm³/h)", "–", 2.689, 2.656, 2.699],
    ["Top gas temperature (K)", 482, 572, 622, 663],
    ["Fractional reduction at tuyere level", "–", "≈1", 0.986, 0.964],
    ["Shaft pressure drop (atm)", 1.48, "–", 0.85, 0.82],
]


def state_at_row(r, inp):
    melt_c = 0.5 * (inp["t_soft"] + inp["t_melt"])
    w = max((inp["t_melt"] - inp["t_soft"]) / 6, 5)
    import math
    melt = 1.0 / (1.0 + math.exp(-max(min((r["Ts"] - melt_c) / w, 60), -60)))
    g = r["gas"]
    eta = g["CO2"] / (g["CO"] + g["CO2"]) if g["CO"] + g["CO2"] > 0 else 0
    return {"fe_phase": fe_phases(r["fs"]), "RD": r["fs"] * 100, "gas_pct": r["gas_pct"], "gas": g,
            "eta_co": eta * 100, "melt": melt * 100, "calc": r["fl"] * 100}


def compute(inp, ctx):
    sh = ctx["mass_balance"]["shaft"]
    rows = [(r["z"], r["Tg"], r["Ts"], state_at_row(r, inp)) for r in sh["rows"]]
    return {"rows": rows}


def _zone_rows(inp, ctx):
    from .temperature import _state
    geo = ctx["geometry"]["geo"]
    rows = ctx["mass_balance"]["shaft"]["rows"]
    zones = []
    for zn in geo.zones:
        if zn["name"] == "Hearth":
            continue
        z_lo = max(zn["z0"], geo.z_tuyere)
        z_hi = min(zn["z1"], geo.z_stockline)
        zm = 0.5 * (z_lo + z_hi)
        r = interp_row(rows, zm)
        zones.append((zn["name"], zn["z0"], zn["z1"], zm, r["Tg"], r["Ts"], state_at_row(r, inp), _state(r["Ts"], inp)))
    return zones


def zone_info(inp, ctx):
    """Per-zone summary for the interactive furnace drawing."""
    mb, en = ctx["mass_balance"], ctx["energy_balance"]
    geo = ctx["geometry"]["geo"]
    hm = mb["hm"]
    out = []
    for name, z0, z1, zm, Tg, Ts, s, state in reversed(_zone_rows(inp, ctx)):
        gp = s["gas_pct"]
        fp = s["fe_phase"]
        out.append({"name": name, "z0": z0, "z1": z1, "state": state, "items": [
            ["Gas temperature", round(Tg), "°C"], ["Solid temperature", round(Ts), "°C"],
            ["Fractional reduction fₛ", round(s["RD"], 1), "%"], ["Gas utilisation ηCO", round(s["eta_co"], 1), "%"],
            ["Gas CO / CO₂", f"{gp['CO']:.1f} / {gp['CO2']:.1f}", "vol %"],
            ["Gas H₂ / N₂", f"{gp['H2']:.1f} / {gp['N2']:.1f}", "vol %"],
            ["Iron as Fe₂O₃ / Fe₃O₄", f"{fp['Fe₂O₃']:.0f} / {fp['Fe₃O₄']:.0f}", "%"],
            ["Iron as FeO / Fe", f"{fp['FeO']:.0f} / {fp['Fe (metallic)']:.0f}", "%"],
            ["Molten fraction", round(s["melt"], 0), "%"],
        ]})
    rg = en["raceway_gas"]
    n = sum(rg.values())
    out.append({"name": "Raceway", "z0": geo.z_tuyere - 0.4, "z1": geo.z_tuyere + 0.4,
                "state": "Coke & coal combustion in front of the tuyeres", "items": [
                    ["Flame temperature (RAFT)", round(en["T_raft"]), "°C"],
                    ["Bosh gas CO", round(rg["CO"] / n * 100, 1), "vol %"],
                    ["Bosh gas H₂", round(rg["H2"] / n * 100, 1), "vol %"],
                    ["Bosh gas N₂", round(rg["N2"] / n * 100, 1), "vol %"],
                    ["Bosh gas volume", round(n * NM3_PER_KMOL / hm * 1000), "Nm³/tHM"],
                    ["Blast temperature", round(inp["t_blast"]), "°C"],
                ]})
    sl = mb["slag"]
    ms = mb["m_slag"]
    out.append({"name": "Hearth", "z0": 0, "z1": geo.z_tuyere,
                "state": "Liquid hot metal under slag, coke deadman", "items": [
                    ["Hot metal", round(hm / 1000, 1), "t/h"], ["Slag", round(ms / 1000, 1), "t/h"],
                    ["Hot metal T", round(inp["t_hm"]), "°C"],
                    ["HM C / Si", f"{inp['hm_c']:.2f} / {inp['hm_si']:.2f}", "wt %"],
                    ["Slag CaO / SiO₂", f"{sl['CaO'] / ms * 100:.1f} / {sl['SiO2'] / ms * 100:.1f}", "wt %"],
                    ["Slag Al₂O₃ / MgO", f"{sl['Al2O3'] / ms * 100:.1f} / {sl['MgO'] / ms * 100:.1f}", "wt %"],
                    ["Basicity B2", round(sl["CaO"] / sl["SiO2"], 2) if sl["SiO2"] > 0 else "-", ""],
                ]})
    return out


def report(inp, ctx):
    c = ctx["composition"]
    mb = ctx["mass_balance"]
    sh = mb["shaft"]
    rows = c["rows"]
    zs = [round(r[0], 3) for r in rows]
    phase_colors = {"Fe₂O₃": "#b03a2e", "Fe₃O₄": "#4a4a4a", "FeO": "#8e6c4a", "Fe (metallic)": "#9fb8c8"}
    phase = chart("fe_phase", "Iron-bearing burden: phase distribution of Fe (%)", [
        {"type": "scatter", "x": [round(r[3]["fe_phase"][k], 2) for r in rows], "y": zs, "name": k,
         "stackgroup": "fe", "orientation": "h", "mode": "lines", "line": {"width": 0.5, "color": col},
         "fillcolor": col} for k, col in phase_colors.items()
    ], {"height": 520, "xaxis": {"title": "% of iron", "range": [0, 100]}, "yaxis": {"title": "Height (m)"}},
        note="Cross-section mean of the 2-D fₛ field, sequential path with Muchi's stage limits 1/9 and 1/3.")
    gas_colors = {"CO": "#f08a24", "CO2": "#8c8c8c", "H2": "#5fa8d3", "H2O": "#9ad0ec", "N2": "#3f6e9a"}
    gas = chart("gas_profile", "Gas composition along the height (vol %, wet)", [
        {"type": "scatter", "x": [round(r[3]["gas_pct"][k], 2) for r in rows], "y": zs, "name": k, "mode": "lines",
         "line": {"width": 3, "color": col}} for k, col in gas_colors.items()
    ], {"height": 520, "xaxis": {"title": "vol %"}, "yaxis": {"title": "Height (m)"}})
    progress = chart("progress", "Reduction, gas utilisation, calcination and melting", [
        {"type": "scatter", "x": [round(r[3]["RD"], 2) for r in rows], "y": zs, "name": "Fractional reduction fₛ (%)",
         "mode": "lines", "line": {"width": 3, "color": "#9fb8c8"}},
        {"type": "scatter", "x": [round(r[3]["eta_co"], 2) for r in rows], "y": zs, "name": "ηCO (%)",
         "mode": "lines", "line": {"width": 3, "color": "#f08a24"}},
        {"type": "scatter", "x": [round(r[3]["melt"], 2) for r in rows], "y": zs, "name": "Molten fraction (%)",
         "mode": "lines", "line": {"width": 3, "dash": "dot", "color": "#ff5a1f"}},
    ] + ([{"type": "scatter", "x": [round(r[3]["calc"], 2) for r in rows], "y": zs, "name": "Limestone decomposed fₗ (%)",
           "mode": "lines", "line": {"width": 2, "dash": "dash", "color": "#c9a227"}}] if mb["n_caco3"] > 0 else []),
        {"height": 520, "xaxis": {"title": "%", "range": [0, 102]}, "yaxis": {"title": "Height (m)"}})
    rate_colors = {"R1": ("#f08a24", "R1 CO indirect red."), "R2": ("#8c8c8c", "R2 solution loss"),
                   "R3": ("#ff5a1f", "R3 direct red. (molten FeO)"), "R4": ("#c9a227", "R4 limestone"),
                   "R5": ("#5fa8d3", "R5 H₂ indirect red."), "R6": ("#3f6e9a", "R6 C + H₂O")}
    rates = chart("rates", "Overall reaction rates along the height (kmol/m³ bed/h)", [
        {"type": "scatter", "x": [round(r["rates"][k], 4) for r in sh["rows"]], "y": zs, "name": lab, "mode": "lines",
         "line": {"width": 2.5, "color": col}} for k, (col, lab) in rate_colors.items()
        if any(abs(r["rates"][k]) > 1e-6 for r in sh["rows"])
    ], {"height": 520, "xaxis": {"title": "kmol / (m³ bed · h)", "type": "log"}, "yaxis": {"title": "Height (m)"}},
        note="Log scale; cross-section means of Muchi's overall rates per unit bed volume in the 2-D cells.")

    # ------------------------------------------------------ Rist diagram
    nFe = mb["n_Fe_HM"]
    R = (mb["C_tuyere"] + mb["C_DR"] + mb["H2_total"]) / nFe
    yb = mb["C_tuyere"] / nFe
    x_top = (mb["C_tuyere"] + mb["O_removed"]) / (nFe * R)
    y_top = R * x_top - yb
    f = sh["field"]
    cz = isotherm_lines(f, f["t"], [inp["t_soft"], inp["t_melt"]])
    fs_field = contour_chart(
        "field_fs", "Fractional reduction fₛ of the ore (2-D model)", f, [[v * 100 for v in row] for row in f["fs"]],
        colorscale=[[0, "#8b1e1e"], [0.111, "#b03a2e"], [0.333, "#4a4a4a"], [0.6, "#8e6c4a"], [1, "#9fb8c8"]],
        zmin=0, zmax=100, step=10, unit="%", extra=[cz],
        note="fₛ = 0: hematite; 11 %: magnetite; 33 %: wüstite; 100 %: metallic iron. Ore near the axis is reduced "
             "early by the hot central gas; ore at the wall reaches the cohesive zone less reduced.")
    eta_field = contour_chart(
        "field_eta", "Gas utilisation ηCO = CO₂/(CO + CO₂) and gas flow (2-D model)", f, f["etaCO"],
        colorscale="Cividis", zmin=0, zmax=60, step=5, unit="%", extra=[flow_arrows(f, color="rgba(255,255,255,0.6)")],
        note="The gas picks up oxygen from the ore on its way up: ηCO rises from 0 at the tuyeres to the top. "
             "A low-ηCO channel marks where the gas passes quickly (central coke column).")
    rist = chart("rist", "Rist operating diagram (C + H₂ as reductants)", [
        {"type": "scatter", "x": [0, x_top], "y": [-yb, y_top], "mode": "lines+markers", "name": "Operating line",
         "line": {"color": "#f08a24", "width": 3}},
        {"type": "scatter", "x": [1.0], "y": [R * 1 - yb], "mode": "markers+text", "text": ["  P (x = 1)"],
         "textposition": "middle right", "name": "Direct/indirect boundary", "marker": {"size": 10, "color": "#5fa8d3"}},
        {"type": "scatter", "x": [1.29], "y": [1.05], "mode": "markers+text", "text": ["  W (wüstite eq.)"],
         "textposition": "middle right", "name": "Wüstite point", "marker": {"size": 10, "symbol": "x", "color": "#7CFC9A"}},
    ], {"height": 440, "xaxis": {"title": "x = O / (C + H₂) of gas", "range": [0, 2]},
        "yaxis": {"title": "y = O / Fe"}, "shapes": [
            {"type": "line", "x0": 0, "x1": 2, "y0": 0, "y1": 0, "line": {"color": "#777", "width": 1}},
            {"type": "line", "x0": 1, "x1": 1, "y0": -yb - 0.3, "y1": y_top + 0.2, "line": {"color": "#777", "dash": "dot"}}]},
        note=f"Slope μ = (C + H₂)/Fe = {R:.2f} mol/mol Fe. Top gas at x = {x_top:.3f}. Built from the same "
             "element balance as the 2-D model's top gas.")

    zone_rows = []
    for name, z0, z1, zm, Tg, Ts, s, state in _zone_rows(inp, ctx):
        fp, gp = s["fe_phase"], s["gas_pct"]
        zone_rows.append([name, Ts, s["RD"], fp["Fe₂O₃"], fp["Fe₃O₄"], fp["FeO"], fp["Fe (metallic)"],
                          gp["CO"], gp["CO2"], gp["H2"], gp["N2"], s["eta_co"], state])
    top = rows[-1][3]["gas_pct"]
    bosh = rows[0][3]["gas_pct"]
    hm = mb["hm"]
    ms = mb["m_slag"]
    per_t = 1000.0 / hm
    I = sh["integrals"]
    ind_O = I["R1"] + I["R5"]
    react_rows = [
        ["R1 Fe-oxides + CO → … + CO₂", I["R1"], "kmol CO/h", I["R1"] * per_t * NM3_PER_KMOL / 1000, "O removed (indirect, CO)"],
        ["R5 Fe-oxides + H₂ → … + H₂O", I["R5"], "kmol H₂/h", I["R5"] * per_t * NM3_PER_KMOL / 1000, "O removed (indirect, H₂)"],
        ["R2 C + CO₂ → 2CO", I["R2"], "kmol C/h", I["R2"] * M["C"] * per_t, "kg C/tHM, solution loss"],
        ["R3 FeO(l) + C → Fe + CO", I["R3"], "kmol C/h", I["R3"] * M["C"] * per_t, "kg C/tHM, above the tuyeres"],
        ["R6 C + H₂O → CO + H₂", I["R6"], "kmol C/h", I["R6"] * M["C"] * per_t, "kg C/tHM"],
        ["R4 CaCO₃ → CaO + CO₂", I["R4"], "kmol/h", I["R4"] * M["CaCO3"] * per_t, "kg CaCO₃/tHM"],
        ["R7 CO + H₂O → CO₂ + H₂ (net)", I["R7"], "kmol/h", I["R7"] * per_t * NM3_PER_KMOL / 1000, "kNm³/tHM"],
        ["Moisture evaporation", I["Rev"], "kmol H₂O/h", I["Rev"] * M["H2O"] * per_t, "kg H₂O/tHM"],
        ["Residual FeO reduced below tuyeres", 3 * sh["params"]["FmH"] * (1 - sh["fs_bottom"]) - mb["n_feo_slag"],
         "kmol O/h", (3 * sh["params"]["FmH"] * (1 - sh["fs_bottom"]) - mb["n_feo_slag"]) * M["C"] * per_t,
         "kg C/tHM, hearth direct reduction"],
    ]
    product_rows = [["Hot metal", ", ".join(f"{el} {mb['hm_el'][el] / hm * 100:.2f}" for el in ("Fe", "C", "Si", "Mn", "P", "S"))],
                    ["Slag", ", ".join(f"{k} {v / ms * 100:.1f}" for k, v in mb["slag"].items())],
                    ["Top gas (wet)", ", ".join(f"{k} {v:.1f}" for k, v in top.items())],
                    ["Gas at tuyere level", ", ".join(f"{k} {v:.1f}" for k, v in bosh.items() if v > 0.05)],
                    ["Dust", ", ".join(f"{k} {v / mb['dust'] * 100:.0f}" for k, v in mb["dust_comp"].items())]]
    charge_rows = []
    for name, wet, dry, fe, comp in mb["charge_detail"]:
        if wet <= 0:
            continue
        charge_rows.append([name] + [comp[k] / dry * 100 for k in ("Fe2O3", "FeO", "SiO2", "Al2O3", "CaO", "MgO", "other")]
                           + [(wet - dry) / wet * 100])
    pm = sh["params"]
    bed_rows = [["Burden volume flow F_s", pm["Fs"], "m³ bed/h"], ["Mean particle size d_p (Eq. 82)", pm["dp"] * 1000, "mm"],
                ["Ore particles per m³ bed N", pm["N_ore"], "1/m³"], ["Coke particles per m³ bed N_c", pm["N_coke"], "1/m³"],
                ["Hematite-equivalent flow F_mH", pm["FmH"], "kmol/h"], ["Initial fractional reduction fₛ₀", pm["fs0"], "–"],
                ["Gas T at tuyere level (Eq. 92)", pm["T_b"] - 273.15, "°C"],
                ["Grid (rings × rows)", f"{f['nr']} × {f['nz']}", "–"], ["Picard iterations", sh["iterations"], "–"],
                ["Ore share at axis / wall", f"{f['alpha'][0]:.2f} / {f['alpha'][-1]:.2f}", "vol. fraction"]]
    return {
        "kpis": [
            kpi("Top gas CO / CO₂", f"{top['CO']:.1f} / {top['CO2']:.1f}", "vol %"),
            kpi("Top gas H₂ / N₂", f"{top['H2']:.1f} / {top['N2']:.1f}", "vol %"),
            kpi("Gas CO at tuyere level", bosh["CO"], "vol %", 1),
            kpi("fₛ at tuyere level", sh["fs_bottom"] * 100, "%", 1, "Fractional reduction leaving the shaft"),
            kpi("Indirect reduction", (1 - mb["r_d"]) * 100, "% of FeO→Fe", 1),
            kpi("H₂ share of indirect reduction", I["R5"] / ind_O * 100 if ind_O > 0 else 0, "%", 1, "∫R5 / ∫(R1+R5)"),
            kpi("Solution loss carbon", I["R2"] * M["C"] * per_t, "kg/tHM", 0, "ΣR2·V over the 2-D cells"),
            kpi("Top gas ηCO axis / wall", f"{f['top_etaCO'][0]:.0f} / {f['top_etaCO'][-1]:.0f}", "%", None,
                "Radial gas utilisation at the stockline"),
            kpi("Rist slope μ", R, "mol/mol Fe", 2),
        ],
        "charts": [fs_field, eta_field, phase, gas, progress, rates, rist],
        "tables": [
            table("Composition at each zone (mid-height)",
                  ["Zone", "Ts (°C)", "fₛ (%)", "Fe₂O₃", "Fe₃O₄", "FeO", "Fe", "CO", "CO₂", "H₂", "N₂",
                   "ηCO (%)", "State"], zone_rows, 1,
                  "Iron phases in % of Fe; gas in vol % (wet)."),
            table("Integrated reaction rates (2-D model, Muchi kinetics)", ["Reaction", "Rate", "Unit", "Per tHM", "Per-tHM unit"],
                  react_rows, 2),
            table("Bed and grid parameters of the 2-D model", ["Quantity", "Value", "Unit"], bed_rows, 3),
            table("Validation: blast furnace (A) of Muchi (1967)",
                  ["Quantity", "Measured", "Muchi 1967 (1-D)", "Previous 1-D implementation", "This 2-D model"],
                  VALIDATION, 3, "2-D model run with the BF (A) inputs and a uniform radial burden (not reported in "
                                 "the paper). Muchi's own top-gas temperature comes from his overall heat balance "
                                 "(Table 6); the measured value is from Table 1."),
            table("Products", ["Stream", "Composition (wt % / vol %)"], product_rows),
            table("Raw-material chemistry (dry basis, wt %)",
                  ["Material", "Fe₂O₃", "FeO", "SiO₂", "Al₂O₃", "CaO", "MgO", "Other", "Moisture"], charge_rows),
        ],
        "warnings": [],
    }


SECTION = Section("composition", "Chemical Composition",
                  "Reduction and gas-utilisation fields, iron phases, gas composition and reaction rates (2-D model, Muchi kinetics).",
                  compute, report, INPUTS, icon="flask")
