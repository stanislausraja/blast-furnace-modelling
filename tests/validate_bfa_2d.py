"""Validation of the 2-D shaft model against blast furnace (A) of
I. Muchi, Trans. ISIJ 7 (1967) 223-237 (Tables 1-6).

    python tests/validate_bfa_2d.py

Runs the whole site model with the BF (A) inputs (tests/BFA_Muchi1967_inputs.json)
and a uniform radial burden (the paper does not report the distribution).
The numbers are the 'Validation' table on the Chemical Composition tab.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "public"))

from bf_model import registry  # noqa: E402
from bf_model.core.constants import NM3_PER_KMOL  # noqa: E402


def run(center_coke=0.0, wall_ore=0.0):
    inp = json.loads((ROOT / "tests" / "BFA_Muchi1967_inputs.json").read_text())
    inp = inp.get("inputs", inp)
    inp.update(center_coke=center_coke, wall_ore=wall_ore)
    defaults = registry.defaults()
    defaults.update(inp)
    ctx = {}
    for s in registry.SECTIONS:
        if s.id in ("geometry", "mass_balance"):
            ctx[s.id] = s.compute(defaults, ctx)
    sh = ctx["mass_balance"]["shaft"]
    g = sh["gas_top"]
    dry = g["CO"] + g["CO2"] + g["H2"] + g["N2"]
    return {"CO": g["CO"] / dry * 100, "CO2": g["CO2"] / dry * 100, "H2": g["H2"] / dry * 100,
            "F0": (dry + g["H2O"]) * NM3_PER_KMOL / 1e5, "T0": sh["T_top"] + 273.15, "fs": sh["fs_bottom"],
            "dP": sh["P_bottom"] - sh["P_top"], "converged": sh["converged"]}


if __name__ == "__main__":
    print("measured: CO 23.6  CO2 18.4  H2 4.4  (T0 482 K; Muchi calc. 572 K)")
    r = run()
    print(f"2-D, uniform burden: CO {r['CO']:.1f}  CO2 {r['CO2']:.1f}  H2 {r['H2']:.1f}  F0 {r['F0']:.3f}e5 Nm3/h  "
          f"T0 {r['T0']:.0f} K  fs {r['fs']:.3f}  dP {r['dP']:.2f} atm  converged {r['converged']}")
