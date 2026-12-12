"""Coupling between the overall balances and the Muchi (1967) shaft model.

Builds the parameters of `core.muchi.MuchiModel` from the furnace geometry,
the burden / blast inputs and the element balance, solves the two-point
boundary-value problem and post-processes the profiles.

Conventions: Muchi's z runs DOWN from the stockline (m); the rest of the site
uses height above the hearth floor, so profiles are converted on output.
"""

import math

import numpy as np

from .constants import M
from .muchi import MuchiModel, solve_warm, sig, NEG_DH1, NEG_DH5, stage_heat

KCAL = 4.1868          # kJ per kcal

# Burden physical data (bulk density t/m3, default particle size field key)
BURDEN = {
    "sinter": (1.80, "d_sinter"),
    "pellet": (2.15, "d_pellet"),
    "lump": (2.30, "d_lump"),
    "coke": (0.50, "d_coke"),
    "limestone": (1.50, "d_limestone"),
}

_trap = getattr(np, "trapezoid", None) or np.trapz

_CACHE = {}            # last converged solution -> warm start of the next run


def _profile(geo):
    """Diameter vs depth below the stockline at every zone break."""
    zs, H = geo.z_stockline, geo.z_stockline - geo.z_tuyere
    breaks = sorted({geo.z_tuyere, geo.z_stockline}
                    | {z for zn in geo.zones for z in (zn["z0"], zn["z1"])
                       if geo.z_tuyere < z < geo.z_stockline})
    depth = [zs - z for z in reversed(breaks)]
    diam = [2 * geo.radius(z) for z in reversed(breaks)]
    return H, depth, diam


def build_params(inp, geo, mb, T_raft_C):
    """Muchi parameters (paper units) from the site's inputs and balances."""
    H, prof_z, prof_D = _profile(geo)
    eps = inp["eps_bed"]

    # ---- burden volumes, particle sizes and particle counts -------------
    vol, dvol = {}, {}
    masses = {"sinter": inp["m_sinter"] * 1000, "pellet": inp["m_pellet"] * 1000,
              "lump": inp["m_lump"] * 1000, "coke": mb["coke"]["wet"],
              "limestone": mb["lime"]}
    for k, m in masses.items():
        rho_b, dkey = BURDEN[k]
        vol[k] = m / (rho_b * 1000.0)                   # m3 bed / h
        dvol[k] = inp[dkey] / 1000.0                    # m
    Fs = sum(vol.values())
    ores = ("sinter", "pellet", "lump")
    V_ore = sum(vol[k] for k in ores)
    d_ore = V_ore / sum(vol[k] / dvol[k] for k in ores if vol[k] > 0) if V_ore > 0 else 0.015
    dp = Fs / sum(vol[k] / dvol[k] for k in vol if vol[k] > 0)       # Eq. 82
    nfrac = lambda v, d: (1 - eps) * (v / Fs) * 6.0 / (math.pi * d ** 3)
    N_ore = nfrac(V_ore, d_ore)
    N_coke = nfrac(vol["coke"], dvol["coke"])
    N_L = nfrac(vol["limestone"], dvol["limestone"]) if vol["limestone"] > 0 else 0.0

    # ---- iron oxides (after the dust that leaves the top unreacted) ------
    n_fe2o3, n_feo = max(mb["n_fe2o3"], 0.0), max(mb["n_feo"], 0.0)
    FmH = n_fe2o3 + 0.5 * n_feo                         # kmol Fe2O3-equivalent / h
    fs0 = 0.5 * n_feo / (3.0 * FmH) if FmH > 0 else 0.0

    Ms0 = mb["m_ore"] + mb["coke"]["wet"] + mb["lime"]
    t_c = inp["t_coke_raceway"] + 273.15
    T_b = (1 - inp["eta_mix"]) * (T_raft_C + 273.15) + inp["eta_mix"] * t_c   # Eq. 92
    return dict(
        H=H, prof_z=prof_z, prof_D=prof_D, Fs=Fs, Ms0=Ms0, FmH=FmH, fs0=fs0,
        nL=mb["n_caco3"], nW=mb["n_H2O_charge"],
        cs_a=0.1897, cs_b=3.147e-5,                       # Eq. 79 (BF A)
        eps=eps, dp=dp, d_ore=d_ore, d_coke=dvol["coke"], d_L=dvol["limestone"],
        N_ore=N_ore, N_coke=N_coke, N_L=N_L, rho_coke=inp["rho_coke"], Ws=max(mb["m_slag"], 1.0),
        eps_p=inp["eps_ore"],
        nCO_b=mb["C_tuyere"], nH2_b=mb["H2_total"],
        nN2=mb["n_N2_blast"] + mb["pool"]["N"] / M["N2"],
        T_b=T_b, extra_CO_b=mb["O_SiMnP"] - mb["n_feo_slag"],
        t_feed=inp["t_charge"] + 273.15, gamma_lambda=inp["gamma_lambda"],
        P_top=1.0 + inp["p_top"] / 1.01325,
        U=inp["u_wall"] / 1.163, Tw=308.0,
        T_soft=inp["t_soft"] + 273.15, T_melt=inp["t_melt"] + 273.15,
        T_ore_melt=inp["t_melt"] + 273.15 + 20.0,
        cz_mult=inp["cz_mult"], kin=inp["kin_mult"], k20=inp["k2_pre"] * 1e14, use_P=bool(inp["rate_basis_p"] >= 0.5),
        burden_vol=vol,
    )


