"""Interactive demo: Hydrogen Truck TCO Explorer.

Run locally from the project root:

    streamlit run streamlit_app.py

The app is a thin presentation layer over src/model.py. Every number shown
comes from the same tested TCO model used by the command line tool.
"""

from __future__ import annotations

from dataclasses import replace

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.model import (
    Scenario,
    compare_all,
    default_vehicles,
    required_fcev_purchase_price,
    sensitivity_analysis,
)

COLORS = {
    "Diesel": "#4C4C4C",
    "Battery-electric": "#1B7F5A",
    "Hydrogen fuel-cell": "#1F6FEB",
}

st.set_page_config(
    page_title="Hydrogen Truck TCO Explorer",
    page_icon="🚛",
    layout="wide",
)

st.title("Hydrogen Truck TCO Explorer")
st.markdown(
    "Compare the total cost of ownership (TCO) of **diesel**, "
    "**battery-electric** and **hydrogen fuel-cell** trucks for a small UK "
    "fleet. Move the inputs in the sidebar and every result updates at once. "
    "All inputs are stated assumptions, not measured fleet data. Costs "
    "exclude VAT."
)

# ---------------------------------------------------------------- sidebar
st.sidebar.header("Your fleet and duty cycle")
annual_km = st.sidebar.slider("Annual distance per truck (km)", 20_000, 160_000, 80_000, 5_000)
fleet_size = st.sidebar.slider("Fleet size (trucks)", 1, 50, 5)
holding_years = st.sidebar.slider("Holding period (years)", 3, 12, 7)
discount_rate = st.sidebar.slider("Discount rate (%)", 0.0, 10.0, 5.0, 0.5) / 100

st.sidebar.header("Energy prices")
diesel_price = st.sidebar.slider("Diesel (£ per litre, ex VAT)", 0.80, 2.00, 1.25, 0.05)
electricity_price = st.sidebar.slider("Depot electricity (£ per kWh)", 0.10, 0.60, 0.25, 0.01)
hydrogen_price = st.sidebar.slider("Hydrogen (£ per kg)", 2.0, 16.0, 9.0, 0.5)

st.sidebar.header("Vehicle purchase prices")
diesel_vehicle = st.sidebar.slider("Diesel truck (£)", 60_000, 200_000, 120_000, 5_000)
bev_vehicle = st.sidebar.slider("Battery-electric truck (£)", 120_000, 500_000, 300_000, 10_000)
fcev_vehicle = st.sidebar.slider("Hydrogen fuel-cell truck (£)", 150_000, 600_000, 400_000, 10_000)

# ---------------------------------------------------------------- model
scenario = Scenario(
    annual_km=float(annual_km),
    holding_years=int(holding_years),
    discount_rate=float(discount_rate),
    fleet_size=int(fleet_size),
)
vehicles = default_vehicles()
vehicles["Diesel"] = replace(
    vehicles["Diesel"], energy_price_gbp=diesel_price,
    purchase_price_gbp=float(diesel_vehicle),
)
vehicles["Battery-electric"] = replace(
    vehicles["Battery-electric"], energy_price_gbp=electricity_price,
    purchase_price_gbp=float(bev_vehicle),
)
vehicles["Hydrogen fuel-cell"] = replace(
    vehicles["Hydrogen fuel-cell"], energy_price_gbp=hydrogen_price,
    purchase_price_gbp=float(fcev_vehicle),
)
results = compare_all(vehicles, scenario)
by_name = {str(r["powertrain"]): r for r in results}
cheapest = min(results, key=lambda r: float(r["cost_per_km_gbp"]))

st.success(
    f"Cheapest option with these inputs: **{cheapest['powertrain']}** at "
    f"**£{float(cheapest['cost_per_km_gbp']):.2f} per km** "
    f"(£{float(cheapest['npv_gbp']):,.0f} per truck over {holding_years} years, "
    f"discounted)."
)

# ---------------------------------------------------------------- KPI cards
columns = st.columns(3)
for column, row in zip(columns, results):
    name = str(row["powertrain"])
    badge = "  ·  cheapest" if name == cheapest["powertrain"] else ""
    with column:
        st.metric(
            label=f"{name}{badge}",
            value=f"£{float(row['cost_per_km_gbp']):.2f} / km",
            delta=(
                f"£{float(row['npv_gbp']):,.0f} per truck · "
                f"{float(row['co2e_g_per_km']):,.0f} g CO2e/km"
            ),
            delta_color="off",
        )

# ---------------------------------------------------------------- charts
tab_charts, tab_sensitivity, tab_table = st.tabs(
    ["Cost breakdown and break-even", "Sensitivity", "Results table"]
)

