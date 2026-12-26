# overnight: get a trading bot ready for 23-hour stock trading

From Sunday 6 December 2026, US stocks trade 23 hours a day: a night session from 9 pm to 4 am
New York, then the early, normal and late sessions, and a one-hour pause from 8 to 9 pm. A bot
that only asks "is the market open?" gets an answer for normal hours alone.

Plain Python on an Alpaca paper account. Four small programs:

- **`session.py`** names the session for any moment in New York (night, early, normal, late,
  pause or closed) and the trade date it belongs to: after 8 pm the date is already tomorrow.
  There is no night before a market holiday.
- **`guard.py`** sits between a bot and the broker. Before an order leaves it checks the session,
  whether `guard.toml` allows trading in it, that the order has a limit price outside normal hours,
  and that the price is not too far past the middle of the spread. `--plan` answers a six-point
  checklist from the code and the settings.
- **`night.py`** measures one night's spreads (the gap between the best buyer and the best seller)
  for a few stocks, against the same stocks the next morning.
- **`check.py`** asks the broker its night rules: is overnight trading on, which stocks can trade
  at night, and the margin cap.

The settings in `guard.toml` are placeholders to learn with, not advice. Choose your own, on purpose.

```
$ uv sync
$ export ALPACA_API_KEY=...  ALPACA_SECRET_KEY=...    # paper keys

$ uv run session.py                                   # the session now, and its trade date
$ uv run session.py "2026-12-07 21:30"                # any moment, New York time
$ uv run guard.py buy AAPL 1                          # no price: refused outside normal hours
$ uv run guard.py buy AAPL 1 --limit 350.10 --at "2026-12-07 21:30"   # checks only, never sends
$ uv run guard.py buy AAPL 1 --limit 350.10 --cancel  # sends one paper order, then cancels it
$ uv run guard.py --plan                              # the checklist, answered by the code
$ uv run night.py AAPL SPY NVDA                       # the last weeknight against the next morning
$ uv run check.py AAPL SPY                            # the broker's night rules
$ uv run pytest -v
```

## Good to know

- Outside normal hours Alpaca takes limit orders only, sent with `extended_hours=True`.
- Night quotes come from the overnight feed (`feed=boats`), morning quotes from the consolidated
  feed (`feed=sip`); both work on free paper keys (the consolidated feed for data at least 15
  minutes old).
- A paper account may not report a stock's `overnight_tradable` flag; `check.py` says "not
  reported" rather than guessing.
- Code to learn from, not financial advice. Trade on paper first.
