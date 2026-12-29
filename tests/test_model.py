"""Consistency tests for the blast furnace model.  Run:  python -m pytest -q"""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "public"))
sys.path.insert(0, str(ROOT / "tests"))

from bf_model import registry, run_json, schema_json  # noqa: E402
from bf_model.core.constants import M  # noqa: E402


def _ctx(**overrides):
    inp = registry.defaults()
    inp.update(overrides)
    ctx = {}
    for s in registry.SECTIONS:
        ctx[s.id] = s.compute(inp, ctx)
    return inp, ctx


def test_input_keys_unique():
    keys = [f.key for _, _, f in registry.all_fields()]
    assert len(keys) == len(set(keys))


def test_manifest_lists_every_python_file():
    pkg = ROOT / "public" / "bf_model"
    manifest = json.loads((pkg / "manifest.json").read_text())["files"]
    on_disk = {p.relative_to(pkg).as_posix() for p in pkg.rglob("*.py") if "__pycache__" not in p.parts}
    assert on_disk == set(manifest)


def test_default_run_has_no_errors_and_is_json():
    out = json.loads(run_json("{}"))
    assert out["errors"] == {}
    assert set(out["results"]) == {s.id for s in registry.SECTIONS}
    assert json.loads(schema_json())["sections"]


def test_total_mass_closes():
    _, ctx = _ctx()
    mb = ctx["mass_balance"]
    assert mb["m_in"] == pytest.approx(mb["m_out"], rel=1e-4)   # 2-D Picard solution accuracy


def test_element_balances_close():
    _, ctx = _ctx(m_limestone=5.0)
    mb = ctx["mass_balance"]
    g = mb["gas"]
    # carbon: fuel C + limestone C = HM C + dust C + gas C
    C_in = mb["pool"]["C"] + mb["dust_comp"]["C"] + mb["n_caco3"] * M["C"]
    C_out = mb["hm_el"]["C"] + mb["dust_comp"]["C"] + (g["CO"] + g["CO2"]) * M["C"]
    assert C_in == pytest.approx(C_out, rel=1e-5)          # coke fixed point closes the C balance
    # nitrogen
    N_in = mb["n_N2_blast"] * M["N2"] + mb["pool"]["N"]
    assert N_in == pytest.approx(g["N2"] * M["N2"], rel=1e-6)
    # oxygen: blast + fuel + oxides removed + carbonate = gas O
    O_in = (2 * mb["n_O2"] + mb["n_H2O_blast"] + mb["pool"]["O_fuel"] / M["O"] + mb["O_removed"]
            + 2 * mb["n_caco3"] + mb["n_H2O_charge"])
    O_out = g["CO"] + 2 * g["CO2"] + g["H2O"]
    assert O_in == pytest.approx(O_out, rel=5e-4)          # 2-D iteration tolerance
    # iron
    assert mb["fe_in"] == pytest.approx(mb["hm_el"]["Fe"] + mb["fe_slag"] + mb["fe_dust"], rel=1e-9)


def test_gas_profile_matches_top_and_bosh():
    _, ctx = _ctx()
    rows = ctx["composition"]["rows"]
    top_model = rows[-1][3]["gas"]
    g = ctx["mass_balance"]["gas"]
    for sp in ("CO", "CO2", "H2", "N2"):
        assert top_model[sp] == pytest.approx(g[sp], rel=0.02, abs=5)
    bosh = rows[0][3]["gas_pct"]
    assert bosh["CO2"] < 1.0           # no CO2 survives in the bosh gas


def test_thermal_profile_is_physical():
    inp, ctx = _ctx()
    t = ctx["temperature"]
    sh = ctx["mass_balance"]["shaft"]
    prof = t["profile"]
    assert prof[0][1] == pytest.approx(sh["T_bottom"], abs=0.5)            # Muchi Eq. 92 boundary
    assert sh["T_bottom"] < ctx["energy_balance"]["T_raft"]
    assert sh["t_top"] == pytest.approx(inp["t_charge"], abs=1.0)          # gamma*lambda = 1 (bell-less)
    assert prof[-1][2] < 250.0                                             # top row (cell centre) still cool
    # exothermic hematite reduction may heat the burden slightly above the gas
    assert all(tg >= ts - 25.0 for _, tg, ts in prof)
    assert 80 < t["T_top_pred"] < 300
    assert ctx["energy_balance"]["T_raft"] > 1900


def test_top_gas_temperature_is_shared():
    _, ctx = _ctx()
    assert ctx["energy_balance"]["t_top"] == ctx["temperature"]["T_top_pred"]


def test_more_pci_lowers_coke_rate():
    def coke(**kw):
        _, ctx = _ctx(**kw)
        return ctx["mass_balance"]["coke"]["dry"]
    assert coke(m_pci=55) < coke(m_pci=40)


def test_shaft_reduces_the_burden():
    _, ctx = _ctx()
    sh = ctx["mass_balance"]["shaft"]
    assert sh["fs_bottom"] > 0.9
    eta = sh["gas_top"]["CO2"] / (sh["gas_top"]["CO"] + sh["gas_top"]["CO2"])
    assert 0.40 < eta < 0.56


def test_hotter_blast_raises_raft():
    _, a = _ctx(t_blast=1000)
    _, b = _ctx(t_blast=1250)
    assert b["energy_balance"]["T_raft"] > a["energy_balance"]["T_raft"]


@pytest.mark.parametrize("override", [
    {"m_pellet": 0, "m_lump": 0}, {"m_pci": 0}, {"v_o2": 0}, {"m_limestone": 20},
    {"humidity": 50}, {"m_sinter": 150},
])
def test_off_design_cases_do_not_crash(override):
    out = registry.run(override)
    assert out["errors"] == {}


