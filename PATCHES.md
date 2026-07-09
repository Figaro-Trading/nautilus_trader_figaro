# Monstro patches

This fork tracks upstream `nautilus_trader` and carries a small set of additive,
merge-clean patches used by the [Monstro](https://github.com/Figaro-Trading/Monstro)
project. Patches live on the `figaro` branch; `master` mirrors the pinned
upstream release. The active commit is pinned by `Monstro/NAUTILUS_SHA` + `make doctor`.

## Patches (on top of 1.230.0)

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

## Rebase history

- **2026-07-09 — bump 1.227.0 → 1.230.0.** The six `develop` backports carried on the
  1.227.0 base (Kraken WS rate limiting, Kraken Futures fee deserialization, four
  matching-engine L1 fill-realism fixes) were dropped: all are contained in v1.228.0.
  The 1.230.0 base also brings the BitMEX `FFMCSX` (futures spread) instrument-type
  variant whose absence made `_connect` fail (fail-total serde parse of the instrument
  list) on the 1.227.0 base, plus Hyperliquid/Binance open-interest custom data.
  Pre-bump history is preserved on the `figaro-pre-1.230` branch.
