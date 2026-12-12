"""Axial gas/solid temperature and pressure distribution — Muchi (1967) model.

The profiles come from the one-dimensional kinetic model of the furnace above
the tuyeres (core/muchi.py, solved in the mass-balance step):

    gas    (Eq. 66):  heat exchange with the burden (Ranz, Eq. 81), sensible heat
                      of the gas released by the reactions, wall loss (Eq. 83)
    solids (Eq. 67):  heat exchange, heats of reaction R1-R6 and moisture
                      evaporation, mass loss of the burden
    gas pressure (Eq. 74, Ergun) with an extra resistance in the cohesive zone.

Boundary conditions: gas at the tuyeres = raceway gas at the cross-section
mean temperature of Eq. 92; burden at the stockline from Eq. 89.

The 2-D field is the 1-D Muchi profile with isotherms shifted radially by the
gas-distribution index (an assumed shape; Muchi's model is one-dimensional).
"""

from ..core.schema import Field, Group, Section, kpi, table, chart

INPUTS = [
    Group("thermal_model", "Thermal Conditions (Muchi model)", [
        Field("t_charge", "Burden charging temperature", "°C", 25.0, 0, 100, 1),
        Field("t_soft", "Softening temperature (cohesive zone top)", "°C", 1200.0, 1000, 1350, 10),
        Field("t_melt", "Melting temperature (cohesive zone bottom)", "°C", 1380.0, 1250, 1550, 10,
              "Ore melting: above melt + 20 °C indirect reduction (R1) is replaced by direct reduction "
              "of molten wüstite (R3), as in Muchi's model (1400 °C)"),
        Field("eta_mix", "Tuyere-level gas mixing factor η", "–", 0.25, 0, 0.8, 0.01,
              "Muchi Eq. 92: mean gas T at tuyere level = (1−η)·RAFT + η·T(coke)"),
        Field("gamma_lambda", "Stockline burden heating factor γλ", "–", 1.0, 0, 1, 0.01,
              "Muchi Eq. 89: t₀ = T₀ − γλ (T₀ − t_charge). 1 = burden enters the bed at the charging "
              "temperature (bell-less top); 0.45 = preheating on a large bell, BF (A)"),
        Field("u_wall", "Wall heat-transfer coefficient (shaft)", "W/m²·K", 12.0, 0, 60, 0.5,
              "Overall gas → cooling-water coefficient, Muchi Eq. 83"),
        Field("p_top", "Top gas pressure", "bar g", 2.0, 0, 4, 0.05),
        Field("cz_mult", "Cohesive-zone flow resistance factor", "×", 3.0, 1, 15, 0.1,
              "Multiplies the Ergun pressure gradient between the softening and melting isotherms"),
        Field("center_index", "Central gas-flow index (2-D picture only)", "m", 3.0, -3, 8, 0.1,
              "Vertical rise of isotherms at the axis vs. the wall used to draw the 2-D field"),
    ], "Boundary conditions and thermal parameters of the Muchi shaft model.", True),
    Group("bed", "Packed Bed & Particles", [
        Field("eps_bed", "Bed voidage ε", "–", 0.40, 0.25, 0.6, 0.005, "Muchi BF (A): 0.384"),
        Field("d_sinter", "Sinter mean size", "mm", 20.0, 5, 50, 0.5),
        Field("d_pellet", "Pellet mean size", "mm", 12.0, 5, 25, 0.5),
        Field("d_lump", "Lump ore mean size", "mm", 18.0, 5, 40, 0.5),
        Field("d_coke", "Coke mean size", "mm", 50.0, 20, 90, 1),
        Field("d_limestone", "Limestone mean size", "mm", 30.0, 5, 60, 1),
        Field("rho_coke", "Coke apparent density", "kg/m³", 1000.0, 800, 1200, 10),
    ], "Particle numbers per m³ of bed follow from the burden volumes: N = 6(1−ε)·(V_i/V)/(π d_i³).", True),
]

# same colour map as the furnace drawing (assets/js/furnace.js), 0-2100 degC
FURNACE_COLORSCALE = [[t / 2100, c] for t, c in [
    (0, "rgb(11,11,38)"), (150, "rgb(42,11,87)"), (350, "rgb(92,18,110)"), (550, "rgb(138,34,106)"),
    (750, "rgb(183,55,89)"), (950, "rgb(221,81,56)"), (1150, "rgb(243,120,25)"), (1350, "rgb(252,165,10)"),
    (1650, "rgb(246,215,70)"), (2100, "rgb(252,255,164)")]]


