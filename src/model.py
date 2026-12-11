"""Transparent total cost of ownership (TCO) model for UK trucks.

The model compares diesel, battery-electric (BEV) and hydrogen fuel-cell
(FCEV) trucks on a like-for-like duty cycle. Every input is an explicit
assumption with a plausible range. Nothing in this module is a measured
fleet result.

Core formula (per vehicle):

    NPV = purchase price
          + infrastructure share
          + sum over years t=1..n of annual running cost / (1 + r) ** t
          - residual value / (1 + r) ** n

    cost per km = NPV / (annual km * n)

Annual running cost is energy + maintenance + fixed annual costs.
Costs are in pounds sterling, excluding VAT, in real terms.
"""

from __future__ import annotations

from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Vehicle:
    """Assumptions for one powertrain. All money values exclude VAT."""

    name: str
    purchase_price_gbp: float
    energy_use_per_km: float  # litres, kWh or kg of hydrogen per km
    energy_unit: str
    energy_price_gbp: float  # per litre, per kWh or per kg
    maintenance_gbp_per_km: float
    fixed_annual_gbp: float  # insurance, tax, inspections, admin
    residual_fraction: float  # share of purchase price after the holding period
    co2e_kg_per_energy_unit: float  # simplified well-to-wheel factor
    infrastructure_site_gbp: float = 0.0  # shared site cost, split across fleet
    infrastructure_per_vehicle_gbp: float = 0.0


@dataclass(frozen=True)
class Scenario:
    """Duty cycle and finance assumptions shared by all powertrains."""

    annual_km: float = 80_000.0
    holding_years: int = 7
    discount_rate: float = 0.05
    fleet_size: int = 5


def default_vehicles() -> dict[str, Vehicle]:
    """Baseline assumptions. See README for sources, ranges and caveats."""
    return {
        "Diesel": Vehicle(
            name="Diesel",
            purchase_price_gbp=120_000.0,
            energy_use_per_km=0.32,  # litres per km (32 litres per 100 km)
            energy_unit="litre",
            energy_price_gbp=1.25,  # per litre, excluding VAT
            maintenance_gbp_per_km=0.18,
            fixed_annual_gbp=6_000.0,
            residual_fraction=0.25,
            co2e_kg_per_energy_unit=2.51,  # kg CO2e per litre, DESNZ factor
        ),
        "Battery-electric": Vehicle(
            name="Battery-electric",
            purchase_price_gbp=300_000.0,
            energy_use_per_km=1.15,  # kWh per km
            energy_unit="kWh",
            energy_price_gbp=0.25,  # depot electricity per kWh, excluding VAT
            maintenance_gbp_per_km=0.12,
            fixed_annual_gbp=5_000.0,
            residual_fraction=0.20,
            co2e_kg_per_energy_unit=0.207,  # kg CO2e per kWh, grid average
            infrastructure_site_gbp=60_000.0,  # depot power and civils, shared
            infrastructure_per_vehicle_gbp=8_000.0,  # charge point per vehicle
        ),
        "Hydrogen fuel-cell": Vehicle(
            name="Hydrogen fuel-cell",
            purchase_price_gbp=400_000.0,
            energy_use_per_km=0.08,  # kg of hydrogen per km (8 kg per 100 km)
            energy_unit="kg H2",
            energy_price_gbp=9.0,  # per kg at a public refuelling station
            maintenance_gbp_per_km=0.16,
            fixed_annual_gbp=5_500.0,
            residual_fraction=0.15,
            # Simplified factor for low-carbon hydrogen supply. Grey hydrogen
            # would be far higher. This is an assumption, not a measurement.
            co2e_kg_per_energy_unit=2.0,
            # Public refuelling assumed, so no depot infrastructure cost.
            # The hydrogen price is assumed to include station costs.
        ),
    }


def infrastructure_share_gbp(vehicle: Vehicle, fleet_size: int) -> float:
    """Upfront infrastructure cost allocated to one vehicle."""
    if fleet_size < 1:
        raise ValueError("fleet_size must be at least 1")
    return (
        vehicle.infrastructure_site_gbp / fleet_size
        + vehicle.infrastructure_per_vehicle_gbp
    )


