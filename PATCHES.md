# Monstro patches

This fork tracks upstream `nautilus_trader` and carries a small set of additive,
merge-clean patches used by the [Monstro](https://github.com/Figaro-Trading/Monstro)
project. Patches live on the `figaro` branch; `master` mirrors the pinned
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

## Backported `develop` fixes (cherry-picked 2026-06-03)

Targeted backports of unreleased `develop` fixes onto the 1.227.0 base, pending the
1.228.0 release. **Drop these at the next `fork-bump` onto 1.228.0** — they will be
included upstream. Verified: `cargo check` clean, 164 matching-engine tests, Monstro
`make backtest` + `make test` (435) green on the rebuilt extension.

- `b1ce6966` Add Kraken WebSocket rate limiting (#4093)
- `82e8083c` Fix Kraken Futures fee schedule field deserialization
- `b69badec` Fix matching engine IOC/FOK limit cancel (Rust)
- `f81109f3` Fix matching engine L1 exhaustion guard (Rust)
- `3a0bffc1` Fix matching engine L1 slip-through (Rust)
- `708dba68` Align MatchingEngine fill quantity caps

The four matching-engine fixes touch `crates/execution/src/matching_engine/engine.rs`
(L1 fill realism) — adjacent to the fill model above. The Hyperliquid Open Interest
custom-data commits were **not** backportable in isolation (deep upstream HL refactor);
they arrive with 1.228.0.