def compute(inp, ctx):
    geo = ctx["geometry"]["geo"]
    sh = ctx["mass_balance"]["shaft"]
    rows = sh["rows"]
    profile = [(r["z"], r["Tg"], r["Ts"]) for r in rows]

    # thermal reserve zone: Tg - Ts < 50 K and 750 < Ts < 1100 degC
    trz = [p for p in profile if p[1] - p[2] < 50 and 750 < p[2] < 1100]
    trz_range = (min(p[0] for p in trz), max(p[0] for p in trz)) if trz else None
    trz_T = sum(p[2] for p in trz) / len(trz) if trz else None

    def z_at(T):
        for (za, _, ta), (zb, _, tb) in zip(profile, profile[1:]):
            if (ta - T) * (tb - T) <= 0 and ta != tb:
                return za + (T - ta) * (zb - za) / (tb - ta)
        return None

    return {"profile": profile, "T_top_pred": sh["T_top"], "Ts_tuyere": sh["t_bottom"],
            "trz_range": trz_range, "trz_T": trz_T,
            "z_soft": z_at(inp["t_soft"]), "z_melt": z_at(inp["t_melt"]), "z_tuyere": geo.z_tuyere,
            "P": [(r["z"], r["P"]) for r in rows]}


def _interp(profile, z, col):
    if z <= profile[0][0]:
        return profile[0][col]
    for a, b in zip(profile, profile[1:]):
        if a[0] <= z <= b[0]:
            f = (z - a[0]) / (b[0] - a[0]) if b[0] != a[0] else 0.0
            return a[col] + f * (b[col] - a[col])
    return profile[-1][col]


def temperature_field(inp, ctx, nr=41, nz=90):
    """2-D (r, z) solid temperature field for the vertical section, NaN outside the furnace."""
    geo = ctx["geometry"]["geo"]
    t = ctx["temperature"]
    prof = t["profile"]
    T_hm = inp["t_hm"]
    R = max(geo.rb, geo.rh, geo.rt)
    xs = [-R + 2 * R * i / (nr - 1) for i in range(nr)]
    zs = [geo.z_top * j / (nz - 1) for j in range(nz)]
    s = inp["center_index"]
    field = []
    for z in zs:
        row = []
        rz = geo.radius(z)
        for x in xs:
            if abs(x) > rz + 1e-9 or z > geo.z_stockline + 0.3:
                row.append(None)
                continue
            if z <= geo.z_tuyere:
                row.append(round(T_hm, 1))
                continue
            xi = abs(x) / rz
            shift = s * (1 - xi ** 2) - 0.25 * s     # centre hotter, wall slightly cooler
            ze = z - shift * min(1.0, (z - geo.z_tuyere) / 3.0)
            row.append(round(_interp(prof, max(min(ze, geo.z_stockline), geo.z_tuyere), 2), 1))
        field.append(row)
    return xs, zs, field


