# Backtest it yourself: a first backtest

Own a fund while it closes above its 200-day average; below it, sell and hold cash. Decide at the
close, trade at the next open. Replayed on daily prices from Alpaca, one day at a time, against
just holding the same fund. No trading costs, and cash earns nothing.

For education only. Not financial advice.

## Run it

You need [uv](https://docs.astral.sh/uv/) and Alpaca API keys (a free paper account gives you
market-data keys). The keys are read from the environment, never from a file:

```
export ALPACA_API_KEY=your-key-id
export ALPACA_SECRET_KEY=your-secret
uv run backtest.py SPY                                   # the summary table
uv run backtest.py SPY --days FROM TO                     # one row a day (dates as year-month-day)
uv run backtest.py SPY --report                          # also writes report.html; open it in a browser
uv run backtest.py QQQ --average 100 --since FROM         # another fund, another average
```

## How it works

- `fetch_bars` reads daily bars twice: the prices as charted (split-adjusted, what TradingView
  shows) for the decisions, and the prices with dividends added back for the money.
- `decide` is the whole rule: `1 if close > average else 0`.
- `replay` walks the days in order. The decision made at day i-1's close is held from day i's open,
  so no day ever sees a price from its future.
- `report.py` draws the run as one HTML file: price and average, the band of days in the fund, both
  money lines, and the drop from each one's last high.

## Test

```
python3 -m unittest discover -s tests
```

The tests use made-up prices with known answers, including one that changes a later price and
checks that no earlier decision moves.
