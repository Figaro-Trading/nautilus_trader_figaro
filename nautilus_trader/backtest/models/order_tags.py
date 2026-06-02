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
Execution-intent tags shared between strategies and backtest fill models.

Strategies attach these tags to orders through ``order.tags`` so that a fill model
can resolve execution intent (entry vs exit) and a strategy-estimated visible
liquidity, without the venue having to publish an order book. The encoding is a
plain ``key=value`` string so it round-trips through ``order.tags: list[str]``.
"""

from __future__ import annotations

from collections.abc import Iterable
from decimal import Decimal
from decimal import InvalidOperation


ORDER_INTENT_PREFIX = "order_intent="
VISIBLE_LIQUIDITY_PREFIX = "visible_liquidity="


def _coerce_positive_float(value: object) -> float | None:
    if value is None:
        return None
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return None
    if numeric <= 0.0:
        return None
    return numeric


def format_order_intent_tag(intent: str) -> str:
    """
    Return an ``order_intent=`` tag for the given intent ("entry" or "exit").
    """
    normalized = str(intent).strip().lower()
    return f"{ORDER_INTENT_PREFIX}{normalized}"


def parse_order_intent(tags: Iterable[str] | None) -> str | None:
    """
    Return the order intent encoded in `tags`, or ``None`` if not present.
    """
    if tags is None:
        return None
    for tag in tags:
        if tag.startswith(ORDER_INTENT_PREFIX):
            value = tag[len(ORDER_INTENT_PREFIX) :].strip().lower()
            return value or None
    return None


def format_visible_liquidity_tag(size: object) -> str | None:
    """
    Return a ``visible_liquidity=`` tag for a positive size, else ``None``.
    """
    numeric = _coerce_positive_float(size)
    if numeric is None:
        return None
    value = Decimal(str(numeric)).normalize()
    return f"{VISIBLE_LIQUIDITY_PREFIX}{value}"


def parse_visible_liquidity(tags: Iterable[str] | None) -> float | None:
    """
    Return the visible liquidity encoded in `tags`, or ``None`` if not present.
    """
    if tags is None:
        return None
    for tag in tags:
        if not tag.startswith(VISIBLE_LIQUIDITY_PREFIX):
            continue
        raw_value = tag[len(VISIBLE_LIQUIDITY_PREFIX) :].strip()
        try:
            numeric = float(Decimal(raw_value))
        except (InvalidOperation, ValueError):
            return None
        return numeric if numeric > 0.0 else None
    return None


__all__ = [
    "ORDER_INTENT_PREFIX",
    "VISIBLE_LIQUIDITY_PREFIX",
    "format_order_intent_tag",
    "format_visible_liquidity_tag",
    "parse_order_intent",
    "parse_visible_liquidity",
]