def report(inp, ctx):
    t = ctx["temperature"]
    sh = ctx["mass_balance"]["shaft"]
    geo = ctx["geometry"]["geo"]
    prof = t["profile"]
    zs = [round(p[0], 3) for p in prof]
    zone_shapes = [{"type": "rect", "xref": "paper", "x0": 0, "x1": 1, "y0": zn["z0"], "y1": zn["z1"],
                    "fillcolor": c, "opacity": 0.06, "line": {"width": 0}}
                   for zn, c in zip(geo.zones, ["#fff", "#000"] * 3)]
    annotations = [{"xref": "paper", "x": 1.0, "y": (zn["z0"] + zn["z1"]) / 2, "text": zn["name"],
                    "showarrow": False, "xanchor": "right", "font": {"size": 11, "color": "#999"}}
                   for zn in geo.zones]
    if t["trz_range"]:
        zone_shapes.append({"type": "rect", "xref": "paper", "x0": 0, "x1": 1, "y0": t["trz_range"][0],
                            "y1": t["trz_range"][1], "fillcolor": "#5fa8d3", "opacity": 0.15, "line": {"width": 0}})
        annotations.append({"xref": "paper", "x": 0.02, "y": sum(t["trz_range"]) / 2, "text": "Thermal reserve zone",
                            "showarrow": False, "xanchor": "left", "font": {"color": "#5fa8d3"}})
    hearth = [[0, inp["t_hm"]], [geo.z_tuyere, inp["t_hm"]]]
    axial = chart("axial", "Axial temperature profile (Muchi 1-D model)", [
        {"type": "scatter", "x": [round(p[1], 1) for p in prof], "y": zs, "name": "Gas T", "mode": "lines",
         "line": {"color": "#ff5a1f", "width": 3}},
        {"type": "scatter", "x": [round(p[2], 1) for p in prof], "y": zs, "name": "Solids t", "mode": "lines",
         "line": {"color": "#5fa8d3", "width": 3}},
        {"type": "scatter", "x": [h[1] for h in hearth], "y": [h[0] for h in hearth], "name": "Liquids (hearth)",
         "mode": "lines", "line": {"color": "#c9a227", "width": 3, "dash": "dot"}},
    ], {"height": 560, "xaxis": {"title": "Temperature (°C)"}, "yaxis": {"title": "Height above hearth floor (m)"},
        "shapes": zone_shapes, "annotations": annotations},
        note="Gas temperature at the tuyere level is the cross-section mean of Muchi Eq. 92, "
             "not the flame temperature.")

    P = t["P"]
    pressure = chart("pressure", "Gas pressure along the shaft (Ergun, Eq. 74)", [
        {"type": "scatter", "x": [round((p - 1.0) * 1.01325, 4) for _, p in P], "y": [round(z, 3) for z, _ in P],
         "mode": "lines", "name": "p (bar g)", "line": {"color": "#c9a227", "width": 3}},
    ], {"height": 420, "xaxis": {"title": "Pressure (bar g)"}, "yaxis": {"title": "Height (m)"},
        "shapes": zone_shapes, "showlegend": False})

    xs, zg, field = temperature_field(inp, ctx)
    contour = chart("field", "Temperature field in the vertical section (solids, °C)", [{
        "type": "contour", "x": [round(x, 2) for x in xs], "y": [round(z, 2) for z in zg], "z": field,
        "colorscale": FURNACE_COLORSCALE, "zmin": 0, "zmax": 2100, "connectgaps": False,
        "contours": {"start": 200, "end": 2200, "size": 200, "showlabels": True,
                     "labelfont": {"size": 10, "color": "white"}},
        "colorbar": {"title": "°C"}, "line": {"width": 0.5, "color": "rgba(255,255,255,0.35)"},
    }, {
        "type": "contour", "x": [round(x, 2) for x in xs], "y": [round(z, 2) for z in zg], "z": field,
        "showscale": False, "contours": {"coloring": "none", "start": inp["t_soft"], "end": inp["t_melt"],
                                         "size": inp["t_melt"] - inp["t_soft"]},
        "line": {"width": 3, "color": "#7CFC9A", "dash": "dash"}, "name": "Cohesive zone", "hoverinfo": "skip",
    }], {"height": 620, "xaxis": {"title": "Radius (m)", "scaleanchor": "y"}, "yaxis": {"title": "Height (m)"}},
        note="Axial values from the 1-D Muchi solution; the radial shape of the isotherms is an assumption "
             "(central gas-flow index). Dashed green lines bound the cohesive zone.")

    rows = []
    for zn in geo.zones:
        zm = 0.5 * (zn["z0"] + zn["z1"])
        if zn["name"] == "Hearth":
            rows.append([zn["name"], zm, inp["t_hm"], inp["t_hm"], "Liquid iron & slag, deadman coke"])
            continue
        zm = min(max(zm, geo.z_tuyere), geo.z_stockline)
        Tg, Ts = _interp(prof, zm, 1), _interp(prof, zm, 2)
        rows.append([zn["name"], zm, Tg, Ts, _state(Ts, inp)])
    rows.insert(1, ["Raceway / tuyeres", geo.z_tuyere, ctx["energy_balance"]["T_raft"], prof[0][2],
                    "Combustion zone (flame T = RAFT)"])
    bar = lambda atm: (atm - 1.0) * 1.01325
    warnings = []
    if sh["fs_bottom"] < 0.85:
        warnings.append(f"Only {sh['fs_bottom'] * 100:.0f} % of the iron oxide is reduced at the tuyere level; the rest "
                        "is reduced directly in the hearth (coke consumption rises). Check the kinetic "
                        "parameters or the burden sizes.")
    return {
        "kpis": [
            kpi("Predicted top gas T", t["T_top_pred"], "°C", 0, "Muchi model (used in the energy balance)",
                "ok" if 80 <= t["T_top_pred"] <= 250 else "warn"),
            kpi("Burden T at stockline", sh["t_top"], "°C", 0, "Muchi Eq. 89"),
            kpi("Thermal reserve zone T", t["trz_T"] or 0.0, "°C", 0, "Typical 850-1000 °C"),
            kpi("TRZ height range", f"{t['trz_range'][0]:.1f}–{t['trz_range'][1]:.1f}" if t["trz_range"] else "n/a", "m"),
            kpi("Cohesive zone (axis-avg.)",
                f"{t['z_melt']:.1f}–{t['z_soft']:.1f}" if t["z_soft"] and t["z_melt"] else "n/a", "m"),
            kpi("Gas T at tuyere level", sh["T_bottom"], "°C", 0, "Cross-section mean (Eq. 92)"),
            kpi("Solids T at tuyere level", sh["t_bottom"], "°C", 0),
            kpi("Blast pressure (calc.)", bar(sh["P_bottom"]), "bar g", 2,
                f"Shaft Δp {bar(sh['P_bottom']) - bar(sh['P_top']):.2f} bar"),
        ],
        "charts": [axial, pressure, contour],
        "tables": [table("Temperature by zone (mid-height)", ["Zone", "z (m)", "Gas T (°C)", "Solid T (°C)", "State"],
                         rows, 1)],
        "warnings": warnings,
    }


def _state(Ts, inp):
    if Ts < 200:
        return "Drying / preheating"
    if Ts < 900:
        return "Granular — indirect reduction"
    if Ts < inp["t_soft"]:
        return "Thermal reserve / solution loss"
    if Ts < inp["t_melt"]:
        return "Cohesive (softening–melting)"
    return "Dripping zone (active coke)"


SECTION = Section("temperature", "Temperature Distribution",
                  "Axial gas & solid temperatures and gas pressure from the Muchi (1967) kinetic shaft model.",
                  compute, report, INPUTS, icon="thermo")
