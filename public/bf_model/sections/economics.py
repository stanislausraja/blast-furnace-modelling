"""Productivity forecast and economics.

Two ways to know how much hot metal the furnace makes:

  * model    the iron balance of the mass-balance section (what the given charge produces)
  * capacity a benchmark productivity times the working volume of the geometry section

        Q_HM (t/d) = productivity (t/m³·d) × V_working (m³)

The economics use the consumption per tonne of hot metal from the mass balance
(ore, coke, PCI, oxygen, blast, flux, slag, top gas) and the prices entered here:

        margin per tHM = HM price + credits − Σ price_i × consumption_i − fixed cost
        profit per year = margin × Q_HM × operating days

All prices are user inputs; the defaults are indicative only.
"""

from ..core.constants import NM3_PER_KMOL
from ..core.schema import Field, Group, Section, chart, in_range, kpi, table

LHV_CO = 12.63    # MJ/Nm³, lower heating value
LHV_H2 = 10.78    # MJ/Nm³

INPUTS = [
    Group("production", "Productivity Forecast", [
        Field("prod_target", "Benchmark productivity", "t/m³·d", 2.4, 1.0, 3.5, 0.05,
              "Hot metal per m³ of working volume per day. Modern large furnaces: 2.0–2.6."),
        Field("days_op", "Operating days per year", "d/yr", 350.0, 200, 366, 1,
              "Calendar days minus planned stops (relines, maintenance)."),
        Field("econ_basis", "Production basis for profit (0 = model, 1 = benchmark)", "", 0.0, 0, 1, 1,
              "0: output from the mass balance (this charge). 1: benchmark productivity × working volume."),
    ], "Forecast hot-metal output from the furnace geometry."),
    Group("prices", "Prices and Costs", [
        Field("p_hm", "Hot metal (pig iron) price", "USD/t", 420.0, 0, 2000, 5),
        Field("p_sinter", "Sinter cost", "USD/t", 105.0, 0, 1000, 1),
        Field("p_pellet", "Pellet price", "USD/t", 140.0, 0, 1000, 1),
        Field("p_lump", "Lump ore price", "USD/t", 110.0, 0, 1000, 1),
        Field("p_coke", "Coke price", "USD/t", 320.0, 0, 2000, 5),
        Field("p_pci", "PCI coal price", "USD/t", 140.0, 0, 1000, 1),
        Field("p_lime", "Limestone price", "USD/t", 35.0, 0, 500, 1),
        Field("p_o2", "Oxygen price", "USD/1000 Nm³", 70.0, 0, 500, 1),
        Field("p_blast", "Blast cost (blower + stoves)", "USD/1000 Nm³", 12.0, 0, 200, 1,
              "Electricity of the blower and fuel of the hot stoves per 1000 Nm³ of cold air."),
        Field("c_fixed", "Fixed and other costs", "USD/tHM", 45.0, 0, 500, 1,
              "Labour, maintenance, refractory, depreciation."),
        Field("p_h2", "Hydrogen price (tuyere injection)", "USD/kg", 4.0, 0, 20, 0.1,
              "Grey ≈ 1–2, blue ≈ 2–3, green ≈ 4–7 USD/kg (indicative)."),
        Field("p_ng", "Natural gas price (tuyere injection)", "USD/1000 Nm³", 300.0, 0, 2000, 5,
              "≈ 8 USD/MMBtu."),
        Field("p_co2", "Carbon price", "USD/t CO₂", 0.0, 0, 300, 1,
              "0 = no carbon cost. Applied to the CO₂ from the top-gas carbon (see Decarbonisation)."),
        Field("p_slag", "Slag credit", "USD/t slag", 8.0, 0, 100, 1, "Granulated slag sold to cement plants."),
        Field("p_topgas", "Top gas value", "USD/GJ", 3.0, 0, 30, 0.1),
        Field("topgas_export", "Top gas exported (not burnt in the stoves)", "%", 50.0, 0, 100, 1),
        Field("fx_idr", "Exchange rate", "IDR/USD", 16000.0, 1000, 30000, 100),
    ], "Indicative defaults; enter your own prices."),
]


