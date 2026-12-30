"""A first backtest: own a fund while it closes above its 200-day average, else sit in cash.

    uv run backtest.py SPY                                  the whole test, as a table
    uv run backtest.py SPY --trades                         every trade, and the numbers that read it
    uv run backtest.py SPY --trades --target 0.2            the same rule, selling at +0.2%
    uv run backtest.py SPY --days 2026-12-01 2026-12-24     the replay, one row a day
    uv run backtest.py SPY --report                         the same, drawn: report.html

Prices come from Alpaca's free market data (set ALPACA_API_KEY and ALPACA_SECRET_KEY). The rule
decides on the closing price you see on a chart (split-adjusted, like TradingView), and trades at
the next morning's open. The money is counted with dividends paid back in (Alpaca's "all"
adjustment), for the rule and for just holding the fund. No trading costs; cash earns nothing.

Plain Python: the standard library, and certifi for the web's certificates. For education only, not financial advice.
"""
from __future__ import annotations

import argparse
import json
import os
import ssl
import sys
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

DATA = "https://data.alpaca.markets/v2/stocks/bars"
HERE = Path(__file__).resolve().parent


# ----------------------------------------------------------------------------- the prices

def _tls() -> ssl.SSLContext:
    """Certificates from certifi when it is installed (python.org's Python on a Mac ships none)."""
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


def fetch_bars(symbol: str, start: str, end: str, adjustment: str) -> list[dict]:
    """Daily bars from Alpaca, every page: [{t, o, h, l, c, v}, ...]."""
    key, secret = os.environ.get("ALPACA_API_KEY"), os.environ.get("ALPACA_SECRET_KEY")
    if not key or not secret:
        sys.exit("set ALPACA_API_KEY and ALPACA_SECRET_KEY (a free Alpaca account's keys)")
    bars, token = [], None
    while True:
        q = {"symbols": symbol, "timeframe": "1Day", "start": start, "end": end,
             "adjustment": adjustment, "feed": "sip", "limit": "10000"}
        if token:
            q["page_token"] = token
        req = urllib.request.Request(DATA + "?" + urllib.parse.urlencode(q),
                                     headers={"APCA-API-KEY-ID": key, "APCA-API-SECRET-KEY": secret})
        with urllib.request.urlopen(req, timeout=60, context=_tls()) as r:
            page = json.load(r)
        bars += page.get("bars", {}).get(symbol, [])
        token = page.get("next_page_token")
        if not token:
            return bars


def load(symbol: str, start: str, end: str) -> tuple[list[dict], list[dict]]:
    """The prices you see (split-adjusted) and the prices with dividends in, day for day."""
    seen = fetch_bars(symbol, start, end, "split")
    total = fetch_bars(symbol, start, end, "all")
    if [b["t"] for b in seen] != [b["t"] for b in total]:
        sys.exit("the two price series do not cover the same days")
    return seen, total


# ----------------------------------------------------------------------------- the rule

def moving_average(closes: list[float], days: int) -> list[float | None]:
    """The average of the last `days` closes, on each day; None until there are enough."""
    out, total = [], 0.0
    for i, c in enumerate(closes):
        total += c
        if i >= days:
            total -= closes[i - days]
        out.append(total / days if i >= days - 1 else None)
    return out


def decide(close: float, average: float | None) -> int | None:
    """The rule, at the close: 1 = own the fund, 0 = cash, None = the average does not exist yet."""
    if average is None:
        return None
    return 1 if close > average else 0


@dataclass
class Result:
    rows: list[dict] = field(default_factory=list)      # one a day of the test
    trades: list[dict] = field(default_factory=list)    # every buy and sell, at an open
    start: str = ""
    end: str = ""

    def curve(self, key: str) -> list[float]:
        return [r[key] for r in self.rows]


