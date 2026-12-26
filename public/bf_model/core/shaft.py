"""Coupling between the overall balances and the 2-D (r, z) shaft model.

Builds the parameters of `core.model2d.Furnace2D` from the furnace geometry,
the burden / blast inputs and the element balance, solves the 2-D fields and
post-processes them: cross-section averages (used by the mass and energy
balances, exactly as the 1-D profiles were) plus the full 2-D fields.

The kinetics are those of Muchi (1967), core/muchi.py; the 1-D boundary-value
model in that file is no longer used by the site.
"""

import math

import numpy as np

from .constants import M
from .model2d import Furnace2D, SP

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
        # 2-D model: burden distribution, raceway, radial dispersion
        V_ore=V_ore + vol["limestone"],
        Ms0_ore=mb["m_ore"] + mb["lime"], Ms0_coke=mb["coke"]["wet"],
        m_ore_frac=(mb["m_ore"] + mb["lime"]) / (mb["m_ore"] + mb["lime"] + mb["coke"]["wet"]),
        center_coke=inp["center_coke"], wall_ore=inp["wall_ore"], descent_wall=inp["descent_wall"],
        l_race=inp["l_race"], Pe_r=inp["pe_r"],
    )


def solve(p, geo):
    """Solve the 2-D model, warm-started from the last converged state of the same grid."""
    model = Furnace2D(p, geo)
    last = _CACHE.get("last")
    if last is None:                                   # first run in this browser: bundled default solution
        try:
            from .warm2d import load
            ws = load()
            if ws is not None and ws["T"].size == model.N:
                last = {"st": ws, "N": model.N}
        except Exception:                              # a missing/corrupt warm start must never break the run
            last = None
    st, how = None, "cold"
    if last is not None and last["N"] == model.N:
        st = {k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in last["st"].items()}
        st.pop("R_relax", None)
        st = model.solve(st=st, max_it=160)
        how = "warm"
        if not st["converged"] and st["hist"][-1][0] > 5.0:
            st = None
    if st is None:
        st = model.solve(max_it=260)
        how = "cold"
    dT, dt, dfs = st["hist"][-1]
    if not st["converged"] and (dT > 10.0 or dt > 10.0 or dfs > 0.01):
        _CACHE.pop("last", None)
        raise RuntimeError("The 2-D shaft model did not converge. The operating point may be outside what the "
                           "model can represent (e.g. far too much blast for the burden). Try a smaller change "
                           "of the inputs, or reset to defaults.")
    # physical sanity: a converged but meaningless state (e.g. far too much blast for the burden)
    top = model.top
    g = (st["n"][:, top] * st["phi_top"]).sum(1)
    flow = (st["n"][:, top].sum(0) + st["nN2"][top]) * st["phi_top"]
    T_top = float(np.sum(flow * st["T"][top]) / np.sum(flow)) - 273.15
    eta = g[1] / max(g[0] + g[1], 1e-9)
    if T_top > 800.0 or eta < 0.05:
        _CACHE.pop("last", None)
        raise RuntimeError(f"The 2-D shaft model gives a top gas at {T_top:.0f} °C with a gas utilisation of "
                           f"{eta * 100:.0f} %: the blast is far too large for this burden (the gas cannot be "
                           "cooled or used by so little ore). Increase the ore charge or reduce the blast.")
    _CACHE["last"] = {"st": st, "N": model.N}
    return model, st, how


