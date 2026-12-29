"""Slag properties: optical basicity, viscosity, sulphide capacity and the
sulphur distribution between slag and hot metal.

Optical basicity (Duffy & Ingram):
    Λ = Σ x_i·n_O,i·Λ_i / Σ x_i·n_O,i          x_i mole fraction, n_O oxygen atoms per oxide

Viscosity (Riboud et al. 1981), Pa·s:
    η = A·T·exp(B/T)
    ln A = −19.81 + 1.73·X_CaO* + 5.82·X_CaF2 + 7.02·X_Na2O − 35.76·X_Al2O3
    B    = 31140 − 23896·X_CaO* − 46356·X_CaF2 − 39159·X_Na2O + 68833·X_Al2O3
    X_CaO* = X_CaO + X_MgO + X_FeO + X_MnO;  X_SiO2* = X_SiO2 + X_P2O5

Sulphide capacity (Sosinsky & Sommerville 1986, 1400–1700 °C):
    log C_S = (22690 − 54640·Λ)/T + 43.6·Λ − 25.2

Sulphur distribution, slag/metal (wt% basis):
    log L_S = log C_S + log f_S − log a_O − 770/T + 1.30
    f_S from interaction parameters in hot metal; a_O from [C] + [O] = CO at tuyere level:
    log K = 1160/T + 2.003,  a_O = p_CO / (K·h_C),  h_C = f_C·[%C]

Predicted sulphur in hot metal (all sulphur to slag + metal):
    [%S] = 100·S_tot / (m_HM + L_S·m_slag)

The sulphur result is an equilibrium estimate: real hearths stay below
equilibrium, so measured L_S is usually lower than this value.
"""

import math

MW = {"CaO": 56.077, "SiO2": 60.084, "Al2O3": 101.961, "MgO": 40.304, "MnO": 70.937, "FeO": 71.844,
      "P2O5": 141.94}
N_O = {"CaO": 1, "SiO2": 2, "Al2O3": 3, "MgO": 1, "MnO": 1, "FeO": 1, "P2O5": 5}
LAMBDA = {"CaO": 1.00, "SiO2": 0.48, "Al2O3": 0.60, "MgO": 0.78, "MnO": 0.59, "FeO": 0.51, "P2O5": 0.40}

# interaction parameters e_S^j in liquid iron (1600 °C)
E_S = {"C": 0.11, "Si": 0.063, "Mn": -0.026, "P": 0.29, "S": -0.028}
E_C = {"C": 0.14, "Si": 0.08, "Mn": -0.012, "P": 0.051, "S": 0.046}


def mole_fractions(slag):
    n = {k: max(slag.get(k, 0.0), 0.0) / MW[k] for k in MW}
    tot = sum(n.values())
    return {k: v / tot for k, v in n.items()} if tot > 0 else n


def optical_basicity(x):
    num = sum(x[k] * N_O[k] * LAMBDA[k] for k in x)
    den = sum(x[k] * N_O[k] for k in x)
    return num / den if den > 0 else 0.0


def viscosity_riboud(x, T_C):
    T = T_C + 273.15
    x_cao = x["CaO"] + x["MgO"] + x["FeO"] + x["MnO"]
    x_al = x["Al2O3"]
    A = math.exp(-19.81 + 1.73 * x_cao - 35.76 * x_al)
    B = 31140 - 23896 * x_cao + 68833 * x_al
    return A * T * math.exp(B / T)


def sulphide_capacity(lam, T_C):
    T = T_C + 273.15
    return 10 ** ((22690 - 54640 * lam) / T + 43.6 * lam - 25.2)


def sulphur_partition(cs, hm_wt, T_C, p_co_atm):
    """L_S = (%S)/[%S] for carbon-saturated hot metal with oxygen set by C–CO."""
    T = T_C + 273.15
    log_fs = sum(E_S[e] * hm_wt.get(e, 0.0) for e in E_S)
    log_fc = sum(E_C[e] * hm_wt.get(e, 0.0) for e in E_C)
    h_c = 10 ** log_fc * hm_wt["C"]
    K = 10 ** (1160.0 / T + 2.003)
    a_o = p_co_atm / (K * h_c)
    log_ls = math.log10(cs) + log_fs - math.log10(a_o) - 770.0 / T + 1.30
    return 10 ** log_ls, {"log_fs": log_fs, "a_o": a_o, "h_c": h_c, "K_CO": K}


def analyse(slag, hm_wt, m_hm, m_slag, s_total, T_slag, T_hm, p_co_atm):
    x = mole_fractions(slag)
    lam = optical_basicity(x)
    eta = viscosity_riboud(x, T_slag)
    cs = sulphide_capacity(lam, T_hm)
    ls, aux = sulphur_partition(cs, hm_wt, T_hm, p_co_atm)
    s_hm_pred = 100.0 * s_total / (m_hm + ls * m_slag) if (m_hm + ls * m_slag) > 0 else 0.0
    return {"x": x, "lambda": lam, "eta": eta, "cs": cs, "ls": ls, "s_hm_pred": s_hm_pred,
            "s_slag_pred": ls * s_hm_pred, **aux}
