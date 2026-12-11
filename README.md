# Hydrogen Truck TCO Explorer

An interactive total cost of ownership (TCO) model comparing diesel,
battery-electric and hydrogen fuel-cell trucks for a small UK fleet. It
answers a practical question with transparent arithmetic: what would have
to change for a hydrogen truck to match diesel or battery-electric on cost
per kilometre?

Built by Samiur Rahman, Doctoral Researcher at the University of
Gloucestershire, working on supply chain management, machine learning,
explainable AI, hydrogen freight and Net Zero. The project sits alongside a
systematic review of zero-emission truck TCO. It is a modelling tool that
makes review-style assumptions testable. It does not report findings from
that review.

## Demo

The interactive app lets you change annual distance, fleet size, energy
prices, vehicle prices and the discount rate, and watch the cheapest option,
the cost breakdown, the break-even lines and the sensitivity ranking update.

The images below are preview renders generated from the same live model
output the app displays, using `scripts/make_preview_assets.py`. They are
labelled as previews inside each image because they are not browser
screenshots. Run the app to see the interactive version.

![Preview of KPI cards and cost breakdown](assets/demo-home.png)

![Preview of break-even charts](assets/demo-breakeven.png)

![Preview of sensitivity chart](assets/demo-sensitivity.png)

![Animation of model output as the hydrogen price falls](assets/demo.gif)

### How to run the demo

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run streamlit_app.py
```

Then open the local address Streamlit prints, usually
`http://localhost:8501`. The entry point is `streamlit_app.py` at the
repository root, so the project is ready to deploy on Streamlit Community
Cloud later by pointing it at that file. No deployment is included here.

## The problem

Small UK fleets face three powertrain choices with very different cost
shapes. Diesel trucks are cheap to buy and expensive to fuel. Battery-
electric trucks cost more upfront, need depot charging, and are cheap to
run. Hydrogen fuel-cell trucks promise fast refuelling and long range, but
both the vehicle and the fuel are currently expensive. A purchase-price
comparison alone misleads, and a fuel-cost comparison alone misleads in the
opposite direction. TCO puts every cost on one basis: pounds per kilometre
over the holding period, with future costs discounted.

## Business relevance

- A fleet operator can test whether a hydrogen truck could work on a
  specific duty cycle before committing capital.
- A policymaker or funder can see which lever matters most: vehicle price,
  hydrogen price, annual distance, or residual value.
- A researcher can expose every assumption, change one at a time, and show
  exactly how fragile or robust a conclusion is.

## Approach

For each powertrain the model calculates, per vehicle:

```text
NPV = purchase price
      + infrastructure share
      + discounted energy, maintenance and fixed costs over the holding period
      - discounted residual value

cost per km = NPV / (annual km x holding years)
```

Battery-electric depot infrastructure is a shared site cost plus a charge
point per vehicle, so larger fleets spread the site cost more thinly.
Hydrogen refuelling is assumed to happen at public stations, so station
costs sit inside the hydrogen price and no depot infrastructure is charged.
The model also reports a simplified carbon figure per kilometre. A fixed
seed (42) is set in the command line tool, although the model itself is
deterministic and uses no randomness.

The analysis adds three things on top of the baseline comparison:

1. **One-at-a-time sensitivity analysis** (tornado chart) for the hydrogen
   minus diesel cost gap.
2. **Break-even charts** against annual distance and hydrogen price, with
   the crossing point found by interpolation when one exists in the range
   tested.
3. **Fleet size scenarios** from 1 to 50 vehicles, plus a solver that finds
   the fuel-cell purchase price needed to match diesel at a given hydrogen
   price.

## Assumptions and sources

Every input below is a modelling assumption, not a measured fact. Published
sources inform the ranges. The baseline value inside each range is a choice
made for this model, and the app lets you change the most important ones.
Check current prices before using the tool for a real purchase decision.

