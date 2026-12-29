"""Formula sheet: the equations behind each key performance indicator.

No inputs and no calculation of its own.  report() returns "formula_sheet":
topics, each with numbered equations written in LaTeX (rendered in the page
with KaTeX), what each one gives, the inputs that move it and the KPIs it
feeds.  Kept in step with the sections it describes.
"""

from ..core.schema import Section


def eq(name, tex, gives, inputs, kpi, where=""):
    return {"name": name, "tex": tex, "gives": gives, "inputs": inputs, "kpi": kpi, "where": where}


TOPICS = [
    ("Geometry and productivity",
     "Volumes are integrated along the inner profile R(z) of the furnace.", [
        eq("Volume between two heights", r"V = \int_{z_1}^{z_2} \pi\, R(z)^2 \, dz",
           "Inner and working volume", "Diameters and heights of hearth, bosh, belly, stack and throat",
           "Inner volume, working volume"),
        eq("Working volume", r"V_{w} = V\!\left(z_{\text{tuyere}} \rightarrow z_{\text{stockline}}\right)",
           "Volume from the tuyere level to the stockline", "Hearth height, stockline depth, profile",
           "Working volume, capacity"),
        eq("Benchmark capacity", r"Q_{\text{cap}} = P_{\text{bench}} \cdot V_{w}",
           "Hot-metal output expected from the volume (t/d)", "Benchmark productivity, geometry",
           "Benchmark capacity", r"P_{\text{bench}} = \text{benchmark productivity, t/(m}^3\cdot\text{d)}"),
        eq("Productivity of the charge", r"P = \dfrac{Q_{HM}}{V_{w}}",
           "Productivity of the given charge (t/m³·d)", "Charge, geometry", "Productivity, capacity utilisation"),
    ]),
    ("Mass balance",
     "The coke rate is an output: the carbon that closes the carbon balance for the gas utilisation "
     "predicted by the 2-D model, found by iteration (start 360 kg/tHM, stop below 0.2 % change).", [
        eq("Hot-metal production", r"\dot m_{HM} = \dfrac{Fe_{\text{in}} - Fe_{\text{slag}} - Fe_{\text{dust}}}{x_{Fe}}",
           "Hot metal (t/h)", "Ore tonnages and Fe contents, Fe to slag, dust", "Hot metal production"),
        eq("Iron fraction of hot metal", r"x_{Fe} = 1 - \left(C + Si + Mn + P + S\right)_{HM}",
           "Mass fraction of Fe in the hot metal", "Hot-metal targets", "Hot metal production"),
        eq("Carbon balance (coke)", r"C_{\text{coke}} = C_{\text{top gas}} + C_{HM} + C_{\text{dust}} - C_{PCI}",
           "Carbon the coke must bring (closing term)", "PCI rate and carbon, hot-metal C, ηCO of the 2-D model",
           "Coke rate"),
        eq("Coke rate", r"\text{coke}_{\text{dry}} = \dfrac{C_{\text{coke}}}{w_{C,\text{coke}}}",
           "Dry coke per tonne of hot metal", "Carbon, ash and moisture of the coke", "Coke rate, fuel rate"),
        eq("Fuel rate", r"FR = \text{coke} + PCI",
           "Total fuel per tonne of hot metal", "PCI rate and everything that moves the coke", "Fuel rate"),
        eq("Oxygen balance of the gas",
           r"n_{CO} + 2\,n_{CO_2} = O_{\text{blast}} + O_{H_2O} + O_{\text{fuel}} + O_{\text{ore}} - O_{\rightarrow H_2O}",
           "Oxygen carried by the top gas", "Blast, O₂ enrichment, moisture, ore oxygen", "Top gas composition"),
        eq("Gas utilisation",
           r"\eta_{CO} = \dfrac{CO_2}{CO + CO_2} \qquad \eta_{H_2} = \dfrac{H_2O}{H_2 + H_2O}",
           "How far the reducing gas has been used", "Kinetics and temperatures of the 2-D model",
           "ηCO, ηH₂, coke rate"),
        eq("Degree of direct reduction",
           r"r_d = \dfrac{O_{FeO \rightarrow Fe}\ \text{removed by carbon}}{O_{FeO \rightarrow Fe}\ \text{total}}",
           "Share of wüstite reduced by carbon", "Reserve-zone temperature, ore reducibility", "r_d, coke rate"),
        eq("Slag basicity", r"B_2 = \dfrac{CaO}{SiO_2}",
           "Binary basicity of the slag", "Ore, flux and ash chemistry", "Slag basicity"),
        eq("Nitrogen in the top gas", r"N_{2,\text{top}} = N_{2,\text{blast}} + N_{\text{coke}} + N_{PCI}",
           "Nitrogen passes through unchanged", "Blast volume, O₂ enrichment", "Top gas volume and composition"),
        eq("Mass-balance closure", r"\varepsilon_m = \dfrac{\sum \dot m_{\text{in}} - \sum \dot m_{\text{out}}}{\sum \dot m_{\text{in}}}",
           "Check of the whole balance", "—", "Mass balance closure"),
    ]),
    ("Energy balance and raceway",
     "Hess's law with 25 °C as reference; the heat losses are the closing term.", [
        eq("Heat balance", r"Q_{\text{supply}} = Q_{\text{demand}} + Q_{\text{loss}}",
           "Heat losses (closing term)", "Fuel, blast temperature, burden", "Heat supply, heat losses"),
        eq("Heat of reaction", r"\Delta H_r = \sum \Delta H_f^{\circ}(\text{products}) - \sum \Delta H_f^{\circ}(\text{reactants})",
           "Reaction heats of the balance", "Composition of charge and products", "Heat demand"),
        eq("Raceway adiabatic flame temperature",
           r"\sum_i n_i\, h_i(T_{RAFT}) = H_{\text{blast}} + H_{\text{coke}} + H_{PCI} - \Delta H_{\text{comb}}",
           "RAFT", "Hot-blast temperature, O₂ enrichment, moisture, PCI rate", "RAFT"),
        eq("Gas entering the shaft (Muchi Eq. 92)",
           r"T_{g,\text{tuyere}} = (1-\eta)\, T_{RAFT} + \eta\, t_{\text{coke}}",
           "Gas temperature at tuyere level", "RAFT, raceway-coke temperature", "Gas T at tuyere level"),
        eq("Split of the heat losses", r"Q_{\text{loss}} = Q_{\text{wall,shaft}}^{\,2\text{-D}} + Q_{\text{lower}}",
           "Shaft wall loss and the rest", "Wall heat-transfer coefficient", "Heat losses"),
    ]),
    ("Tuyeres and raceway",
     "The raceway depth sets the ring from which the gas enters the 2-D shaft model.", [
        eq("Blast velocity at the tuyere nose",
           r"u_t = \dfrac{\dot V_N \cdot \dfrac{T_b}{273.15} \cdot \dfrac{1.013}{p_b}}{n_t \cdot \pi D_t^2 / 4}",
           "Actual gas velocity leaving the tuyeres", "Blast volume, O₂, moisture, blast T, number and diameter of tuyeres",
           "Blast velocity, raceway depth", r"\dot V_N = \text{blast volume (Nm}^3\text{/s)},\ p_b = \text{blast pressure (bar abs)}"),
        eq("Blast kinetic energy", r"E_k = \tfrac{1}{2}\, \dfrac{\dot m_b}{n_t}\, u_t^2",
           "Kinetic energy per tuyere (kJ/s)", "Blast mass flow, tuyere velocity", "Blast kinetic energy"),
        eq("Raceway depth (Tamura et al. 1987)",
           r"D_R = \dfrac{5.00\, D_t\, u_t^2 \sqrt{P_b + 1}}{\rho_c\, d_p\, (T_b + 273)}",
           "Raceway penetration (m)", "Tuyere diameter, blast velocity and pressure, coke density and size, blast T",
           "Raceway depth, gas distribution",
           r"P_b\ \text{in kgf/cm}^2\ \text{gauge},\ T_b\ \text{in}\ ^{\circ}\text{C}"),
        eq("Raceway / hearth area ratio", r"n = 1 - \left(\dfrac{D_h - 2 D_R}{D_h}\right)^2",
           "Share of the hearth cross-section covered by the raceway ring", "Raceway depth, hearth diameter",
           "Area ratio n (good operation 0.45–0.50, Sugisaki et al. 1979)"),
    ]),
    ("Slag properties and sulphur", "Equilibrium estimates; real hearths stay below equilibrium.", [
        eq("Optical basicity", r"\Lambda = \dfrac{\sum x_i\, n_{O,i}\, \Lambda_i}{\sum x_i\, n_{O,i}}",
           "Basicity of the slag on one scale", "Slag composition", "Optical basicity, sulphide capacity",
           r"x_i = \text{mole fraction},\ n_{O,i} = \text{O atoms per oxide}"),
        eq("Viscosity (Riboud)", r"\eta = A\, T \exp\!\left(\dfrac{B}{T}\right)",
           "Slag viscosity (Pa·s)", "CaO + MgO + FeO + MnO and Al₂O₃ mole fractions, temperature", "Slag viscosity",
           r"\ln A = -19.81 + 1.73 X_{CaO^*} - 35.76 X_{Al_2O_3},\ B = 31140 - 23896 X_{CaO^*} + 68833 X_{Al_2O_3}"),
        eq("Sulphide capacity (Sosinsky & Sommerville)", r"\log C_S = \dfrac{22690 - 54640\,\Lambda}{T} + 43.6\,\Lambda - 25.2",
           "Ability of the slag to take up sulphur", "Optical basicity, temperature", "Sulphide capacity"),
        eq("Sulphur partition", r"\log L_S = \log C_S + \log f_S - \log a_O - \dfrac{770}{T} + 1.30",
           "L_S = (%S)/[%S]", "Sulphide capacity, hot-metal composition, CO pressure", "Sulphur partition",
           r"a_O = \dfrac{p_{CO}}{K\, h_C},\ \log K = \dfrac{1160}{T} + 2.003"),
        eq("Sulphur in hot metal", r"[\%S] = \dfrac{100\, S_{\text{tot}}}{m_{HM} + L_S\, m_{\text{slag}}}",
           "Predicted hot-metal sulphur", "Sulphur input, slag rate, L_S", "Predicted hot metal S"),
    ]),
    ("Gas flow and pressure (2-D)",
     "Gas takes the path of least resistance: a coke-rich centre draws the gas to the axis.", [
        eq("Vectorial Ergun equation", r"-\nabla p = \left(a + b\,\lvert \mathbf{G} \rvert\right)\mathbf{G}",
           "Pressure gradient from the gas mass flux", "Particle sizes, voidage, gas T and p", "Pressure field, Δp"),
        eq("Viscous and inertial coefficients",
           r"a = \dfrac{150\,\mu (1-\varepsilon)^2}{\varepsilon^3 d_p^2\, \rho}\, m_{cz} \qquad b = \dfrac{1.75\,(1-\varepsilon)}{\varepsilon^3 d_p\, \rho}\, m_{cz}",
           "Bed resistance", "Ore/coke share, voidage, cohesive-zone factor", "Δp, gas distribution",
           r"\varepsilon = \text{voidage},\ d_p = \text{particle size},\ m_{cz} = \text{cohesive-zone factor}"),
        eq("Gas mass balance", r"\nabla \cdot \mathbf{G} = S_m",
           "Gas flow field with reaction source", "Reaction rates", "Gas flow field"),
        eq("Pressure equation", r"\nabla \cdot \left(K\, \nabla p\right) = -S_m, \qquad K = \dfrac{1}{a + b\,\lvert \mathbf{G} \rvert}",
           "Pressure solved on the 2-D grid", "As above", "Blast pressure, shaft Δp"),
        eq("Blast pressure", r"p_{\text{blast}} = p_{\text{top}} + \Delta p_{\text{shaft}}",
           "Pressure at the tuyeres", "Top pressure, bed resistance", "Blast pressure"),
    ]),
    ("Burden distribution and cohesive zone",
     "ξ = r / R(z): 0 at the axis, 1 at the wall.", [
        eq("Radial ore share",
           r"g(\xi) = 1 - c\, e^{-(\xi/0.30)^2} + w\, e^{-\left((1-\xi)/0.15\right)^2}, \qquad \alpha \propto g",
           "Ore share across the radius", "Central coke index c, ore at the wall w", "Gas distribution, radial profiles"),
        eq("Burden descent", r"v_s(\xi) \propto 1 + b\,\xi^2",
           "Faster descent above the raceways", "Descent excess at the wall b", "Residence time, fields"),
        eq("Mean particle size", r"\dfrac{1}{d_p} = \dfrac{\alpha}{d_{\text{ore}}} + \dfrac{1-\alpha}{d_{\text{coke}}}",
           "Particle size of the mixed bed", "Ore and coke sizes, ore share", "Ergun resistance"),
        eq("Cohesive-zone boundaries", r"t = t_{\text{soft}} \quad \text{(softening)}, \qquad t = t_{\text{melt}} \quad \text{(melting)}",
           "Isotherms that bound the cohesive zone", "Softening and melting temperatures", "Cohesive zone apex / root"),
        eq("Resistance of the cohesive zone", r"m_{cz} = 1 + (m - 1)\, w_{cz}(t)\, \dfrac{\alpha}{\bar\alpha}",
           "Extra Ergun resistance of softened ore", "Cohesive-zone resistance factor", "Δp, gas distribution"),
    ]),
    ("Heat transfer", "", [
        eq("Gas–particle heat transfer (Ranz)", r"h_p = \left(2 + 0.6\, Re^{1/2} Pr^{1/3}\right) \dfrac{k_g}{d_p}",
           "Heat-transfer coefficient", "Gas flux, particle size", "Gas–solid temperature gap"),
        eq("Per unit bed volume", r"h_a = \dfrac{6\,(1-\varepsilon)}{d_p}\, h_p",
           "Heat transfer per m³ of bed", "Voidage, particle size", "Temperature fields, top gas T"),
        eq("Radial dispersion", r"k_{er} = \dfrac{c_p\, G\, d_p}{Pe_r}, \qquad Pe_r = 10",
           "Radial spreading of heat", "Gas flux, particle size", "Radial temperature profiles"),
        eq("Wall heat loss", r"q_w = U A_w \left(T - T_w\right)",
           "Heat lost through the wall (outer ring)", "Wall heat-transfer coefficient U", "Heat losses"),
        eq("Thermal reserve zone criterion",
           r"T_g - t_s < 50\ \text{K} \quad \text{and} \quad 750 < t_s < 1100\ ^{\circ}\text{C}",
           "Rows of the mean profile that form the reserve zone", "Everything that sets the temperatures",
           "TRZ temperature, TRZ height range"),
    ]),
    ("Reduction kinetics (Muchi 1967)",
     "Rates are evaluated in every 2-D cell at its local gas flux, temperatures, pressure and particle numbers.", [
        eq("Indirect reduction by CO (unreacted core)",
           r"R_1 = \dfrac{\pi d^2 N_{\text{ore}}\, C_t \left(x_{CO} - x_{CO}^{*}\right)}{\dfrac{1}{k_f} + \dfrac{d}{2}\,\dfrac{(1-f)^{-1/3} - 1}{D_e} + \dfrac{1}{(1-f)^{2/3}\, k_1 \left(1 + 1/K_1\right)}}",
           "Rate of oxygen removal by CO", "Ore size and porosity, temperature, gas composition", "ηCO, fₛ, coke rate",
           r"k_f = \text{gas film},\ D_e = \text{pore diffusion},\ k_1 = \text{chemical step},\ K_1 = \text{equilibrium constant}"),
        eq("Indirect reduction by H₂", r"R_5:\ \text{same form as } R_1 \text{ with } H_2",
           "Rate of oxygen removal by H₂", "PCI and blast moisture", "ηH₂, H₂ share of reduction"),
        eq("Solution loss", r"R_2:\quad C + CO_2 \rightarrow 2\,CO",
           "Coke gasification", "Temperature, coke reactivity", "Solution loss carbon, r_d, coke rate"),
        eq("Direct reduction of molten wüstite", r"R_3:\quad FeO_{(l)} + C \rightarrow Fe + CO",
           "Reduction below the melting isotherm", "Melting temperature, fₛ at the cohesive zone", "r_d, coke rate"),
        eq("Arrhenius law", r"k = k_0 \exp\!\left(-\dfrac{E}{RT}\right)",
           "Temperature dependence of each rate", "Local temperature", "Where each reaction happens"),
        eq("Boudouard equilibrium", r"\Delta G^{\circ} = 170\,700 - 174.5\, T \quad \text{J/mol}",
           "C + CO₂ ⇌ 2 CO", "Temperature, pressure", "CO/CO₂ low in the furnace"),
        eq("Fractional reduction", r"f_s = \dfrac{O_{\text{removed}}}{O_{\text{ore}}}",
           "11 % magnetite, 33 % wüstite, 100 % iron", "All of the above", "fₛ at tuyere level, indirect reduction"),
    ]),
    ("Rist diagram", "W is the textbook wüstite–iron point (x = 1.29, y = 1.05).", [
        eq("Slope of the operating line", r"\mu = \dfrac{C_{\text{tuyere}} + C_{DR} + H_2}{Fe}",
           "Reductant per mole of iron", "Coke, PCI, H₂, r_d", "Rist slope μ"),
        eq("Operating line", r"y = \mu\, x - y_b, \qquad y_b = \dfrac{C_{\text{tuyere}}}{Fe}",
           "Oxygen balance as one straight line", "Blast oxygen", "Rist diagram"),
        eq("Minimum slope", r"\mu_{\min} = \dfrac{y_W + y_b}{x_W}",
           "Ideal line through W", "Blast oxygen", "Shaft efficiency μ_min / μ"),
    ]),
    ("Decarbonisation", "All top-gas carbon is counted as CO₂; hot-metal carbon leaves with the iron.", [
        eq("CO₂ from the blast furnace", r"CO_2 = \left(n_{CO} + n_{CO_2}\right)_{\text{top}} \cdot \dfrac{44.01}{\dot m_{HM}}",
           "kg CO₂ per tonne of hot metal", "Coke, PCI, natural gas, limestone", "CO₂ per tonne"),
        eq("Natural gas in the raceway", r"CH_4 \rightarrow C + 2\,H_2, \qquad \Delta H = +74.9\ \text{kJ/mol}",
           "Extra carbon and hydrogen at the tuyeres", "Natural gas injection", "Coke rate, RAFT, H₂ share"),
        eq("H₂ share of the reducing gas", r"x_{H_2} = \dfrac{n_{H_2}}{n_{H_2} + n_{CO}}\Big|_{\text{bosh}}",
           "Hydrogen share at tuyere level", "H₂ and natural gas injection, PCI, blast moisture", "H₂ share, ηH₂"),
        eq("Cost of CO₂ avoided", r"c_{CO_2} = \dfrac{\Delta c_{\text{fuel}}}{-\Delta CO_2}",
           "USD per tonne of CO₂ saved", "Injectant prices, coke price, CO₂ change", "Cost of CO₂ avoided"),
    ]),
    ("Economics", "Lower heating values of the top gas: CO 12.63 MJ/Nm³, H₂ 10.78 MJ/Nm³.", [
        eq("Cost per tonne", r"c = \sum_i p_i\, m_i + c_{\text{fixed}}",
           "Cost of one tonne of hot metal", "Prices, coke and PCI rates, ore tonnages", "Cost per tonne",
           r"p_i = \text{price},\ m_i = \text{consumption per tonne}"),
        eq("By-product credits", r"cr = m_{\text{slag}}\, p_{\text{slag}} + LHV_{\text{top gas}}\, \phi_{\text{export}}\, p_{\text{gas}}",
           "Credits for slag and exported top gas", "Slag rate, top gas, prices", "Margin, break-even"),
        eq("Margin per tonne", r"M = p_{HM} + cr - c",
           "Margin on each tonne of hot metal", "Hot-metal price and all of the above", "Margin per tonne"),
        eq("Break-even price", r"p_{HM}^{\,\text{BE}} = c - cr",
           "Hot-metal price with zero margin", "All costs and credits", "Break-even price"),
        eq("Annual profit", r"\Pi = M \cdot Q_{HM} \cdot d_{\text{op}}",
           "Profit per year", "Production basis, operating days", "Annual profit"),
    ]),
]


def compute(inp, ctx):
    return {}


def report(inp, ctx):
    sheet = [{"title": t, "intro": intro, "items": items} for t, intro, items in TOPICS]
    return {"kpis": [], "formula_sheet": sheet, "tables": [], "charts": [], "warnings": []}


SECTION = Section("formulas", "Formulas",
                  "The equations behind each key performance indicator: what they give, the inputs that move "
                  "them and the KPIs they feed.", compute, report, [], "book")
