"""Reading the result: what a backtest's trades and money line really say.

    trades(res)        every round trip: bought, sold, what it made
    stats(res)         win rate, average win and loss, expectancy, Sharpe with its error bar,
                       worst drop, green days, time in the market
    print_stats(...)   the table backtest.py --trades prints

A win rate alone says nothing: it counts trades and ignores their size. Expectancy weighs them:
what an average trade makes once the losers are paid for. The Sharpe ratio is the yearly return
divided by how much it wobbles, and its error bar says how sure ten years can make you.

Standard library only. For education only, not financial advice.
"""
from __future__ import annotations

import math
import statistics


def trades(res) -> list[dict]:
    """Each buy and the sell that closed it, with what the money did in between (dividends in).

    A trade still open on the last day is closed at that day's close and marked open."""
    out, buy = [], None
    for t in res.trades:
        if t["side"] == "buy":
            buy = t
        elif buy is not None:
            out.append(_trade(buy, t["date"], t["price"], t["money"], t.get("why", "rule")))
            buy = None
    if buy is not None and res.rows:
        last = res.rows[-1]
        out.append(_trade(buy, last["date"], last["close"], last["rule"], "still open"))
    return out


def _trade(buy: dict, date: str, price: float, money: float, why: str) -> dict:
    return {"bought": buy["date"], "buy_price": buy["price"], "sold": date, "sell_price": price,
            "ret": money / buy["money"] - 1, "why": why}


def daily_returns(values: list[float], cash: float) -> list[float]:
    """Each day's change in the money, from the starting cash."""
    vals = [cash] + list(values)
    return [b / a - 1 for a, b in zip(vals, vals[1:])]


def sharpe(rets: list[float]) -> tuple[float, float]:
    """The yearly Sharpe ratio of daily returns, and its standard error.

    Sharpe = average daily return / its standard deviation, times the square root of 252 trading
    days. Its error (Lo, 2002) is about sqrt((1 + Sharpe^2 / 2) / years): ten years of data still
    leaves a Sharpe near 0.9 uncertain by about +/- 0.37."""
    if len(rets) < 2:
        return 0.0, float("inf")
    sd = statistics.pstdev(rets)
    if sd == 0:
        return 0.0, float("inf")
    s = statistics.fmean(rets) / sd * math.sqrt(252)
    years = len(rets) / 252
    return s, math.sqrt((1 + s * s / 2) / years)


def worst_drop(values: list[float]) -> float:
    """The biggest fall from a high point, as a fraction (-0.2 = twenty percent down)."""
    peak, worst = values[0], 0.0
    for v in values:
        peak = max(peak, v)
        worst = min(worst, v / peak - 1)
    return worst


def stats(res, cash: float = 10_000.0) -> dict:
    """Every number worth reading, for the rule and for just holding the same fund."""
    tr = trades(res)
    wins = [t["ret"] for t in tr if t["ret"] > 0]
    losses = [t["ret"] for t in tr if t["ret"] <= 0]
    rule, hold = res.curve("rule"), res.curve("hold")
    r_rule, r_hold = daily_returns(rule, cash), daily_returns(hold, cash)
    held = [r["held"] for r in res.rows]
    in_fund = [x for x, h in zip(r_rule, held) if h]
    s_rule, e_rule = sharpe(r_rule)
    s_hold, e_hold = sharpe(r_hold)
    n = len(tr)
    win_rate = len(wins) / n if n else 0.0
    avg_win = statistics.fmean(wins) if wins else 0.0
    avg_loss = statistics.fmean(losses) if losses else 0.0
    return {
        "trades": n, "wins": len(wins), "losses": len(losses), "win_rate": win_rate,
        "avg_win": avg_win, "avg_loss": avg_loss,
        # expectancy: win rate x average win + loss rate x average loss (the loss is negative)
        "expectancy": win_rate * avg_win + (1 - win_rate) * avg_loss,
        "best": max((t["ret"] for t in tr), default=0.0), "worst": min((t["ret"] for t in tr), default=0.0),
        "sharpe": s_rule, "sharpe_err": e_rule, "hold_sharpe": s_hold, "hold_sharpe_err": e_hold,
        "drop": worst_drop([cash] + rule), "hold_drop": worst_drop([cash] + hold),
        "green": sum(x > 0 for x in in_fund) / len(in_fund) if in_fund else 0.0,
        "hold_green": sum(x > 0 for x in r_hold) / len(r_hold) if r_hold else 0.0,
        "in_market": sum(held) / len(held) if held else 0.0,
        "end": rule[-1] if rule else cash, "hold_end": hold[-1] if hold else cash,
        "years": len(r_rule) / 252,
    }


def pct(x: float, sign: bool = True) -> str:
    """A fraction as a percent; two decimals under one percent, so -0.0005 reads -0.05%, not -0.0%."""
    places = 2 if abs(x) < 0.01 else 1
    return ("{:+.%df}%%" % places if sign else "{:.%df}%%" % places).format(100 * x)


def print_trades(tr: list[dict]) -> None:
    print("")
    print("   #  bought       sold          made   why it sold")
    for i, t in enumerate(tr, 1):
        print("  {:>2}  {}   {}   {:>7}   {}".format(i, t["bought"], t["sold"], pct(t["ret"]), t["why"]))


def print_stats(label: str, s: dict) -> None:
    money = lambda v: "${:,.0f}".format(v)
    sh = lambda v, e: "{:.2f} +/- {:.2f}".format(v, e)
    print("")
    print("  reading the result               {:<21} just holding".format(label))
    print("  trades                           {:<21} 1".format(s["trades"]))
    print("  win rate                         {:<21} -".format("{:.1f}% ({} of {})".format(100 * s["win_rate"], s["wins"], s["trades"])))
    print("  average win                      {:<21} -".format(pct(s["avg_win"])))
    print("  average loss                     {:<21} -".format(pct(s["avg_loss"])))
    print("  expectancy, a trade              {:<21} -".format(pct(s["expectancy"])))
    print("  worst drop                       {:<21} {}".format(pct(s["drop"]), pct(s["hold_drop"])))
    print("  Sharpe ratio, +/- its error      {:<21} {}".format(sh(s["sharpe"], s["sharpe_err"]), sh(s["hold_sharpe"], s["hold_sharpe_err"])))
    print("  in the market                    {:<21} 100%".format(pct(s["in_market"], False)))
    print("  green days, while in the fund    {:<21} {}".format(pct(s["green"], False), pct(s["hold_green"], False)))
    print("  $10,000 became                   {:<21} {}".format(money(s["end"]), money(s["hold_end"])))
    print("")