| Assumption | Diesel | Battery-electric | Hydrogen fuel-cell | Range tested or plausible range | Source basis |
| --- | --- | --- | --- | --- | --- |
| Purchase price, ex VAT | £120,000 | £300,000 | £400,000 | FCEV £300,000 to £500,000 in sensitivity | Published zero-emission HGV cost studies (ICCT, Transport & Environment, Ricardo work for the Department for Transport). Prices move quickly and vary by weight class. |
| Energy use | 0.32 litres/km | 1.15 kWh/km | 0.08 kg/km | FCEV 0.065 to 0.095 kg/km | Manufacturer figures and simulation studies in the same published TCO literature. Real use depends on load, route and weather. |
| Energy price, ex VAT | £1.25/litre | £0.25/kWh depot | £9.00/kg | Diesel £1.00 to £1.60; hydrogen £6 to £14 | DESNZ weekly road fuel prices (pump price converted to ex VAT); DESNZ industrial electricity prices for depot supply; UK hydrogen station retail prices and DESNZ hydrogen production cost work. Public rapid charging would cost more than depot electricity. |
| Maintenance | £0.18/km | £0.12/km | £0.16/km | FCEV £0.10 to £0.22/km | Published TCO studies. Electric drivetrains have fewer moving parts; fuel-cell maintenance evidence is thin. |
| Fixed annual costs | £6,000 | £5,000 | £5,500 | Held fixed | Insurance, vehicle tax, inspections and administration. Illustrative values for a small fleet. |
| Residual value after 7 years | 25% of price | 20% of price | 15% of price | FCEV 5% to 30% | Assumption. The used market for zero-emission HGVs is young, so this is one of the weakest inputs. |
| Infrastructure | None | £60,000 site plus £8,000 per vehicle | None, public refuelling | Fleet of 1 to 50 | Depot charging cost guidance from UK government and industry sources (OZEV and charge point installers). Site civils and grid connection costs vary widely. |
| Annual distance | 80,000 km for all | 80,000 km | 80,000 km | 20,000 to 160,000 km | Regional distribution duty cycle. Sensitivity uses 50,000 to 120,000 km. |
| Holding period | 7 years | 7 years | 7 years | 3 to 12 years in the app | Typical first-owner HGV holding period in published TCO studies. |
| Discount rate | 5% real | 5% real | 5% real | 2% to 9% | HM Treasury Green Book social time preference rate is 3.5%. A private fleet cost of capital is usually higher, hence 5% baseline. |
| Carbon factor | 2.51 kg CO2e/litre | 0.207 kg CO2e/kWh | 2.0 kg CO2e/kg H2 | Not varied | DESNZ greenhouse gas conversion factors for diesel and grid electricity. The hydrogen factor assumes low-carbon supply and is an assumption; grey hydrogen would be far higher. |

## Key findings from the baseline run

Baseline: 80,000 km per year, 7 years, 5% discount rate, fleet of 5,
hydrogen at £9 per kg. These numbers come from running
`python -m src.main` and are stored in `outputs/summary.json`.

| Powertrain | TCO per truck (NPV) | Annualised cost | Cost per km | CO2e |
| --- | ---: | ---: | ---: | ---: |
| Diesel | £401,886 | £69,454/year | £0.72/km | 803 g/km |
| Battery-electric | £494,927 | £85,533/year | £0.88/km | 238 g/km |
| Hydrogen fuel-cell | £796,545 | £137,659/year | £1.42/km | 160 g/km |

- Diesel is cheapest in the baseline run. Hydrogen costs £0.70/km more
  than diesel and £0.54/km more than battery-electric.
- There is no break-even inside the ranges tested: not on hydrogen price
  (£3 to £15 per kg in the chart), and not on annual distance (20,000 to
  160,000 km per year).
- Even with hydrogen at £0 per kg, the fuel-cell truck costs £0.83/km,
  still above diesel at £0.72/km. The purchase price alone keeps it behind.
- At £6 per kg, the fuel-cell truck would need a purchase price near
  £82,604 to match diesel. At £9 per kg, even a free fuel-cell truck would
  not match diesel, because its running costs alone are higher.
- The tornado chart ranks what matters most for the hydrogen minus diesel
  gap: hydrogen price first (gap £0.51 to £1.04/km across £6 to £14 per
  kg), then annual distance (£0.55 to £0.98/km across 50,000 to 120,000
  km), then fuel-cell purchase price (£0.55 to £0.86/km across £300,000 to
  £500,000). The discount rate matters least (£0.68 to £0.72/km).