def replay(seen: list[dict], total: list[dict], days: int = 200, cash: float = 10_000.0,
           target: float | None = None) -> Result:
    """Walk the days in order. Each day only uses what was known by its close.

    The decision made at day i's close is traded at day i+1's open, so the position held from
    day i's open to day i+1's open is the decision of day i-1.

    target: a profit target, as a fraction (0.002 = 0.2%). Once a trade's price touches it during
    a day, the fund is sold at the target (or at the open, if the day opens above it), and the
    rule waits for its next fresh buy: a close below the average first, then one above."""
    closes = [b["c"] for b in seen]
    avg = moving_average(closes, days)
    signal = [decide(c, a) for c, a in zip(closes, avg)]
    first = next(i for i, s in enumerate(signal) if s is not None) + 1   # the first day we can act
    res = Result(start=seen[first]["t"][:10], end=seen[-1]["t"][:10])
    rule_open = hold_open = cash
    held, entry, waiting = 0, 0.0, False
    for i in range(first, len(seen)):
        want = signal[i - 1]
        if waiting and want == 0:
            waiting = False                                            # the rule said cash: re-armed
        if waiting:
            want = 0
        if want != held:
            res.trades.append({"date": seen[i]["t"][:10], "side": "buy" if want else "sell",
                               "price": seen[i]["o"], "money": rule_open, "why": "rule"})
            held, entry = want, seen[i]["o"]
        o, c = total[i]["o"], total[i]["c"]
        nxt = total[i + 1]["o"] if i + 1 < len(total) else c          # the last day ends at its close
        was_held = held
        if held and target is not None and seen[i]["h"] >= entry * (1 + target):
            price = max(seen[i]["o"], entry * (1 + target))
            rule_open *= price / seen[i]["o"]                           # the same move in either price
            res.trades.append({"date": seen[i]["t"][:10], "side": "sell", "price": price,
                               "money": rule_open, "why": "target"})
            held, waiting = 0, True
            rule_close = rule_open
        else:
            rule_close = rule_open * (c / o if held else 1.0)
        hold_close = hold_open * (c / o)
        res.rows.append({"date": seen[i]["t"][:10], "close": closes[i], "average": avg[i], "signal": signal[i],
                         "held": was_held, "rule": rule_close, "hold": hold_close})
        rule_open *= (nxt / o) if held else 1.0
        hold_open *= nxt / o
    res.rows[-1]["rule"], res.rows[-1]["hold"] = rule_open, hold_open
    return res


# ----------------------------------------------------------------------------- what it says

def worst_drop(values: list[float]) -> float:
    """The biggest fall from a high point, as a fraction (-0.2 = twenty percent down)."""
    peak, worst = values[0], 0.0
    for v in values:
        peak = max(peak, v)
        worst = min(worst, v / peak - 1)
    return worst


def per_year(start: float, end: float, days: int) -> float:
    """The steady yearly growth that turns start into end over `days` trading days."""
    return (end / start) ** (252 / days) - 1


def sells_bought_back_higher(trades: list[dict]) -> tuple[int, int]:
    """How many times the rule sold, and how many of those it bought back at a higher price."""
    sells = higher = 0
    for a, b in zip(trades, trades[1:] + [None]):
        if a["side"] != "sell":
            continue
        sells += 1
        if b is not None and b["side"] == "buy" and b["price"] > a["price"]:
            higher += 1
    return sells, higher


def summary(res: Result, cash: float = 10_000.0) -> dict:
    rule, hold = res.curve("rule"), res.curve("hold")
    sells, higher = sells_bought_back_higher(res.trades)
    n = len(res.rows)
    return {"start": res.start, "end": res.end, "days": n,
            "rule_end": rule[-1], "hold_end": hold[-1],
            "rule_year": per_year(cash, rule[-1], n), "hold_year": per_year(cash, hold[-1], n),
            "rule_drop": worst_drop([cash] + rule), "hold_drop": worst_drop([cash] + hold),
            "in_market": sum(r["held"] for r in res.rows) / n, "sells": sells, "higher": higher}


def what_happens(row: dict, before: dict | None) -> str:
    """The table's last column, in words."""
    if row["signal"] == 1 and row["held"] == 0:
        return "close above: buy at the next open"
    if row["signal"] == 0 and row["held"] == 1:
        return "close below: sell at the next open"
    return "own the fund" if row["held"] else "in cash"


