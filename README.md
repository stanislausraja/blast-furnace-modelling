# Blast Furnace Simulator

Interactive numerical & visual model of an iron-making blast furnace.
The model is written in **pure Python** and runs **inside the browser** (via [Pyodide](https://pyodide.org)),
so the website is fully static — no server, no build step — and deploys identically on **Vercel** or **Netlify**.

| Section | What it computes |
|---|---|
| **Furnace Geometry** | Inner profile, zone heights/diameters, inner & working volume, bosh/stack angles |
| **Mass Balance** | `m charge + m blast = M tap + m gas`, element by element. Hot metal from the Fe balance; **top gas from the Muchi shaft model; coke rate computed** so that the carbon balance closes |
| **Energy Balance** | Hess-law enthalpy balance (25 °C reference) shown as a heat-flow Sankey diagram, RAFT, bosh gas; heat loss split into the shaft wall loss of the Muchi model and the rest (tuyeres, hearth) |
| **Temperature Distribution** | **Muchi (1967) 1-D kinetic model**: gas & burden temperatures, gas pressure (Ergun), thermal reserve zone, cohesive zone; 2-D picture with an assumed radial isotherm shape |
| **Chemical Composition** | Fractional reduction, Fe-phase split, gas composition, reaction rates R1–R6 along the height, Rist diagram, validation against Muchi's BF (A) |
| **Productivity & Economics** | Output forecast `Q = productivity × V_working` from the geometry, cost per tonne from the mass-balance consumptions and user prices, margin, break-even price, daily and annual profit (USD and IDR) |
| **Literature Guide** | The 60 papers of the course reading list (1-D, 2-D, 3-D) summarised and mapped onto this model |

Every chart and balance card shows the law, equation or classic diagram it aligns with ("This model aligns with …", `core/refs.py`): conservation of mass, first law + Hess's law, Reichardt diagram, Ergun equation, Baur–Glaessner diagram, Boudouard reaction, Arrhenius law, Rist diagram and others.

A **raw-material preset** selector (sidebar) loads an Indonesian, specification-based burden (Krakatau-group ore/pellet
specs, Morowali met coke, Krakatau hot-metal ranges); sources are shown with the preset.

## The Muchi shaft model (`public/bf_model/core/muchi.py`)

I. Muchi, *Mathematical Model of Blast Furnace*, Trans. ISIJ 7 (1967) 223–237. Steady state, plug flow, from the
stockline to the tuyere level; 11 ODEs (T, t, f_s, f_l, moisture, coke C gasified, n_CO, n_CO₂, n_H₂, n_H₂O, p) with
overall rates R1 (CO reduction, unreacted core), R2 (solution loss), R3 (molten wüstite + C), R4 (limestone),
R5 (H₂ reduction), R6 (C + H₂O), R7 (shift) and charge-moisture evaporation. Boundary conditions: burden at the
stockline (Eq. 89), raceway gas at the tuyere level at the cross-section mean temperature (Eq. 92). Solved as a
two-point BVP with `scipy.integrate.solve_bvp` (warm start, kinetic continuation, parameter homotopy) — Muchi's
Runge–Kutta shooting is unstable.

Deviations from the paper (all documented in the code):
* rates use the local gas pressure (Yagi & Muchi 1970) — switchable to Muchi's 1 atm basis;
* Eq. 25 prints k₂ = 2.99·10³ exp(−80 000/Rt), which makes solution loss vanish; the pre-exponential factor is an
  input with default 2.99·10¹⁴;
* K₅ (H₂) for the hematite/magnetite stages is K₁/K₇ (Muchi's Eq. 52/54 is the FeO/Fe equilibrium);
* the shift reaction is frozen below ~600 °C; R4 is capped so calcination spreads over ≥ 1 m (numerics);
* energy equations written with species enthalpies + heats of reaction at 298 K (all reaction heat to the solid,
  as Muchi assumed α′ = … = 1).

Validation, BF (A) of the paper (`python tests/validate_muchi_bfa.py`): top gas CO/CO₂/H₂ = 24.1/18.6/3.7 % vs
measured 23.6/18.4/4.4 % with particle numbers from the burden volume.

## Project structure

```
public/                     ← the deployed website (static)
  index.html
  assets/css/style.css
  assets/js/app.js          ← UI: forms, tabs, KPIs, equations, charts, tables (generated from the Python schema)
  assets/js/furnace.js      ← interactive SVG furnace drawing
  assets/js/worker.js       ← Web Worker hosting Pyodide + the Python model
  bf_model/                 ← THE MODEL (Python + NumPy/SciPy; Pyodide loads both in the browser)
    manifest.json           ← list of .py files the browser loads
    registry.py             ← ordered list of model sections + pipeline
    core/                   ← constants, thermodynamics, schema helpers
    sections/               ← one file per model section
run_model.py                ← run the model from the command line
tests/test_model.py         ← balance-closure & physics tests
vercel.json / netlify.toml  ← deployment config (publish directory = public)
```

## Run locally

```powershell
python -m http.server 8765 --directory public
```
Open http://localhost:8765. (The first visit downloads the Python runtime, ≈ 10 MB, then it is cached.)

Command line / tests:
```powershell
python run_model.py                    # default case
python run_model.py my_inputs.json     # inputs exported from the web page (⋯ → Export inputs)
python -m pytest -q
python tests/validate_muchi_bfa.py     # Muchi BF (A) validation
```
Command-line use needs `numpy` and `scipy` (`pip install numpy scipy pytest`).

## Deploy

**Vercel:** import the repository (or run `vercel` in this folder). `vercel.json` sets the output directory to `public`; no build command.

**Netlify:** import the repository (or drag the `public` folder into Netlify Drop). `netlify.toml` sets `publish = "public"`.

## Adding / extending a model

1. Create `public/bf_model/sections/my_model.py`:

```python
from ..core.schema import Field, Group, Section, kpi, table, chart

INPUTS = [Group("my_inputs", "My Model Inputs", [
    Field("my_param", "Some parameter", "unit", 1.0, 0, 10, 0.1, "help text"),
])]

def compute(inp, ctx):
    mb = ctx["mass_balance"]            # results of earlier sections are available
    return {"answer": inp["my_param"] * mb["hm"]}

def report(inp, ctx):
    r = ctx["my_model"]
    return {"kpis": [kpi("Answer", r["answer"], "kg/h")],
            "tables": [], "charts": [], "warnings": []}

SECTION = Section("my_model", "My Model", "One-line description.", compute, report, INPUTS)
```

2. Register it in `public/bf_model/registry.py` (`SECTIONS` list — order = calculation order).
3. Add the file path to `public/bf_model/manifest.json` (a test checks you did).

The web page creates the input form and a results tab automatically.
Charts are plain [Plotly](https://plotly.com/javascript/) figure dicts, so any Plotly chart type works.
`report()` can also return `"equations"` (see `mass_balance.py`) to show a balance equation with numbers.

## Main assumptions

- Steady state; basis is hourly mass flows (t/h, Nm³/h). Hot-metal production follows from the Fe balance.
- Ores are given as dry analyses (Fe, FeO, gangue); the remainder to 100 % reports to slag as "other".
- Coke & coal by ultimate analysis; ash, dust and limestone compositions are fixed in `core/constants.py`.
- Hot-metal C, Si, Mn, P, S are targets; the rest of each element reports to slag. Sulphur to gas is neglected.
- All tuyere oxygen burns carbon to CO in the raceway; the remaining gasified carbon is solution loss / direct reduction (Rist approach).
- Heat losses are the closing term of the enthalpy balance; 60 % of them are distributed along the shaft wall in the thermal model.
- Reduction kinetics use temperature windows (semi-empirical) scaled to match r_d from the mass balance.

Results are engineering estimates for teaching and scoping, not plant guarantees.
