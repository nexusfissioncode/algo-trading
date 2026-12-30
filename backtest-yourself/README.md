# Backtest it yourself: a first backtest, and how to read its result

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
uv run backtest.py SPY --trades                          # every trade, and the numbers that read the result
uv run backtest.py SPY --trades --target 0.2             # the same rule, selling as soon as a trade is up 0.2%
uv run backtest.py SPY --report --target 0.2             # the report, with both versions side by side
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

## Reading the result

A win rate alone says nothing: it counts trades and ignores their size. `stats.py` reads a run
the way you should:

- `trades()` pairs every buy with the sell that closed it, and what the money made in between
  (dividends in). A trade still open on the last day is closed at that day's close.
- `stats()` gives the win rate, the average win and the average loss, and the **expectancy**:
  win rate x average win + loss rate x average loss (the loss is negative), what one average trade
  is worth. Beside it the **worst drop**, the time in the market, the share of green days, and the
  **Sharpe ratio** (average daily return over its standard deviation, times the square root of 252)
  with its standard error, about sqrt((1 + Sharpe^2 / 2) / years). Always next to just
  holding the same fund: the **benchmark**.
- `--target PCT` adds a profit target, the trap made on purpose: once a trade's price touches
  +PCT% during a day it sells there (or at the open, if the day opens above it), then waits for the
  rule's next fresh buy. A tiny target wins most trades and cuts off the few big ones that paid for
  all the losses: read the expectancy, not the win rate.
- `--report` adds a panel to report.html: the numbers in a table, and every trade as one bar. With
  `--target`, the same rule without the target is drawn alongside.

## Test

```
python3 -m unittest discover -s tests
```

The tests use made-up prices with known answers, including one that changes a later price and
checks that no earlier decision moves.
