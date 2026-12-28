"""Formula sheet: the equations behind each key performance indicator.

No inputs and no calculation of its own: one table per topic, each row
giving the equation used in the code, what it yields, the inputs that move
it and the KPIs it feeds.  Kept in step with the sections it describes.
"""

from ..core.schema import Section, table

COLS = ["Formula", "Gives", "Inputs that move it", "KPI affected"]

TOPICS = [
    ("1 · Geometry and productivity", [
        ["V = ∫ π·R(z)² dz", "Volume of the furnace between two heights", "Diameters and heights of hearth, bosh, belly, stack, throat", "Inner / working volume"],
        ["V_working = V(z_tuyere → z_stockline)", "Working volume", "Hearth height, stockline depth, profile", "Working volume, capacity"],
        ["Q_cap = productivity_benchmark × V_working", "Benchmark hot-metal output (t/d)", "Benchmark productivity, geometry", "Benchmark capacity"],
        ["productivity_model = Q_HM / V_working", "Productivity of the given charge (t/m³·d)", "Charge, geometry", "Productivity, capacity utilisation"],
    ], "Volumes are integrated along the inner profile R(z); the working volume runs from the tuyere level to the stockline."),
    ("2 · Mass balance", [
        ["HM = (Fe_in − Fe_slag − Fe_dust) / x_Fe", "Hot-metal production", "Ore tonnages and Fe contents, Fe to slag, dust", "Hot metal production"],
        ["x_Fe = 1 − (C + Si + Mn + P + S)_HM", "Iron fraction of hot metal", "Hot-metal targets C, Si, Mn, P, S", "Hot metal production"],
        ["C_coke = C_top gas + C_HM + C_dust − C_PCI", "Carbon the coke must bring (closing term)", "PCI rate and C, hot-metal C, ηCO from the 2-D model", "Coke rate"],
        ["coke_dry = C_coke / %C_coke", "Dry coke rate", "Coke C / ash / moisture", "Coke rate, fuel rate"],
        ["fuel rate = coke + PCI", "Total fuel per tonne", "PCI rate, everything that moves the coke", "Fuel rate"],
        ["CO + 2·CO₂ = O_blast + O_H₂O + O_fuel + O_ore − O_to H₂O", "Oxygen in the top gas", "Blast, O₂ enrichment, moisture, ore oxygen", "Top gas composition"],
        ["ηCO = CO₂ / (CO + CO₂);  ηH₂ = H₂O / (H₂ + H₂O)", "Gas utilisation", "Kinetics and temperatures of the 2-D model", "ηCO, ηH₂, coke rate"],
        ["r_d = O(FeO→Fe) by carbon / O(FeO→Fe) total", "Degree of direct reduction", "Reserve-zone temperature, ore reducibility", "r_d, coke rate"],
        ["B2 = CaO / SiO₂", "Slag basicity", "Ore, flux and ash chemistry", "Slag basicity"],
        ["N₂,top = N₂,blast + N_coke + N_PCI", "Nitrogen in the top gas", "Blast volume, O₂ enrichment", "Top gas volume and composition"],
        ["closure = (in − out) / in", "Mass balance check", "—", "Mass balance closure"],
    ], "The coke rate is an output: it is the carbon that closes the carbon balance for the gas utilisation predicted by the 2-D model, found by iteration (start 360 kg/tHM, stop below 0.2 % change)."),
    ("3 · Energy balance and raceway", [
        ["Q_supply = Q_demand + Q_loss  (Hess, reference 25 °C)", "Heat balance; losses are the closing term", "Fuel, blast temperature, burden", "Heat supply, heat losses"],
        ["ΔH_r = Σ ΔH_f(products) − Σ ΔH_f(reactants)", "Reaction heats", "Composition of charge and products", "Heat demand"],
        ["Σ n_i·h_i(RAFT) = H_blast + H_coke + H_PCI − ΔH_comb", "Raceway adiabatic flame temperature", "Hot-blast T, O₂ enrichment, moisture, PCI rate", "RAFT"],
        ["T_gas,tuyere = (1 − η)·RAFT + η·t_coke  (Muchi Eq. 92)", "Gas temperature entering the shaft", "RAFT, raceway-coke temperature", "Gas T at tuyere level"],
        ["Q_loss = Q_wall,shaft (2-D) + Q_lower", "Split of the heat losses", "Wall heat-transfer coefficient", "Heat losses"],
    ], "RAFT and the bosh gas set the gas that enters the 2-D shaft model."),
    ("4 · Gas flow and pressure (2-D)", [
        ["−∇p = (a + b·|G|)·G", "Vectorial Ergun equation", "Particle sizes, voidage, gas T and p", "Pressure field, Δp"],
        ["a = 150·μ(1−ε)² / (ε³·d_p²·ρ) · m_cz;  b = 1.75·(1−ε) / (ε³·d_p·ρ) · m_cz", "Viscous and inertial resistance", "Ore/coke share, voidage, cohesive-zone factor", "Δp, gas distribution"],
        ["∇·G = S_m", "Gas mass balance with reaction source", "Reaction rates", "Gas flow field"],
        ["∇·(K∇p) = −S_m,  K = 1/(a + b|G|)", "Pressure equation solved on the grid", "As above", "Blast pressure, shaft Δp"],
        ["p_blast = p_top + Δp_shaft", "Blast pressure", "Top pressure, bed resistance", "Blast pressure"],
    ], "Gas takes the path of least resistance: a coke-rich centre draws the gas to the axis."),
    ("5 · Burden distribution and cohesive zone", [
        ["g(ξ) = 1 − c·e^−(ξ/0.30)² + w·e^−((1−ξ)/0.15)²,  α ∝ g", "Radial ore share", "Central coke index c, ore at the wall w", "Gas distribution, radial profiles"],
        ["v_s(ξ) ∝ 1 + b·ξ²", "Burden descent velocity", "Descent excess at the wall b", "Residence time, fields"],
        ["1/d_p = α/d_ore + (1−α)/d_coke", "Mean particle size of the bed", "Ore and coke sizes, ore share", "Ergun resistance"],
        ["softening: t = t_soft;  melting: t = t_melt", "Cohesive-zone boundaries (isotherms)", "Softening and melting temperatures", "Cohesive zone apex / root"],
        ["m_cz = 1 + (m − 1)·w_cz(t)·α/ᾱ", "Extra resistance in the cohesive zone", "Cohesive-zone resistance factor", "Δp, gas distribution"],
    ], "ξ = r/R(z): 0 at the axis, 1 at the wall."),
    ("6 · Heat transfer", [
        ["h_p = (2 + 0.6·Re^½·Pr^⅓)·k_g / d_p  (Ranz)", "Gas–particle heat-transfer coefficient", "Gas flux, particle size", "Gas–solid temperature gap"],
        ["h_a = 6(1−ε)·h_p / d_p", "Heat transfer per m³ of bed", "Voidage, particle size", "Temperature fields, top gas T"],
        ["k_er = c_p·G·d_p / Pe_r,  Pe_r = 10", "Radial dispersion", "Gas flux, particle size", "Radial temperature profiles"],
        ["q_wall = U·A_w·(T − T_w)", "Wall heat loss (outer ring)", "Wall heat-transfer coefficient U", "Heat losses, wall temperature"],
        ["TRZ: T_gas − t_solid < 50 K and 750 < t_solid < 1100 °C", "Thermal reserve zone (rows of the mean profile)", "Everything that sets the temperature field", "TRZ temperature and height range"],
    ], ""),
    ("7 · Reduction kinetics (Muchi 1967)", [
        ["R1 = π d² N_ore C_t (x_CO − x_CO*) / [1/k_f + (d/2)((1−f)^−⅓ − 1)/D_e + 1/((1−f)^⅔·k₁(1 + 1/K₁))]", "Indirect reduction by CO (unreacted core)", "Ore size and porosity, temperature, gas composition", "ηCO, f_s, coke rate"],
        ["R5: same form with H₂", "Indirect reduction by H₂", "PCI and blast moisture (H₂)", "ηH₂, H₂ share of reduction"],
        ["R2: C + CO₂ → 2 CO (solution loss)", "Coke gasification", "Temperature, coke reactivity, rate constant", "Solution loss carbon, r_d, coke rate"],
        ["R3: FeO(l) + C → Fe + CO", "Direct reduction of molten wüstite", "Melting temperature, f_s at the cohesive zone", "r_d, coke rate"],
        ["k = k₀·exp(−E / RT)", "Temperature dependence of each rate (Arrhenius)", "Local temperature", "Where each reaction happens"],
        ["ΔG° = 170 700 − 174.5·T  J/mol", "Boudouard equilibrium C + CO₂ ⇌ 2 CO", "Temperature, pressure", "CO/CO₂ low in the furnace"],
        ["f_s = O removed / O in the ore", "Fractional reduction (11 % magnetite, 33 % wüstite)", "All of the above", "f_s at tuyere level, indirect reduction"],
    ], "Rates are evaluated in every 2-D cell at its local gas flux, temperatures, pressure and particle numbers."),
    ("8 · Rist diagram", [
        ["μ = (C_tuyere + C_DR + H₂) / Fe", "Slope of the operating line (reductant per Fe)", "Coke, PCI, H₂, r_d", "Rist slope μ"],
        ["y = μ·x − y_b,  y_b = C_tuyere / Fe", "Operating line (oxygen balance)", "Blast oxygen", "Rist diagram"],
        ["μ_min = (y_W + y_b) / x_W,  W = (1.29, 1.05)", "Minimum slope through the wüstite point", "Blast oxygen", "Shaft efficiency μ_min/μ"],
    ], "W uses the textbook wüstite–iron point."),
    ("9 · Economics", [
        ["cost/t = Σ price_i × consumption_i + fixed", "Cost per tonne of hot metal", "Prices, coke and PCI rates, ore tonnages", "Cost per tonne"],
        ["credit/t = slag × p_slag + LHV_top gas × export % × p_top gas", "By-product credits", "Slag rate, top gas, prices", "Margin, break-even"],
        ["margin/t = p_HM + credit − cost", "Margin per tonne", "Hot-metal price, all of the above", "Margin per tonne"],
        ["break-even = cost − credit", "Hot-metal price with zero margin", "All costs and credits", "Break-even price"],
        ["profit/yr = margin × Q_HM × operating days", "Annual profit", "Production basis, operating days", "Annual profit"],
    ], "LHV of the top gas: CO 12.63 MJ/Nm³, H₂ 10.78 MJ/Nm³."),
]


def compute(inp, ctx):
    return {}


def report(inp, ctx):
    return {
        "kpis": [],
        "tables": [table(title, COLS, rows, note=note) for title, rows, note in TOPICS],
        "charts": [],
        "warnings": [],
    }


SECTION = Section("formulas", "Formulas",
                  "The equations behind each key performance indicator: what they give, the inputs that move "
                  "them and the KPIs they feed.", compute, report, [], "book")