def annual_running_cost_gbp(vehicle: Vehicle, scenario: Scenario) -> float:
    """Energy + maintenance + fixed costs for one year, undiscounted."""
    energy = scenario.annual_km * vehicle.energy_use_per_km * vehicle.energy_price_gbp
    maintenance = scenario.annual_km * vehicle.maintenance_gbp_per_km
    return energy + maintenance + vehicle.fixed_annual_gbp


def discount_factor(rate: float, year: int) -> float:
    return 1.0 / (1.0 + rate) ** year


def compute_tco(vehicle: Vehicle, scenario: Scenario) -> dict[str, float | str]:
    """Return NPV, cost per km and a component breakdown for one vehicle."""
    if scenario.annual_km <= 0:
        raise ValueError("annual_km must be positive")
    if scenario.holding_years < 1:
        raise ValueError("holding_years must be at least 1")

    infra = infrastructure_share_gbp(vehicle, scenario.fleet_size)
    residual_gbp = vehicle.purchase_price_gbp * vehicle.residual_fraction
    residual_npv = residual_gbp * discount_factor(
        scenario.discount_rate, scenario.holding_years
    )

    # Discounted running-cost components, kept separate for the stacked chart.
    annuity = sum(
        discount_factor(scenario.discount_rate, year)
        for year in range(1, scenario.holding_years + 1)
    )
    energy_annual = (
        scenario.annual_km * vehicle.energy_use_per_km * vehicle.energy_price_gbp
    )
    maintenance_annual = scenario.annual_km * vehicle.maintenance_gbp_per_km
    energy_npv = energy_annual * annuity
    maintenance_npv = maintenance_annual * annuity
    fixed_npv = vehicle.fixed_annual_gbp * annuity
    running_npv = energy_npv + maintenance_npv + fixed_npv

    npv = vehicle.purchase_price_gbp + infra + running_npv - residual_npv
    lifetime_km = scenario.annual_km * scenario.holding_years

    # Annualised cost: the equal annual payment with the same NPV.
    r, n = scenario.discount_rate, scenario.holding_years
    capital_recovery = (r * (1 + r) ** n) / ((1 + r) ** n - 1) if r else 1.0 / n

    co2e_kg_per_km = vehicle.energy_use_per_km * vehicle.co2e_kg_per_energy_unit

    return {
        "powertrain": vehicle.name,
        "purchase_price_gbp": vehicle.purchase_price_gbp,
        "infrastructure_share_gbp": infra,
        "energy_npv_gbp": energy_npv,
        "maintenance_npv_gbp": maintenance_npv,
        "fixed_npv_gbp": fixed_npv,
        "residual_npv_gbp": residual_npv,
        "npv_gbp": npv,
        "annualised_cost_gbp": npv * capital_recovery,
        "cost_per_km_gbp": npv / lifetime_km,
        "lifetime_km": lifetime_km,
        "co2e_g_per_km": co2e_kg_per_km * 1000.0,
        "lifetime_co2e_tonnes": co2e_kg_per_km * lifetime_km / 1000.0,
    }


def compare_all(
    vehicles: dict[str, Vehicle] | None = None,
    scenario: Scenario | None = None,
) -> list[dict[str, float | str]]:
    vehicles = vehicles or default_vehicles()
    scenario = scenario or Scenario()
    return [compute_tco(v, scenario) for v in vehicles.values()]


def cumulative_discounted_cost(
    vehicle: Vehicle, scenario: Scenario
) -> list[tuple[int, float]]:
    """Cumulative discounted cost at year 0..n, residual credited in year n."""
    infra = infrastructure_share_gbp(vehicle, scenario.fleet_size)
    total = vehicle.purchase_price_gbp + infra
    points = [(0, total)]
    annual = annual_running_cost_gbp(vehicle, scenario)
    for year in range(1, scenario.holding_years + 1):
        total += annual * discount_factor(scenario.discount_rate, year)
        if year == scenario.holding_years:
            residual = vehicle.purchase_price_gbp * vehicle.residual_fraction
            total -= residual * discount_factor(scenario.discount_rate, year)
        points.append((year, total))
    return points


# One-at-a-time sensitivity ranges: (label, low value, high value, applier).
# The applier takes (vehicles, scenario, value) and returns new copies.
def _set_vehicle_field(field: str, name: str):
    def apply(vehicles, scenario, value):
        updated = dict(vehicles)
        updated[name] = replace(updated[name], **{field: value})
        return updated, scenario

    return apply


