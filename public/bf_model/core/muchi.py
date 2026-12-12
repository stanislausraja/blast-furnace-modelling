"""Muchi (1967) one-dimensional steady-state model of the blast-furnace
upper zone (stockline -> tuyere level).

Reference: I. Muchi, "Mathematical Model of Blast Furnace",
Trans. ISIJ 7 (1967) 223-237.  Equation numbers in comments refer to it.

Units follow the paper: m, h, kgmol (kmol), kcal, K.  Gas species are
tracked as molar flow rates (kmol/h, positive upward) instead of the
paper's mole fractions + total volume flow; this is algebraically
equivalent (N2 is inert) and keeps the C, H, O balances exact.

State vector y (z measured downward from the stockline):
  0 T    gas temperature (K)
  1 t    solid temperature (K)
  2 fs   fractional reduction of iron oxide (0 = all Fe2O3, 1 = Fe)
  3 fl   fractional decomposition of limestone
  4 fw   fraction of charge moisture evaporated
  5 xc   coke carbon gasified above z (kmol C/h)    [R2 + R3 + R6]
  6 nCO  7 nCO2  8 nH2  9 nH2O   gas molar flows (kmol/h, upward)
  10 P   gas pressure (atm, absolute)

Reactions (rates per m3 of bed, kmol/m3/h):
  R1  Fe-oxides + CO  -> ... + CO2         Eq. 6   (t <= 1673 K)
  R2  C + CO2 -> 2CO  (solution loss)      Eq. 23
  R3  FeO(l) + C -> Fe(l) + CO             Eq. 31  (t >  1673 K)
  R4  CaCO3 -> CaO + CO2                   Eq. 41
  R5  Fe-oxides + H2 -> ... + H2O          Eq. 48
  R6  C + H2O -> CO + H2                   Eq. 56
  R7  CO + H2O <-> CO2 + H2  (near-equilibrium, Eq. 63; fast relaxation)
  Rev evaporation of charge moisture (added; not in Muchi)

Deviations from the paper (documented in the UI):
  * Energy balances are written with species sensible enthalpies and
    heats of reaction at 298 K; all heterogeneous reaction heat goes to
    the solid (alpha' = ... = 1, as assumed by Muchi), R7 heat to the gas.
  * R7 is a fast first-order relaxation toward Eq. 63 instead of an
    algebraic equilibrium correction (Eq. 77), switched off below ~600 degC
    where the water-gas shift is kinetically frozen (otherwise all H2O made
    by H2 reduction would be shifted back to H2 at the stockline).
  * Gas concentrations in the rate laws use the local pressure
    (use_P=True, default); Muchi used 1 atm (273/22.4t).
  * Eq. 25 (k2, solution loss) is printed with a pre-exponential factor of
    2.99e3, which gives a negligible rate; k20 = 2.99e14 is used instead
    (calibrated, user-adjustable).
  * K5 (Eqs. 52, 54) is the FeO/Fe equilibrium; Muchi applies it at all
    stages, which makes R5 run backwards over hematite.  Below f_s = 1/3 we use
    K_H2 = K1 / K7 (same stage equilibria as for CO, via the shift reaction).
  * D_CO uses T^1.78 at all temperatures (Eq. 12 would make D jump 4x
    at 848 K).
  * The R1 -> R3 switch at 1673 K and the stage switches of K1 / heats
    of reaction are smoothed with logistic blends so the BVP solver
    sees continuous right-hand sides.
"""
import numpy as np
from scipy.integrate import solve_bvp

RG = 1.987          # kcal/kmol/K
T0 = 298.15         # enthalpy reference, K
NV = 11
IDX = dict(T=0, t=1, fs=2, fl=3, fw=4, xc=5, nCO=6, nCO2=7, nH2=8, nH2O=9, P=10)

# Molar masses (kg/kmol)
M = dict(CO=28.01, CO2=44.01, H2=2.016, H2O=18.015, N2=28.013)