def _econ(inp, ctx):
    mb = ctx["mass_balance"]
    V = ctx["geometry"]["V_working"]
    hm_tph = mb["hm"] / 1000
    q_model = hm_tph * 24                                    # t/d
    q_cap = inp["prod_target"] * V
    q = q_cap if inp["econ_basis"] >= 0.5 else q_model
    per_t = 1000.0 / mb["hm"]                                # (kg/h) -> kg/tHM

    ores = {n: w for n, w, *_ in mb["charge_detail"]}
    gas = mb["gas"]
    gj_topgas = (gas["CO"] * LHV_CO + gas["H2"] * LHV_H2) * NM3_PER_KMOL / 1000   # GJ/h
    cons = [  # (item, consumption per tHM, unit, price, price unit, group)
        ("Sinter", ores.get("Sinter", 0) * per_t / 1000, "t", inp["p_sinter"], "USD/t", "Raw materials"),
        ("Pellet", ores.get("Pellet", 0) * per_t / 1000, "t", inp["p_pellet"], "USD/t", "Raw materials"),
        ("Lump ore", ores.get("Lump ore", 0) * per_t / 1000, "t", inp["p_lump"], "USD/t", "Raw materials"),
        ("Limestone", mb["lime"] * per_t / 1000, "t", inp["p_lime"], "USD/t", "Raw materials"),
        ("Coke", mb["coke"]["wet"] * per_t / 1000, "t", inp["p_coke"], "USD/t", "Fuels and gases"),
        ("PCI", mb["pci"]["wet"] * per_t / 1000, "t", inp["p_pci"], "USD/t", "Fuels and gases"),
        ("Oxygen", inp["v_o2"] / hm_tph / 1000, "1000 Nm³", inp["p_o2"], "USD/1000 Nm³", "Fuels and gases"),
        ("Blast air", inp["v_air"] / hm_tph / 1000, "1000 Nm³", inp["p_blast"], "USD/1000 Nm³", "Fuels and gases"),
        ("Hydrogen injection", inp.get("v_h2_inj", 0.0) * 0.08988 / hm_tph, "kg", inp["p_h2"], "USD/kg",
         "Fuels and gases"),
        ("Natural gas injection", inp.get("v_ng_inj", 0.0) / hm_tph / 1000, "1000 Nm³", inp["p_ng"], "USD/1000 Nm³",
         "Fuels and gases"),
        ("CO₂ (carbon price)", (gas["CO"] + gas["CO2"]) * 44.01 / mb["hm"], "t CO₂", inp["p_co2"], "USD/t CO₂",
         "Carbon"),
        ("Fixed and other", 1.0, "tHM", inp["c_fixed"], "USD/tHM", "Fixed"),
    ]
    costs = [(n, c * p) for n, c, _, p, _, _ in cons]
    credits = [("Slag credit", mb["m_slag"] * per_t / 1000 * inp["p_slag"]),
               ("Top gas credit", gj_topgas / hm_tph * inp["topgas_export"] / 100 * inp["p_topgas"])]
    cost_t = sum(v for _, v in costs)
    credit_t = sum(v for _, v in credits)
    margin_t = inp["p_hm"] + credit_t - cost_t
    return {
        "V": V, "q_model": q_model, "q_cap": q_cap, "q": q, "prod_model": q_model / V, "cons": cons,
        "costs": costs, "credits": credits, "cost_t": cost_t, "credit_t": credit_t, "margin_t": margin_t,
        "breakeven": cost_t - credit_t, "profit_d": margin_t * q, "profit_y": margin_t * q * inp["days_op"],
        "gj_topgas_t": gj_topgas / hm_tph,
    }


def compute(inp, ctx):
    return _econ(inp, ctx)


