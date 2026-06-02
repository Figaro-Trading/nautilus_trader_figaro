# -------------------------------------------------------------------------------------------------
#  Copyright (C) 2015-2026 Nautech Systems Pty Ltd. All rights reserved.
#  https://nautechsystems.io
#
#  Licensed under the GNU Lesser General Public License Version 3.0 (the "License");
#  You may not use this file except in compliance with the License.
#  You may obtain a copy of the License at https://www.gnu.org/licenses/lgpl-3.0.en.html
#
#  Unless required by applicable law or agreed to in writing, software
#  distributed under the License is distributed on an "AS IS" BASIS,
#  WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
#  See the License for the specific language governing permissions and
#  limitations under the License.
# -------------------------------------------------------------------------------------------------
"""
Liquidity-aware taker fill model for trade-tick backtests.

For trade-tick replays (no historical L2 book), this model builds a synthetic L2
order book shifted adverse to the taker, so the matching engine fills at a worse
price than the last trade print. Slippage composes a tick-based shift and a
percentage-of-price shift, with asymmetric entry/exit costs resolved from order
tags or ``reduce_only`` instructions.

Unlike the example fill models in :mod:`nautilus_trader.backtest.models.fill`, the
shifted prices are NOT clamped to the ``[0, 1]`` range, so the model is correct for
unbounded instrument prices (e.g. crypto perpetuals); the bid is only floored at one
price increment to keep a valid positive price.
"""

from __future__ import annotations

from nautilus_trader.backtest.models.fill import FillModel
from nautilus_trader.backtest.models.order_tags import parse_order_intent
from nautilus_trader.backtest.models.order_tags import parse_visible_liquidity
from nautilus_trader.common.config import NautilusConfig
from nautilus_trader.core.rust.model import BookType
from nautilus_trader.core.rust.model import OrderSide
from nautilus_trader.core.rust.model import OrderType
from nautilus_trader.model.book import OrderBook
from nautilus_trader.model.data import BookOrder
from nautilus_trader.model.objects import Quantity


class LiquidityAwareFillModelConfig(NautilusConfig, frozen=True):
    """
    Configuration for ``LiquidityAwareTakerFillModel``.

    Parameters
    ----------
    slippage_ticks : int, default 1
        The number of venue ticks of adverse shift applied to taker fills.
    entry_slippage_pct : float, default 0.0
        The adverse shift, as a fraction of price, applied to entry fills.
    exit_slippage_pct : float, default 0.0
        The adverse shift, as a fraction of price, applied to exit fills.
    prob_fill_on_limit : float, default 0.25
        The probability of a limit order filling if the market rests on its price.
    min_synthetic_book_size : float, default 10.0
        The minimum size of each synthetic book level.
    synthetic_book_depth_multiplier : float, default 1.0
        The multiplier applied to a tag-provided visible liquidity.

    """

    slippage_ticks: int = 1
    entry_slippage_pct: float = 0.0
    exit_slippage_pct: float = 0.0
    prob_fill_on_limit: float = 0.25
    min_synthetic_book_size: float = 10.0
    synthetic_book_depth_multiplier: float = 1.0


def _coerce_positive_float(value: object) -> float | None:
    if value is None:
        return None
    if hasattr(value, "as_double"):
        try:
            numeric = float(value.as_double())
        except (TypeError, ValueError):
            return None
    else:
        try:
            numeric = float(value)
        except (TypeError, ValueError):
            return None
    if numeric <= 0.0:
        return None
    return numeric


def _order_quantity(order) -> float | None:
    for attr in ("leaves_qty", "quantity"):
        numeric = _coerce_positive_float(getattr(order, attr, None))
        if numeric is not None:
            return numeric
    return None


def _is_entry_order(order) -> bool:
    intent = parse_order_intent(getattr(order, "tags", None))
    if intent == "entry":
        return True
    if intent == "exit":
        return False
    if getattr(order, "reduce_only", False):
        return False
    return order.side == OrderSide.BUY


def _synthetic_book_size(
    order,
    *,
    min_synthetic_book_size: float,
    synthetic_book_depth_multiplier: float,
) -> float:
    observed_visible_liquidity = parse_visible_liquidity(getattr(order, "tags", None))
    quantity = _order_quantity(order)
    if observed_visible_liquidity is not None:
        return max(observed_visible_liquidity * synthetic_book_depth_multiplier, 0.0)
    if quantity is not None:
        return max(min_synthetic_book_size, quantity)
    return min_synthetic_book_size


