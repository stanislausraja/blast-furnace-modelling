"""Gas / solid temperature and pressure fields — 2-D (r, z) shaft model.

The fields come from the two-dimensional model of the furnace above the
tuyeres (core/model2d.py, solved in the mass-balance step):

    gas flow       vectorial Ergun equation with the local bed (ore/coke share,
                   particle size, cohesive-zone resistance)
    gas energy     convection along the computed flow, gas-solid heat exchange
                   (Ranz), radial dispersion, wall loss
    solid energy   descent along stream tubes, heats of reaction (Muchi kinetics)
    cohesive zone  between the softening and melting isotherms of the computed
                   solid temperature — its inverted-V shape is a result

Boundary conditions: raceway gas enters from a ring at the tuyere level at the
mean temperature of Muchi Eq. 92; burden enters at the stockline (Eq. 89).
"""

import math
import numpy as np

from ..core.fields2d import FURNACE_COLORSCALE as _FCS, cohesive_geometry, contour_chart, flow_arrows, isotherm_lines
from ..core.schema import Field, Group, Section, kpi, table, chart, in_range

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
    ], "Boundary conditions and thermal parameters of the 2-D shaft model.", True),
    Group("flow2d", "Burden Distribution & Gas Flow (2-D)", [
        Field("center_coke", "Central coke index", "–", 0.30, 0, 0.9, 0.01,
              "Reduction of the ore/coke ratio at the furnace axis (0 = uniform burden; 0.3 = moderate central "
              "coke charging). Less ore in the centre lowers the bed resistance there and draws gas to the axis."),
        Field("wall_ore", "Ore enrichment at the wall", "–", 0.10, -0.5, 0.8, 0.01,
              "Extra ore share in the outer ring (positive = peripheral ore, suppresses wall gas flow)"),
        Field("descent_wall", "Burden descent: wall/axis excess", "–", 0.30, 0, 1.5, 0.05,
              "Descent velocity ∝ 1 + value·(r/R)²: burden moves faster above the raceways"),
        Field("race_mode", "Raceway depth from blast conditions (1) or manual (0)", "–", 1.0, 0, 1, 1,
              "1 = raceway depth from the Tamura et al. (1987) correlation (tuyeres, blast velocity, coke); "
              "0 = use the manual raceway depth below"),
        Field("n_tuyeres", "Number of tuyeres", "–", 30.0, 8, 50, 1),
        Field("d_tuyere", "Tuyere nose diameter", "mm", 132.5, 80, 200, 0.5),
        Field("l_race", "Raceway depth (manual)", "m", 1.4, 0.5, 3.0, 0.05,
              "Used when the mode above is 0. Gas enters the shaft from a ring this far inside the wall"),
        Field("pe_r", "Radial Péclet number", "–", 10.0, 4, 30, 0.5,
              "Radial dispersion of heat and gas species in the packed bed: k_er = c_p·G·d_p/Pe_r"),
    ], "Radial burden and gas distribution of the 2-D (r, z) model.", True),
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