def _blend(p0, p1, lam):
    """Parameter set a fraction `lam` of the way from p0 to p1 (numbers and
    equal-length lists are interpolated, everything else is taken from p1)."""
    out = dict(p1)
    for k, v1 in p1.items():
        v0 = p0.get(k)
        if isinstance(v1, bool) or isinstance(v0, bool):
            continue
        if isinstance(v1, (int, float)) and isinstance(v0, (int, float)):
            out[k] = v0 + lam * (v1 - v0)
        elif isinstance(v1, list) and isinstance(v0, list) and len(v0) == len(v1):
            out[k] = [a + lam * (b - a) for a, b in zip(v0, v1)]
    return out


def solve(p):
    """Solve the shaft model.  Strategy: warm start from the last converged run;
    if that fails, parameter homotopy from the last converged parameter set to
    the new one; finally continuation in the kinetics from scratch."""
    last = _CACHE.get("last")
    model = MuchiModel(p)
    sol, how = solve_warm(model, last)
    if sol.status != 0 and last is not None and "p" in last:
        cache = last
        for lam in (0.2, 0.4, 0.6, 0.8, 1.0):
            m = MuchiModel(_blend(last["p"], p, lam))
            s, _ = solve_warm(m, cache)
            if s.status != 0:
                break
            cache = {"sol": s.sol, "H": m.p["H"], "p": m.p}
            model, sol, how = m, s, "homotopy"
    if sol.status != 0:
        _CACHE.pop("last", None)
        raise RuntimeError(f"Muchi shaft model did not converge ({sol.message}). The operating point may be "
                           "outside what the model can represent (e.g. far too much blast for the burden). "
                           "Try a smaller change of the inputs, or reset to defaults.")
    _CACHE["last"] = {"sol": sol.sol, "H": p["H"], "p": dict(model.p)}
    return model, sol, how


