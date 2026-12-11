"""Generate README preview images and an animated GIF from real model output.

These are preview renders built from the same src/model.py results the
Streamlit app displays. They are not browser screenshots. Run:

    python scripts/make_preview_assets.py
"""

from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter
from matplotlib.patches import FancyBboxPatch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.model import Scenario, compare_all, default_vehicles, sensitivity_analysis

ASSETS = Path(__file__).resolve().parents[1] / "assets"
COLORS = {"Diesel": "#4C4C4C", "Battery-electric": "#1B7F5A",
          "Hydrogen fuel-cell": "#1F6FEB"}
NOTE = "Preview render from live model output (not a browser screenshot)"


def demo_home(results, scenario) -> None:
    fig = plt.figure(figsize=(12, 7))
    fig.patch.set_facecolor("white")
    fig.text(0.04, 0.94, "Hydrogen Truck TCO Explorer", fontsize=22, weight="bold")
    fig.text(0.04, 0.905,
             "Diesel against battery-electric against hydrogen for a small UK fleet. "
             "Baseline: 80,000 km/year, 7 years, fleet of 5.",
             fontsize=11, color="#444444")
    cheapest = min(results, key=lambda r: float(r["cost_per_km_gbp"]))
    for i, row in enumerate(results):
        x = 0.04 + i * 0.32
        name = str(row["powertrain"])
        edge = "#1B7F5A" if name == cheapest["powertrain"] else "#D5DCE5"
        box = FancyBboxPatch((x, 0.72), 0.29, 0.14, boxstyle="round,pad=0.01",
                             facecolor="#F2F5F9", edgecolor=edge, linewidth=2.5,
                             transform=fig.transFigure)
        fig.add_artist(box)
        badge = "  (cheapest)" if name == cheapest["powertrain"] else ""
        fig.text(x + 0.015, 0.825, name + badge, fontsize=12, color="#444444")
        fig.text(x + 0.015, 0.765, f"£{float(row['cost_per_km_gbp']):.2f} / km",
                 fontsize=20, weight="bold", color=COLORS[name])
        fig.text(x + 0.015, 0.73,
                 f"£{float(row['npv_gbp']):,.0f} per truck  ·  "
                 f"{float(row['co2e_g_per_km']):,.0f} g CO2e/km",
                 fontsize=10, color="#444444")
    ax = fig.add_axes([0.07, 0.10, 0.89, 0.55])
    lifetime_km = scenario.annual_km * scenario.holding_years
    parts = [
        ("Capital, net of residual",
         [(float(r["purchase_price_gbp"]) + float(r["infrastructure_share_gbp"])
           - float(r["residual_npv_gbp"])) / lifetime_km for r in results], "#8E9AAF"),
        ("Energy", [float(r["energy_npv_gbp"]) / lifetime_km for r in results], "#E8A33D"),
        ("Maintenance",
         [float(r["maintenance_npv_gbp"]) / lifetime_km for r in results], "#5B8E7D"),
        ("Fixed costs",
         [float(r["fixed_npv_gbp"]) / lifetime_km for r in results], "#BC6C25"),
    ]
    bottom = [0.0] * 3
    for label, values, color in parts:
        ax.bar([str(r["powertrain"]) for r in results], values,
               bottom=bottom, label=label, color=color)
        bottom = [b + v for b, v in zip(bottom, values)]
    ax.set_title("Cost per km by powertrain and cost component")
    ax.set_ylabel("Discounted cost per km (£)")
    ax.legend(fontsize=9, ncol=4, loc="upper left")
    ax.grid(axis="y", alpha=0.3)
    fig.text(0.04, 0.02, NOTE, fontsize=9, style="italic", color="#666666")
    fig.savefig(ASSETS / "demo-home.png", dpi=150)
    plt.close(fig)


