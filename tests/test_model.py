"""Smoke tests. Run with pytest, or directly: python tests/test_model.py"""

import sys
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.model import (  # noqa: E402
    Scenario,
    compare_all,
    compute_tco,
    default_vehicles,
    find_break_even,
    infrastructure_share_gbp,
    sensitivity_analysis,
)


def test_all_powertrains_present_and_positive():
    results = compare_all()
    assert [r["powertrain"] for r in results] == [
        "Diesel", "Battery-electric", "Hydrogen fuel-cell",
    ]
    for row in results:
        assert float(row["npv_gbp"]) > 0
        assert float(row["cost_per_km_gbp"]) > 0


def test_cost_per_km_matches_npv_over_lifetime_km():
    scenario = Scenario()
    row = compute_tco(default_vehicles()["Diesel"], scenario)
    expected = float(row["npv_gbp"]) / (scenario.annual_km * scenario.holding_years)
    assert abs(float(row["cost_per_km_gbp"]) - expected) < 1e-9


def test_cheaper_hydrogen_lowers_fcev_cost():
    vehicles = default_vehicles()
    dear = compute_tco(vehicles["Hydrogen fuel-cell"], Scenario())
    cheap_vehicle = replace(vehicles["Hydrogen fuel-cell"], energy_price_gbp=4.0)
    cheap = compute_tco(cheap_vehicle, Scenario())
    assert float(cheap["cost_per_km_gbp"]) < float(dear["cost_per_km_gbp"])


def test_larger_fleet_spreads_bev_infrastructure():
    bev = default_vehicles()["Battery-electric"]
    assert infrastructure_share_gbp(bev, 1) > infrastructure_share_gbp(bev, 25)
    # 60,000 site cost over 5 vehicles plus 8,000 per vehicle = 20,000.
    assert infrastructure_share_gbp(bev, 5) == 20_000.0


def test_higher_annual_km_lowers_cost_per_km():
    diesel = default_vehicles()["Diesel"]
    low = compute_tco(diesel, Scenario(annual_km=40_000))
    high = compute_tco(diesel, Scenario(annual_km=120_000))
    assert float(high["cost_per_km_gbp"]) < float(low["cost_per_km_gbp"])


def test_sensitivity_rows_are_sorted_by_swing():
    rows = sensitivity_analysis()
    swings = [float(r["swing_gbp_per_km"]) for r in rows]
    assert swings == sorted(swings)
    assert len(rows) == 8


def test_find_break_even_interpolates_and_reports_none():
    assert find_break_even([0.0, 10.0], [-1.0, 1.0]) == 5.0
    assert find_break_even([0.0, 10.0], [1.0, 2.0]) is None


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for test in tests:
        test()
        print(f"PASS {test.__name__}")
    print(f"{len(tests)} tests passed.")
