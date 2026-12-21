"""Scientific references shown next to each chart / balance card.

Each entry names the law, equation or classic diagram the result follows, so the
page can say "this model aligns with ...".  Keys are chart ids (unique across all
sections) or equation-card titles.  Fields:

    name      the law / diagram / equation
    eq        its statement (plain text, Unicode maths)
    aligns    how this model's result agrees with it (what to point at on the chart)
    source    the original or standard reference
"""

REFS = {
    # ---------------------------------------------------------------- mass balance
    "Overall mass balance": {
        "name": "Law of conservation of mass (Lavoisier)",
        "eq": "Σ ṁ_in = Σ ṁ_out   →   m_charge + m_blast = M_tap + m_gas",
        "aligns": "Both sides are computed independently, element by element (Fe, C, O, H, N, S, oxides); "
                  "the closure shown under the card is the numerical error and should be ≈ 0 %.",
        "source": "A. L. Lavoisier, Traité élémentaire de chimie (1789); A. K. Biswas, Principles of Blast "
                  "Furnace Ironmaking (1981), ch. 6.",
    },
    "sankey": {
        "name": "Sankey diagram of the conservation of mass",
        "eq": "Width of each band ∝ mass flow;  Σ inflow widths = Σ outflow widths",
        "aligns": "Every input stream merges in the furnace node and leaves as hot metal, slag, top gas "
                  "and dust with the same total width (t/h), i.e. mass is conserved.",
        "source": "M. H. P. R. Sankey (1898); Biswas (1981), ch. 6.",
    },
    "topgas": {
        "name": "Gas utilisation and the Boudouard / Baur–Glaessner equilibria",
        "eq": "ηCO = CO₂ / (CO + CO₂),   ηH₂ = H₂O / (H₂ + H₂O)",
        "aligns": "Top gas CO/CO₂/H₂ comes out of the Muchi kinetics, not from an assumed utilisation; "
                  "modern furnaces reach ηCO ≈ 45–52 %, and Muchi's furnace (A) measured ≈ 43 %.",
        "source": "A. Rist & N. Meysson, J. Metals 19 (1967) 50; Geerdes et al., Modern Blast Furnace "
                  "Ironmaking (2015), ch. 5.",
    },
    "slag": {
        "name": "Slag basicity and the CaO–SiO₂–Al₂O₃–MgO system",
        "eq": "B2 = CaO / SiO₂,   B4 = (CaO + MgO) / (SiO₂ + Al₂O₃)",
        "aligns": "All oxides not reduced to the hot metal report to the slag; B2 ≈ 1.0–1.3 and "
                  "Al₂O₃ ≈ 10–16 % keep the slag in the low-liquidus region of the quaternary diagram.",
        "source": "E. F. Osborn et al., J. Metals 6 (1954) 33; Slag Atlas, 2nd ed. (VDEh, 1995).",
    },
    # -------------------------------------------------------------- energy balance
    "Overall enthalpy balance": {
        "name": "First law of thermodynamics + Hess's law",
        "eq": "Q_supply = Q_demand + Q_loss;   ΔH_r = Σ ΔH_f(products) − Σ ΔH_f(reactants)  (ref. 25 °C)",
        "aligns": "Reaction heats are built from standard enthalpies of formation (Hess), sensible heats "
                  "from c_p integrals; the heat loss is the closing term, split into the Muchi shaft "
                  "wall loss and the rest.",
        "source": "G. H. Hess (1840); Biswas (1981), ch. 7; JANAF Thermochemical Tables.",
    },
    "energy_sankey": {
        "name": "Sankey diagram of the first law of thermodynamics",
        "eq": "Σ heat in = Σ heat used + heat lost   (GJ/tHM)",
        "aligns": "Supply bands (hot blast, C → CO, C → CO₂, H₂ → H₂O) join in the furnace node and split "
                  "into reduction, melting, top-gas and loss bands of equal total width: energy is conserved.",
        "source": "Sankey's original 1898 steam-engine diagram was an energy balance; Biswas (1981), ch. 7.",
    },
    "demand": {
        "name": "Heat-demand breakdown of the blast-furnace enthalpy balance",
        "eq": "Q_supply = Q_reduction + Q_hot metal + Q_slag + Q_top gas + Q_loss",
        "aligns": "Oxide dissociation (reduction) and the sensible heat of hot metal and slag take the "
                  "largest shares, top gas and losses the smallest, as in published blast-furnace heat balances.",
        "source": "Biswas (1981), ch. 7; Geerdes et al. (2015), ch. 5.",
    },
    # ------------------------------------------------------------------ geometry
    "profile": {
        "name": "Working volume of a blast furnace",
        "eq": "V_w = ∫ π r(z)² dz   from the tuyere centreline to the stockline",
        "aligns": "Each zone is a cylinder or a truncated cone; the volume is integrated numerically along "
                  "this profile. Productivity is then expressed per m³ of this working volume.",
        "source": "Geerdes, Chaigneau & Lingiardi, Modern Blast Furnace Ironmaking, 3rd ed. (2015), ch. 2.",
    },
    # --------------------------------------------------------------- temperature
    "axial": {
        "name": "Reichardt diagram — thermal reserve zone",
        "eq": "G·c_g·dT/dz = h·a·(T − t)   →   T − t = (G·c_g / h·a)·dT/dz",
        "aligns": "Gas and solids temperatures almost coincide on a plateau of ≈ 850–1000 °C where the heat "
                  "capacity flows of gas and burden balance and no strong endothermic reaction runs: the "
                  "thermal reserve zone predicted by Reichardt and measured in real furnaces.",
        "source": "P. Reichardt, Arch. Eisenhüttenwes. 1 (1927) 77; K. Muchi, Trans. ISIJ 7 (1967) 223.",
    },
    "pressure": {
        "name": "Ergun equation (packed-bed pressure drop)",
        "eq": "−dP/dz = 150 μ(1−ε)² u / (ε³ d²) + 1.75 ρ(1−ε) u² / (ε³ d)",
        "aligns": "The pressure falls from the blast pressure at the tuyeres to the top pressure; the "
                  "gradient is steepest where the bed is finest and the cohesive layers add resistance.",
        "source": "S. Ergun, Chem. Eng. Prog. 48 (1952) 89; Muchi (1967) Eq. 74.",
    },
    "field": {
        "name": "Inverted-V cohesive zone (dissection studies)",
        "eq": "Isotherms bend upward in the centre when the central gas flow is strong",
        "aligns": "The 1-D Muchi profile is stretched across the radius with the central-flow index; the "
                  "dashed softening–melting band reproduces the inverted-V cohesive zone found when "
                  "quenched Japanese furnaces were dissected.",
        "source": "K. Kanbara et al., Trans. ISIJ 17 (1977) 371; Y. Omori (ed.), Blast Furnace Phenomena "
                  "and Modelling (1987).",
    },
    # --------------------------------------------------------------- composition
    "fe_phase": {
        "name": "Stepwise reduction (Baur–Glaessner diagram)",
        "eq": "Fe₂O₃ → Fe₃O₄ → FeO → Fe   (each step with CO or H₂)",
        "aligns": "Hematite disappears first near the top, magnetite next, wüstite in the middle shaft and "
                  "metallic iron forms below — the same sequence and phase fields as the Baur–Glaessner "
                  "equilibrium diagram.",
        "source": "E. Baur & A. Glaessner, Z. phys. Chem. 43 (1903) 354.",
    },
    "gas_profile": {
        "name": "Boudouard reaction",
        "eq": "C + CO₂ ⇌ 2 CO   (ΔH = +172 kJ/mol; CO₂ ≈ 0 above ≈ 1000 °C)",
        "aligns": "Below the thermal reserve zone CO₂ is consumed by solution loss and the gas is almost "
                  "pure CO + H₂ + N₂; above it CO₂ rises as the ore takes oxygen from CO.",
        "source": "O. Boudouard, Ann. Chim. Phys. 24 (1901) 5.",
    },
    "progress": {
        "name": "Unreacted-core (shrinking-core) model",
        "eq": "rate ∝ (C − C*) / [ 1/k_f + (r₀/D_e)·((1−f)^(−1/3) − 1) + 1/(k_c·(1−f)^(2/3)) ]",
        "aligns": "The fractional reduction fₛ rises smoothly through the shaft and reaches ≈ 100 % before "
                  "the tuyeres, with the rate controlled by gas-film, pore-diffusion and chemical steps.",
        "source": "S. Yagi & D. Kunii (1955); J. Yagi & I. Muchi, Trans. ISIJ 10 (1970) 392; Muchi (1967).",
    },
    "rates": {
        "name": "Arrhenius law",
        "eq": "k = k₀ · exp(−E / RT)",
        "aligns": "Every reaction rate rises steeply with temperature, so solution loss (high E) only "
                  "switches on low in the furnace while indirect reduction already runs in the upper shaft.",
        "source": "S. Arrhenius, Z. phys. Chem. 4 (1889) 226; rate constants of Muchi (1967).",
    },
    "rist": {
        "name": "Rist operating diagram",
        "eq": "y = μ·x − y_b,   μ = (C + H₂)/Fe",
        "aligns": "The operating line is a straight line built from the same element balance; its slope μ is "
                  "the reductant demand per Fe. It passes below the wüstite point W, as it must: a line through W "
                  "would be the thermodynamic minimum (ideal furnace), and the gap to W is the efficiency reserve.",
        "source": "A. Rist & N. Meysson, J. Metals 19 (1967) 50; Rist & Bonnivard (1963).",
    },
    # ---------------------------------------------------------------- economics
    "Production and profit": {
        "name": "Profit equation (gross margin)",
        "eq": "Profit = P_HM·Q_HM − Σ (price_i · consumption_i) − fixed cost + credits",
        "aligns": "Every consumption (ore, coke, PCI, oxygen, blast, flux) comes from the mass balance per "
                  "tonne of hot metal, so changing an operating input changes the cost per tonne.",
        "source": "Standard cost-of-production accounting; Geerdes et al. (2015), ch. 1.",
    },
    "econ_flow": {
        "name": "Money-flow Sankey (revenue → costs → margin)",
        "eq": "HM price + credits = Σ cost items per tHM + margin",
        "aligns": "Each band on the right is one cost item computed from the mass balance consumptions; the "
                  "green band is what is left per tonne of hot metal (red input band = loss if prices do not cover cost).",
        "source": "Standard cost-of-production accounting.",
    },
    "econ_price": {
        "name": "Break-even analysis",
        "eq": "Profit = 0   ⇔   P_HM, break-even = total cost per tHM",
        "aligns": "Annual profit is a straight line in the hot-metal price; it crosses zero at the "
                  "break-even price marked on the chart.",
        "source": "Standard break-even analysis.",
    },
    "econ_prod": {
        "name": "Productivity of the working volume",
        "eq": "Q_HM (t/d) = productivity (t/m³·d) × V_working (m³)",
        "aligns": "Output is proportional to the working volume of the geometry tab; modern furnaces run at "
                  "≈ 2.0–2.6 t/m³·d. The two marked points are the model's own productivity and the benchmark.",
        "source": "Geerdes et al. (2015), ch. 1–2; World Steel benchmarks.",
    },
}

