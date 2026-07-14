# pyright: reportPrivateUsage=false
"""Tick-grid conformance for limit and protected-market price validation.

``_resolve_price`` (limit) and ``_resolve_protected_market_price`` (market)
claim, in their own error message, that a price "must conform to tick size" --
but they only check the *decimal-place count* (``decimal_places(price) <=
config.price``). For every power-of-ten tick (0.1, 0.01, 0.001, 0.0001)
decimal-count and tick-grid membership describe the same set, so the check is
correct there. For the two half-step ticks the SDK also supports -- 0.005
(3 dp) and 0.0025 (4 dp) -- they diverge: 0.007 has three decimals but is not a
multiple of 0.005, so it passes validation, gets signed, and is sent to the
exchange, which rejects it for not matching the market's tick size. The
client-side guard that exists to prevent that wasted round-trip fails to.
"""

from decimal import Decimal

import pytest

from polymarket._internal.actions.orders.limit import _resolve_price
from polymarket._internal.actions.orders.market import _resolve_protected_market_price
from polymarket.errors import UserInputError

# Off-grid prices whose decimal-place count is within the tick's allowance but
# which are NOT integer multiples of the tick. These currently slip through.
_OFF_GRID = [
    (Decimal("0.007"), Decimal("0.005")),  # 3 dp, allowed=3, but 0.007 % 0.005 = 0.002
    (Decimal("0.013"), Decimal("0.005")),  # 3 dp, allowed=3, but 0.013 % 0.005 = 0.003
    (Decimal("0.0033"), Decimal("0.0025")),  # 4 dp, allowed=4, but 0.0033 % 0.0025 = 0.0008
    (Decimal("0.0077"), Decimal("0.0025")),  # 4 dp, allowed=4, but 0.0077 % 0.0025 = 0.0002
]

# On-grid prices that must keep working -- the fix must not reject valid prices.
# Includes the exact range boundaries (price == tick, price == 1 - tick).
_ON_GRID = [
    (Decimal("0.005"), Decimal("0.005")),  # lower bound: price == tick
    (Decimal("0.015"), Decimal("0.005")),
    (Decimal("0.500"), Decimal("0.005")),
    (Decimal("0.995"), Decimal("0.005")),  # upper bound: price == 1 - tick
    (Decimal("0.0075"), Decimal("0.0025")),
    (Decimal("0.9975"), Decimal("0.0025")),  # upper bound
    (Decimal("0.5"), Decimal("0.01")),  # power-of-ten tick, unaffected
]


@pytest.mark.parametrize("price,tick", _OFF_GRID)
def test_resolve_price_rejects_off_grid_half_tick(price: Decimal, tick: Decimal) -> None:
    with pytest.raises(UserInputError, match="multiple of tick size"):
        _resolve_price(price, tick)


@pytest.mark.parametrize("price,tick", _OFF_GRID)
def test_resolve_protected_market_price_rejects_off_grid_half_tick(
    price: Decimal, tick: Decimal
) -> None:
    with pytest.raises(UserInputError, match="multiple of tick size"):
        _resolve_protected_market_price(price, tick, field="min_price")


@pytest.mark.parametrize("price,tick", _ON_GRID)
def test_resolve_price_accepts_on_grid(price: Decimal, tick: Decimal) -> None:
    assert _resolve_price(price, tick) == price


@pytest.mark.parametrize("price,tick", _ON_GRID)
def test_resolve_protected_market_price_accepts_on_grid(price: Decimal, tick: Decimal) -> None:
    assert _resolve_protected_market_price(price, tick, field="min_price") == price


def test_power_of_ten_too_many_decimals_still_raises_decimal_message() -> None:
    """Regression guard: the pre-existing decimal-count error path is unchanged
    for power-of-ten ticks (the fix is purely additive, running after it)."""
    with pytest.raises(UserInputError, match="decimal places"):
        _resolve_price(Decimal("0.123"), Decimal("0.01"))
