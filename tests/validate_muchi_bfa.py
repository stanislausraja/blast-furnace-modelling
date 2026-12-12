"""Validation of the Muchi shaft model against blast furnace (A) of
I. Muchi, Trans. ISIJ 7 (1967) 223-237 (Tables 1-6, Fig. 5).

    python tests/validate_muchi_bfa.py

Prints the top-gas analysis for two particle-number assumptions; the numbers
are the 'Validation' table on the Chemical Composition tab.
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "public"))

from bf_model.core.muchi import MuchiModel, solve_warm  # noqa: E402


def bfa_params(N_ore=None):
    Fb = 2942 * 60                                   # dry blast, Nm3/h (Table 3)
    nO2 = 0.21 * Fb / 22.414
    nH2O_b = 23.2e-3 * Fb / 18.015                   # 23.2 g/Nm3
    nH2_oil = 7615 * 0.118 / 2.016                   # oil 7615 kg/h, H 11.8 %
    hm = 145.6e3
    O_SiMnP = 2 * hm * 0.0058 / 28.086 + hm * 0.0076 / 54.938 + 2.5 * hm * 0.00184 / 30.974
    eps = 0.384
    Wore = 230.63e3
    nFe_ore = Wore * 0.5911 / 55.845
    nFeO = Wore * 0.1122 / 71.85
    if N_ore is None:                                # from burden volume (Table 1)
        N_ore = (1 - eps) * (17.54 / 39.68) * 6 / (math.pi * 0.0193 ** 3)
    return dict(
        H=24.7, prof_z=[0.0, 18.7, 21.2, 24.7], prof_D=[6.7, 10.0, 10.0, 9.0],
        Fs=271.7, Ms0=314.1e3, FmH=1224.0, fs0=0.5 * nFeO / (1.5 * nFe_ore),
        nL=11.226e3 / 100.09, nW=0.0, cs_a=0.1897, cs_b=3.147e-5,
        eps=eps, dp=2.97e-2, d_ore=0.0193, d_coke=0.053, d_L=0.0331, N_ore=N_ore,
        N_coke=(1 - eps) * (21.10 / 39.68) * 6 / (math.pi * 0.053 ** 3),
        N_L=(1 - eps) * (1.04 / 39.68) * 6 / (math.pi * 0.0331 ** 3), rho_coke=960.0, Ws=49.0e3,
        nCO_b=2 * nO2 + nH2O_b, nH2_b=nH2O_b + nH2_oil, nN2=0.79 * Fb / 22.414, T_b=2200.0,
        extra_CO_b=O_SiMnP, t_feed=302.0, gamma_lambda=0.448, P_top=1.387, U=10.0, Tw=305.0)


def run(N_ore=None):
    p = bfa_params(N_ore)
    sol, _ = solve_warm(MuchiModel(p), tol=4e-3)
    top = sol.y[:, 0]
    dry = top[6] + top[7] + top[8] + p["nN2"]
    return {"CO": top[6] / dry * 100, "CO2": top[7] / dry * 100, "H2": top[8] / dry * 100,
            "F0": (dry + top[9]) * 22.414, "T0": top[0], "fs": sol.y[2, -1],
            "dP": sol.y[10, -1] - sol.y[10, 0], "status": sol.status}


if __name__ == "__main__":
    print("measured: CO 23.6  CO2 18.4  H2 4.4  (T0 482 K; Muchi calc. 572 K)")
    for label, N in (("N from paper (4.49e4)", 4.49e4), ("N from burden volume", None)):
        r = run(N)
        print(f"{label:24s} CO {r['CO']:.1f}  CO2 {r['CO2']:.1f}  H2 {r['H2']:.1f}  "
              f"F0 {r['F0']:.4g} Nm3/h  T0 {r['T0']:.0f} K  fs {r['fs']:.3f}  dP {r['dP']:.2f} atm")
