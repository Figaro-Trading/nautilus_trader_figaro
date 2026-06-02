# Monstro patches

This fork tracks upstream `nautilus_trader` and carries a small set of additive,
merge-clean patches used by the [Monstro](https://github.com/Figaro-Trading/Monstro)
project. Patches live on the `monstro-patches` branch; `master` mirrors the pinned
upstream release. The active commit is pinned by `Monstro/NAUTILUS_SHA` + `make doctor`.

## Patches (on top of 1.227.0)

### backtest: LiquidityAwareTakerFillModel

- `nautilus_trader/backtest/models/fill_liquidity.py` (new) — pure-Python `FillModel`
  subclass that builds a synthetic L2 order book shifted adverse to the taker, to
  approximate taker slippage on trade-tick backtests (no historical L2). Composes a
  tick-based and a percentage-of-price shift, with entry/exit asymmetry resolved from
  order tags / `reduce_only`. Unlike the example fill models it does NOT clamp prices
  to `[0, 1]`, so it is correct for unbounded instrument prices (crypto perpetuals).
- `nautilus_trader/backtest/models/order_tags.py` (new) — `order_intent` /
  `visible_liquidity` order-tag codec consumed by the fill model.
- `nautilus_trader/backtest/models/__init__.py` (+2 exports).
- `tests/unit_tests/backtest/test_fill_models.py` (+13 tests).

All additive, pure-Python (no `.pyx` changes), so they survive an upstream rebase
without recompilation. Run the fork test suite with the `test` dependency group:

```bash
uv sync --all-groups && uv run --no-sync pytest tests/unit_tests/backtest/test_fill_models.py
```
