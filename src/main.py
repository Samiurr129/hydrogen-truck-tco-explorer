"""Command line entry point.

Run from the project root:

    python -m src.main
    python -m src.main --annual-km 100000 --hydrogen-price 6 --fleet-size 10

Outputs are written to outputs/: results.csv, summary.json, report.html
and chart PNGs in outputs/charts/.
"""

from __future__ import annotations

import argparse
import json
import random
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np
import pandas as pd

from src.charts import make_all_charts
from src.model import (
    Scenario,
    compare_all,
    compute_tco,
    default_vehicles,
    required_fcev_purchase_price,
)

SEED = 42


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Compare diesel, battery-electric and hydrogen truck TCO."
    )
    parser.add_argument("--annual-km", type=float, default=80_000.0)
    parser.add_argument("--holding-years", type=int, default=7)
    parser.add_argument("--discount-rate", type=float, default=0.05)
    parser.add_argument("--fleet-size", type=int, default=5)
    parser.add_argument("--hydrogen-price", type=float, default=9.0,
                        help="Hydrogen price in pounds per kg")
    parser.add_argument("--diesel-price", type=float, default=1.25,
                        help="Diesel price in pounds per litre, excluding VAT")
    parser.add_argument("--electricity-price", type=float, default=0.25,
                        help="Depot electricity price in pounds per kWh")
    parser.add_argument("--output-dir", type=Path, default=Path("outputs"))
    return parser.parse_args()


def build_report_html(results: pd.DataFrame, summary: dict, chart_names: list[str]) -> str:
    table = results.to_html(index=False, float_format=lambda x: f"{x:,.2f}")
    images = "\n".join(
        f'<figure><img src="charts/{name}" alt="{name}" style="max-width:100%"></figure>'
        for name in chart_names
    )
    findings = "\n".join(f"<li>{line}</li>" for line in summary["findings"])
    return f"""<!DOCTYPE html>
<html lang="en-GB">
<head><meta charset="utf-8">
<title>Hydrogen Truck TCO Explorer: report</title>
<style>body{{font-family:system-ui,sans-serif;max-width:900px;margin:2rem auto;
padding:0 1rem;line-height:1.5}}table{{border-collapse:collapse;font-size:.85rem}}
td,th{{border:1px solid #ccc;padding:.3rem .5rem;text-align:right}}
td:first-child,th:first-child{{text-align:left}}</style></head>
<body>
<h1>Hydrogen Truck TCO Explorer</h1>
<p>Diesel against battery-electric against hydrogen fuel-cell trucks for a
small UK fleet. All inputs are stated assumptions, not measured fleet data.
Costs exclude VAT.</p>
<h2>Key findings from this run</h2>
<ul>{findings}</ul>
<h2>Results table</h2>
{table}
<h2>Charts</h2>
{images}
<p>See README.md for assumptions, sources and limitations.</p>
</body></html>
"""