- Fleet size mainly helps battery-electric, by spreading depot costs:
  £0.97/km for a single truck, £0.88/km at 5 trucks and £0.86/km at 50
  trucks. Diesel and hydrogen are unchanged in this model because neither
  carries shared depot infrastructure.
- Carbon tells the opposite story to cost in this run: 450 tonnes CO2e per
  diesel truck over 7 years, against 133 tonnes for battery-electric and
  90 tonnes for hydrogen on the stated low-carbon hydrogen assumption.

A more favourable hydrogen scenario shows the gap narrowing but not
closing. At 120,000 km per year, hydrogen at £6 per kg and a fleet of 25,
the same model gives diesel £0.64/km, battery-electric £0.69/km and
hydrogen £0.99/km.

![Cost per km by powertrain](outputs/charts/cost_per_km_by_powertrain.png)

![Sensitivity tornado chart](outputs/charts/tornado_sensitivity.png)

![Break-even against annual distance](outputs/charts/breakeven_annual_km.png)

![Break-even against hydrogen price](outputs/charts/breakeven_hydrogen_price.png)

## How to run the command line tool

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m src.main
```

Useful options:

```bash
python -m src.main --annual-km 120000 --hydrogen-price 6 --fleet-size 25
python -m src.main --help
```

Outputs land in `outputs/`: `results.csv`, `sensitivity.csv`,
`fleet_size_scenarios.csv`, `summary.json`, a standalone `report.html`,
and six titled chart PNGs in `outputs/charts/`.

## Tests

```bash
python tests/test_model.py
```

The same file also runs under pytest if it is installed. Seven smoke tests
cover the cost per km identity, infrastructure spreading, the direction of
price and distance effects, sensitivity ordering and break-even
interpolation.

## Project structure

```text
streamlit_app.py        Interactive demo (Streamlit Community Cloud entry point)
src/model.py            TCO model, sensitivity analysis, break-even solver
src/charts.py           Matplotlib and seaborn charts for the CLI report
src/main.py             Command line entry point: python -m src.main
tests/test_model.py     Smoke tests, runnable with or without pytest
outputs/                CSV, JSON, HTML report and chart PNGs from the baseline run
assets/                 Demo preview images and animation for this README
scripts/                Regenerates the README preview assets from model output
.streamlit/config.toml  App theme
STUDY-GUIDE.md          Plain-English study notes for explaining the project
```

## Limitations

- One truck class on one duty cycle. Weight class, payload, route profile
  and dwell time can change the ranking, and none of them is modelled.
- No payload penalty for batteries or hydrogen tanks, no driver cost, no
  downtime or refuelling time cost, and no value placed on range or
  operational flexibility.
- No grants, tax reliefs, road user levy differences, congestion or clean
  air zone charges, and no carbon price. Policy support could close part
  of the gap and should be added as an explicit scenario, not hidden.
- Prices are static. The model does not forecast vehicle price falls,
  electricity price paths or hydrogen production cost reductions. The
  break-even solver is the honest way to ask what future prices would need
  to be.
- Residual values for zero-emission HGVs are assumptions with weak
  evidence. The sensitivity chart shows how much that uncertainty matters.
- Carbon figures use simplified factors. They are not a life cycle
  assessment and exclude vehicle manufacture and infrastructure emissions.
- One-at-a-time sensitivity ignores interactions. In reality hydrogen
  price, vehicle price and residual value would move together.

## What was learned

Building the model made three points concrete. First, energy cost per
kilometre is simple multiplication, yet it decides a lot: diesel
0.32 x £1.25 = £0.40/km, battery-electric 1.15 x £0.25 = £0.29/km,
hydrogen 0.08 x £9 = £0.72/km. Second, discounting and residual value
quietly shape the answer, which is why they belong in the assumptions
table rather than in footnotes. Third, a negative result can be the most
useful output: showing that no break-even exists in the tested range, and
exactly which price would create one, is more decision-ready than a single
headline cost.

## Licence

MIT. See `LICENSE`.
