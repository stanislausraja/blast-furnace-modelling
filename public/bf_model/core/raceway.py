"""Tuyeres and raceway: blast velocity, kinetic energy, raceway depth and the
active raceway area ratio.

Raceway penetration (Tamura, Ichida, Wakimoto, Ono, Hayashi, Tetsu-to-Hagane
73 (1987) 1980):

    D_R = 5.00 · D_t · u_t² · sqrt(P_b + 1) / (rho_c · d_p · (T_b + 273))

D_t tuyere diameter (m), u_t blast velocity at the tuyere nose (m/s), P_b blast
pressure (kgf/cm² gauge), rho_c coke apparent density (kg/m³), d_p coke size
(m), T_b blast temperature (°C).  The abstract's plain text prints u_t without
an exponent; with u_t to the first power the formula gives millimetres, with
u_t² it gives the ≈1.4 m the authors quote for large furnaces, so u_t² is used
(the raceway factor of Hatano et al. 1976 also scales with ρ·u²).

Active raceway area ratio (Sugisaki, Ohta, Kitagawa, Shimada, Tetsu-to-Hagane
65 (1979) 2005; good operation 0.45–0.50), taken here as the share of the
hearth cross-section covered by the raceway ring of depth D_R:

    n = 1 − ((D_h − 2·D_R) / D_h)²
"""

import math

from .constants import M, NM3_PER_KMOL

KGF_CM2_PER_BAR = 1.0 / 0.980665


def depth_tamura(d_t, u_t, p_b_barg, rho_c, d_p, t_b):
    return 5.00 * d_t * u_t ** 2 * math.sqrt(p_b_barg * KGF_CM2_PER_BAR + 1.0) / (rho_c * d_p * (t_b + 273.0))


def area_ratio(d_hearth, l_race):
    inner = max(d_hearth - 2.0 * l_race, 0.0)
    return 1.0 - (inner / d_hearth) ** 2


def compute(inp, mb, d_hearth, p_blast_barg):
    """Blast at the tuyeres -> velocity, kinetic energy, raceway depth, area ratio."""
    n_t = max(int(round(inp["n_tuyeres"])), 1)
    d_t = inp["d_tuyere"] / 1000.0
    # blast volume: air + oxygen + moisture (steam), Nm³/s
    v_steam = mb["m_moist"] / M["H2O"] * NM3_PER_KMOL
    v_n = (inp["v_air"] + inp["v_o2"] + v_steam + inp.get("v_h2_inj", 0.0) + inp.get("v_ng_inj", 0.0)) / 3600.0
    m_dot = (mb["m_blast_gas"] + inp.get("v_h2_inj", 0.0) / NM3_PER_KMOL * M["H2"]
             + inp.get("v_ng_inj", 0.0) / NM3_PER_KMOL * 16.043) / 3600.0      # kg/s
    T = inp["t_blast"] + 273.15
    p_abs = 1.01325 + p_blast_barg
    v_act = v_n * (T / 273.15) * (1.01325 / p_abs)                       # m³/s at tuyere conditions
    a_t = n_t * math.pi * d_t ** 2 / 4.0
    u_t = v_act / a_t
    rho_g = m_dot / v_act
    bke = 0.5 * (m_dot / n_t) * u_t ** 2 / 1000.0                          # kW (kJ/s) per tuyere
    d_r = depth_tamura(d_t, u_t, p_blast_barg, inp["rho_coke"], inp["d_coke"] / 1000.0, inp["t_blast"])
    manual = inp.get("race_mode", 1.0) < 0.5
    used = inp["l_race"] if manual else min(max(d_r, 0.3), 0.45 * d_hearth)
    return {
        "n_t": n_t, "d_t": d_t, "v_n": v_n, "v_act": v_act, "u_t": u_t, "rho_g": rho_g, "bke": bke,
        "d_r_corr": d_r, "d_r_used": used, "manual": manual, "p_blast": p_blast_barg,
        "n_ratio": area_ratio(d_hearth, used), "n_ratio_corr": area_ratio(d_hearth, d_r),
        "d_hearth": d_hearth,
    }