def money(x: float) -> str:
    return "${:,.0f}".format(x)


def pct(x: float) -> str:
    return "{:+.1f}%".format(100 * x) if x < 0 else "{:.1f}%".format(100 * x)


def print_summary(symbol: str, days: int, seen: list[dict], s: dict) -> None:
    print("")
    print("  {} daily bars from Alpaca: {} days, {} to {}".format(symbol, "{:,}".format(len(seen)), seen[0]["t"][:10], seen[-1]["t"][:10]))
    print("  rule: own {} while it closes above its {}-day average, else cash".format(symbol, days))
    print("        decide at the close, trade at the next open")
    print("  test: {} to {}, {:,} days (the first {} only build the average)".format(s["start"], s["end"], s["days"], days))
    print("")
    print("                       the rule       just holding")
    print("  $10,000 became       {:<14} {}".format(money(s["rule_end"]), money(s["hold_end"])))
    print("  a year, on average   {:<14} {}".format(pct(s["rule_year"]), pct(s["hold_year"])))
    print("  worst drop           {:<14} {}".format(pct(s["rule_drop"]), pct(s["hold_drop"])))
    print("  in the market        {:<14} {}".format("{:.0f}%".format(100 * s["in_market"]), "100%"))
    print("")
    print("  sold {} times, bought back higher {} times".format(s["sells"], s["higher"]))
    print("  no trading costs, cash earns nothing")
    print("")


def print_days(res: Result, since: str, until: str) -> None:
    print("")
    print("  date          close   200-day avg   in the fund?   what happens")
    before = None
    for r in res.rows:
        if since <= r["date"] <= until:
            print("  {}  {:>8.2f}   {:>11.2f}   {:<13}  {}".format(
                r["date"], r["close"], r["average"], "yes" if r["held"] else "no", what_happens(r, before)))
        before = r
    print("")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="A first backtest: a price above its moving average.")
    p.add_argument("symbol")
    p.add_argument("--average", type=int, default=200, help="days in the average (200)")
    p.add_argument("--since", default="2016-01-01")
    p.add_argument("--until", default=None, help="last day (default: today)")
    p.add_argument("--days", nargs=2, metavar=("FROM", "TO"), help="print the replay, one row a day")
    p.add_argument("--report", action="store_true", help="draw it: report.html")
    p.add_argument("--trades", action="store_true", help="every trade, and the numbers that read the result")
    p.add_argument("--target", type=float, default=None, metavar="PCT",
                   help="sell as soon as a trade is up PCT percent (0.2 = 0.2%%), then wait for the next buy")
    a = p.parse_args(argv)
    import datetime as dt
    until = a.until or dt.date.today().isoformat()
    seen, total = load(a.symbol, a.since, until)
    target = a.target / 100 if a.target is not None else None
    res = replay(seen, total, a.average, target=target)
    if a.days:
        print_days(res, a.days[0], a.days[1])
        return 0
    s = summary(res)
    label = "with a {:g}% target".format(a.target) if target is not None else "the rule"
    if a.trades:
        import stats
        print("")
        print("  {} daily bars from Alpaca, {} to {}".format(a.symbol, seen[0]["t"][:10], seen[-1]["t"][:10]))
        print("  rule: own {} above its {}-day average{}".format(
            a.symbol, a.average, ", sell at +{:g}%".format(a.target) if target is not None else ""))
        stats.print_trades(stats.trades(res))
        stats.print_stats(label, stats.stats(res))
    else:
        print_summary(a.symbol, a.average, seen, s)
    if a.report:
        import report
        import stats
        out = HERE / "report.html"
        plain = replay(seen, total, a.average) if target is not None else None
        out.write_text(report.html(a.symbol, a.average, res, s, target=a.target, plain=plain), encoding="utf-8")
        print("  wrote report.html")
        print("")
    return 0


if __name__ == "__main__":
    sys.exit(main())
