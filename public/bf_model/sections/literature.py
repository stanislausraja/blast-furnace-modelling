"""Literature guide: the 60 blast-furnace modelling papers used as guidance
for this simulator (course reading list, folders 01_1D_BF, 02_2D_BF, 03_3D_BF),
summarised and mapped onto the parts of the model they inform.
"""

from ..core.schema import Section, kpi, table

# (year, first author, title, dimension, steady/transient, short contribution, link to this simulator)
PAPERS = [
    # ------------------------------------------------------------------ 1-D
    (1967, "Muchi", "Mathematical Model of Blast Furnace", "1-D", "Steady",
     "Kinetic model above the tuyeres: 9 ODEs + 2 algebraic eqs., rates R1–R7, initial values from overall "
     "material & heat balances; validated on two Japanese furnaces.",
     "IMPLEMENTED — core of the Temperature & Composition tabs (core/muchi.py)."),
    (1968, "Yagi", "Theoretical Investigation on the Blast Furnace Operations with the Aid of Mathematical Model",
     "1-D", "Steady",
     "Uses the Muchi model to compute production rate and carbon ratio versus top pressure, ore size, blast "
     "volume, blast temperature, steam and O₂ enrichment.",
     "Parameter studies you can reproduce with the input panel (p_top, particle sizes, blast)."),
    (1970, "Yagi", "Improved Mathematical Model for Estimating Process Variables in Blast Furnace", "1-D", "Steady",
     "Adds rates of silica reduction and water-gas shift and temperature-dependent burden heat capacities; "
     "studies the effect of H₂ utilisation and of heat-transfer correlations.",
     "Next step: Si transfer (hot-metal Si is still a target input) and Cs(t) per material."),
    (1970, "Yagi & Muchi", "Theoretical Estimations on the Longitudinal Distributions of Process Variables in "
     "Blast Furnace and on Its Productivity", "1-D", "Steady",
     "Revised Muchi model: pressure effect on the rates of R1, R2, R4, R5, R6; rate constants re-fitted; "
     "productivity estimates.",
     "Basis for the 'gas concentration at local pressure' option (default on)."),
    (1972, "Miyasaka", "Prediction of Blast Pressure Change by a Mathematical Model", "1-D", "Steady",
     "Five zones (indirect, smelting, direct, tuyere, raceway) with deadman; 12 ODEs; fitted to pressure-drop "
     "and temperature data to explain abnormal blast-pressure rises.",
     "Guides the cohesive-zone flow-resistance factor in the Ergun pressure profile."),
    (1975, "Chon", "A Mathematical Model of Blast Furnace Based on the Assumption of Uniform Distribution of "
     "Burdens and Gas", "1-D", "Steady",
     "Three regions split by two isotherms; staged heat balance + topochemical (two-interface) reduction; "
     "effect of coke reactivity on coke rate.",
     "Coke reactivity ↔ the solution-loss pre-exponential k₂,₀ input."),
    (1977, "Kuwabara", "Mathematical Model of Blast Furnace with Horizontally Layered Burdens", "1-D", "Steady",
     "Alternating ore and coke layers from the top to the melting level; layer effects on gas and reduction.",
     "Muchi treats a mixed bed; layering is a possible extension."),
    (1980, "Togino", "Estimation of Lower Limit of Fuel Rate in Blast Furnace by Mathematical Model", "1-D", "Steady",
     "Muchi-type model with softening–melting zone, dripping through the deadman and Si reduction; fuel "
     "rate of Kimitsu No. 3 BF and its theoretical lower limit.",
     "Same idea as the computed coke rate here; compare with the Rist diagram."),
    (1982, "Hatano", "A Mathematical Model of Blast Furnace for Control of Hot Metal Temperature", "1-D", "Steady",
     "Five-zone simplified model for automatic hot-metal temperature control, tuned on plant data (Kokura No. 2).",
     "Example of calibrating rate/heat-transfer factors to plant data (kinetic multiplier, U_wall)."),
    (1985, "Hatano", "Computer Aided-Analysis of Blow-in Operation by a Blast Furnace Dynamic Model", "1-D",
     "Transient",
     "Dynamic model (method of characteristics, 10 reactions, refractory heat capacity) simulating blow-in.",
     "Transient extension of the present steady model."),
    (1985, "Hatano", "Computer Aided-Analysis of Blow-Out Operation of Blast Furnace by Mathematical Simulation "
     "Models", "1-D + 2-D gas", "Transient",
     "2-D gas-flow model + 1-D dynamic model to schedule a blow-out (channelling, top-gas overheat, water spray).",
     "Shows how a 1-D model is combined with a 2-D gas-flow model."),
    (1992, "Bi", "Simulation of the Blast Furnace Process by a Mathematical Model", "1-D", "Steady",
     "KTH static model: 14 process variables along the axis including gas pressure and density.",
     "Close relative of the implemented model; useful for cross-checking profiles."),
    (1992, "Bi", "Prediction of the Blast Furnace Process by a Mathematical Model", "1-D", "Steady",
     "KTH prediction model: uses a simulated base case and rules for changing operation.",
     "Approach for 'what-if' studies around a calibrated base case."),
    (2018, "Hashimoto", "Development and Validation of Kinematical Blast Furnace Model with Long-term Operation Data",
     "2-D", "Transient",
     "Online 2-D transient kinetic model; method to adjust uncertain reaction-rate and heat-transfer factors "
     "against long-term operating data.",
     "Calibration strategy for the k₂,₀ / kinetic-multiplier inputs."),
    (2019, "Hashimoto", "Online Prediction of Hot Metal Temperature Using Transient Model and Moving Horizon "
     "Estimation", "1-D", "Transient",
     "Moving-horizon estimation updates model parameters online; 8-h-ahead hot-metal T prediction.",
     "Future: data assimilation on top of the Muchi model."),
    (2019, "Hashimoto", "Transient Model-Based Operation Guidance on Blast Furnace", "1-D", "Transient",
     "Nonlinear model-predictive control with a transient model; reduced hot-metal T variance in a real furnace.",
     "Application layer beyond this simulator."),
    (2019, "Hashimoto", "Practical Operation Guidance on Thermal Control of Blast Furnace", "1-D", "Transient",
     "Operation-guidance system for hot-metal temperature applied at JFE Fukuyama.",
     "Application layer beyond this simulator."),
    # ------------------------------------------------------------------ 2-D
    (1975, "Chon", "A Mathematical Model of Blast Furnace Considering Uneven Distribution of Burdens and Gas",
     "Quasi 2-D", "Steady",
     "Three annular zones (centre, middle, wall) each solved with the 1-D model; gas split by equal pressure.",
     "Simplest route from this 1-D model to radial distribution (three parallel Muchi columns)."),
    (1975, "Kuwabara", "A Mathematical Model for Blast Furnace Operation with Inclined Layers of Burdens", "2-D",
     "Steady", "Radially varying layer thickness; radial distributions of T, gas, reduction and melting level.",
     "Radial picture that the 2-D field here only approximates."),
    (1977, "Kuwabara", "Mathematical Model of Blast Furnace with Radially Distributed Burdens", "2-D", "Steady",
     "Full paper of the inclined-layer model; agrees with probe and quenched-furnace data.",
     "Same as above."),
    (1980, "Hatano", "A Mathematical Model of Blast Furnace Considering Radial Distribution of Gas Flow, Heat "
     "Transfer and Reactions", "2-D", "Steady",
     "Gas–solid–liquid balances + gas momentum, method of characteristics; 1400 °C isotherm like quenched BFs.",
     "Explains the inverted-V cohesive zone drawn on the Overview."),
    (1980, "Yagi", "Two-dimensional Mathematical Analysis on Gas Flow and Heat Transfer in Blast Furnace by the "
     "Application of Finite Element Method", "2-D", "Steady",
     "FEM solution of multi-dimensional Ergun + continuity; layered ore/coke; zig-zag gas flow.",
     "Background for the Ergun pressure model."),
    (1982, "Hatano", "A Mathematical Model of Blast Furnace with Radial Distribution of Gas Flow, Heat Transfer and "
     "Reactions Considered", "2-D", "Steady", "Journal version of the 1980 model.", "Same as above."),
    (1982, "Kase", "Analysis of Blast Furnace Operation Based on the Mathematical Model for Estimating the Profile "
     "of Softening-melting Zone", "2-D", "Steady",
     "Estimates cohesive-zone profile and radial gas distribution from measured shaft pressures.",
     "Use the computed pressure profile here to reason about cohesive-zone position."),
    (1982, "Yagi", "Two-dimensional Simulation on the Gas Flow and Heat Transfer in the Blast Furnace", "2-D",
     "Steady", "Journal version of the 1980 FEM model.", "Same as above."),
    (1991, "Kuwabara", "Mathematical Two-dimensional Model of the Blast Furnace Process", "2-D", "Steady",
     "PDE model of gas & burden flow, heat and mass transfer; SiO formation; PCI vs all-coke.",
     "Reference for Si transfer and PCI effects."),
    (1997, "Austin", "A Mathematical Model of Four Phase Motion and Heat Transfer in the Blast Furnace", "2-D",
     "Steady", "Four-fluid model (gas, lump solid, liquid, powder): velocities, temperatures, volume fractions.",
     "Multi-fluid framework — the next generation after Muchi."),
    (1997, "Austin", "A Mathematical Model for Blast Furnace Reaction Analysis Based on the Four Fluid Model",
     "2-D", "Steady", "Adds chemistry and Si transfer to the four-fluid model.", "As above."),
    (1998, "Austin", "Analysis of Actual Blast Furnace Operations and Evaluation of Static Liquid Holdup Effects "
     "by the Four Fluid Model", "2-D", "Steady",
     "Validation against operating and probe data; static liquid holdup.", "Validation practice."),
    (1998, "Austin", "Computational Investigation of Scrap Charging to the Blast Furnace", "2-D", "Steady",
     "Scrap charging: higher production, lower fuel rate.", "Possible new burden component."),
    (2000, "de Castro", "Transient Mathematical Model of Blast Furnace Based on Multi-fluid Concept, with "
     "Application to High PCI Operation", "2-D", "Transient",
     "Five-phase transient multi-fluid model; high-PCI operation.", "PCI studies beyond the raceway balance."),
    (2001, "Chew", "Modelling of Liquid Flow in the Blast Furnace. Application in a Comprehensive Blast Furnace "
     "Model", "2-D", "Steady", "Force-balance liquid-flow sub-model coupled to a comprehensive BF model.",
     "Dripping-zone physics not in Muchi."),
    (2005, "Nogami", "Multi-dimensional transient mathematical simulator of blast furnace process based on "
     "multi-fluid and kinetic theories", "2-D", "Transient",
     "Multi-fluid + kinetic simulator with >30 reactions; top-gas recycling, composite ore, plastics injection.",
     "Reaction set to compare with R1–R7."),
    (2006, "Dong", "Gas-powder flow in blast furnace with different shapes of cohesive zone", "2-D", "Steady",
     "Powder (unburnt coal) accumulation for V, inverted-V and W cohesive zones.", "High-PCI permeability."),
    (2009, "Dong", "Modelling of Multiphase Flow in Ironmaking Blast Furnace", "2-D", "Steady",
     "Gas, powder, liquid, solid flows; stagnant zone and liquid flow region.", "Multiphase flow background."),
    (2010, "Dong", "Modeling of Blast Furnace with Layered Cohesive Zone", "2-D", "Steady",
     "Compares layered vs isotropic vs anisotropic cohesive-zone treatments.",
     "Why a single resistance factor is a simplification."),
    (2010, "Yang", "Numerical Modeling of Reaction and Flow Characteristics in a Blast Furnace with Consideration "
     "of Layered Burden", "2-D", "Steady", "Axisymmetric gas–solid model with layered porous burden.",
     "Layered-burden extension."),
    (2014, "Kuang", "Numerical study of hot charge operation in ironmaking blast furnace", "2-D", "Steady",
     "Hot charging of coke and ferrous burden.", "Try it here: raise the burden charging temperature."),
    (2017, "Li", "Numerical Investigation of the Inner Profiles of Ironmaking Blast Furnaces – Effect of "
     "Throat-to-Belly Diameter Ratio", "2-D", "Steady",
     "Fuel rate vs throat/belly ratio at different productivities.", "Try it here with the geometry inputs."),
    (2018, "Yu", "Modelling of Blast Furnace with Respective Chemical Reactions in Coke and Ore Burden Layers",
     "2-D", "Steady", "Reactions assigned to the coke or ore layer; fluctuating iso-lines.", "Layer chemistry."),
    (2019, "Li", "Numerical investigation of burden distribution in ironmaking blast furnace", "2-D", "Steady",
     "Optimising top burden distribution with a process model.", "Radial O/C — not in a 1-D model."),
    (2019, "Yu", "Computational Fluid Dynamics Study of the Flow and Thermochemical Behaviors of a Carbon "
     "Composite Briquette in an Ironmaking Blast Furnace", "2-D", "Steady",
     "Carbon composite briquettes: higher productivity, lower coke rate and top gas T.", "New burden material."),
    (2019, "Yu", "Model analysis of gas residence time in an ironmaking blast furnace", "2-D", "Steady",
     "Gas residence-time distribution; mean ≈ 13.5 s, mostly plug flow.", "Supports Muchi's plug-flow gas."),
    (2020, "Yu", "Numerical Study of the Influence of Burden Batch Weight on Blast Furnace Performance", "2-D",
     "Steady", "Batch weight changes layer thickness, central gas flow and cohesive zone.", "Operation study."),
    (2022, "Abhale", "Development of 2D Steady-State Mathematical Model for Blast Furnace Using OpenFOAM", "2-D",
     "Steady", "Open-source CFD (OpenFOAM) blast-furnace model.", "Open tool for a 2-D follow-up."),
    (2022, "Yu", "Transient State modeling of Industry-scale ironmaking blast furnaces", "2-D", "Transient",
     "Transient BF model; hot burden charging response within 8–10 h.", "Transient extension."),
    (2022, "Zhao", "Transient CFD study of wet burden charging on dynamic in-furnace phenomena in an ironmaking "
     "blast furnace – Impacts and remedies", "2-D", "Transient",
     "Wet burden: coke ratio +25 %, top gas to 373 K; remedies.",
     "Try it here: raise ore/coke moisture — evaporation is in the Muchi model."),
    (2023, "Yu", "Numerical Study of Transient Thermochemical States Inside an Ironmaking Blast Furnace – Impacts "
     "of Blast Temperature Drop and Recovery", "2-D", "Transient",
     "200 K blast-temperature drop moves the cohesive zone down; PCI/coke countermeasures.",
     "Steady counterpart: change the blast temperature here."),
    (2024, "Xie", "How blast rate variation affects dynamic in-furnace behaviours and energy consumption of an "
     "industrial-scale blast furnace – A transient-state CFD study", "2-D", "Transient",
     "Dynamics after a blast-rate change; countermeasures; fuel and productivity.", "Transient extension."),
    (2025, "Zhao", "Effects and mechanism of using ferro-coke in an ironmaking blast furnace – A virtual "
     "experiment", "2-D", "Steady",
     "Ferro-coke lowers the thermal-reserve-zone temperature; analysed with an updated Rist diagram.",
     "Thermal reserve zone & Rist diagram are both shown here."),
    # ------------------------------------------------------------------ 3-D
    (1987, "Ohno", "Mathematical Model Analysis on Three-dimensional Gas Flow in Blast Furnace", "3-D", "Steady",
     "FEM 3-D gas flow with layer structure; validated with measured cohesive zone and pressures.",
     "Circumferential effects — outside a 1-D model."),
    (1999, "Takatani", "Three-Dimensional Dynamic Simulator for Blast Furnace", "3-D", "Transient",
     "3-D dynamic simulator; blow-in/blow-out; effect of furnace shape.", "Geometry effects."),
    (2002, "de Castro", "Three-dimensional Multiphase Mathematical Modeling of the Blast Furnace Based on the "
     "Multifluid Model", "3-D", "Steady", "Five-phase 3-D multi-fluid model.", "3-D multi-fluid reference."),
    (2011, "de Castro", "A Six-phases 3-D Model to Study Simultaneous Injection of High Rates of Pulverized Coal "
     "and Charcoal into the Blast Furnace with Oxygen Enrichment", "3-D", "Steady",
     "Six phases; PCI + charcoal + O₂ enrichment lowers coke rate.", "Relevant to biomass/charcoal in Indonesia."),
    (2015, "Shen", "Three-Dimensional Modeling of Flow and Thermochemical Behavior in a Blast Furnace", "3-D",
     "Steady", "3-D CFX model from burden surface to hearth with explicit raceway.", "3-D reference model."),
    (2020, "Jiao", "Three-Dimensional Modeling of an Ironmaking Blast Furnace with a Layered Cohesive Zone", "3-D",
     "Steady", "Parallel 3-D CFD of a 5000 m³ BF; compares slot, axisymmetric, sector and full 3-D.",
     "When is a reduced (1-D/2-D) model acceptable?"),
    (2021, "Jiao", "Numerical Simulation of 3D Asymmetric Inner States of an Ironmaking Blast Furnace Resulting "
     "from Tuyere Closure", "3-D", "Steady", "Closed tuyeres enlarge and shift the deadman.", "Asymmetry."),
    (2023, "Jiao", "Numerical Simulation of the 3D Asymmetric Inner States of an Ironmaking Blast Furnace "
     "Resulting From Circumferential Non-uniform Burden Distribution", "3-D", "Steady",
     "Circumferential O/C non-uniformity (bell-less top) and cohesive-zone asymmetry.", "Asymmetry."),
    (2024, "Li", "Numerical Investigation of the Coupled Effect of H-D Ratio and Effective Volume on Optimized "
     "Blast Furnace Profile", "3-D", "Steady",
     "Optimum height/diameter ratio from minimum total energy over 500–6000 m³.",
     "Try it here with the geometry inputs."),
    (2025, "Xie", "Transient-state three-dimensional modelling of an industrial-scale ironmaking blast furnace",
     "3-D", "Transient", "First transient 3-D BF model; response to non-uniform blast temperature.",
     "State of the art."),
]