def main() -> None:
    random.seed(SEED)
    np.random.seed(SEED)
    args = parse_args()

    scenario = Scenario(
        annual_km=args.annual_km,
        holding_years=args.holding_years,
        discount_rate=args.discount_rate,
        fleet_size=args.fleet_size,
    )
    vehicles = default_vehicles()
    vehicles["Diesel"] = replace(vehicles["Diesel"], energy_price_gbp=args.diesel_price)
    vehicles["Battery-electric"] = replace(
        vehicles["Battery-electric"], energy_price_gbp=args.electricity_price
    )
    vehicles["Hydrogen fuel-cell"] = replace(
        vehicles["Hydrogen fuel-cell"], energy_price_gbp=args.hydrogen_price
    )

    results = compare_all(vehicles, scenario)
    frame = pd.DataFrame(results)
    out = args.output_dir
    charts_dir = out / "charts"
    chart_data = make_all_charts(vehicles, scenario, results, charts_dir)

    by_name = {str(r["powertrain"]): r for r in results}
    diesel = float(by_name["Diesel"]["cost_per_km_gbp"])
    bev = float(by_name["Battery-electric"]["cost_per_km_gbp"])
    fcev = float(by_name["Hydrogen fuel-cell"]["cost_per_km_gbp"])
    cheapest = min(results, key=lambda r: float(r["cost_per_km_gbp"]))

    def break_even_text(value, unit: str, label: str) -> str:
        if value is None:
            return f"No break-even for {label} inside the range tested."
        return f"Break-even for {label}: {value:,.2f} {unit}."

    findings = [
        f"Cheapest option in this run: {cheapest['powertrain']} at "
        f"£{float(cheapest['cost_per_km_gbp']):.2f} per km.",
        f"Diesel £{diesel:.2f}/km, battery-electric £{bev:.2f}/km, "
        f"hydrogen fuel-cell £{fcev:.2f}/km.",
        f"Hydrogen costs £{fcev - diesel:.2f}/km more than diesel and "
        f"£{fcev - bev:.2f}/km more than battery-electric in this run.",
        break_even_text(
            chart_data["hydrogen_price_break_even_vs_diesel"],
            "£/kg", "hydrogen price against diesel",
        ),
        break_even_text(
            chart_data["hydrogen_price_break_even_vs_bev"],
            "£/kg", "hydrogen price against battery-electric",
        ),
        break_even_text(
            chart_data["annual_km_break_even"],
            "km/year", "annual distance, hydrogen against diesel",
        ),
    ]
    free_h2 = compute_tco(
        replace(vehicles["Hydrogen fuel-cell"], energy_price_gbp=0.0), scenario
    )
    findings.append(
        "Even with hydrogen at £0/kg, the fuel-cell truck costs "
        f"£{float(free_h2['cost_per_km_gbp']):.2f}/km in this run, so the "
        "purchase price alone keeps it above diesel."
    )
    required = {}
    for h2_price in (6.0, 9.0):
        price = required_fcev_purchase_price(vehicles, scenario, h2_price)
        required[str(h2_price)] = price
        if price is None:
            findings.append(
                f"At £{h2_price:.0f}/kg hydrogen, even a free fuel-cell truck "
                "would not match diesel in this run."
            )
        else:
            findings.append(
                f"At £{h2_price:.0f}/kg hydrogen, the fuel-cell truck would "
                f"need a purchase price near £{price:,.0f} to match diesel."
            )

    summary = {
        "seed": SEED,
        "scenario": asdict(scenario),
        "energy_prices_gbp": {
            "diesel_per_litre": args.diesel_price,
            "electricity_per_kwh": args.electricity_price,
            "hydrogen_per_kg": args.hydrogen_price,
        },
        "results": results,
        "sensitivity_fcev_minus_diesel": chart_data["sensitivity_rows"],
        "fleet_size_table": chart_data["fleet_table"],
        "annual_km_break_even": chart_data["annual_km_break_even"],
        "hydrogen_price_break_even_vs_diesel": chart_data[
            "hydrogen_price_break_even_vs_diesel"
        ],
        "hydrogen_price_break_even_vs_bev": chart_data[
            "hydrogen_price_break_even_vs_bev"
        ],
        "findings": findings,
        "required_fcev_purchase_price_vs_diesel": required,
        "fcev_cost_per_km_at_zero_hydrogen_price": float(free_h2["cost_per_km_gbp"]),
        "charts": [p.name for p in chart_data["charts"]],
    }

    out.mkdir(parents=True, exist_ok=True)
    frame.to_csv(out / "results.csv", index=False)
    pd.DataFrame(chart_data["sensitivity_rows"]).to_csv(
        out / "sensitivity.csv", index=False
    )
    pd.DataFrame(chart_data["fleet_table"]).to_csv(
        out / "fleet_size_scenarios.csv", index=False
    )
    (out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    (out / "report.html").write_text(
        build_report_html(frame, summary, summary["charts"]), encoding="utf-8"
    )

    print("Hydrogen Truck TCO Explorer")
    print(
        f"Scenario: {scenario.annual_km:,.0f} km/year, {scenario.holding_years} years, "
        f"discount rate {scenario.discount_rate:.1%}, fleet of {scenario.fleet_size}"
    )
    print(
        frame[
            ["powertrain", "npv_gbp", "annualised_cost_gbp", "cost_per_km_gbp",
             "co2e_g_per_km", "lifetime_co2e_tonnes"]
        ].to_string(index=False, float_format=lambda x: f"{x:,.2f}")
    )
    print()
    for line in findings:
        print(f"- {line}")
    print(f"\nWrote {out}/results.csv, sensitivity.csv, fleet_size_scenarios.csv,")
    print(f"summary.json, report.html and {len(summary['charts'])} charts in {charts_dir}/")


if __name__ == "__main__":
    main()
