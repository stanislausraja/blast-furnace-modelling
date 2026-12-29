"""Decarbonisation: CO₂ per tonne of hot metal and tuyere injection of H₂ or
natural gas.

CO₂ is counted the usual way for a blast furnace: all carbon that leaves in
the top gas (CO + CO₂) ends up as CO₂ once the gas is burnt in the stoves or
the power plant.  Carbon dissolved in the hot metal leaves with it (it is
oxidised later in the converter) and the dust carbon is recycled, so neither
is counted here.

    CO₂ = (n_CO + n_CO₂)_top · 44.01 / m_HM

When H₂ or natural gas is injected, the whole model is run a second time with
the same inputs and no injection (reference), so the change in coke rate,
RAFT, top gas and CO₂ comes from the 2-D model itself.
"""

from ..core.constants import M, NM3_PER_KMOL
from ..core.schema import Section, kpi, table, chart, in_range

M_CO2 = 44.01
RHO_H2 = 0.08988       # kg/Nm³


def _carbon(mb):
    """Carbon flows, kg C per tonne of hot metal."""
    per_t = 1000.0 / mb["hm"]
    g = mb["gas"]
    c_in = {
        "Coke": mb["coke"]["C"] * per_t,
        "PCI coal": mb["pci"]["C"] * per_t,
        "Natural gas": mb.get("n_ch4_inj", 0.0) * M["C"] * per_t,
        "Limestone": mb["n_caco3"] * M["C"] * per_t,
    }
    c_top = (g["CO"] + g["CO2"]) * M["C"] * per_t
    c_hm = mb["hm_el"]["C"] * per_t
    c_dust = mb["dust_comp"].get("C", 0.0) * per_t
    tot = sum(c_in.values())
    co2_src = {k: (v / tot * c_top * M_CO2 / M["C"] if tot else 0.0) for k, v in c_in.items()}
    return {"c_in": c_in, "c_top": c_top, "c_hm": c_hm, "c_dust": c_dust,
            "co2": c_top * M_CO2 / M["C"], "co2_src": co2_src}


def _summary(inp, mb, e_bal):
    per_t = 1000.0 / mb["hm"]
    c = _carbon(mb)
    bosh = mb["bosh_gas"]
    g = mb["gas"]
    return {
        "coke": mb["coke"]["dry"] * per_t, "pci": mb["pci"]["dry"] * per_t,
        "h2_inj": inp.get("v_h2_inj", 0.0) / (mb["hm"] / 1000), "ng_inj": inp.get("v_ng_inj", 0.0) / (mb["hm"] / 1000),
        "raft": mb["T_raft"], "t_top": mb["shaft"]["T_top"] - 273.15 if mb["shaft"]["T_top"] > 200 else mb["shaft"]["T_top"],
        "eta_co": g["CO2"] / (g["CO"] + g["CO2"]) * 100,
        "eta_h2": mb["n_H2O_red"] / mb["H2_total"] * 100 if mb["H2_total"] else 0.0,
        "h2_share": bosh["H2"] / (bosh["H2"] + bosh["CO"]) * 100,
        "r_d": mb["r_d"], "co2": c["co2"], "carbon": c,
        "q_loss": e_bal["Q_loss"] / 1e6 * per_t if e_bal else None,
    }


def compute(inp, ctx):
    from . import mass_balance, energy_balance
    from ..core import shaft
    mb = ctx["mass_balance"]
    cur = _summary(inp, mb, ctx.get("energy_balance"))
    ref = None
    if inp.get("v_h2_inj", 0.0) > 0 or inp.get("v_ng_inj", 0.0) > 0:
        snap = dict(shaft._CACHE)
        try:
            inp_ref = dict(inp, v_h2_inj=0.0, v_ng_inj=0.0)
            mb_ref = mass_balance.compute(inp_ref, {"geometry": ctx["geometry"]})
            e_ref = energy_balance.compute(inp_ref, {"mass_balance": mb_ref})
            ref = _summary(inp_ref, mb_ref, e_ref)
        finally:
            shaft._CACHE.clear()
            shaft._CACHE.update(snap)
    return {"cur": cur, "ref": ref}


