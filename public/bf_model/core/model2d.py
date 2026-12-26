"""Two-dimensional (r, z) steady-state model of the blast furnace above the tuyeres.

The furnace is axisymmetric.  The domain runs from the tuyere level to the
stockline and from the axis to the wall; a body-fitted grid (xi = r / R(z),
equal-area rings) follows the bosh, belly, stack and throat.

Physics, per control volume (finite volumes, upwind):

  gas flow       vectorial Ergun equation  -grad P = (a + b|G|) G,  div G = S_m
                 solved as a nonlinear pressure (Darcy-Forchheimer) equation;
                 the gas enters from the raceway ring at the bottom and leaves
                 through the burden surface at the top pressure
  burden         radial ore/coke distribution set at the stockline (central-coke
                 index); burden descends in stream tubes xi = const with a
                 wall-weighted velocity (more descent above the raceway)
  cohesive zone  where the ore is between its softening and melting temperature
                 the bed resistance is multiplied (cz_mult x ore share); below
                 the melting isotherm only coke remains.  Its shape follows from
                 the computed solid temperature field — it is a result.
  kinetics       Muchi (1967) rates R1-R7 + moisture evaporation (core/muchi.py)
                 evaluated in every cell with the local G, T, t, fs, P and the
                 local numbers of ore and coke particles
  energy         gas and solid enthalpy balances with gas-solid heat transfer
                 (Ranz), heats of reaction to the solid (as Muchi), shift heat to
                 the gas, wall loss from the wall ring

Solution: Picard iteration.  Each pass solves (1) the pressure / flow field,
(2) the four gas species as one sparse linear system (rates linearised in the
mole fractions), (3) the solid conversions by marching down each stream tube,
(4) gas and solid temperatures together as one sparse linear system.

Units follow Muchi: m, h, kmol, kcal, K, atm (the flow solver uses SI internally).
"""

import math

import numpy as np
import scipy.sparse as sps
from scipy.sparse.linalg import spsolve

from .muchi import (D_CO, D_CO2, D_H2, D_H2O, K1, K4, K5, K7, M, NEG_DH1, NEG_DH2, NEG_DH3, NEG_DH4,
                    NEG_DH5, NEG_DH6, NEG_DH7, NEG_DHEV, T0, cp_gas, effectiveness, h_gas, k1, k2, k3,
                    k4, k5, k6, mu_gas, sig, stage_heat)

SP = ("CO", "CO2", "H2", "H2O")
MW = np.array([M[s] for s in SP])
KCAL = 4.1868