with tab_charts:
    lifetime_km = scenario.annual_km * scenario.holding_years
    components = {
        "Capital and infrastructure, net of residual": (
            lambda r: (float(r["purchase_price_gbp"])
                       + float(r["infrastructure_share_gbp"])
                       - float(r["residual_npv_gbp"])) / lifetime_km
        ),
        "Energy": lambda r: float(r["energy_npv_gbp"]) / lifetime_km,
        "Maintenance": lambda r: float(r["maintenance_npv_gbp"]) / lifetime_km,
        "Fixed annual costs": lambda r: float(r["fixed_npv_gbp"]) / lifetime_km,
    }
    fig = go.Figure()
    for label, fn in components.items():
        fig.add_bar(
            name=label,
            x=[str(r["powertrain"]) for r in results],
            y=[fn(r) for r in results],
        )
    fig.update_layout(
        barmode="stack",
        title="Cost per km by powertrain and cost component",
        yaxis_title="Discounted cost per km (£)",
        legend_title="Component",
        height=460,
    )
    st.plotly_chart(fig, width="stretch")

    left, right = st.columns(2)
    with left:
        kms = [float(x) for x in range(20_000, 160_001, 5_000)]
        fig_km = go.Figure()
        for name in vehicles:
            costs = []
            for km in kms:
                rows = compare_all(vehicles, replace(scenario, annual_km=km))
                costs.append(
                    float({r["powertrain"]: r for r in rows}[name]["cost_per_km_gbp"])
                )
            fig_km.add_scatter(
                x=[k / 1000 for k in kms], y=costs, mode="lines",
                name=name, line={"color": COLORS[name], "width": 3},
            )
        fig_km.update_layout(
            title="Break-even check: annual distance",
            xaxis_title="Annual distance (thousand km)",
            yaxis_title="Cost per km (£)",
            height=400,
        )
        st.plotly_chart(fig_km, width="stretch")
    with right:
        prices = [2.0 + 0.25 * i for i in range(57)]
        fcev_costs = []
        for price in prices:
            updated = dict(vehicles)
            updated["Hydrogen fuel-cell"] = replace(
                updated["Hydrogen fuel-cell"], energy_price_gbp=price
            )
            rows = {r["powertrain"]: r for r in compare_all(updated, scenario)}
            fcev_costs.append(float(rows["Hydrogen fuel-cell"]["cost_per_km_gbp"]))
        fig_h2 = go.Figure()
        fig_h2.add_scatter(
            x=prices, y=fcev_costs, mode="lines", name="Hydrogen fuel-cell",
            line={"color": COLORS["Hydrogen fuel-cell"], "width": 3},
        )
        for name in ("Diesel", "Battery-electric"):
            fig_h2.add_hline(
                y=float(by_name[name]["cost_per_km_gbp"]),
                line_dash="dash", line_color=COLORS[name],
                annotation_text=name,
            )
        fig_h2.update_layout(
            title="Break-even check: hydrogen price",
            xaxis_title="Hydrogen price (£ per kg)",
            yaxis_title="Cost per km (£)",
            height=400,
        )
        st.plotly_chart(fig_h2, width="stretch")

with tab_sensitivity:
    rows = sensitivity_analysis(vehicles, scenario)
    fig_t = go.Figure()
    for row in rows:
        low = float(row["gap_at_low_gbp_per_km"])
        high = float(row["gap_at_high_gbp_per_km"])
        fig_t.add_bar(
            y=[str(row["parameter"])],
            x=[max(low, high) - min(low, high)],
            base=[min(low, high)],
            orientation="h",
            marker_color=COLORS["Hydrogen fuel-cell"],
            showlegend=False,
            hovertemplate=(
                f"{row['parameter']}<br>Gap range: "
                f"£{min(low, high):.2f} to £{max(low, high):.2f} per km<extra></extra>"
            ),
        )
    fig_t.add_vline(x=0, line_color="grey")
    fig_t.update_layout(
        title="What moves the hydrogen minus diesel gap? (one input at a time)",
        xaxis_title="Hydrogen fuel-cell minus diesel cost (£ per km)",
        height=460,
    )
    st.plotly_chart(fig_t, width="stretch")
    st.caption(
        "Each bar shows the gap when one input moves across its stated range "
        "and everything else stays at the sidebar values. Longer bars matter more."
    )

with tab_table:
    frame = pd.DataFrame(results)[
        ["powertrain", "npv_gbp", "annualised_cost_gbp", "cost_per_km_gbp",
         "co2e_g_per_km", "lifetime_co2e_tonnes"]
    ].rename(columns={
        "powertrain": "Powertrain",
        "npv_gbp": "TCO per truck, NPV (£)",
        "annualised_cost_gbp": "Annualised cost (£/year)",
        "cost_per_km_gbp": "Cost per km (£)",
        "co2e_g_per_km": "CO2e (g/km)",
        "lifetime_co2e_tonnes": "Lifetime CO2e (tonnes)",
    })
    st.dataframe(frame, width="stretch", hide_index=True)
    st.download_button(
        "Download results as CSV",
        frame.to_csv(index=False),
        file_name="tco_results.csv",
        mime="text/csv",
    )

# ---------------------------------------------------------------- verdict
st.subheader("What would have to change for hydrogen to match diesel?")
required = required_fcev_purchase_price(vehicles, scenario, hydrogen_price)
if required is None:
    st.write(
        f"At £{hydrogen_price:.2f} per kg, even a free fuel-cell truck would "
        "not match diesel with these inputs, because its running costs alone "
        "are higher. Try a lower hydrogen price or a higher annual distance."
    )
else:
    st.write(
        f"At £{hydrogen_price:.2f} per kg, the fuel-cell truck would need a "
        f"purchase price near **£{required:,.0f}** to match diesel on cost "
        "per km, with every other input unchanged."
    )

st.divider()
st.caption(
    "Assumptions and limitations: one truck class on one duty cycle; energy "
    "use, maintenance, residual values and infrastructure costs are stated "
    "assumptions with ranges in the README, not measurements; no payload "
    "penalty, driver cost, downtime cost, grants or carbon price; hydrogen "
    "refuelling at public stations, so station costs sit inside the hydrogen "
    "price; battery-electric depot infrastructure is shared across the "
    "fleet. Built by Samiur Rahman, Doctoral Researcher, University of "
    "Gloucestershire. The model supports a systematic review of "
    "zero-emission truck TCO; it does not report review findings."
)