# ---- gas heat capacities (kcal/kmol/K), from Eq. 78 (Kelley form) ----
# cp = a + b T - c/T^2
CP = dict(N2=(6.50, 1.00e-3, 0.0), CO=(7.10, 1.20e-3, 0.0),
          CO2=(10.50, 2.40e-3, 2.0e5), H2=(6.62, 0.81e-3, 0.0),
          H2O=(7.16, 2.58e-3, 0.0))


def cp_gas(sp, T):
    a, b, c = CP[sp]
    return a + b * T - c / T ** 2


def h_gas(sp, T):
    """Sensible enthalpy above 298.15 K (kcal/kmol)."""
    a, b, c = CP[sp]
    return a * (T - T0) + 0.5 * b * (T ** 2 - T0 ** 2) + c * (1.0 / T - 1.0 / T0)


def sig(x):
    return 0.5 * (1.0 + np.tanh(0.5 * np.clip(x, -60, 60)))


# --------------------------------------------------------------------------
# Kinetic / thermodynamic sub-models
# --------------------------------------------------------------------------

def D_CO(T):            # Eq. 8 (m2/h)
    return 2.592e-6 * T ** 1.78


def D_CO2(T):           # Eq. 24
    return 2.236e-6 * T ** 1.78


def D_H2(T):            # Eq. 49
    return 3.960e-6 * T ** 1.78


def D_H2O(T):           # Eq. 57
    return 1.500e-6 * T ** 1.78


def mu_gas(T):          # Eq. 74, kg/m/h
    return 4.960e-3 * T ** 1.5 / (T + 103.0)


def K1(t, fs):
    """Eqs. 14-18: CO2/CO equilibrium ratio for the current oxide stage."""
    w_hi = sig((t - 848.0) / 8.0)
    s1 = sig((fs - 0.1111) / 0.012)     # past hematite stage
    s2 = sig((fs - 0.3333) / 0.012)     # past magnetite stage
    lnK_hem = 4.91 + 6235.0 / t
    # low T (<848 K): only two regions
    lnK_low = (1 - s1) * lnK_hem + s1 * (-0.7625 + 543.3 / t)
    lnK_high = (1 - s1) * lnK_hem + s1 * ((1 - s2) * (2.13 - 2050.0 / t)
                                          + s2 * (-2.642 + 2164.0 / t))
    return np.exp((1 - w_hi) * lnK_low + w_hi * lnK_high)


def K5(t):
    """Eqs. 52, 54 (H2O/H2)."""
    w = sig((t - 848.0) / 8.0)
    return np.exp((1 - w) * (8.883 - 8475.0 / t) + w * (1.0837 - 1737.2 / t))


def k1(t):              # Eq. 13, m/h
    return 347.0 * np.exp(-3460.0 / t)


def k2(t, k20=2.99e14):  # Eq. 25, m3/kg/h
    # Printed as 2.99e3, which makes solution loss vanish at all furnace
    # temperatures (contradicting Muchi's own discussion of R2).  The
    # pre-exponential factor is therefore a calibrated input (default 2.99e14).
    return k20 * np.exp(-80000.0 / (RG * t))


def k3(t):              # Eq. 32, m4/kmol/h
    return 4.66e4 * np.exp(-53300.0 / (RG * t))


def k4(T):              # Eq. 45, m/h
    return 5.47e6 * np.exp(-40000.0 / (RG * T))


def K4(t):              # Eq. 46, atm
    return 10.0 ** (-8202.5 / t + 7.0099)


def k5(t):              # Eqs. 51, 53, m/h
    w = sig((t - 848.0) / 8.0)
    return t * ((1 - w) * 102.78 * np.exp(-14900.0 / (RG * t))
                + w * 82.50 * np.exp(-15300.0 / (RG * t)))


def k6(t):              # Eq. 61, m3/kg/h
    return 4.83e4 * t * np.exp(-17311.0 / t)


def K7(T):              # Eq. 63, (CO2*H2)/(CO*H2O)
    return np.exp(4355.0 / T - 3.8207)