FURNACE_COLORSCALE = _FCS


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

    f = sh["field"]
    cz = cohesive_geometry(f, inp["t_soft"], inp["t_melt"])
    soft = [c[0] for c in cz if c[0] is not None]
    melt = [c[1] for c in cz if c[1] is not None]
    t = np.asarray(f["t"])
    return {"profile": profile, "T_top_pred": sh["T_top"], "Ts_tuyere": sh["t_bottom"],
            "cz": cz, "cz_apex": max(soft) if soft else None, "cz_root": min(melt) if melt else None,
            "t_center": [(z, float(t[k, 0])) for k, z in enumerate(f["z"])],
            "t_wall": [(z, float(t[k, -1])) for k, z in enumerate(f["z"])],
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


def _raceway_chart(inp, rw):
    """Raceway depth and area ratio against the number of tuyeres (same blast, same tuyere size)."""
    from ..core import raceway as rwm
    xs, dr, nr = [], [], []
    for nt in range(22, 43):
        u = rw["v_act"] / (nt * math.pi * rw["d_t"] ** 2 / 4.0)
        d = rwm.depth_tamura(rw["d_t"], u, rw["p_blast"], inp["rho_coke"], inp["d_coke"] / 1000.0, inp["t_blast"])
        xs.append(nt); dr.append(round(d, 3)); nr.append(round(rwm.area_ratio(rw["d_hearth"], min(d, 0.5 * rw["d_hearth"])), 4))
    return chart("raceway", "Raceway depth and raceway/hearth area ratio vs number of tuyeres", [
        {"type": "scatter", "x": xs, "y": [0.45] * len(xs), "mode": "lines", "line": {"width": 0}, "yaxis": "y2",
         "showlegend": False, "hoverinfo": "skip"},
        {"type": "scatter", "x": xs, "y": [0.50] * len(xs), "mode": "lines", "line": {"width": 0}, "yaxis": "y2",
         "fill": "tonexty", "fillcolor": "rgba(76,195,138,0.15)", "name": "Good operation n = 0.45–0.50"},
        {"type": "scatter", "x": xs, "y": dr, "mode": "lines", "name": "Raceway depth D_R (m)",
         "line": {"color": "#f08a24", "width": 3}},
        {"type": "scatter", "x": xs, "y": nr, "mode": "lines", "name": "Area ratio n", "yaxis": "y2",
         "line": {"color": "#5fa8d3", "width": 3}},
        {"type": "scatter", "x": [rw["n_t"]], "y": [round(rw["n_ratio"], 4)], "mode": "markers+text", "yaxis": "y2",
         "text": [f"  this furnace: n = {rw['n_ratio']:.2f}"], "textposition": "middle right",
         "marker": {"size": 12, "color": "#5fa8d3", "symbol": "diamond"}, "name": "This furnace"},
    ], {"xaxis": {"title": "Number of tuyeres (same blast volume and tuyere diameter)"},
        "yaxis": {"title": "Raceway depth D_R (m)", "range": [0, 3]},
        "yaxis2": {"title": "Raceway / hearth area ratio n", "overlaying": "y", "side": "right", "range": [0, 0.9],
                   "showgrid": False},
        "legend": {"orientation": "h", "y": -0.25}},
        "Fewer tuyeres for the same blast raise the blast velocity, so the raceway reaches deeper towards the centre. "
        "D_R from Tamura et al. (1987); n = 1 − ((D_h − 2·D_R)/D_h)², the share of the hearth cross-section covered by "
        "the raceway ring (Sugisaki et al. 1979: well-run furnaces at 0.45–0.50).")


def report(inp, ctx):
    t = ctx["temperature"]
    sh = ctx["mass_balance"]["shaft"]
    rw = ctx["mass_balance"]["raceway"]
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
    f = sh["field"]
    hearth = [[0, inp["t_hm"]], [geo.z_tuyere, inp["t_hm"]]]
    axial = chart("axial", "Axial temperature profiles (2-D model: mean, axis, wall)", [
        {"type": "scatter", "x": [round(p[1], 1) for p in prof], "y": zs, "name": "Gas T (cup-mixed mean)", "mode": "lines",
         "line": {"color": "#ff5a1f", "width": 3}},
        {"type": "scatter", "x": [round(p[2], 1) for p in prof], "y": zs, "name": "Solids t (mean)", "mode": "lines",
         "line": {"color": "#5fa8d3", "width": 3}},
        {"type": "scatter", "x": [round(v, 1) for _, v in t["t_center"]], "y": [round(z, 3) for z, _ in t["t_center"]],
         "name": "Solids t at the axis", "mode": "lines", "line": {"color": "#f6d746", "width": 2, "dash": "dash"}},
        {"type": "scatter", "x": [round(v, 1) for _, v in t["t_wall"]], "y": [round(z, 3) for z, _ in t["t_wall"]],
         "name": "Solids t at the wall", "mode": "lines", "line": {"color": "#8a7dff", "width": 2, "dash": "dash"}},
        {"type": "scatter", "x": [h[1] for h in hearth], "y": [h[0] for h in hearth], "name": "Liquids (hearth)",
         "mode": "lines", "line": {"color": "#c9a227", "width": 3, "dash": "dot"}},
    ], {"height": 560, "xaxis": {"title": "Temperature (°C)"}, "yaxis": {"title": "Height above hearth floor (m)"},
        "shapes": zone_shapes, "annotations": annotations, "legend": {"orientation": "h", "y": -0.18}},
        note="Means over the cross-section of the 2-D solution (gas weighted by its flow, solids by their mass "
             "flow). The axis and wall curves show how far the radial distribution departs from the mean.")

    P = t["P"]
    Pf = np.asarray(f["P"])
    pressure = chart("pressure", "Gas pressure along the shaft (2-D Ergun)", [
        {"type": "scatter", "x": [round((p - 1.0) * 1.01325, 4) for _, p in P], "y": [round(z, 3) for z, _ in P],
         "mode": "lines", "name": "Mean", "line": {"color": "#c9a227", "width": 3}},
        {"type": "scatter", "x": [round((v - 1.0) * 1.01325, 4) for v in Pf[:, 0]], "y": [round(z, 3) for z in f["z"]],
         "mode": "lines", "name": "Axis", "line": {"color": "#f6d746", "width": 1.5, "dash": "dash"}},
        {"type": "scatter", "x": [round((v - 1.0) * 1.01325, 4) for v in Pf[:, -1]], "y": [round(z, 3) for z in f["z"]],
         "mode": "lines", "name": "Wall", "line": {"color": "#8a7dff", "width": 1.5, "dash": "dash"}},
    ], {"height": 420, "xaxis": {"title": "Pressure (bar g)"}, "yaxis": {"title": "Height (m)"},
        "shapes": zone_shapes})

    cz_lines = isotherm_lines(f, f["t"], [inp["t_soft"], inp["t_melt"]])
    solid_field = contour_chart(
        "field", "Solid temperature field and cohesive zone (2-D model)", f, f["t"], colorscale=FURNACE_COLORSCALE,
        zmin=0, zmax=2100, step=200, unit="°C", extra=[cz_lines],
        note=f"Computed field (vertical section through the axis, mirrored). Dashed green: softening "
             f"({inp['t_soft']:.0f} °C) and melting ({inp['t_melt']:.0f} °C) isotherms = cohesive zone, a result of "
             f"the model. Central coke index {inp['center_coke']:.2f}.")
    gas_field = contour_chart(
        "field_gas", "Gas temperature field and gas flow (2-D model)", f, f["T"], colorscale=FURNACE_COLORSCALE,
        zmin=0, zmax=2100, step=200, unit="°C", extra=[flow_arrows(f)],
        note="Arrows: gas mass flux from the 2-D Ergun solution (length ∝ |G|). Gas enters from the raceway ring "
             "at the tuyere level and is redistributed by the resistance of the bed.")
    radial = chart("radial", "Radial gas temperature profiles at several heights", [
        {"type": "scatter", "x": [round(x, 3) for x in f["xi"]], "y": [round(v, 1) for v in f["T"][k]],
         "mode": "lines+markers", "name": f"z = {f['z'][k]:.1f} m" + (" (stockline)" if k == len(f["z"]) - 1 else ""),
         "line": {"width": 2.5}}
        for k in sorted({len(f["z"]) - 1, int(len(f["z"]) * 0.75), int(len(f["z"]) * 0.5), int(len(f["z"]) * 0.25)},
                        reverse=True)
    ], {"height": 420, "xaxis": {"title": "Dimensionless radius r / R (0 = axis, 1 = wall)", "range": [0, 1]},
        "yaxis": {"title": "Gas temperature (°C)"}},
        note="The top curve is what an above-burden probe measures; a peak at the axis shows central gas flow.")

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
            kpi("Predicted top gas T", t["T_top_pred"], "°C", 0, "2-D model, mixed (used in the energy balance)",
                "ok" if 80 <= t["T_top_pred"] <= 250 else "warn"),
            kpi("Burden T at stockline", sh["t_top"], "°C", 0, "Muchi Eq. 89"),
            kpi("2-D solver", f"{sh['iterations']} it", "", None,
                f"{sh['nodes']} cells · {'converged' if sh['converged'] else 'max. iterations'}"),
            kpi("Thermal reserve zone T", t["trz_T"] or 0.0, "°C", 0, "Typical 850-1000 °C"),
            kpi("TRZ height range", f"{t['trz_range'][0]:.1f}–{t['trz_range'][1]:.1f}" if t["trz_range"] else "n/a", "m"),
            kpi("Cohesive zone apex / root", f"{t['cz_apex']:.1f} / {t['cz_root']:.1f}" if t["cz_apex"] and t["cz_root"]
                else "n/a", "m", None, "Highest softening point / lowest melting point (2-D)"),
            kpi("Top gas T axis / wall", f"{f['top_T'][0]:.0f} / {f['top_T'][-1]:.0f}", "°C", None,
                "Above-burden radial profile"),
            kpi("Gas T at tuyere level", sh["T_bottom"], "°C", 0, "Cross-section mean (Eq. 92)"),
            kpi("Solids T at tuyere level", sh["t_bottom"], "°C", 0),
            kpi("Blast pressure (calc.)", bar(sh["P_bottom"]), "bar g", 2,
                f"Shaft Δp {bar(sh['P_bottom']) - bar(sh['P_top']):.2f} bar"),
            kpi("Blast velocity at tuyere", rw["u_t"], "m/s", 0, f"{rw['n_t']} tuyeres × Ø {rw['d_t'] * 1000:.1f} mm",
                in_range(rw["u_t"], 180, 300)),
            kpi("Blast kinetic energy", rw["bke"], "kJ/s per tuyere", 0, "½·ṁ·u² per tuyere"),
            kpi("Raceway depth", rw["d_r_used"], "m", 2,
                "Manual input" if rw["manual"] else "Tamura et al. (1987) correlation",
                in_range(rw["d_r_used"], 0.8, 2.2)),
            kpi("Raceway / hearth area ratio n", rw["n_ratio"], "–", 3,
                "Good operation 0.45–0.50 (Sugisaki et al. 1979)", in_range(rw["n_ratio"], 0.45, 0.50)),
        ],
        "charts": [solid_field, gas_field, axial, pressure, radial, _raceway_chart(inp, rw)],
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
                  "Gas and solid temperature fields, gas flow and pressure from the 2-D (r, z) shaft model.",
                  compute, report, INPUTS, icon="thermo")