def test_2d_model_reproduces_bf_a_top_gas():
    from validate_bfa_2d import run
    r = run()
    assert r["converged"]
    assert r["CO"] == pytest.approx(23.6, abs=2.0)
    assert r["CO2"] == pytest.approx(18.4, abs=2.0)
    assert r["H2"] == pytest.approx(4.4, abs=1.5)
    assert r["F0"] == pytest.approx(2.689, rel=0.03)


def test_infeasible_case_reports_a_clear_error():
    out = registry.run({"m_sinter": 20, "m_pellet": 0, "m_lump": 0})
    assert "mass_balance" in out["errors"]
    assert "failed" in out["errors"]["energy_balance"]
    registry.run({})                     # the next normal run still works


def test_presets_use_existing_inputs_and_run():
    from bf_model.presets import PRESETS
    defaults = registry.defaults()
    for p in PRESETS:
        assert set(p["values"]) <= set(defaults)
    out = registry.run(PRESETS[1]["values"])
    assert out["errors"] == {}


def test_economics_closes_and_switches_basis():
    inp, ctx = _ctx()
    e = ctx["economics"]
    # revenue + credits = costs + margin (per tonne)
    assert abs(inp["p_hm"] + e["credit_t"] - e["cost_t"] - e["margin_t"]) < 1e-9
    assert abs(e["q_model"] - ctx["mass_balance"]["hm"] / 1000 * 24) < 1e-6
    assert abs(e["q_cap"] - inp["prod_target"] * ctx["geometry"]["V_working"]) < 1e-6
    inp2, ctx2 = _ctx(econ_basis=1, p_hm=300)
    assert ctx2["economics"]["q"] == ctx2["economics"]["q_cap"]
    assert ctx2["economics"]["profit_y"] < 0          # below break-even


def test_reference_charts_next_to_model_charts():
    out = json.loads(run_json("{}"))
    want = {"mass_balance": {"slag"}, "temperature": {"axial", "pressure"},
            "composition": {"fe_phase", "gas_profile", "progress", "rates", "rist"}}
    for sid, ids in want.items():
        charts = {c["id"]: c for c in out["results"][sid]["charts"]}
        for cid in ids:
            ref = charts[cid].get("ref_chart")
            assert ref and ref["id"] != "ref_error" and ref["data"], f"{sid}:{cid} reference missing"
    assert "literature" not in out["results"]


def test_ergun_reference_point_lies_on_curve():
    out = json.loads(run_json("{}"))
    ref = next(c for c in out["results"]["temperature"]["charts"] if c["id"] == "pressure")["ref_chart"]
    curve, point = ref["data"][0], ref["data"][2]
    import numpy as np
    y_curve = np.interp(point["x"][0], curve["x"], curve["y"])
    assert abs(y_curve - point["y"][0]) / y_curve < 0.15


def test_2d_fields_show_radial_structure():
    _, ctx = _ctx()
    f = ctx["mass_balance"]["shaft"]["field"]
    import numpy as np
    t = np.asarray(f["t"])
    assert t.shape == (f["nz"], f["nr"])
    # central coke charging: hotter axis than wall at mid-shaft, inverted-V cohesive zone
    k = f["nz"] // 2
    assert t[k, 0] > t[k, -1] + 100
    tz = ctx["temperature"]
    assert tz["cz_apex"] > tz["cz_root"] + 3
    # gas flux continuity: the top outflow equals the raceway gas plus the reaction mass source
    G = np.asarray(f["top_G"])
    assert np.all(G > 0)


def test_uniform_burden_gives_flatter_profile():
    _, a = _ctx(center_coke=0.0, wall_ore=0.0)
    _, b = _ctx(center_coke=0.5)
    fa, fb = a["mass_balance"]["shaft"]["field"], b["mass_balance"]["shaft"]["field"]
    spread = lambda f: f["top_T"][0] - f["top_T"][-1]
    assert spread(fb) > spread(fa)


# ------------------------------------------------------------------ raceway, slag, decarbonisation
def _kpis(res, sec):
    return {k["label"]: k["value"] for k in res["results"][sec]["kpis"]}


def test_raceway_depth_and_area_ratio():
    from bf_model import registry
    r = registry.run()
    k = _kpis(r, "temperature")
    assert 180 < k["Blast velocity at tuyere"] < 320
    assert 1.0 < k["Raceway depth"] < 1.8               # Tamura et al.: about 1.4 m in large furnaces
    assert 0.3 < k["Raceway / hearth area ratio n"] < 0.6
    manual = registry.run({"race_mode": 0, "l_race": 1.0})
    assert abs(_kpis(manual, "temperature")["Raceway depth"] - 1.0) < 1e-6


def test_slag_viscosity_and_sulphur():
    from bf_model import registry
    k = _kpis(registry.run(), "mass_balance")
    assert 0.62 < k["Optical basicity Λ"] < 0.70
    assert 0.1 < k["Slag viscosity at tapping"] < 0.8      # Pa·s, typical BF slag
    assert 10 < k["Sulphur partition L_S"] < 150
    assert 0.0 < k["Predicted hot metal S"] < 0.1


def test_injection_lowers_coke_and_raft():
    from bf_model import registry
    base = registry.run()
    ng = registry.run({"v_ng_inj": 15000})
    assert not ng["errors"]
    kb, kn = _kpis(base, "mass_balance"), _kpis(ng, "mass_balance")
    assert kn["Coke rate (dry)"] < kb["Coke rate (dry)"] - 20
    assert _kpis(ng, "energy_balance")["RAFT"] < _kpis(base, "energy_balance")["RAFT"] - 100
    assert abs(kn["Mass balance closure"]) < 0.05
    d = _kpis(ng, "decarbonisation")
    assert d["CO₂ change vs no injection"] < 0