def effectiveness(m):   # Eq. 26
    m = np.maximum(m, 1e-6)
    return np.where(m < 1e-3, 1.0, 3.0 * (m / np.tanh(m) - 1.0) / m ** 2)


# Heats of reaction  (-dH at 298 K, kcal/kmol of the reference gas)
NEG_DH1 = (7.88e3, -7.12e3, 5.45e3)      # hem->mag, mag->wus, wus->Fe (per CO)
NEG_DH5 = (2.8e3, -16.1e3, -6.5e3)       # same stages, per H2
NEG_DH2 = -40.8e3                        # per CO2
NEG_DH3 = -31.13e3                       # per CO
NEG_DH4 = -42.5e3                        # per CO2
NEG_DH6 = -31.5e3                        # per CO
NEG_DH7 = 9.84e3                         # per CO2 formed
NEG_DHEV = -10.52e3                      # evaporation at 298 K, per H2O


def stage_heat(fs, table):
    s1 = sig((fs - 0.1111) / 0.012)
    s2 = sig((fs - 0.3333) / 0.012)
    return (1 - s1) * table[0] + s1 * ((1 - s2) * table[1] + s2 * table[2])


# --------------------------------------------------------------------------
# Model
# --------------------------------------------------------------------------

class MuchiModel:
    """Parameters (dict p) -- all in paper units:

    geometry: H (m, stockline->tuyere), prof_z, prof_D (arrays, z downward)
    solids  : Fs (m3 bed/h), Ms0 (kg/h solids charged, dry+moisture),
              FmH (kmol Fe2O3-equivalent /h), fs0, nL (kmol CaCO3/h),
              nW (kmol H2O/h charge moisture), cs_a, cs_b (Cs = a + b t, kcal/kg/K)
    bed     : eps, dp (mean m), d_ore, d_coke, d_L, N_ore, N_coke, N_L (1/m3 bed),
              rho_coke (kg/m3 particle), eps_p (ore porosity), eps_c (coke)
              Ws (slag kg/h), rho_slag, rho_wus
    gas BC  : nCO_b, nH2_b, nN2, T_b, extra_CO_b (from lower zone, added via BC)
    top BC  : t_feed (K), gamma_lambda (Eq. 89), P_top (atm)
    wall    : U (kcal/m2/h/K), Tw (K)
    misc    : k_shift (1/h), k_evap (1/h), T_soft, T_melt (K), cz_mult (Ergun
              multiplier in cohesive zone), kin (global rate multiplier)
    """

    def __init__(self, p):
        self.p = dict(p)
        q = self.p
        q.setdefault('k_shift', 1.0e3)
        q.setdefault('k_evap', 25.0)
        q.setdefault('kin', 1.0)
        q.setdefault('use_P', True)
        q.setdefault('k20', 2.99e14)
        q.setdefault('T_shift', 873.0)          # below ~600 degC the shift is frozen
        q.setdefault('cz_mult', 3.0)
        q.setdefault('T_soft', 1473.0)
        q.setdefault('T_melt', 1653.0)
        q.setdefault('T_ore_melt', 1673.0)      # Muchi: ore melts at 1400 degC
        q.setdefault('t_feed', 298.15)
        q.setdefault('phi', 1.0)
        q.setdefault('eps_p', 0.25)
        q.setdefault('eps_c', 0.45)
        q.setdefault('eps_pL', 0.20)
        q.setdefault('rho_slag', 2700.0)
        q.setdefault('rho_wus', 4800.0)
        q.setdefault('extra_CO_b', 0.0)
        q.setdefault('gamma_lambda', 1.0)
        self.prof_z = np.asarray(q['prof_z'], float)
        self.prof_D = np.asarray(q['prof_D'], float)

    # geometry
    def D(self, z):
        return np.interp(z, self.prof_z, self.prof_D)

    def A(self, z):
        return np.pi * self.D(z) ** 2 / 4.0

    # ------------------------------------------------------------------
    def rates(self, z, y):
        """All reaction rates (kmol/m3 bed/h) and helper quantities."""
        p = self.p
        T = np.maximum(y[0], 250.0)
        t = np.maximum(y[1], 250.0)
        fs = np.clip(y[2], 0.0, 1.0 - 1e-9)
        fl = np.clip(y[3], 0.0, 1.0 - 1e-9)
        fw = np.clip(y[4], 0.0, 1.0)
        nCO = np.maximum(y[6], 0.0)
        nCO2 = np.maximum(y[7], 0.0)
        nH2 = np.maximum(y[8], 0.0)
        nH2O = np.maximum(y[9], 0.0)
        Ptot = np.maximum(y[10], 0.5)
        nN2 = p['nN2']
        ntot = nCO + nCO2 + nH2 + nH2O + nN2
        x, yy, w, v = nCO / ntot, nCO2 / ntot, nH2 / ntot, nH2O / ntot

        A = self.A(z)
        eps = p['eps']
        kin = p['kin']
        # gas properties
        mass_flow = (nCO * M['CO'] + nCO2 * M['CO2'] + nH2 * M['H2']
                     + nH2O * M['H2O'] + nN2 * M['N2'])            # kg/h
        G = mass_flow / A                                          # kg/m2/h
        mu = mu_gas(T)
        Mmix = mass_flow / ntot
        rho_t = 273.0 / (22.414 * t) * Mmix                         # kg/m3 @1 atm, t
        # gas concentration at solid temperature: Muchi uses 1 atm (273/22.4t);
        # use_P = True scales with the local pressure (physically correct)
        Ct = 273.0 / (22.414 * t) * (Ptot if p['use_P'] else 1.0)

        def kf(d, Dm):
            Re = d * G / mu
            Sc = mu / (rho_t * Dm)
            Sh = 2.0 + 0.55 * np.sqrt(Re) * Sc ** (1.0 / 3.0)       # Eq. 7
            return Sh * Dm / d

        # ---------------- R1 : indirect reduction by CO (Eq. 6) ----------
        d = p['d_ore']
        N = p['N_ore']
        phi = p['phi']
        epv = 0.53 + 0.47 * p['eps_p']                               # Eq. 10
        xi = 0.238 * p['eps_p'] + 0.04                               # Eq. 11
        Dco = D_CO(T)
        Ds1 = D_CO(t) * epv * xi                                     # Eq. 9
        Kk1 = K1(t, fs)
        x_e = (x + yy) / (1.0 + Kk1)
        om = 1.0 - fs
        res1 = (1.0 / kf(d, Dco) + (d / 2.0) * (om ** (-1.0 / 3.0) - 1.0) / Ds1
                + 1.0 / (om ** (2.0 / 3.0) * k1(t) * (1.0 + 1.0 / Kk1)))
        R1 = np.pi * d ** 2 / phi * N * Ct * (x - x_e) / res1

        # ---------------- R5 : indirect reduction by H2 (Eq. 48) ---------
        Ds5 = D_H2(t) * epv * xi
        # Eqs. 52/54 are the FeO/Fe equilibrium; for the hematite and magnetite
        # stages use K_H2 = K_CO / K7 (thermodynamically consistent with Eqs. 14-18, 63)
        s2 = sig((fs - 0.3333) / 0.012)
        Kk5 = (1.0 - s2) * Kk1 / K7(t) + s2 * K5(t)
        w_e = (w + v) / (1.0 + Kk5)
        res5 = (1.0 / kf(d, D_H2(T)) + (d / 2.0) * (om ** (-1.0 / 3.0) - 1.0) / Ds5
                + 1.0 / (om ** (2.0 / 3.0) * k5(t) * (1.0 + 1.0 / Kk5)))
        R5 = np.pi * d ** 2 / phi * N * Ct * (w - w_e) / res5

        # melting switch (Muchi: ore melts at 1673 K; R1 -> R3)
        wm = sig((t - p['T_ore_melt']) / 12.0)

        # ---------------- R2 : solution loss (Eq. 23) ---------------------
        dc = p['d_coke']
        Nc = p['N_coke']
        rc = p['rho_coke']
        epc = p['eps_c']
        xic = 0.238 * epc + 0.04
        Ds2 = D_CO2(t) * epc * xic                                   # Eq. 28
        kk2 = k2(t, p['k20'])
        m2 = (dc / 2.0) * np.sqrt(rc * kk2 / Ds2)                     # Eq. 27
        Ef = effectiveness(m2)
        R2 = (np.pi * dc ** 2 * Nc * Ct * yy
              / (1.0 / kf(dc, D_CO2(T)) + 6.0 / (dc * rc * Ef * kk2 + 1e-30)))

        # ---------------- R3 : direct reduction of molten wustite (Eq. 31)
        FmH = p['FmH']
        nFeO = 3.0 * FmH * om                                        # kmol FeO/h
        cW = nFeO / (p['Ws'] / p['rho_slag'] + 71.85 * nFeO / p['rho_wus'])   # Eq. 33
        AV = 0.078 * 6.0 * (1.0 - eps) / dc                          # Eq. 35
        R3 = wm * k3(t) * AV * cW ** 2

        R1 = (1.0 - wm) * R1

        # ---------------- R4 : limestone (Eq. 41) -------------------------
        if p['nL'] > 0:
            dL = p['d_L']
            NL = p['N_L']
            epvL = 0.702 * p['eps_pL'] + 0.298                       # Eq. 43
            xiL = epvL ** 0.41                                       # Eq. 44
            TL = np.where(T > 1173.0, 0.5 * (T + t), T)
            Ds4 = D_CO2(TL) * epvL * xiL                             # Eq. 42
            Rp = 0.08206                                             # atm m3/kmol/K
            ce = K4(t) / (Rp * t)                                    # eq. CO2 conc.
            c = Ct * yy
            omL = 1.0 - fl
            res4 = (1.0 / kf(dL, D_CO2(T)) + dL * (omL ** (-1.0 / 3.0) - 1.0) / (2.0 * Ds4)
                    + 1.0 / (omL ** (2.0 / 3.0) * k4(T) * Rp * t / K4(t)))
            dc4 = ce - c
            drive = 0.5 * (dc4 + np.sqrt(dc4 * dc4 + 1e-8))           # smooth max(ce - c, 0)
            R4 = np.pi * dL ** 2 * NL * drive / res4
            # calcination is so fast once ce > c that it would form a mm-thin front;
            # cap it so it spreads over >= ~1 m of bed (keeps the BVP well conditioned)
            R4max = p['nL'] * (1.0 - fl) / (A * 1.0)
            R4 = R4 / (1.0 + R4 / (R4max + 1e-12))
        else:
            R4 = np.zeros_like(T)

        # ---------------- R6 : C + H2O (Eq. 56) ----------------------------
        Ds6 = 6.620e-2 * D_H2O(t)                                     # Eq. 60
        kk6 = k6(t)
        m6 = (dc / 2.0) * np.sqrt(rc * kk6 / Ds6)                     # Eq. 58
        Ef6 = effectiveness(m6)
        R6 = (np.pi * dc ** 2 * Nc * Ct * v
              / (1.0 / kf(dc, D_H2O(T)) + 6.0 / (dc * rc * Ef6 * kk6 + 1e-30)))

        # ---------------- R7 : water-gas shift, relaxed to Eq. 63 ----------
        CT = 273.0 / (22.414 * T)
        # catalysed by iron oxides; kinetically frozen in the cold upper shaft
        R7 = p['k_shift'] * sig((T - p['T_shift']) / 30.0) * CT * (x * v - yy * w / K7(T))

        # ---------------- evaporation of charge moisture ---------------------
        if p['nW'] > 0:
            Rev = p['k_evap'] * (1.0 - fw) * (p['nW'] / p['Fs']) * sig((t - 373.0) / 8.0)
        else:
            Rev = np.zeros_like(T)

        R1, R2, R3, R4, R5, R6 = (kin * R1, kin * R2, kin * R3, kin * R4,
                                  kin * R5, kin * R6)
        return dict(T=T, t=t, fs=fs, fl=fl, x=x, y=yy, w=w, v=v, ntot=ntot,
                    R1=R1, R2=R2, R3=R3, R4=R4, R5=R5, R6=R6, R7=R7, Rev=Rev,
                    G=G, mu=mu, A=A, mass_flow=mass_flow, P=Ptot, Mmix=Mmix)

    # ------------------------------------------------------------------
    def rhs(self, z, y):
        p = self.p
        r = self.rates(z, y)
        T, t, A = r['T'], r['t'], r['A']
        R1, R2, R3, R4, R5, R6, R7, Rev = (r[k] for k in
                                           ('R1', 'R2', 'R3', 'R4', 'R5', 'R6', 'R7', 'Rev'))
        fs = r['fs']
        # species produced (+) in the gas per m3 bed per h, split into what
        # comes FROM the solid (gen) and what goes TO the solid (cons).
        genCO = 2 * R2 + R3 + R6
        genCO2 = R1 + R4
        genH2 = R6
        genH2O = R5 + Rev
        consCO = R1
        consCO2 = R2
        consH2 = R5
        consH2O = R6
        netCO = genCO - consCO - R7
        netCO2 = genCO2 - consCO2 + R7
        netH2 = genH2 - consH2 + R7
        netH2O = genH2O - consH2O - R7

        dy = np.zeros_like(y)
        # gas flows are upward: N(z) = N(z+dz) + net*A*dz
        dy[6] = -A * netCO
        dy[7] = -A * netCO2
        dy[8] = -A * netH2
        dy[9] = -A * netH2O

        FmH = p['FmH']
        dy[2] = A * (R1 + R3 + R5) / (3.0 * FmH)                    # Eq. 68
        dy[3] = A * R4 / p['nL'] if p['nL'] > 0 else 0.0 * T        # Eq. 69
        dy[4] = A * Rev / p['nW'] if p['nW'] > 0 else 0.0 * T
        dy[5] = A * (R2 + R3 + R6)

        # ---- heat transfer gas -> solid (Eq. 81, q3 of Eq. 66) ----
        dp = p['dp']
        k_g = 2.0e-4 * T ** 0.8 * 3.6 / 4.1868 * 1.0                 # rough gas conductivity kcal/m/h/K
        # Ranz (Eq. 81): Nu = 2 + 0.6 Re^0.5 Pr^(1/3)
        Cg_mass = self._cp_mix_mass(y, T)
        Re = dp * r['G'] / r['mu']
        Pr = Cg_mass * r['mu'] / k_g
        hp = (2.0 + 0.6 * np.sqrt(Re) * Pr ** (1.0 / 3.0)) * k_g / dp
        q3 = 6.0 * (1.0 - p['eps']) * hp * (T - t) / (p.get('phi_h', 1.0) * dp)

        D = self.D(z)
        wall = np.pi * D * p['U'] * (T - p['Tw'])

        nN2 = p['nN2']
        nCO, nCO2, nH2, nH2O = (np.maximum(y[i], 0.0) for i in (6, 7, 8, 9))
        NCp = (nCO * cp_gas('CO', T) + nCO2 * cp_gas('CO2', T) + nH2 * cp_gas('H2', T)
               + nH2O * cp_gas('H2O', T) + nN2 * cp_gas('N2', T))
        gen_dh = (genCO * (h_gas('CO', T) - h_gas('CO', t))
                  + genCO2 * (h_gas('CO2', T) - h_gas('CO2', t))
                  + genH2 * (h_gas('H2', T) - h_gas('H2', t))
                  + genH2O * (h_gas('H2O', T) - h_gas('H2O', t)))
        dy[0] = (A * q3 + A * gen_dh + wall - A * NEG_DH7 * R7) / NCp

        # ---- solid energy ----
        q4 = (R1 * stage_heat(fs, NEG_DH1) + R5 * stage_heat(fs, NEG_DH5)
              + R2 * NEG_DH2 + R3 * NEG_DH3 + R4 * NEG_DH4 + R6 * NEG_DH6
              + Rev * NEG_DHEV)
        gen_h = (genCO * h_gas('CO', t) + genCO2 * h_gas('CO2', t)
                 + genH2 * h_gas('H2', t) + genH2O * h_gas('H2O', t))
        cons_h = (consCO * h_gas('CO', T) + consCO2 * h_gas('CO2', T)
                  + consH2 * h_gas('H2', T) + consH2O * h_gas('H2O', T))
        q5 = (genCO * M['CO'] + genCO2 * M['CO2'] + genH2 * M['H2'] + genH2O * M['H2O']
              - consCO * M['CO'] - consCO2 * M['CO2'] - consH2 * M['H2'] - consH2O * M['H2O'])
        Ms = self.solid_mass(y)
        Cs = p['cs_a'] + p['cs_b'] * t
        hs = p['cs_a'] * (t - T0) + 0.5 * p['cs_b'] * (t ** 2 - T0 ** 2)
        dy[1] = A * (q3 + q4 - gen_h + cons_h + q5 * hs) / (Ms * Cs)

        # ---- pressure (Ergun, Eq. 74, SI) ----
        Gs = r['G'] / 3600.0
        mu_si = r['mu'] / 3600.0
        Pp = np.maximum(y[10], 0.5)
        rho_act = r['Mmix'] / (22.414 * T / 273.15) * Pp
        eps = p['eps']
        Re_e = dp * Gs / mu_si
        fk = 1.75 + 150.0 * (1.0 - eps) / Re_e
        czw = sig((t - p['T_soft']) / 10.0) * (1.0 - sig((t - p['T_melt']) / 10.0))
        mult = 1.0 + (p['cz_mult'] - 1.0) * czw
        dPdz = mult * fk * (1.0 - eps) * Gs ** 2 / (eps ** 3 * dp * rho_act)   # Pa/m
        dy[10] = dPdz / 101325.0
        return dy

    def _cp_mix_mass(self, y, T):
        nN2 = self.p['nN2']
        n = [np.maximum(y[i], 0.0) for i in (6, 7, 8, 9)]
        sp = ('CO', 'CO2', 'H2', 'H2O')
        num = sum(n[i] * cp_gas(sp[i], T) for i in range(4)) + nN2 * cp_gas('N2', T)
        mass = sum(n[i] * M[sp[i]] for i in range(4)) + nN2 * M['N2']
        return num / mass

    def solid_mass(self, y):
        """Solid mass flow (kg/h) from conversion state variables."""
        p = self.p
        fs = y[2]
        return (p['Ms0'] - 16.0 * 3.0 * p['FmH'] * (fs - p['fs0'])
                - 44.01 * p['nL'] * y[3] - 18.015 * p['nW'] * y[4] - 12.011 * y[5])

    # ------------------------------------------------------------------
    def bc(self, ya, yb):
        p = self.p
        T0g = ya[0]
        # Eq. 89: t0 = T0 - gamma*lambda (T0 - t_f)
        t_top = T0g - p['gamma_lambda'] * (T0g - p['t_feed'])
        # Residual FeO / CaCO3 reaching the tuyeres is reduced / calcined in the
        # lower zone; their CO joins the bottom gas.
        extra = (p['extra_CO_b'] + 3.0 * p['FmH'] * (1.0 - yb[2]) * p.get('lower_red', 1.0)
                 + 2.0 * p['nL'] * (1.0 - yb[3]))
        return np.array([
            ya[1] - t_top,
            ya[2] - p['fs0'],
            ya[3] - 0.0,
            ya[4] - 0.0,
            ya[5] - 0.0,
            ya[10] - p['P_top'],
            yb[0] - p['T_b'],
            yb[6] - (p['nCO_b'] + extra),
            yb[7] - 0.0,
            yb[8] - p['nH2_b'],
            yb[9] - 0.0,
        ])

    # ------------------------------------------------------------------
    def initial_guess(self, z):
        p = self.p
        H = p['H']
        s = z / H
        y = np.zeros((NV, z.size))
        Tt = 480.0
        y[0] = Tt + (p['T_b'] - Tt) * s ** 1.6
        y[1] = y[0] - 60.0 * (1 - s) - 300.0 * s ** 6
        y[2] = p['fs0'] + (0.98 - p['fs0']) * np.clip(1.3 * s, 0, 1) ** 1.2
        y[3] = np.clip(1.6 * s - 0.4, 0, 1)
        y[4] = np.clip(8 * s, 0, 1)
        O_removed = 3 * p['FmH'] * (1 - p['fs0'])
        Cg = 0.35 * O_removed
        y[5] = Cg * s ** 3
        nCO_b = p['nCO_b']
        # CO consumed by indirect reduction above z, CO2 produced
        ind = 0.65 * O_removed * (1 - s ** 2)
        y[6] = nCO_b + Cg * (1 - s ** 3) * 2 - ind
        y[7] = ind - Cg * (1 - s ** 3) + p['nL'] * np.clip(1 - s, 0, 1)
        y[8] = p['nH2_b'] * (0.65 + 0.35 * s)
        y[9] = p['nH2_b'] * 0.35 * (1 - s) + p['nW'] * (1 - np.clip(8 * s, 0, 1))
        y[10] = p['P_top'] + 1.2 * s
        return y

    def solve(self, n_mesh=80, tol=2e-3, max_nodes=20000, y_guess=None, z_guess=None,
              verbose=0):
        H = self.p['H']
        if y_guess is None:
            z = np.linspace(0.0, H, n_mesh)
            y0 = self.initial_guess(z)
        else:
            z, y0 = z_guess, y_guess
        sol = solve_bvp(self.rhs, self.bc, z, y0, tol=tol, max_nodes=max_nodes,
                        verbose=verbose)
        return sol

    def solve_continuation(self, steps=(0.05, 0.2, 0.5, 1.0), verbose=0, **kw):
        """Continuation in the kinetic multiplier (paper's shooting is unstable)."""
        kin_target = self.p['kin']
        sol = None
        for s in steps:
            self.p['kin'] = s * kin_target
            if sol is None:
                sol = self.solve(verbose=verbose, **kw)
            else:
                z = coarse_mesh(self.p['H'])
                sol = self.solve(y_guess=sol.sol(z), z_guess=z, verbose=verbose, **kw)
            if verbose:
                print(f'  kin={self.p["kin"]:.3g}: status={sol.status} nodes={sol.x.size} '
                      f'msg={sol.message}')
        self.p['kin'] = kin_target
        return sol