class LiquidityAwareTakerFillModel(FillModel):
    """
    Approximate taker slippage with a synthetic order book for trade-tick backtests.

    Slippage is configurable two ways and composes additively:

    **Tick-based** (``slippage_ticks``): shifts the synthetic book by N venue ticks
    adverse to the taker.

    **Percentage-based** (``entry_slippage_pct``, ``exit_slippage_pct``): shifts the
    synthetic book by a fraction of the current price, with independent entry and
    exit values (exits are often costlier on thin books).

    Entry vs exit is resolved from the ``order_intent`` tag first, then ``reduce_only``,
    then order side (BUY treated as entry) as a fallback. Strategies that emit neither
    tags nor ``reduce_only`` (e.g. the bundled EMACross example) always take the
    BUY-as-entry fallback.

    Market orders return a synthetic book; limit orders return ``None`` so the engine
    keeps its passive-book heuristics (with ``prob_fill_on_limit`` applied).

    Note: the synthetic book has finite depth, but under an L1 venue the matching
    engine fills any residual beyond the book at one tick past the last level, so
    ``visible_liquidity`` models a marginal slippage cost, not a hard quantity cap.

    Parameters
    ----------
    slippage_ticks : int, default 1
        The number of venue ticks of adverse shift applied to taker fills.
    entry_slippage_pct : float, default 0.0
        The adverse shift, as a fraction of price, applied to entry fills.
    exit_slippage_pct : float, default 0.0
        The adverse shift, as a fraction of price, applied to exit fills.
    prob_fill_on_limit : float, default 0.25
        The probability of a limit order filling if the market rests on its price.
    min_synthetic_book_size : float, default 10.0
        The minimum size of each synthetic book level.
    synthetic_book_depth_multiplier : float, default 1.0
        The multiplier applied to a tag-provided visible liquidity.
    config : LiquidityAwareFillModelConfig, optional
        The configuration for the model (overrides the explicit arguments).

    Raises
    ------
    ValueError
        If any slippage argument is negative, ``prob_fill_on_limit`` is outside
        ``[0, 1]``, or a synthetic book sizing argument is not positive.

    """

    def __init__(
        self,
        slippage_ticks: int = 1,
        entry_slippage_pct: float = 0.0,
        exit_slippage_pct: float = 0.0,
        prob_fill_on_limit: float = 0.25,
        min_synthetic_book_size: float = 10.0,
        synthetic_book_depth_multiplier: float = 1.0,
        config: LiquidityAwareFillModelConfig | None = None,
    ) -> None:
        if config is not None:
            slippage_ticks = config.slippage_ticks
            entry_slippage_pct = config.entry_slippage_pct
            exit_slippage_pct = config.exit_slippage_pct
            prob_fill_on_limit = config.prob_fill_on_limit
            min_synthetic_book_size = config.min_synthetic_book_size
            synthetic_book_depth_multiplier = config.synthetic_book_depth_multiplier

        if slippage_ticks < 0:
            raise ValueError(f"slippage_ticks must be >= 0, got {slippage_ticks}")
        if entry_slippage_pct < 0.0:
            raise ValueError(f"entry_slippage_pct must be >= 0, got {entry_slippage_pct}")
        if exit_slippage_pct < 0.0:
            raise ValueError(f"exit_slippage_pct must be >= 0, got {exit_slippage_pct}")
        if not 0.0 <= prob_fill_on_limit <= 1.0:
            raise ValueError(
                f"prob_fill_on_limit must be within [0.0, 1.0], got {prob_fill_on_limit}"
            )
        if min_synthetic_book_size <= 0.0:
            raise ValueError(
                f"min_synthetic_book_size must be > 0.0, got {min_synthetic_book_size}"
            )
        if synthetic_book_depth_multiplier <= 0.0:
            raise ValueError(
                f"synthetic_book_depth_multiplier must be > 0.0, got {synthetic_book_depth_multiplier}",
            )

        self._slippage_ticks = slippage_ticks
        self._entry_slippage_pct = entry_slippage_pct
        self._exit_slippage_pct = exit_slippage_pct
        self._min_synthetic_book_size = min_synthetic_book_size
        self._synthetic_book_depth_multiplier = synthetic_book_depth_multiplier
        # Slippage is modeled entirely through the synthetic book, so prob_slippage
        # is forced to 0.0 to avoid the engine adding another tick via is_slipped().
        super().__init__(prob_fill_on_limit=prob_fill_on_limit, prob_slippage=0.0)

    def get_orderbook_for_fill_simulation(self, instrument, order, best_bid, best_ask):
        """
        Return a synthetic L2 book shifted adverse to the taker (``None`` for limits).
        """
        if order.order_type == OrderType.LIMIT:
            return None

        tick = float(instrument.price_increment)
        tick_shift = tick * self._slippage_ticks

        pct = self._entry_slippage_pct if _is_entry_order(order) else self._exit_slippage_pct

        raw_ask = float(best_ask)
        raw_bid = float(best_bid)
        # No [0, 1] clamp on the ask (prices are unbounded); floor the bid at one tick.
        slipped_ask = raw_ask + tick_shift + raw_ask * pct
        slipped_bid = max(tick, raw_bid - tick_shift - raw_bid * pct)

        slipped_bid = instrument.make_price(slipped_bid)
        slipped_ask = instrument.make_price(slipped_ask)
        synthetic_book_size = Quantity(
            _synthetic_book_size(
                order,
                min_synthetic_book_size=self._min_synthetic_book_size,
                synthetic_book_depth_multiplier=self._synthetic_book_depth_multiplier,
            ),
            instrument.size_precision,
        )

        book = OrderBook(instrument_id=instrument.id, book_type=BookType.L2_MBP)
        book.add(
            BookOrder(side=OrderSide.BUY, price=slipped_bid, size=synthetic_book_size, order_id=1),
            0,
            0,
        )
        book.add(
            BookOrder(side=OrderSide.SELL, price=slipped_ask, size=synthetic_book_size, order_id=2),
            0,
            0,
        )
        return book


__all__ = [
    "LiquidityAwareFillModelConfig",
    "LiquidityAwareTakerFillModel",
]