def postprocess(model, sol, geo, n_out=121):
    """Profiles on a uniform grid + integrals of every reaction rate."""
    p = model.p
    H = p["H"]
    # integrals on the solver mesh (fine where the solution is steep)
    zm = sol.x
    ym = sol.y
    r = model.rates(zm, ym)
    A = r["A"]
    integ = {}
    for k in ("R1", "R2", "R3", "R4", "R5", "R6", "R7", "Rev"):
        integ[k] = float(_trap(A * r[k], zm))       # kmol/h
    D = model.D(zm)
    Q_wall = float(_trap(np.pi * D * p["U"] * (ym[0] - p["Tw"]), zm)) * KCAL   # kJ/h

    z = np.linspace(0.0, H, n_out)
    y = sol.sol(z)
    rr = model.rates(z, y)
    nN2 = p["nN2"]
    ntot = y[6] + y[7] + y[8] + y[9] + nN2
    rows = []
    for i in range(n_out):
        rows.append({
            "z": float(geo.z_stockline - z[i]),            # height above hearth floor
            "depth": float(z[i]),
            "Tg": float(y[0, i] - 273.15), "Ts": float(y[1, i] - 273.15),
            "fs": float(min(max(y[2, i], 0.0), 1.0)), "fl": float(min(max(y[3, i], 0.0), 1.0)),
            "fw": float(min(max(y[4, i], 0.0), 1.0)),
            "gas": {"CO": float(y[6, i]), "CO2": float(max(y[7, i], 0.0)), "H2": float(y[8, i]),
                    "H2O": float(max(y[9, i], 0.0)), "N2": float(nN2)},
            "gas_pct": {"CO": float(y[6, i] / ntot[i] * 100), "CO2": float(max(y[7, i], 0) / ntot[i] * 100),
                        "H2": float(y[8, i] / ntot[i] * 100), "H2O": float(max(y[9, i], 0) / ntot[i] * 100),
                        "N2": float(nN2 / ntot[i] * 100)},
            "P": float(y[10, i]),
            "rates": {k: float(rr[k][i]) for k in ("R1", "R2", "R3", "R4", "R5", "R6", "Rev")},
        })
    rows.reverse()                                       # bottom (tuyere) first, like the old profile
    top, bot = sol.y[:, 0], sol.y[:, -1]
    gas_top = {"CO": float(top[6]), "CO2": float(max(top[7], 0.0)), "H2": float(top[8]),
               "H2O": float(max(top[9], 0.0)), "N2": float(nN2)}
    return {
        "rows": rows, "integrals": integ, "Q_wall": Q_wall,
        "T_top": float(top[0] - 273.15), "t_top": float(top[1] - 273.15),
        "T_bottom": float(bot[0] - 273.15), "t_bottom": float(bot[1] - 273.15),
        "fs_bottom": float(bot[2]), "fl_bottom": float(bot[3]),
        "P_top": float(top[10]), "P_bottom": float(bot[10]),
        "C_gasified": float(bot[5]), "gas_top": gas_top,
        "nodes": int(sol.x.size), "params": {k: v for k, v in p.items()
                                            if isinstance(v, (int, float, bool))},
        "burden_vol": p.get("burden_vol", {}),
    }


def fe_phases(fs):
    """Iron distribution (% of Fe) for a fractional reduction fs, assuming the
    sequential path Fe2O3 -> Fe3O4 -> FeO -> Fe (the stage limits of Eqs. 14-18)."""
    of = 1.5 * (1.0 - fs)                                # O / Fe
    if of >= 4.0 / 3.0:
        a = (of - 4.0 / 3.0) / (1.5 - 4.0 / 3.0)
        return {"Fe₂O₃": a * 100, "Fe₃O₄": (1 - a) * 100, "FeO": 0.0, "Fe (metallic)": 0.0}
    if of >= 1.0:
        b = (of - 1.0) * 3.0
        return {"Fe₂O₃": 0.0, "Fe₃O₄": b * 100, "FeO": (1 - b) * 100, "Fe (metallic)": 0.0}
    return {"Fe₂O₃": 0.0, "Fe₃O₄": 0.0, "FeO": of * 100, "Fe (metallic)": (1 - of) * 100}


def interp_row(rows, z):
    """Linear interpolation of a profile row at height z (rows sorted bottom->top)."""
    if z <= rows[0]["z"]:
        return rows[0]
    if z >= rows[-1]["z"]:
        return rows[-1]
    for a, b in zip(rows, rows[1:]):
        if a["z"] <= z <= b["z"]:
            f = (z - a["z"]) / (b["z"] - a["z"]) if b["z"] != a["z"] else 0.0
            mix = lambda u, v: u + f * (v - u)
            out = {k: mix(a[k], b[k]) for k in ("z", "depth", "Tg", "Ts", "fs", "fl", "fw", "P")}
            for grp in ("gas", "gas_pct", "rates"):
                out[grp] = {k: mix(a[grp][k], b[grp][k]) for k in a[grp]}
            return out
    return rows[-1]