class Furnace2D:
    """Grid, burden distribution and the solver state.  p: see shaft.build_params."""

    def __init__(self, p, geo, nr=10, nz=44):
        self.p = dict(p)
        q = self.p
        for k, v in dict(k_shift=1.0e3, k_evap=25.0, kin=1.0, use_P=True, k20=2.99e14, T_shift=873.0,
                         cz_mult=3.0, phi=1.0, eps_p=0.25, eps_c=0.45, eps_pL=0.20, rho_slag=2700.0,
                         rho_wus=4800.0, extra_CO_b=0.0, gamma_lambda=1.0, center_coke=0.45,
                         wall_ore=0.10, descent_wall=0.30, l_race=1.4).items():
            q.setdefault(k, v)
        self.geo = geo
        self.nr, self.nz = nr, nz
        N = nr * nz
        self.N = N
        zb, zt = geo.z_tuyere, geo.z_stockline
        self.H = zt - zb
        dz = self.H / nz
        self.dz = dz
        zc = zb + (np.arange(nz) + 0.5) * dz                     # height above hearth floor
        zf = zb + np.arange(nz + 1) * dz
        Rc = np.array([geo.radius(z) for z in zc])
        Rf = np.array([geo.radius(z) for z in zf])
        xf = np.sqrt(np.arange(nr + 1) / nr)                      # equal-area ring faces
        xc = np.sqrt((np.arange(nr) + 0.5) / nr)
        self.zc, self.zf, self.Rc, self.Rf, self.xf, self.xc = zc, zf, Rc, Rf, xf, xc
        jj, kk = np.meshgrid(np.arange(nr), np.arange(nz))
        self.j, self.k = jj.ravel(), kk.ravel()                   # c = k * nr + j
        self.V = (math.pi * Rc[self.k] ** 2 / nr) * dz            # m3 bed
        self.r = xc[self.j] * Rc[self.k]
        self.z = zc[self.k]
        self.depth = zt - self.z
        # internal radial faces (c, c+1) and axial faces (c, c+nr)
        rf = [(k * nr + j, k * nr + j + 1, 2 * math.pi * xf[j + 1] * Rc[k] * dz,
               Rc[k] * (xc[j + 1] - xc[j])) for k in range(nz) for j in range(nr - 1)]
        af = [(k * nr + j, (k + 1) * nr + j, math.pi * Rf[k + 1] ** 2 / nr, dz)
              for k in range(nz - 1) for j in range(nr)]
        faces = rf + af
        self.fa = np.array([f[0] for f in faces])
        self.fb = np.array([f[1] for f in faces])
        self.fA = np.array([f[2] for f in faces])
        self.fd = np.array([f[3] for f in faces])
        self.f_axial = np.array([0] * len(rf) + [1] * len(af), bool)
        self.top = (nz - 1) * nr + np.arange(nr)
        self.bot = np.arange(nr)
        self.A_top = math.pi * Rf[-1] ** 2 / nr
        self.A_bot = math.pi * Rf[0] ** 2 / nr
        self.wall = self.j == nr - 1
        self.A_wall = np.where(self.wall, 2 * math.pi * Rc[self.k] * dz, 0.0)
        self._burden()

    # ------------------------------------------------------------------ burden
    def _burden(self):
        p, nr = self.p, self.nr
        xc = self.xc
        ar = np.full(nr, 1.0 / nr)                                # area share of each ring
        w = 1.0 + p["descent_wall"] * xc ** 2                     # descent velocity profile
        w = w * ar / np.sum(w * ar)                               # solid volume share per tube
        Fs, Vo = p["Fs"], p["V_ore"]
        a_mean = Vo / Fs
        g = 1.0 - p["center_coke"] * np.exp(-(xc / 0.30) ** 2) + p["wall_ore"] * np.exp(-((1 - xc) / 0.15) ** 2)
        g = np.maximum(g, 0.05)
        alpha = a_mean * g / np.sum(w * g)                        # ore volume fraction per tube
        alpha = np.clip(alpha, 0.02, 0.95)
        alpha = alpha * a_mean / np.sum(w * alpha)
        self.w_tube, self.alpha = w, alpha
        ore_share = w * alpha / np.sum(w * alpha)                 # share of the ore (and flux, moisture)
        coke_share = w * (1 - alpha) / np.sum(w * (1 - alpha))
        self.ore_share, self.coke_share = ore_share, coke_share
        self.FmH_t = p["FmH"] * ore_share
        self.nL_t = p["nL"] * ore_share
        self.nW_t = p["nW"] * (ore_share * p["m_ore_frac"] + coke_share * (1 - p["m_ore_frac"]))
        self.Ms0_t = p["Ms0_ore"] * ore_share + p["Ms0_coke"] * coke_share
        eps = p["eps"]
        a = alpha[self.j]
        self.N_ore = (1 - eps) * a * 6.0 / (math.pi * p["d_ore"] ** 3)
        self.N_coke = (1 - eps) * (1 - a) * 6.0 / (math.pi * p["d_coke"] ** 3)
        self.dp_mix = 1.0 / (a / p["d_ore"] + (1 - a) / p["d_coke"])
        self.N_L = p["N_L"] * a / a_mean if p["nL"] > 0 else np.zeros(self.N)
        r_race = max(0.0, 1.0 - p["l_race"] / self.Rf[0])
        q = np.exp(-((xc - r_race) / 0.12) ** 2) + 0.08
        self.q_bot = q / q.sum()

    # ------------------------------------------------------------------ init
    def initial_state(self):
        p, N = self.p, self.N
        s = self.depth / self.H
        st = {}
        st["T"] = 480.0 + (p["T_b"] - 480.0) * s ** 1.6
        st["t"] = st["T"] - 60.0 * (1 - s) - 300.0 * s ** 6
        st["fs"] = p["fs0"] + (0.98 - p["fs0"]) * np.clip(1.3 * s, 0, 1) ** 1.2
        st["fl"] = np.clip(1.6 * s - 0.4, 0, 1)
        st["fw"] = np.clip(8 * s, 0, 1)
        st["xc"] = np.zeros(N)
        O_rem = 3 * p["FmH"] * (1 - p["fs0"])
        Cg = 0.35 * O_rem
        ind = 0.65 * O_rem * (1 - s ** 2)
        tot = np.vstack([p["nCO_b"] + 2 * Cg * (1 - s ** 3) - ind,
                         np.maximum(ind - Cg * (1 - s ** 3), 1.0),
                         p["nH2_b"] * (0.65 + 0.35 * s),
                         p["nH2_b"] * 0.35 * (1 - s) + 1.0])
        st["n"] = np.maximum(tot, 1.0) / self.nr                  # kmol/h leaving each cell
        st["nN2"] = np.full(N, p["nN2"] / self.nr)
        st["P"] = p["P_top"] + 1.2 * s
        st["G"] = np.zeros(N)
        return st

    # ------------------------------------------------------------------ gas properties
    def _props(self, st):
        n = np.maximum(st["n"], 0.0)
        O = n.sum(0) + st["nN2"]
        x = n / np.maximum(O, 1e-9)
        Mmix = (n * MW[:, None]).sum(0) / np.maximum(O, 1e-9) + st["nN2"] * M["N2"] / np.maximum(O, 1e-9)
        T = np.maximum(st["T"], 280.0)
        rho = Mmix / (22.414 * T / 273.15) * np.maximum(st["P"], 0.5)     # kg/m3 actual
        return O, x, Mmix, rho

    def _cohesive(self, t):
        p = self.p
        soft = sig((t - p["T_soft"]) / 12.0)
        melt = sig((t - p["T_melt"]) / 12.0)
        return soft * (1 - melt), melt

    # ------------------------------------------------------------------ flow field
    def flow(self, st, n_iter=5):
        p, N = self.p, self.N
        O, x, Mmix, rho = self._props(st)
        T = np.maximum(st["T"], 280.0)
        mu = mu_gas(T) / 3600.0                                    # Pa s
        eps = p["eps"]
        czw, melt = self._cohesive(st["t"])
        a_ore = self.alpha[self.j]
        dp = (1 - melt) * self.dp_mix + melt * p["d_coke"]
        mult = 1.0 + (p["cz_mult"] - 1.0) * czw * a_ore / max(np.mean(self.alpha), 1e-3)
        if "mult" in st:                                            # relax the cohesive-zone resistance
            mult = 0.7 * st["mult"] + 0.3 * mult
            dp = 0.7 * st["dp_bed"] + 0.3 * dp
        st["mult"], st["dp_bed"] = mult, dp
        A_ = mult * 150.0 * mu * (1 - eps) ** 2 / (eps ** 3 * dp ** 2 * rho)
        B_ = mult * 1.75 * (1 - eps) / (eps ** 3 * dp * rho)
        m_in = (p["nCO_b"] * M["CO"] + p["nH2_b"] * M["H2"] + p["nN2"] * M["N2"]) / 3600.0   # kg/s
        Qb = m_in * self.q_bot
        Sm = st.get("Sm", np.zeros(N))                              # kg/s from reactions
        G = st["G"].copy()
        if not np.any(G > 0):
            G = m_in / (math.pi * self.Rc[self.k] ** 2) * np.ones(N)
        Ptop = p["P_top"] * 101325.0
        fa, fb = self.fa, self.fb
        for _ in range(n_iter):
            K = 1.0 / (A_ + B_ * np.maximum(G, 1e-4))              # kg/(m2 s) per Pa/m
            Kf = 2 * K[fa] * K[fb] / (K[fa] + K[fb])
            Cf = Kf * self.fA / self.fd
            Ct = K[self.top] * self.A_top / (self.dz / 2)
            rows = np.concatenate([fa, fb, fa, fb, self.top])
            cols = np.concatenate([fa, fb, fb, fa, self.top])
            vals = np.concatenate([Cf, Cf, -Cf, -Cf, Ct])
            Amat = sps.csr_matrix((vals, (rows, cols)), shape=(N, N))
            rhs = Sm.copy()
            rhs[self.bot] += Qb
            rhs[self.top] += Ct * Ptop
            Pp = spsolve(Amat.tocsc(), rhs)
            F = Cf * (Pp[fa] - Pp[fb])                              # kg/s, + from a to b
            Ftop = Ct * (Pp[self.top] - Ptop)
            # cell mass flux magnitude
            Gz_in = np.zeros(N)
            Gz_out = np.zeros(N)
            Gr = np.zeros(N)
            ax = self.f_axial
            np.add.at(Gz_out, fa[ax], F[ax] / self.fA[ax])
            np.add.at(Gz_in, fb[ax], F[ax] / self.fA[ax])
            Gz_out[self.top] += Ftop / self.A_top
            Gz_in[self.bot] += Qb / self.A_bot
            rr = ~ax
            np.add.at(Gr, fa[rr], 0.5 * F[rr] / self.fA[rr])
            np.add.at(Gr, fb[rr], 0.5 * F[rr] / self.fA[rr])
            Gz = 0.5 * (Gz_in + Gz_out)
            Gnew = np.sqrt(Gz ** 2 + Gr ** 2)
            G = 0.6 * G + 0.4 * Gnew
        st["G"], st["Gz"], st["Gr"] = G, Gz, Gr
        st["P"] = Pp / 101325.0
        st["F"], st["Ftop"], st["Qb"] = F, Ftop, Qb
        # upwind fractions: share of each cell's outflow leaving through each face
        out = np.zeros(N)
        up = np.where(F >= 0, fa, fb)
        dn = np.where(F >= 0, fb, fa)
        np.add.at(out, up, np.abs(F))
        out[self.top] += np.maximum(Ftop, 0.0)
        st["up"], st["dn"] = up, dn
        st["phi"] = np.abs(F) / np.maximum(out[up], 1e-30)
        st["phi_top"] = np.maximum(Ftop, 0.0) / np.maximum(out[self.top], 1e-30)
        st["Tm"] = sps.csr_matrix((st["phi"], (dn, up)), shape=(N, N))
        st["dPdz_mult"] = mult

    # ------------------------------------------------------------------ kinetics
    def kinetics(self, st):
        """Linear rate coefficients in the mole fractions + explicit rates (kmol/m3/h)."""
        p = self.p
        O, x, Mmix, rho = self._props(st)
        T = np.maximum(st["T"], 280.0)
        t = np.maximum(st["t"], 280.0)
        fs = np.clip(st["fs"], 0.0, 1.0 - 1e-9)
        fl = np.clip(st["fl"], 0.0, 1.0 - 1e-9)
        fw = np.clip(st["fw"], 0.0, 1.0)
        Ptot = np.maximum(st["P"], 0.5)
        G = np.maximum(st["G"], 1e-3) * 3600.0                     # kg/m2/h
        mu = mu_gas(T)
        rho_t = 273.0 / (22.414 * t) * Mmix
        Ct = 273.0 / (22.414 * t) * (Ptot if p["use_P"] else 1.0)
        kin = p["kin"] * st.get("ramp", 1.0)

        def kf(d, Dm):
            Re = d * G / mu
            Sc = mu / (rho_t * Dm)
            return (2.0 + 0.55 * np.sqrt(Re) * Sc ** (1.0 / 3.0)) * Dm / d

        d, phi = p["d_ore"], p["phi"]
        epv = 0.53 + 0.47 * p["eps_p"]
        xi = 0.238 * p["eps_p"] + 0.04
        om = 1.0 - fs
        wm = sig((t - p["T_ore_melt"]) / 25.0)
        Kk1 = K1(t, fs)
        res1 = (1.0 / kf(d, D_CO(T)) + (d / 2.0) * (om ** (-1.0 / 3.0) - 1.0) / (D_CO(t) * epv * xi)
                + 1.0 / (om ** (2.0 / 3.0) * k1(t) * (1.0 + 1.0 / Kk1)))
        a1 = kin * (1 - wm) * math.pi * d ** 2 / phi * self.N_ore * Ct / res1
        s2 = sig((fs - 0.3333) / 0.012)
        Kk5 = (1.0 - s2) * Kk1 / K7(t) + s2 * K5(t)
        res5 = (1.0 / kf(d, D_H2(T)) + (d / 2.0) * (om ** (-1.0 / 3.0) - 1.0) / (D_H2(t) * epv * xi)
                + 1.0 / (om ** (2.0 / 3.0) * k5(t) * (1.0 + 1.0 / Kk5)))
        a5 = kin * (1 - wm) * math.pi * d ** 2 / phi * self.N_ore * Ct / res5
        dc, rc = p["d_coke"], p["rho_coke"]
        Nc = self.N_coke + self._cohesive(t)[1] * self.N_ore * (d / dc) ** 3 * 0.0
        epc = p["eps_c"]
        xic = 0.238 * epc + 0.04
        Ds2 = D_CO2(t) * epc * xic
        kk2 = k2(t, p["k20"])
        Ef = effectiveness((dc / 2.0) * np.sqrt(rc * kk2 / Ds2))
        a2 = kin * math.pi * dc ** 2 * Nc * Ct / (1.0 / kf(dc, D_CO2(T)) + 6.0 / (dc * rc * Ef * kk2 + 1e-30))
        Ds6 = 6.620e-2 * D_H2O(t)
        kk6 = k6(t)
        Ef6 = effectiveness((dc / 2.0) * np.sqrt(rc * kk6 / Ds6))
        a6 = kin * math.pi * dc ** 2 * Nc * Ct / (1.0 / kf(dc, D_H2O(T)) + 6.0 / (dc * rc * Ef6 * kk6 + 1e-30))
        CT = 273.0 / (22.414 * T)
        a7 = p["k_shift"] * sig((T - p["T_shift"]) / 30.0) * CT
        K7T = K7(T)
        # explicit: R3 (molten wustite + C), R4 (limestone), Rev (moisture)
        FmH_c = self.FmH_t[self.j]
        nFeO = 3.0 * np.maximum(FmH_c, 1e-9) * om
        Ws = p["Ws"] * self.ore_share[self.j]
        cW = nFeO / (np.maximum(Ws, 1e-6) / p["rho_slag"] + 71.85 * nFeO / p["rho_wus"])
        AV = 0.078 * 6.0 * (1.0 - p["eps"]) / dc
        R3 = kin * wm * k3(t) * AV * cW ** 2
        R3max = 3.0 * np.maximum(FmH_c, 1e-9) * om / self.V      # cannot reduce more FeO than the cell holds
        R3 = R3 / (1.0 + R3 / R3max)
        if p["nL"] > 0:
            dL = p["d_L"]
            epvL = 0.702 * p["eps_pL"] + 0.298
            xiL = epvL ** 0.41
            TL = np.where(T > 1173.0, 0.5 * (T + t), T)
            Ds4 = D_CO2(TL) * epvL * xiL
            Rp = 0.08206
            ce = K4(t) / (Rp * t)
            omL = 1.0 - fl
            res4 = (1.0 / kf(dL, D_CO2(T)) + dL * (omL ** (-1.0 / 3.0) - 1.0) / (2.0 * Ds4)
                    + 1.0 / (omL ** (2.0 / 3.0) * k4(T) * Rp * t / K4(t)))
            dc4 = ce - Ct * x[1]
            R4 = kin * math.pi * dL ** 2 * self.N_L * 0.5 * (dc4 + np.sqrt(dc4 * dc4 + 1e-8)) / res4
            R4max = self.nL_t[self.j] * (1.0 - fl) / (self.V / self.dz)
            R4 = R4 / (1.0 + R4 / (R4max + 1e-12))
        else:
            R4 = np.zeros(self.N)
        if p["nW"] > 0:
            vol_tube = p["Fs"] * self.w_tube[self.j]
            Rev = p["k_evap"] * (1.0 - fw) * (self.nW_t[self.j] / vol_tube) * sig((t - 373.0) / 8.0)
        else:
            Rev = np.zeros(self.N)
        return dict(a1=a1, K1=Kk1, a5=a5, K5=Kk5, a2=a2, a6=a6, a7=a7, K7=K7T,
                    R3=R3, R4=R4, Rev=Rev, x=x, O=O, Mmix=Mmix, rho=rho)

    def rates(self, st, kc=None):
        kc = kc or self.kinetics(st)
        x = kc["x"]
        R1 = kc["a1"] * (kc["K1"] * x[0] - x[1]) / (1 + kc["K1"])
        R5 = kc["a5"] * (kc["K5"] * x[2] - x[3]) / (1 + kc["K5"])
        R2 = kc["a2"] * x[1]
        R6 = kc["a6"] * x[3]
        R7 = kc["a7"] * (x[0] * x[3] - x[1] * x[2] / kc["K7"])
        return dict(R1=R1, R2=R2, R3=kc["R3"], R4=kc["R4"], R5=R5, R6=R6, R7=R7, Rev=kc["Rev"])

    def _radial_dispersion(self, st, per_mole):
        """Sparse Laplacian-like operator for radial dispersion between neighbouring rings.

        per_mole=False: heat, conductance k_er A / d with k_er = c_p G d_p / Pe_r  (kcal/h/K)
        per_mole=True : species, conductance D_er C_tot A / d with D_er = u d_p / Pe_r (kmol/h)
        """
        p, N = self.p, self.N
        rr = ~self.f_axial
        a, b = self.fa[rr], self.fb[rr]
        Gh = np.maximum(st["G"], 1e-3) * 3600.0                       # kg/m2/h
        dp = st.get("dp_bed", self.dp_mix)
        Pe = p.get("Pe_r", 10.0)
        if per_mole:
            O, x, Mmix, rho = self._props(st)
            coef = Gh * dp / Pe / Mmix                              # kmol/m/h   (= u dp/Pe * C_tot)
        else:
            n = np.maximum(st["n"], 0.0)
            T = np.maximum(st["T"], 280.0)
            cpg = np.array([cp_gas(s_, T) for s_ in SP])
            mass = (n * MW[:, None]).sum(0) + st["nN2"] * M["N2"]
            cpm = ((n * cpg).sum(0) + st["nN2"] * cp_gas("N2", T)) / mass
            coef = cpm * Gh * dp / Pe                               # kcal/m/h/K
        cf = 2 * coef[a] * coef[b] / (coef[a] + coef[b]) * self.fA[rr] / self.fd[rr]
        L = sps.csr_matrix((np.concatenate([cf, cf, -cf, -cf]),
                            (np.concatenate([a, b, a, b]), np.concatenate([a, b, b, a]))), shape=(N, N))
        return L

    # ------------------------------------------------------------------ species
    def _bottom_gas(self, st):
        p = self.p
        b = self.bot
        fsb = np.clip(st["fs"][b], 0, 1)
        flb = np.clip(st["fl"][b], 0, 1)
        extra = (p["extra_CO_b"] + np.sum(3.0 * self.FmH_t * (1.0 - fsb))
                 + 2.0 * np.sum(self.nL_t * (1.0 - flb)))
        nb = np.array([p["nCO_b"] + extra, 0.0, p["nH2_b"], 0.0])
        return nb[:, None] * self.q_bot[None, :], p["nN2"] * self.q_bot

    def _transport_matrix(self, st):
        """T such that inflow_to_c = sum_u T[c, u] * outflow_u (cell -> cell); built in flow()."""
        if "Tm" not in st:
            st["Tm"] = sps.csr_matrix((st["phi"], (st["dn"], st["up"])), shape=(self.N, self.N))
        return st["Tm"]

    def species(self, st, kc):
        N = self.N
        V = self.V
        O = np.maximum(kc["O"], 1e-6)
        x = kc["x"]
        Tm = self._transport_matrix(st)
        I = sps.identity(N, format="csr")
        nb, n2b = self._bottom_gas(st)
        # N2: inert
        n2 = np.zeros(N)
        rhs2 = np.zeros(N)
        rhs2[self.bot] = n2b
        n2 = spsolve((I - Tm).tocsc(), rhs2) if st.get("n2_for") is not Tm else st["nN2"]
        st["n2_for"] = Tm
        # coefficients d(gen_i)/d(n_k) = V * c_ik / O  (gen in kmol/h)
        c = np.zeros((4, 4, N))
        e1 = kc["a1"] / (1 + kc["K1"])
        c[0, 0] -= e1 * kc["K1"]; c[0, 1] += e1                    # noqa: E702  CO   -R1
        c[1, 0] += e1 * kc["K1"]; c[1, 1] -= e1                    # noqa: E702  CO2  +R1
        e5 = kc["a5"] / (1 + kc["K5"])
        c[2, 2] -= e5 * kc["K5"]; c[2, 3] += e5                    # noqa: E702  H2   -R5
        c[3, 2] += e5 * kc["K5"]; c[3, 3] -= e5                    # noqa: E702  H2O  +R5
        c[1, 1] -= kc["a2"]; c[0, 1] += 2 * kc["a2"]               # noqa: E702  R2
        c[3, 3] -= kc["a6"]; c[0, 3] += kc["a6"]; c[2, 3] += kc["a6"]   # noqa: E702  R6
        # R7 linearised around the current fractions (Newton)
        a7, K7T = kc["a7"], kc["K7"]
        dR7 = np.array([a7 * x[3], -a7 * x[2] / K7T, -a7 * x[1] / K7T, a7 * x[0]])
        R7c = a7 * (x[0] * x[3] - x[1] * x[2] / K7T) - (dR7 * x).sum(0)
        sgn7 = np.array([-1.0, 1.0, 1.0, -1.0])
        for i in range(4):
            for kk in range(4):
                c[i, kk] += sgn7[i] * dR7[kk]
        expl = np.array([kc["R3"] + sgn7[0] * R7c, kc["R4"] + sgn7[1] * R7c,
                         sgn7[2] * R7c, kc["Rev"] + sgn7[3] * R7c])
        Ld = (self._radial_dispersion(st, per_mole=True) @ sps.diags(1.0 / O)).tocoo()
        Tc = Tm.tocoo()
        cells = np.arange(N)
        rows, cols, vals = [], [], []
        for i in range(4):
            off = i * N
            rows += [cells + off, Tc.row + off, Ld.row + off]
            cols += [cells + off, Tc.col + off, Ld.col + off]
            vals += [np.ones(N), -Tc.data, Ld.data]
            for kk in range(4):
                rows.append(cells + off)
                cols.append(cells + kk * N)
                vals.append(-V * c[i, kk] / O)
        Amat = sps.csc_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))),
                              shape=(4 * N, 4 * N))
        rhs = (V * expl).copy()
        rhs[:, self.bot] += nb
        n = spsolve(Amat, rhs.ravel()).reshape(4, N)
        return np.maximum(n, 1e-6), n2

    # ------------------------------------------------------------------ solids
    def solids(self, st, R):
        """March down each stream tube; returns updated conversions."""
        p, nr, nz = self.p, self.nr, self.nz
        V = self.V.reshape(nz, nr)
        fs = np.empty((nz, nr)); fl = np.empty((nz, nr)); fw = np.empty((nz, nr)); xc = np.empty((nz, nr))  # noqa: E702
        dfs = (V * (R["R1"] + R["R3"] + R["R5"]).reshape(nz, nr)) / (3.0 * np.maximum(self.FmH_t, 1e-9))
        dfl = (V * R["R4"].reshape(nz, nr)) / np.maximum(self.nL_t, 1e-9) if p["nL"] > 0 else 0.0 * V
        dfw = (V * R["Rev"].reshape(nz, nr)) / np.maximum(self.nW_t, 1e-9) if p["nW"] > 0 else 0.0 * V
        dxc = V * (R["R2"] + R["R3"] + R["R6"]).reshape(nz, nr)
        a = np.full(nr, p["fs0"]); b = np.zeros(nr); c = np.zeros(nr); d = np.zeros(nr)  # noqa: E702
        for k in range(nz - 1, -1, -1):
            a = np.minimum(a + dfs[k], 1.0); b = np.minimum(b + dfl[k], 1.0)                  # noqa: E702
            c = np.minimum(c + dfw[k], 1.0); d = d + dxc[k]                                    # noqa: E702
            fs[k], fl[k], fw[k], xc[k] = a, b, c, d
        return fs.ravel(), fl.ravel(), fw.ravel(), xc.ravel()

    def solid_mass(self, fs, fl, fw, xc):
        p = self.p
        j = self.j
        return (self.Ms0_t[j] - 48.0 * self.FmH_t[j] * (fs - p["fs0"]) - 44.01 * self.nL_t[j] * fl
                - 18.015 * self.nW_t[j] * fw - 12.011 * xc)

    # ------------------------------------------------------------------ energy
    def energy(self, st, kc, R, beta=0.0):
        p, N, nr = self.p, self.N, self.nr
        V = self.V
        T = np.maximum(st["T"], 280.0)
        t = np.maximum(st["t"], 280.0)
        n = st["n"]
        n2 = st["nN2"]
        fs = st["fs"]
        # gas-solid heat transfer coefficient per m3 bed (Ranz, as Muchi Eq. 81)
        cpg = np.array([cp_gas(s, T) for s in SP])                 # kcal/kmol/K
        cpN2 = cp_gas("N2", T)
        mass = (n * MW[:, None]).sum(0) + n2 * M["N2"]
        cp_mass = ((n * cpg).sum(0) + n2 * cpN2) / mass
        mu = mu_gas(T)
        Gh = np.maximum(st["G"], 1e-3) * 3600.0
        kg = 2.0e-4 * T ** 0.8 * 3.6 / 4.1868
        czw, melt = self._cohesive(t)
        dp = (1 - melt) * self.dp_mix + melt * p["d_coke"]
        Re = dp * Gh / mu
        Pr = cp_mass * mu / kg
        hp = (2.0 + 0.6 * np.sqrt(Re) * Pr ** (1.0 / 3.0)) * kg / dp
        ha = 6.0 * (1.0 - p["eps"]) * hp / dp                       # kcal/m3/h/K
        # gas generated at the solid / consumed from the gas (kmol/m3/h)
        gen = np.array([2 * R["R2"] + R["R3"] + R["R6"], R["R1"] + R["R4"], R["R6"], R["R5"] + R["Rev"]])
        cons = np.array([R["R1"], R["R2"], R["R5"], R["R6"]])
        hT = np.array([h_gas(s, T) for s in SP])
        ht = np.array([h_gas(s, t) for s in SP])
        H_gen = V * (gen * ht).sum(0)
        H_cons = V * (cons * hT).sum(0)
        q4 = (R["R1"] * stage_heat(fs, NEG_DH1) + R["R5"] * stage_heat(fs, NEG_DH5) + R["R2"] * NEG_DH2
              + R["R3"] * NEG_DH3 + R["R4"] * NEG_DH4 + R["R6"] * NEG_DH6 + R["Rev"] * NEG_DHEV)
        # ---- gas rows: sum_i n_i cp_i T_c - sum_u phi n_u cp_u T_u + (haV + UA) T_c - haV t_c = rhs
        ncp = (n * cpg).sum(0) + n2 * cpN2                          # kcal/h/K of each cell's outflow
        hN2 = h_gas("N2", T)
        nh = (n * hT).sum(0) + n2 * hN2                             # enthalpy flow out at T*
        U = p["U"] * self.A_wall
        Tm = self._transport_matrix(st)
        I = sps.identity(N, format="csr")
        tau_g = beta * (ncp + ha * V)                               # false-transient damping
        Agg = sps.diags(ncp + ha * V + U + tau_g) - Tm @ sps.diags(ncp) + self._radial_dispersion(st, per_mole=False)
        Ags = sps.diags(-ha * V)
        lin = ncp * T - nh                                          # linearisation constant per cell outflow
        rhs_g = lin - Tm @ lin + H_gen - H_cons + V * NEG_DH7 * R["R7"] + U * p["Tw"] + tau_g * T
        nb, n2b = self._bottom_gas(st)
        Tb = p["T_b"]
        hb = (nb * np.array([h_gas(s, Tb) for s in SP])[:, None]).sum(0) + n2b * h_gas("N2", Tb)
        rhs_g[self.bot] += hb
        # ---- solid rows (march down each tube): Ms_out hs(t_c) - Ms_in hs(t_up) = V(ha(T-t) + q4 + cons_h - gen_h)
        Ms = self.solid_mass(st["fs"], st["fl"], st["fw"], st["xc"])
        Cs = p["cs_a"] + p["cs_b"] * t
        hs = p["cs_a"] * (t - T0) + 0.5 * p["cs_b"] * (t ** 2 - T0 ** 2)
        Ms_in = np.empty(N)
        above = self.k < self.nz - 1
        Ms_in[above] = Ms[np.arange(N)[above] + nr]
        Ms_in[~above] = self.Ms0_t[self.j[~above]]
        rhs_s = np.zeros(N)
        tau_s = beta * (Ms * Cs + ha * V)
        diag = Ms * Cs + ha * V + tau_s
        rhs_s += Ms * (Cs * t - hs) + V * q4 + H_cons - H_gen + tau_s * t
        # upstream solid (cell above): + Ms_in hs(t_up) ~ Ms_in (hs* + Cs* (t_up - t*))
        idx = np.arange(N)
        up = idx[above] + nr
        Cs_up, hs_up, t_up = Cs[up], hs[up], t[up]
        rhs_s[above] += Ms_in[above] * (hs_up - Cs_up * t_up)
        t_feed = p["t_feed"]
        Ttop_gas = T[self.top]
        t_in_top = Ttop_gas - p["gamma_lambda"] * (Ttop_gas - t_feed)
        hs_in = p["cs_a"] * (t_in_top - T0) + 0.5 * p["cs_b"] * (t_in_top ** 2 - T0 ** 2)
        rhs_s[self.top] += Ms_in[self.top] * hs_in
        Ass_main = sps.diags(diag) - sps.csr_matrix((Ms_in[above] * Cs_up, (idx[above], up)), shape=(N, N))
        Asg = sps.diags(-ha * V)
        Amat = sps.bmat([[Agg, Ags], [Asg, Ass_main]], format="csc")
        sol = spsolve(Amat, np.concatenate([rhs_g, rhs_s]))
        st["ha"] = ha
        st["Q_wall"] = float(np.sum(U * (sol[:N] - p["Tw"]))) * KCAL
        return sol[:N], sol[N:], t_in_top

    _AKEYS = (("T", 100.0), ("t", 100.0), ("fs", 1.0), ("fl", 1.0), ("fw", 1.0), ("xc", 1000.0))

    def _pack(self, st):
        parts = [st[k] / sc for k, sc in self._AKEYS]
        parts.append((st["n"] / 1000.0).ravel())
        return np.concatenate(parts)

    def _unpack(self, st, x):
        N = self.N
        i = 0
        for k, sc in self._AKEYS:
            st[k] = x[i:i + N] * sc
            i += N
        st["n"] = np.maximum(x[i:i + 4 * N].reshape(4, N) * 1000.0, 1e-6)
        st["T"] = np.clip(st["T"], 280.0, 2600.0)
        st["t"] = np.clip(st["t"], 280.0, 2600.0)
        for k in ("fs", "fl", "fw"):
            st[k] = np.clip(st[k], 0.0, 1.0)

    @staticmethod
    def _relax_rates(st, R, w=0.4, store=False):
        """Blend the rates with those of the previous pass (damps the melting / direct-reduction cycle)."""
        old = st.get("R_relax")
        if old is None:
            out = R
        else:
            out = {k: (1 - w) * old[k] + w * R[k] for k in R}
        if store:
            st["R_relax"] = out
        return out

    # ------------------------------------------------------------------ driver
    def solve(self, st=None, max_it=220, tol_T=1.5, tol_f=1e-3, verbose=False, ramp_its=30):
        cold = st is None
        st = st or self.initial_state()
        st.setdefault("Sm", np.zeros(self.N))
        self.flow(st, n_iter=6)
        hist = []
        conv = False
        R = None
        t_top = None
        AX, AF = [], []                                             # Anderson history
        for it in range(max_it):
            x0 = self._pack(st)
            st["ramp"] = min(1.0, 0.1 + 0.9 * it / ramp_its) if cold else 1.0
            beta = max(0.3, 3.0 * (1 - it / 40)) if cold else 0.5
            kc = self.kinetics(st)
            n, n2 = self.species(st, kc)
            st["n"] = 0.4 * st["n"] + 0.6 * n
            st["nN2"] = n2
            kc = self.kinetics(st)
            R = self._relax_rates(st, self.rates(st, kc))
            fs, fl, fw, xc = self.solids(st, R)
            dfs = np.max(np.abs(fs - st["fs"]))
            ws = 0.35
            for key, val in (("fs", fs), ("fl", fl), ("fw", fw), ("xc", xc)):
                st[key] = (1 - ws) * st[key] + ws * val
            kc = self.kinetics(st)
            R = self._relax_rates(st, self.rates(st, kc), store=True)
            T, t, t_top = self.energy(st, kc, R, beta=beta)
            T = np.clip(T, 280.0, 2600.0)
            t = np.clip(t, 280.0, 2600.0)
            dT = np.max(np.abs(T - st["T"]))
            dt = np.max(np.abs(t - st["t"]))
            st["T"], st["t"] = T, t
            gen_mass = self.V * (12.011 * (R["R2"] + R["R3"] + R["R6"]) + 16.0 * (R["R1"] + R["R5"] + R["R3"])
                                 + 44.01 * R["R4"] + 18.015 * R["Rev"]) / 3600.0
            st["Sm"] = 0.5 * st["Sm"] + 0.5 * gen_mass
            # Anderson acceleration of the whole Picard pass (after the kinetic ramp)
            if st["ramp"] >= 1.0 and it >= 2:
                x1 = self._pack(st)
                fk = x1 - x0
                AX.append(x0); AF.append(fk)
                if len(AX) > 6:
                    AX.pop(0); AF.pop(0)
                if len(AX) >= 3:
                    dF = np.array([AF[i + 1] - AF[i] for i in range(len(AF) - 1)]).T
                    dX = np.array([AX[i + 1] - AX[i] for i in range(len(AX) - 1)]).T
                    try:
                        gam = np.linalg.lstsq(dF, fk, rcond=None)[0]
                        xa = x1 - (dX + dF) @ gam
                        if np.all(np.isfinite(xa)):
                            self._unpack(st, 0.5 * xa + 0.5 * x1)
                    except np.linalg.LinAlgError:
                        AX, AF = [], []
            self.flow(st, n_iter=1)
            hist.append((dT, dt, dfs))
            if verbose:
                print(f"it {it:3d}  dT {dT:8.3f}  dt {dt:8.3f}  dfs {dfs:.2e}  T[{st['T'].min()-273:.0f},{st['T'].max()-273:.0f}]"
                      f" t[{st['t'].min()-273:.0f},{st['t'].max()-273:.0f}] fs_bot {st['fs'][self.bot].mean():.3f}"
                      f" Ttop {st['T'][self.top].mean()-273:.0f} Pb {st['P'][self.bot].mean():.2f} ramp {st['ramp']:.2f}")
            if st["ramp"] >= 1.0 and dT < tol_T and dt < tol_T and dfs < tol_f:
                conv = True
                break
        self.flow(st, n_iter=4)
        kc = self.kinetics(st)                                      # species consistent with the final flow field
        st["n"], st["nN2"] = self.species(st, kc)
        st["it"], st["converged"], st["hist"] = it + 1, conv, hist
        st["R"] = R
        st["t_top_feed"] = t_top
        return st
