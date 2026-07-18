"""Transparent local-operation and user-supplied cloud comparison costs."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

MONEY_QUANTUM = Decimal("0.0001")
MILLION = Decimal("1000000")
MONTHS_PER_YEAR = Decimal("12")


@dataclass(frozen=True)
class CostReport:
    """Monthly estimate with local costs kept separate from cloud comparison."""

    electricity_cost: Decimal
    hardware_amortization: Decimal
    local_total: Decimal
    cloud_equivalent: Decimal
    difference: Decimal
    cloud_comparison_label: str = "user-supplied API price comparison"


def _number(name: str, value: object, *, positive: bool = False) -> Decimal:
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"{name} must be a decimal number") from exc
    if not result.is_finite():
        raise ValueError(f"{name} must be finite")
    if positive and result <= 0:
        raise ValueError(f"{name} must be greater than zero")
    if not positive and result < 0:
        raise ValueError(f"{name} must not be negative")
    return result


def _money(value: Decimal) -> Decimal:
    return value.quantize(MONEY_QUANTUM, rounding=ROUND_HALF_UP)


def calculate_costs(
    *,
    hours: object,
    active_watts: object,
    electricity_rate: object,
    hardware_cost: object,
    hardware_years: object,
    monthly_input_tokens: object,
    monthly_output_tokens: object,
    cloud_input_per_million: object,
    cloud_output_per_million: object,
) -> CostReport:
    """Calculate monthly local cost and a user-provided API-price comparison."""

    hours_value = _number("hours", hours)
    watts_value = _number("active_watts", active_watts)
    electricity_value = _number("electricity_rate", electricity_rate)
    hardware_value = _number("hardware_cost", hardware_cost)
    years_value = _number("hardware_years", hardware_years, positive=True)
    input_tokens = _number("monthly_input_tokens", monthly_input_tokens)
    output_tokens = _number("monthly_output_tokens", monthly_output_tokens)
    input_price = _number("cloud_input_per_million", cloud_input_per_million)
    output_price = _number("cloud_output_per_million", cloud_output_per_million)

    electricity_cost = _money(hours_value * watts_value / Decimal("1000") * electricity_value)
    hardware_amortization = _money(hardware_value / (years_value * MONTHS_PER_YEAR))
    local_total = _money(electricity_cost + hardware_amortization)
    cloud_equivalent = _money(
        input_tokens / MILLION * input_price + output_tokens / MILLION * output_price
    )
    return CostReport(
        electricity_cost=electricity_cost,
        hardware_amortization=hardware_amortization,
        local_total=local_total,
        cloud_equivalent=cloud_equivalent,
        difference=_money(cloud_equivalent - local_total),
    )