def report(inp, ctx):
    d = ctx["decarbonisation"]
    cur, ref = d["cur"], d["ref"]
    c = cur["carbon"]
    warnings = []
    if cur["raft"] < 2000:
        warnings.append(f"RAFT {cur['raft']:.0f} °C is below about 2,000 °C: cold injectants cool the raceway. Raise the "
                        "oxygen enrichment or the hot-blast temperature to keep the raceway hot.")
    kpis = [
        kpi("CO₂ from the blast furnace", cur["co2"], "kg CO₂/tHM", 0, "All top-gas carbon burnt to CO₂"),
        kpi("Carbon in the top gas", c["c_top"], "kg C/tHM", 0),
        kpi("Carbon in hot metal", c["c_hm"], "kg C/tHM", 0, "Leaves with the iron (oxidised later in the converter)"),
        kpi("H₂ share of reducing gas", cur["h2_share"], "% of CO + H₂", 1, "Bosh gas at tuyere level"),
        kpi("H₂ injection", cur["h2_inj"], "Nm³/tHM", 0),
        kpi("Natural gas injection", cur["ng_inj"], "Nm³/tHM", 0),
    ]
    if ref:
        d_co2 = cur["co2"] - ref["co2"]
        kpis += [
            kpi("CO₂ change vs no injection", d_co2, "kg CO₂/tHM", 0, f"{d_co2 / ref['co2'] * 100:+.1f} %",
                "ok" if d_co2 < 0 else "warn"),
            kpi("Coke change vs no injection", cur["coke"] - ref["coke"], "kg/tHM", 1,
                f"{ref['coke']:.0f} → {cur['coke']:.0f} kg/tHM"),
            kpi("RAFT change", cur["raft"] - ref["raft"], "K", 0, f"{ref['raft']:.0f} → {cur['raft']:.0f} °C"),
        ]
        e = ctx.get("economics")
        if e:
            per_t_h2 = cur["h2_inj"] * RHO_H2 * inp["p_h2"]
            per_t_ng = cur["ng_inj"] / 1000 * inp["p_ng"]
            d_coke_cost = (cur["coke"] - ref["coke"]) / 1000 / (1 - inp["coke_h2o"] / 100) * inp["p_coke"]
            d_cost = per_t_h2 + per_t_ng + d_coke_cost
            kpis.append(kpi("Fuel cost change", d_cost, "USD/tHM", 1,
                            f"Injectant +{per_t_h2 + per_t_ng:.1f}, coke {d_coke_cost:+.1f}"))
            if d_co2 < -1:
                kpis.append(kpi("Cost of CO₂ avoided", d_cost / (-d_co2 / 1000), "USD/t CO₂", 0,
                                "Fuel cost change ÷ CO₂ saved (before any carbon price)"))
    else:
        kpis.append(kpi("Reference comparison", "set an injection", "", None,
                        "Enter H₂ or natural gas injection (Blast & Tuyere Injection) to compare with no injection"))

    src_names = list(c["co2_src"])
    colors = {"Coke": "#6b7280", "PCI coal": "#8d6e63", "Natural gas": "#5fa8d3", "Limestone": "#c9a227"}
    cats = (["No injection (reference)"] if ref else []) + ["This scenario"]
    data = []
    for n in src_names:
        ys = ([round(ref["carbon"]["co2_src"][n], 1)] if ref else []) + [round(c["co2_src"][n], 1)]
        if max(ys) > 0.05:
            data.append({"type": "bar", "x": cats, "y": ys, "name": n, "marker": {"color": colors.get(n, "#999")}})
    bars = chart("co2_sources", "CO₂ per tonne of hot metal by carbon source", data,
                 {"barmode": "stack", "yaxis": {"title": "kg CO₂ / tHM"}, "legend": {"orientation": "h", "y": -0.2}},
                 "The top-gas carbon is shared out over the carbon sources in proportion to the carbon they bring.")
    charts = [bars]
    rows = []
    if ref:
        labels = [("Coke rate (dry)", "coke", "kg/tHM", 1), ("PCI rate (dry)", "pci", "kg/tHM", 1),
                  ("H₂ injection", "h2_inj", "Nm³/tHM", 0), ("Natural gas injection", "ng_inj", "Nm³/tHM", 0),
                  ("RAFT", "raft", "°C", 0), ("Gas utilisation ηCO", "eta_co", "%", 1),
                  ("Gas utilisation ηH₂", "eta_h2", "%", 1), ("H₂ share of reducing gas", "h2_share", "%", 1),
                  ("Direct reduction r_d", "r_d", "–", 3), ("Heat losses (closing term)", "q_loss", "GJ/tHM", 2),
                  ("CO₂ from the blast furnace", "co2", "kg/tHM", 0)]
        rows = [[lbl, ref[k], cur[k], cur[k] - ref[k], u] for lbl, k, u, _ in labels]
        cmp_keys = ["coke", "raft", "eta_co", "co2"]
        cmp_lbl = ["Coke (kg/tHM)", "RAFT (°C)", "ηCO (%)", "CO₂ (kg/tHM)"]
        charts.append(chart("decarb_compare", "This scenario relative to no injection", [
            {"type": "bar", "x": cmp_lbl, "y": [round((cur[k] - ref[k]) / ref[k] * 100, 2) for k in cmp_keys],
             "marker": {"color": ["#f08a24" if cur[k] < ref[k] else "#5fa8d3" for k in cmp_keys]},
             "text": [f"{cur[k] - ref[k]:+.0f}" if abs(cur[k] - ref[k]) >= 1 else f"{cur[k] - ref[k]:+.1f}" for k in cmp_keys],
             "textposition": "outside", "name": "Change"}],
            {"yaxis": {"title": "Change vs no injection (%)"}, "showlegend": False},
            "Labels show the absolute change. With the blast held constant the carbon burnt at the tuyeres stays the "
            "same, so injected H₂ saves coke only through more indirect reduction (less solution loss and direct "
            "reduction); natural gas also replaces tuyere carbon. A real furnace would trim the blast or the coke "
            "to hold its thermal state."))
    tables = [table("Carbon balance", ["Item", "kg C/tHM"],
                    [[f"In: {k}", v] for k, v in c["c_in"].items()] +
                    [["Out: top gas (→ CO₂)", c["c_top"]], ["Out: hot metal", c["c_hm"]], ["Out: dust", c["c_dust"]]], 1)]
    if rows:
        tables.insert(0, table("No injection vs this scenario", ["Quantity", "No injection", "This scenario", "Change", "Unit"],
                               rows, 2))
    return {"kpis": kpis, "charts": charts, "tables": tables, "warnings": warnings}


SECTION = Section("decarbonisation", "Decarbonisation",
                  "CO₂ per tonne of hot metal and the effect of injecting hydrogen or natural gas through the tuyeres, "
                  "computed with the 2-D model against a no-injection reference.", compute, report, [], "leaf")