def report(inp, ctx):
    e = ctx["economics"]
    fx = inp["fx_idr"]
    days = inp["days_op"]
    basis = "benchmark capacity" if inp["econ_basis"] >= 0.5 else "mass-balance output"
    util = e["q_model"] / e["q_cap"] * 100 if e["q_cap"] else 0.0
    profit_idr_y = e["profit_y"] * fx
    idr_txt = (f"Rp {profit_idr_y / 1e12:,.2f} triliun/yr" if abs(profit_idr_y) >= 1e12
               else f"Rp {profit_idr_y / 1e9:,.1f} miliar/yr")

    kpis = [
        kpi("Working volume", e["V"], "m³", 0, "From Furnace Geometry"),
        kpi("Benchmark capacity", e["q_cap"], "tHM/d", 0, f"{inp['prod_target']:.2f} t/m³·d × {e['V']:,.0f} m³"),
        kpi("Model output", e["q_model"], "tHM/d", 0, f"Mass balance · {e['prod_model']:.2f} t/m³·d"),
        kpi("Capacity utilisation", util, "%", 1, "Model ÷ benchmark", in_range(util, 85, 110)),
        kpi("Annual hot metal", e["q"] * days / 1e6, "Mt/yr", 2, f"{basis}, {days:.0f} d/yr"),
        kpi("Cost per tonne", e["cost_t"], "USD/tHM", 1, f"Credits −{e['credit_t']:.1f} USD/tHM"),
        kpi("Margin per tonne", e["margin_t"], "USD/tHM", 1, f"HM price {inp['p_hm']:.0f} USD/t",
            "ok" if e["margin_t"] > 0 else "bad"),
        kpi("Break-even HM price", e["breakeven"], "USD/t", 1, "Cost − credits"),
        kpi("Profit per day", e["profit_d"] / 1e3, "kUSD/d", 1, f"Rp {e['profit_d'] * fx / 1e9:,.2f} miliar/d",
            "ok" if e["profit_d"] > 0 else "bad"),
        kpi("Annual profit", e["profit_y"] / 1e6, "MUSD/yr", 1, idr_txt, "ok" if e["profit_y"] > 0 else "bad"),
    ]

    # ---------------------------------------------------------- equation card (USD/tHM)
    groups = {}
    for (n, c, u, p, pu, g), (_, v) in zip(e["cons"], e["costs"]):
        groups.setdefault(g, []).append([n, v])
    equations = [{
        "title": "Production and profit", "unit": "USD/tHM",
        "terms": [{"name": "Revenue", "items": [["Hot metal sales", inp["p_hm"]]] + [[n, v] for n, v in e["credits"]]}]
        + [{"name": g, "items": items, "side": "out"} for g, items in groups.items()]
        + [{"name": "Margin", "items": [["Profit per tonne", e["margin_t"]]], "side": "out"}],
        "lhs_total": inp["p_hm"] + e["credit_t"], "rhs_total": e["cost_t"] + e["margin_t"],
    }]

    # ---------------------------------------------------------- money-flow Sankey (USD/tHM)
    # left: what one tonne costs (+ the margin that is left); right: the income opportunities
    left = [(n, v) for n, v in e["costs"] if v > 1e-3]
    right = [("Hot metal sales", inp["p_hm"])] + [(n, v) for n, v in e["credits"] if v > 1e-3]
    if e["margin_t"] >= 0:
        left.append(("Profit (margin)", e["margin_t"]))
    else:
        right.append(("Loss (cost not covered)", -e["margin_t"]))
    labels = [n for n, _ in left] + ["ONE TONNE HOT METAL"] + [n for n, _ in right]
    hub = len(left)
    money = chart("econ_flow", "Money flow per tonne hot metal (USD/tHM): costs → revenue", [{
        "type": "sankey", "arrangement": "snap",
        "node": {"label": labels, "pad": 14, "thickness": 18,
                 "color": ["#2e9e5b" if n.startswith("Profit") else "#8fb3d9" for n, _ in left] + ["#555555"]
                 + ["#c0392b" if n.startswith("Loss") else "#c9a227" for n, _ in right]},
        "link": {"source": list(range(hub)) + [hub] * len(right),
                 "target": [hub] * len(left) + list(range(hub + 1, hub + 1 + len(right))),
                 "value": [round(v, 2) for _, v in left] + [round(v, 2) for _, v in right],
                 "color": ["rgba(46,158,91,0.40)" if n.startswith("Profit") else "rgba(95,168,211,0.28)"
                           for n, _ in left] + ["rgba(201,162,39,0.30)"] * len(right)},
        "valueformat": ".1f", "valuesuffix": " USD/tHM",
    }], {"height": 480},
        note="Left: cost items per tonne (from the mass-balance consumptions) plus the margin left over. "
             "Right: income opportunities per tonne (hot-metal sales, slag and top-gas credits).")

    # ---------------------------------------------------------- sensitivity to HM price
    lo, hi = max(0.0, min(e["breakeven"], inp["p_hm"]) * 0.7), max(e["breakeven"], inp["p_hm"]) * 1.3
    prices = [lo + (hi - lo) * i / 40 for i in range(41)]
    vol_y = e["q"] * days
    price_chart = chart("econ_price", "Annual profit versus hot-metal price", [
        {"type": "scatter", "x": [round(p, 1) for p in prices],
         "y": [round((p + e["credit_t"] - e["cost_t"]) * vol_y / 1e6, 2) for p in prices],
         "mode": "lines", "name": "Annual profit", "line": {"color": "#f08a24", "width": 3}},
        {"type": "scatter", "x": [round(inp["p_hm"], 1)], "y": [round(e["profit_y"] / 1e6, 2)],
         "mode": "markers+text", "text": ["  current price"], "textposition": "middle right",
         "name": "Current", "marker": {"size": 11, "color": "#5fa8d3"}},
        {"type": "scatter", "x": [round(e["breakeven"], 1)], "y": [0], "mode": "markers+text",
         "text": [f"  break-even {e['breakeven']:.0f}"], "textposition": "bottom right", "name": "Break-even",
         "marker": {"size": 11, "symbol": "x", "color": "#c0392b"}},
    ], {"height": 400, "xaxis": {"title": "Hot metal price (USD/t)"}, "yaxis": {"title": "Profit (MUSD/yr)"},
        "shapes": [{"type": "line", "xref": "paper", "x0": 0, "x1": 1, "y0": 0, "y1": 0,
                    "line": {"color": "#777", "width": 1}}]})

    # ---------------------------------------------------------- sensitivity to productivity
    prods = [1.6 + 0.05 * i for i in range(29)]                 # 1.6 ... 3.0 t/m³·d
    prod_chart = chart("econ_prod", "Hot-metal output versus productivity (this geometry)", [
        {"type": "scatter", "x": [round(p, 2) for p in prods], "y": [round(p * e["V"]) for p in prods],
         "customdata": [round(e["margin_t"] * p * e["V"] * days / 1e6, 1) for p in prods],
         "hovertemplate": "%{x:.2f} t/m³·d<br>%{y:,.0f} tHM/d<br>profit %{customdata} MUSD/yr<extra></extra>",
         "mode": "lines", "name": "Output = productivity × V_working", "line": {"color": "#5fa8d3", "width": 3}},
        {"type": "scatter", "x": [round(e["prod_model"], 3), round(inp["prod_target"], 3)],
         "y": [round(e["q_model"]), round(e["q_cap"])], "mode": "markers+text",
         "text": [f"  model {e['q_model']:,.0f} t/d · {e['margin_t'] * e['q_model'] * days / 1e6:,.0f} MUSD/yr",
                  f"  benchmark {e['q_cap']:,.0f} t/d · {e['margin_t'] * e['q_cap'] * days / 1e6:,.0f} MUSD/yr"],
         "textposition": ["bottom right", "top left"], "name": "Operating points",
         "marker": {"size": 11, "color": ["#c9a227", "#2e9e5b"]}},
    ], {"height": 400, "xaxis": {"title": "Productivity (t/m³·d)"}, "yaxis": {"title": "Hot metal (tHM/d)"}},
        note=f"Working volume {e['V']:,.0f} m³. Profit at each point (hover) assumes the consumption per tonne "
             "stays as in the mass balance.")

    cost_rows = [[n, c, u, p, pu, v, v * e["q"], v / e["cost_t"] * 100]
                 for (n, c, u, p, pu, _), (_, v) in zip(e["cons"], e["costs"])]
    cost_rows += [["Total cost", "", "", "", "", e["cost_t"], e["cost_t"] * e["q"], 100.0]]
    cost_rows += [[n, "", "", "", "", -v, -v * e["q"], ""] for n, v in e["credits"]]
    cost_rows += [["Hot metal price", "", "", inp["p_hm"], "USD/t", "", "", ""],
                  ["Margin", "", "", "", "", e["margin_t"], e["margin_t"] * e["q"], ""]]
    prod_rows = [
        ["Working volume (m³)", e["V"]],
        ["Benchmark productivity (t/m³·d)", inp["prod_target"]],
        ["Benchmark capacity (tHM/d)", e["q_cap"]],
        ["Model productivity (t/m³·d)", e["prod_model"]],
        ["Model output (tHM/d)", e["q_model"]],
        ["Capacity utilisation (%)", util],
        ["Operating days (d/yr)", days],
        [f"Annual hot metal, {basis} (t/yr)", e["q"] * days],
        ["Top gas energy (GJ/tHM)", e["gj_topgas_t"]],
    ]
    return {
        "kpis": kpis, "equations": equations, "charts": [money, price_chart, prod_chart],
        "tables": [
            table("Productivity forecast", ["Item", "Value"], prod_rows),
            table("Cost of hot metal", ["Item", "Consumption /tHM", "Unit", "Price", "Price unit",
                                        "USD/tHM", "USD/day", "% of cost"], cost_rows,
                  note="USD/day uses the production basis chosen in the inputs."),
        ],
        "warnings": ([] if e["margin_t"] > 0 else
                     [f"The hot-metal price is below the break-even price ({e['breakeven']:.0f} USD/t): "
                      "the furnace runs at a loss with these prices."]),
    }


SECTION = Section("economics", "Productivity & Economics",
                  "Hot-metal output forecast from the working volume, cost per tonne and profit.",
                  compute, report, INPUTS, icon="coins")