def _set_scenario_field(field: str):
    def apply(vehicles, scenario, value):
        return vehicles, replace(scenario, **{field: value})

    return apply


SENSITIVITY_CASES = [
    ("Hydrogen price (£/kg)", 6.0, 14.0,
     _set_vehicle_field("energy_price_gbp", "Hydrogen fuel-cell")),
    ("FCEV purchase price (£)", 300_000.0, 500_000.0,
     _set_vehicle_field("purchase_price_gbp", "Hydrogen fuel-cell")),
    ("Annual distance (km)", 50_000.0, 120_000.0,
     _set_scenario_field("annual_km")),
    ("Diesel price (£/litre)", 1.00, 1.60,
     _set_vehicle_field("energy_price_gbp", "Diesel")),
    ("FCEV hydrogen use (kg/km)", 0.065, 0.095,
     _set_vehicle_field("energy_use_per_km", "Hydrogen fuel-cell")),
    ("FCEV residual value (share)", 0.05, 0.30,
     _set_vehicle_field("residual_fraction", "Hydrogen fuel-cell")),
    ("Discount rate", 0.02, 0.09,
     _set_scenario_field("discount_rate")),
    ("FCEV maintenance (£/km)", 0.10, 0.22,
     _set_vehicle_field("maintenance_gbp_per_km", "Hydrogen fuel-cell")),
]


def sensitivity_analysis(
    vehicles: dict[str, Vehicle] | None = None,
    scenario: Scenario | None = None,
) -> list[dict[str, float | str]]:
    """How the FCEV minus diesel cost-per-km gap moves, one input at a time."""
    vehicles = vehicles or default_vehicles()
    scenario = scenario or Scenario()

    def gap(vs, sc) -> float:
        results = {r["powertrain"]: r for r in compare_all(vs, sc)}
        return float(results["Hydrogen fuel-cell"]["cost_per_km_gbp"]) - float(
            results["Diesel"]["cost_per_km_gbp"]
        )

    base_gap = gap(vehicles, scenario)
    rows = []
    for label, low, high, apply in SENSITIVITY_CASES:
        low_gap = gap(*apply(vehicles, scenario, low))
        high_gap = gap(*apply(vehicles, scenario, high))
        rows.append(
            {
                "parameter": label,
                "low_value": low,
                "high_value": high,
                "gap_at_low_gbp_per_km": low_gap,
                "gap_at_high_gbp_per_km": high_gap,
                "base_gap_gbp_per_km": base_gap,
                "swing_gbp_per_km": abs(high_gap - low_gap),
            }
        )
    return sorted(rows, key=lambda row: float(row["swing_gbp_per_km"]))


def find_break_even(xs: list[float], differences: list[float]) -> float | None:
    """First x where difference crosses zero, by linear interpolation."""
    for i in range(1, len(xs)):
        d0, d1 = differences[i - 1], differences[i]
        if d0 == 0:
            return xs[i - 1]
        if (d0 < 0) != (d1 < 0):
            fraction = abs(d0) / (abs(d0) + abs(d1))
            return xs[i - 1] + fraction * (xs[i] - xs[i - 1])
    return None


def required_fcev_purchase_price(
    vehicles: dict[str, Vehicle],
    scenario: Scenario,
    hydrogen_price_gbp: float,
    target: str = "Diesel",
) -> float | None:
    """FCEV purchase price that matches the target cost per km.

    Solved by bisection between £0 and £1,000,000. Returns None if even a
    free vehicle cannot match the target at the given hydrogen price.
    """
    target_cost = float(
        compute_tco(vehicles[target], scenario)["cost_per_km_gbp"]
    )
    fcev = replace(
        vehicles["Hydrogen fuel-cell"], energy_price_gbp=hydrogen_price_gbp
    )

    def cost_at(price: float) -> float:
        return float(
            compute_tco(replace(fcev, purchase_price_gbp=price), scenario)[
                "cost_per_km_gbp"
            ]
        )

    if cost_at(0.0) > target_cost:
        return None
    low, high = 0.0, 1_000_000.0
    for _ in range(60):
        mid = (low + high) / 2
        if cost_at(mid) < target_cost:
            low = mid
        else:
            high = mid
    return (low + high) / 2