def demo_breakeven(vehicles, scenario, results) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.5))
    kms = [float(x) for x in range(20_000, 160_001, 5_000)]
    for name in vehicles:
        costs = []
        for km in kms:
            rows = {r["powertrain"]: r for r in
                    compare_all(vehicles, replace(scenario, annual_km=km))}
            costs.append(float(rows[name]["cost_per_km_gbp"]))
        axes[0].plot([k / 1000 for k in kms], costs, label=name,
                     color=COLORS[name], linewidth=2.5)
    axes[0].set_title("Break-even check: annual distance")
    axes[0].set_xlabel("Annual distance (thousand km)")
    axes[0].set_ylabel("Cost per km (£)")
    axes[0].legend(); axes[0].grid(alpha=0.3)

    prices = [2.0 + 0.25 * i for i in range(57)]
    fcev = []
    for price in prices:
        updated = dict(vehicles)
        updated["Hydrogen fuel-cell"] = replace(
            updated["Hydrogen fuel-cell"], energy_price_gbp=price)
        rows = {r["powertrain"]: r for r in compare_all(updated, scenario)}
        fcev.append(float(rows["Hydrogen fuel-cell"]["cost_per_km_gbp"]))
    axes[1].plot(prices, fcev, label="Hydrogen fuel-cell",
                 color=COLORS["Hydrogen fuel-cell"], linewidth=2.5)
    by_name = {str(r["powertrain"]): r for r in results}
    for name in ("Diesel", "Battery-electric"):
        axes[1].axhline(float(by_name[name]["cost_per_km_gbp"]), linestyle="--",
                        color=COLORS[name], label=name)
    axes[1].set_title("Break-even check: hydrogen price")
    axes[1].set_xlabel("Hydrogen price (£ per kg)")
    axes[1].set_ylabel("Cost per km (£)")
    axes[1].legend(); axes[1].grid(alpha=0.3)
    fig.suptitle("No break-even in the ranges tested at baseline inputs", fontsize=14)
    fig.text(0.02, 0.01, NOTE, fontsize=9, style="italic", color="#666666")
    fig.tight_layout(rect=[0, 0.04, 1, 0.94])
    fig.savefig(ASSETS / "demo-breakeven.png", dpi=150)
    plt.close(fig)


def demo_sensitivity(vehicles, scenario) -> None:
    rows = sensitivity_analysis(vehicles, scenario)
    fig, ax = plt.subplots(figsize=(11, 6))
    for i, row in enumerate(rows):
        low, high = float(row["gap_at_low_gbp_per_km"]), float(row["gap_at_high_gbp_per_km"])
        ax.barh(i, max(low, high) - min(low, high), left=min(low, high),
                color=COLORS["Hydrogen fuel-cell"], alpha=0.8)
    ax.set_yticks(range(len(rows)), [str(r["parameter"]) for r in rows])
    ax.axvline(0, color="grey")
    ax.set_title("What moves the hydrogen minus diesel gap? (one input at a time)")
    ax.set_xlabel("Hydrogen fuel-cell minus diesel cost (£ per km)")
    ax.grid(axis="x", alpha=0.3)
    fig.text(0.02, 0.01, NOTE, fontsize=9, style="italic", color="#666666")
    fig.tight_layout(rect=[0, 0.04, 1, 1])
    fig.savefig(ASSETS / "demo-sensitivity.png", dpi=150)
    plt.close(fig)


def demo_gif(vehicles, scenario) -> None:
    prices = [14.0, 12.0, 10.0, 9.0, 8.0, 6.0, 5.0, 4.0, 3.0]
    frames = []
    for price in prices:
        updated = dict(vehicles)
        updated["Hydrogen fuel-cell"] = replace(
            updated["Hydrogen fuel-cell"], energy_price_gbp=price)
        rows = compare_all(updated, scenario)
        frames.append((price, [float(r["cost_per_km_gbp"]) for r in rows]))
    names = list(vehicles)
    fig, ax = plt.subplots(figsize=(9, 5.5))

    def draw(i):
        price, costs = frames[i]
        ax.clear()
        bars = ax.bar(names, costs, color=[COLORS[n] for n in names])
        for bar, cost in zip(bars, costs):
            ax.text(bar.get_x() + bar.get_width() / 2, cost + 0.03,
                    f"£{cost:.2f}/km", ha="center", fontsize=11)
        ax.set_ylim(0, 2.0)
        ax.set_ylabel("Cost per km (£)")
        ax.set_title(f"Hydrogen price slider: £{price:.0f} per kg\n"
                     "Cheapest option stays diesel in this range")
        ax.grid(axis="y", alpha=0.3)
        fig.text(0.02, 0.01, "Animation of live model output (not a screen recording)",
                 fontsize=9, style="italic", color="#666666")

    anim = FuncAnimation(fig, draw, frames=len(frames), interval=700)
    anim.save(ASSETS / "demo.gif", writer=PillowWriter(fps=1.4))
    plt.close(fig)
    for price, costs in frames:
        print(f"H2 £{price:.0f}/kg -> " + ", ".join(f"{c:.2f}" for c in costs))


def main() -> None:
    ASSETS.mkdir(exist_ok=True)
    vehicles, scenario = default_vehicles(), Scenario()
    results = compare_all(vehicles, scenario)
    demo_home(results, scenario)
    demo_breakeven(vehicles, scenario, results)
    demo_sensitivity(vehicles, scenario)
    demo_gif(vehicles, scenario)
    print("Wrote assets/demo-home.png, demo-breakeven.png, "
          "demo-sensitivity.png and demo.gif")


if __name__ == "__main__":
    main()
