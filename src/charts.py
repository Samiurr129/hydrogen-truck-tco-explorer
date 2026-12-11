"""Chart generation. Every chart is a titled PNG saved under outputs/charts."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns

from src.model import (
    Scenario,
    Vehicle,
    compare_all,
    cumulative_discounted_cost,
    find_break_even,
    sensitivity_analysis,
)

COLORS = {
    "Diesel": "#4C4C4C",
    "Battery-electric": "#1B7F5A",
    "Hydrogen fuel-cell": "#1F6FEB",
}


def _save(fig, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path, dpi=180)
    plt.close(fig)
    return path


def chart_cost_per_km(results, scenario: Scenario, out: Path) -> Path:
    """Stacked cost per km: capital (net of residual), energy, upkeep, fixed."""
    sns.set_theme(style="whitegrid")
    fig, ax = plt.subplots(figsize=(8, 5))
    labels = [str(r["powertrain"]) for r in results]
    lifetime_km = scenario.annual_km * scenario.holding_years
    capital = [
        (float(r["purchase_price_gbp"]) + float(r["infrastructure_share_gbp"])
         - float(r["residual_npv_gbp"])) / lifetime_km
        for r in results
    ]
    energy = [float(r["energy_npv_gbp"]) / lifetime_km for r in results]
    maintenance = [float(r["maintenance_npv_gbp"]) / lifetime_km for r in results]
    fixed = [float(r["fixed_npv_gbp"]) / lifetime_km for r in results]
    bottom = [0.0] * len(labels)
    for values, label, colour in [
        (capital, "Capital and infrastructure, net of residual", "#8E9AAF"),
        (energy, "Energy", "#E8A33D"),
        (maintenance, "Maintenance", "#5B8E7D"),
        (fixed, "Fixed annual costs", "#BC6C25"),
    ]:
        ax.bar(labels, values, bottom=bottom, label=label, color=colour)
        bottom = [b + v for b, v in zip(bottom, values)]
    for i, r in enumerate(results):
        total = float(r["cost_per_km_gbp"])
        ax.text(i, total + 0.02, f"£{total:.2f}/km", ha="center", fontsize=10)
    ax.set_title(
        f"Cost per km by powertrain ({scenario.annual_km:,.0f} km/year, "
        f"{scenario.holding_years} years, fleet of {scenario.fleet_size})"
    )
    ax.set_ylabel("Discounted cost per km (£)")
    ax.set_ylim(0, max(bottom) * 1.18)
    ax.legend(fontsize=8, loc="upper left")
    return _save(fig, out / "cost_per_km_by_powertrain.png")


def chart_cumulative(vehicles, scenario: Scenario, out: Path) -> Path:
    sns.set_theme(style="whitegrid")
    fig, ax = plt.subplots(figsize=(8, 5))
    for name, vehicle in vehicles.items():
        points = cumulative_discounted_cost(vehicle, scenario)
        ax.plot(
            [p[0] for p in points],
            [p[1] / 1000 for p in points],
            marker="o",
            label=name,
            color=COLORS[name],
        )
    ax.set_title("Cumulative discounted cost per vehicle (residual credited in final year)")
    ax.set_xlabel("Year")
    ax.set_ylabel("Cumulative discounted cost (£ thousand)")
    ax.legend()
    return _save(fig, out / "cumulative_cost.png")


def chart_tornado(vehicles, scenario: Scenario, out: Path) -> tuple[Path, list]:
    rows = sensitivity_analysis(vehicles, scenario)
    sns.set_theme(style="whitegrid")
    fig, ax = plt.subplots(figsize=(9, 5.5))
    base = float(rows[0]["base_gap_gbp_per_km"])
    for i, row in enumerate(rows):
        low = float(row["gap_at_low_gbp_per_km"])
        high = float(row["gap_at_high_gbp_per_km"])
        left, right = min(low, high), max(low, high)
        ax.barh(i, right - left, left=left, color="#1F6FEB", alpha=0.75)
        ax.text(left - 0.01, i, f"{left:.2f}", va="center", ha="right", fontsize=8)
        ax.text(right + 0.01, i, f"{right:.2f}", va="center", fontsize=8)
    ax.set_yticks(range(len(rows)), [str(r["parameter"]) for r in rows], fontsize=9)
    ax.axvline(base, color="black", linestyle="--", label=f"Baseline gap £{base:.2f}/km")
    ax.axvline(0, color="grey", linewidth=0.8)
    ax.set_title("Sensitivity of the hydrogen minus diesel cost gap (one input at a time)")
    ax.set_xlabel("Hydrogen fuel-cell minus diesel cost (£ per km)")
    ax.legend(fontsize=9)
    return _save(fig, out / "tornado_sensitivity.png"), rows


def chart_break_even_km(vehicles, scenario: Scenario, out: Path):
    kms = [float(x) for x in range(20_000, 160_001, 5_000)]
    series = {name: [] for name in vehicles}
    for km in kms:
        for row in compare_all(vehicles, replace(scenario, annual_km=km)):
            series[str(row["powertrain"])].append(float(row["cost_per_km_gbp"]))
    sns.set_theme(style="whitegrid")
    fig, ax = plt.subplots(figsize=(8, 5))
    for name, values in series.items():
        ax.plot([k / 1000 for k in kms], values, label=name, color=COLORS[name])
    ax.set_title("Break-even check: cost per km against annual distance")
    ax.set_xlabel("Annual distance (thousand km)")
    ax.set_ylabel("Cost per km (£)")
    ax.legend()
    path = _save(fig, out / "breakeven_annual_km.png")
    diffs = [
        h - d for h, d in zip(series["Hydrogen fuel-cell"], series["Diesel"])
    ]
    return path, find_break_even(kms, diffs), kms, series


def chart_break_even_hydrogen_price(vehicles, scenario: Scenario, out: Path):
    prices = [3.0 + 0.25 * i for i in range(49)]  # £3.00 to £15.00 per kg
    fcev_costs, diesel_cost, bev_cost = [], None, None
    for price in prices:
        updated = dict(vehicles)
        updated["Hydrogen fuel-cell"] = replace(
            updated["Hydrogen fuel-cell"], energy_price_gbp=price
        )
        results = {r["powertrain"]: r for r in compare_all(updated, scenario)}
        fcev_costs.append(float(results["Hydrogen fuel-cell"]["cost_per_km_gbp"]))
        diesel_cost = float(results["Diesel"]["cost_per_km_gbp"])
        bev_cost = float(results["Battery-electric"]["cost_per_km_gbp"])
    sns.set_theme(style="whitegrid")
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot(prices, fcev_costs, label="Hydrogen fuel-cell", color=COLORS["Hydrogen fuel-cell"])
    ax.axhline(diesel_cost, label="Diesel", color=COLORS["Diesel"], linestyle="--")
    ax.axhline(bev_cost, label="Battery-electric", color=COLORS["Battery-electric"], linestyle=":")
    ax.set_title("Break-even check: hydrogen price against cost per km")
    ax.set_xlabel("Hydrogen price (£ per kg)")
    ax.set_ylabel("Cost per km (£)")
    ax.legend()
    path = _save(fig, out / "breakeven_hydrogen_price.png")
    be_diesel = find_break_even(prices, [c - diesel_cost for c in fcev_costs])
    be_bev = find_break_even(prices, [c - bev_cost for c in fcev_costs])
    return path, be_diesel, be_bev


def chart_fleet_size(vehicles, scenario: Scenario, out: Path):
    sizes = [1, 2, 5, 10, 25, 50]
    series = {name: [] for name in vehicles}
    table = []
    for size in sizes:
        for row in compare_all(vehicles, replace(scenario, fleet_size=size)):
            series[str(row["powertrain"])].append(float(row["cost_per_km_gbp"]))
            table.append(
                {"fleet_size": size, "powertrain": row["powertrain"],
                 "cost_per_km_gbp": row["cost_per_km_gbp"]}
            )
    sns.set_theme(style="whitegrid")
    fig, ax = plt.subplots(figsize=(8, 5))
    for name, values in series.items():
        ax.plot(sizes, values, marker="o", label=name, color=COLORS[name])
    ax.set_xscale("log")
    ax.set_xticks(sizes, [str(s) for s in sizes])
    ax.set_title("Fleet size and cost per km (shared depot infrastructure spread wider)")
    ax.set_xlabel("Fleet size (vehicles, log scale)")
    ax.set_ylabel("Cost per km (£)")
    ax.legend()
    return _save(fig, out / "fleet_size_scenarios.png"), table


def make_all_charts(vehicles, scenario: Scenario, results, out: Path) -> dict:
    """Build every chart and return paths plus break-even and sensitivity data."""
    tornado_path, sensitivity_rows = chart_tornado(vehicles, scenario, out)
    km_path, km_break_even, _, _ = chart_break_even_km(vehicles, scenario, out)
    h2_path, h2_be_diesel, h2_be_bev = chart_break_even_hydrogen_price(
        vehicles, scenario, out
    )
    fleet_path, fleet_table = chart_fleet_size(vehicles, scenario, out)
    return {
        "charts": [
            chart_cost_per_km(results, scenario, out),
            chart_cumulative(vehicles, scenario, out),
            tornado_path,
            km_path,
            h2_path,
            fleet_path,
        ],
        "sensitivity_rows": sensitivity_rows,
        "annual_km_break_even": km_break_even,
        "hydrogen_price_break_even_vs_diesel": h2_be_diesel,
        "hydrogen_price_break_even_vs_bev": h2_be_bev,
        "fleet_table": fleet_table,
    }
