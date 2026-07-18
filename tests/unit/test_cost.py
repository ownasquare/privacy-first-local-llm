from decimal import Decimal

import pytest

from local_llm_ops.cost import calculate_costs


def test_cost_report_counts_non_cloud_costs() -> None:
    report = calculate_costs(
        hours=10,
        active_watts=80,
        electricity_rate=0.30,
        hardware_cost=1600,
        hardware_years=4,
        monthly_input_tokens=2_000_000,
        monthly_output_tokens=500_000,
        cloud_input_per_million=3.0,
        cloud_output_per_million=15.0,
    )

    assert report.electricity_cost == Decimal("0.2400")
    assert report.hardware_amortization == Decimal("33.3333")
    assert report.cloud_equivalent == Decimal("13.5000")
    assert report.local_total == Decimal("33.5733")
    assert report.cloud_comparison_label == "user-supplied API price comparison"


@pytest.mark.parametrize(
    "overrides",
    [
        {"hours": -1},
        {"active_watts": -1},
        {"electricity_rate": -1},
        {"hardware_cost": -1},
        {"hardware_years": 0},
        {"monthly_input_tokens": -1},
        {"cloud_output_per_million": -1},
    ],
)
def test_cost_report_rejects_invalid_inputs(overrides: dict[str, int]) -> None:
    inputs: dict[str, int | float] = {
        "hours": 10,
        "active_watts": 80,
        "electricity_rate": 0.30,
        "hardware_cost": 1600,
        "hardware_years": 4,
        "monthly_input_tokens": 2_000_000,
        "monthly_output_tokens": 500_000,
        "cloud_input_per_million": 3.0,
        "cloud_output_per_million": 15.0,
    }
    inputs.update(overrides)

    with pytest.raises(ValueError):
        calculate_costs(**inputs)