def coarse_mesh(H, n=150):
    """Uniform mesh with extra points near the stockline (drying / heating front)
    and the tuyeres (melting, raceway-gas boundary)."""
    u = np.linspace(0.0, 1.0, n)
    s_top = 0.08 * u[:30] ** 2
    s_mid = np.linspace(0.08, 0.92, n - 60)
    s_bot = 1.0 - 0.08 * u[:30][::-1] ** 2
    s = np.unique(np.concatenate([s_top, s_mid, s_bot]))
    return s * H


def solve_warm(model, cache=None, tol=1e-2, verbose=0):
    """Solve, re-using a previous solution as the initial guess when available.

    The previous dense solution is resampled on a coarse mesh: solve_bvp only
    ever adds nodes, so restarting from its refined mesh makes the mesh (and
    the run time) grow from one run to the next.  Falls back to continuation
    in the kinetic multiplier from scratch."""
    H = model.p['H']
    if cache is not None:
        z = coarse_mesh(H)
        y0 = cache['sol'](z / H * cache['H'])
        sol = model.solve(y_guess=y0, z_guess=z, tol=tol, verbose=verbose, max_nodes=6000)
        if sol.status == 0:
            return sol, 'warm'
    sol = model.solve_continuation(steps=(0.25, 1.0), tol=tol, verbose=verbose, n_mesh=50, max_nodes=6000)
    if sol.status != 0:
        sol = model.solve_continuation(steps=(0.05, 0.2, 0.5, 1.0), tol=tol, verbose=verbose, n_mesh=80,
                                       max_nodes=12000)
    return sol, 'cold'