ROADMAP = [
    ["1. Overall balances (Rist, 1960s)", "Mass & energy balances, Rist diagram",
     "Mass Balance, Energy Balance, Rist diagram"],
    ["2. 1-D kinetic models (Muchi 1967 → Yagi 1970 → Togino 1980 → Bi 1992)",
     "ODEs for gas & solids along the height with overall rates of R1–R7",
     "Temperature & Composition tabs (implemented)"],
    ["3. Zone / quasi-2-D models (Chon 1975, Hatano 1982)",
     "Parallel annular columns or zones, radial O/C", "Next step: three parallel Muchi columns"],
    ["4. 2-D continuum & FEM (Kuwabara, Yagi, Hatano 1980-91)", "Radial gas flow (Ergun), cohesive-zone shape",
     "2-D picture is only an assumed radial shape here"],
    ["5. Multi-fluid (Austin 1997, de Castro 2000, Nogami 2005, Dong 2009)", "Gas, solid, liquid, powder phases",
     "Outside the scope of this web model"],
    ["6. 3-D and transient CFD (Shen 2015, Jiao 2020-23, Xie 2025)", "Asymmetry, dynamics, industrial scale",
     "Reference / literature only"],
]


def compute(inp, ctx):
    return {}


def report(inp, ctx):
    n1 = sum(1 for p in PAPERS if p[3].startswith(("1-D",)) or p[3] == "Quasi 2-D")
    n2 = sum(1 for p in PAPERS if p[3] == "2-D")
    n3 = sum(1 for p in PAPERS if p[3] == "3-D")
    rows = [[i + 1, p[0], p[1], p[2], p[3], p[4], p[5], p[6]] for i, p in enumerate(sorted(PAPERS, key=lambda q: (q[3] != "1-D" and q[3] != "1-D + 2-D gas", q[3] == "3-D", q[0])))]
    return {
        "kpis": [kpi("Papers", len(PAPERS), "", 0, "Course reading list"),
                 kpi("1-D / zone models", n1, "", 0), kpi("2-D models", n2, "", 0), kpi("3-D models", n3, "", 0),
                 kpi("Implemented here", "Muchi (1967)", "", hint="+ Yagi 1970 pressure effect")],
        "tables": [
            table("How the literature maps onto this simulator", ["Generation", "What it adds", "Where in this site"],
                  ROADMAP),
            table("Reading list (summaries)", ["#", "Year", "Author", "Title", "Dim.", "Type",
                                               "Contribution", "Link to this simulator"], rows, 0,
                  "Summaries written from the papers' abstracts/synopses."),
        ],
        "charts": [],
        "warnings": [],
    }


SECTION = Section("literature", "Literature Guide",
                  "60 blast-furnace modelling papers (1-D, 2-D, 3-D) and how each relates to this model.",
                  compute, report, [], icon="book")