def postprocess(model, st, geo, n_out=None):
    """Cross-section averages per grid row (bottom first) + 2-D fields + integrals."""
    m, p = model, model.p
    nr, nz, N = m.nr, m.nz, m.N
    R = m.rates(st)
    V = m.V
    integ = {k: float(np.sum(V * R[k])) for k in ("R1", "R2", "R3", "R4", "R5", "R6", "R7", "Rev")}
    n, n2 = st["n"], st["nN2"]
    O = n.sum(0) + n2
    # gas crossing the plane above each row = what each cell sends to the cell above (or to the top)
    up_share = np.zeros(N)
    F, ax = st["F"], m.f_axial
    out = np.zeros(N)
    upc = np.where(F >= 0, m.fa, m.fb)
    np.add.at(out, upc, np.abs(F))
    out[m.top] += np.maximum(st["Ftop"], 0)
    sel = ax & (F > 0)
    np.add.at(up_share, m.fa[sel], F[sel] / np.maximum(out[m.fa[sel]], 1e-30))
    up_share[m.top] = st["phi_top"]
    Ms = m.solid_mass(st["fs"], st["fl"], st["fw"], st["xc"])
    T, t = st["T"], st["t"]
    rows = []
    for k in range(nz):
        c = slice(k * nr, (k + 1) * nr)
        w = up_share[c]
        gk = {s_: float(np.sum(n[i, c] * w)) for i, s_ in enumerate(SP)}
        gk["N2"] = float(np.sum(n2[c] * w))
        tot = sum(gk.values())
        flow = O[c] * w
        Tg = float(np.sum(flow * T[c]) / max(np.sum(flow), 1e-9)) - 273.15
        Ts = float(np.sum(Ms[c] * t[c]) / np.sum(Ms[c])) - 273.15
        fw_ = m.FmH_t / max(np.sum(m.FmH_t), 1e-9)
        Vk = V[c]
        rows.append({
            "z": float(m.zc[k]), "depth": float(m.zf[-1] - m.zc[k]),
            "Tg": Tg, "Ts": Ts,
            "fs": float(np.sum(fw_ * st["fs"][c])), "fl": float(np.sum(fw_ * st["fl"][c])),
            "fw": float(np.mean(st["fw"][c])),
            "gas": gk, "gas_pct": {s_: v / tot * 100 for s_, v in gk.items()},
            "P": float(np.sum(Vk * st["P"][c]) / np.sum(Vk)),
            "rates": {kk: float(np.sum(Vk * R[kk][c]) / np.sum(Vk)) for kk in ("R1", "R2", "R3", "R4", "R5", "R6", "Rev")},
        })
    top, bot = m.top, m.bot
    wt = st["phi_top"]
    gas_top = {s_: float(np.sum(n[i, top] * wt)) for i, s_ in enumerate(SP)}
    gas_top["N2"] = float(np.sum(n2[top] * wt))
    ft = O[top] * wt
    T_top = float(np.sum(ft * T[top]) / np.sum(ft)) - 273.15
    fsb = float(np.sum(m.FmH_t * st["fs"][bot]) / np.sum(m.FmH_t))
    flb = float(np.sum(m.nL_t * st["fl"][bot]) / max(np.sum(m.nL_t), 1e-9)) if p["nL"] > 0 else 1.0
    field = {
        "nr": nr, "nz": nz, "xi": m.xc.tolist(), "z": m.zc.tolist(), "R": m.Rc.tolist(),
        "r": m.r.reshape(nz, nr).tolist(),
        "T": (T - 273.15).reshape(nz, nr).tolist(), "t": (t - 273.15).reshape(nz, nr).tolist(),
        "fs": st["fs"].reshape(nz, nr).tolist(),
        "CO": (n[0] / O * 100).reshape(nz, nr).tolist(), "CO2": (n[1] / O * 100).reshape(nz, nr).tolist(),
        "H2": (n[2] / O * 100).reshape(nz, nr).tolist(),
        "etaCO": (n[1] / np.maximum(n[0] + n[1], 1e-9) * 100).reshape(nz, nr).tolist(),
        "P": st["P"].reshape(nz, nr).tolist(), "Gz": st["Gz"].reshape(nz, nr).tolist(),
        "Gr": st["Gr"].reshape(nz, nr).tolist(), "G": st["G"].reshape(nz, nr).tolist(),
        "alpha": m.alpha.tolist(), "q_bot": m.q_bot.tolist(), "w_tube": m.w_tube.tolist(),
        "R2": R["R2"].reshape(nz, nr).tolist(), "R1": R["R1"].reshape(nz, nr).tolist(),
        "top_T": (T[top] - 273.15).tolist(), "top_etaCO": (n[1, top] / np.maximum(n[0, top] + n[1, top], 1e-9) * 100).tolist(),
        "top_G": (st["Ftop"] / m.A_top).tolist(),
    }
    return {
        "rows": rows, "integrals": integ, "Q_wall": st["Q_wall"],
        "T_top": T_top, "t_top": float(np.mean(st["t_top_feed"])) - 273.15,
        "T_bottom": rows[0]["Tg"], "t_bottom": rows[0]["Ts"],
        "fs_bottom": fsb, "fl_bottom": flb,
        "P_top": p["P_top"], "P_bottom": rows[0]["P"],
        "C_gasified": float(np.sum(st["xc"][bot])), "gas_top": gas_top,
        "nodes": int(N), "iterations": int(st["it"]), "converged": bool(st["converged"]),
        "residual": [float(v) for v in st["hist"][-1]],
        "params": {k: v for k, v in p.items() if isinstance(v, (int, float, bool))},
        "burden_vol": p.get("burden_vol", {}), "field": field,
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
