"""A guard that sits between your bot and the broker, for a market that trades 23 hours a day.

Before an order leaves, it asks:
  1. Which session is it?          (session.py: night, early, normal, late, pause, closed)
  2. Do we trade in this session?  (guard.toml: on or off, chosen on purpose)
  3. Does the order have a price?  Outside normal hours only limit orders are allowed.
  4. Is the price sensible?        Not too far past the middle of the spread, and not when the spread is too wide.

Run it:
  uv run guard.py buy AAPL 1                    a buy with no price: refused outside normal hours
  uv run guard.py buy AAPL 1 --limit 350.10     a priced buy: sent with extended hours on
  uv run guard.py buy AAPL 1 --limit 350.10 --at "2026-12-07 21:30"   checks only, never sends
  uv run guard.py --plan                        the checklist, answered by the code
"""
import argparse
import sys
import time
import tomllib
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

import session as sessions

HERE = Path(__file__).parent
MODES = ("on", "off")


@dataclass(frozen=True)
class Decision:
    ok: bool
    reason: str
    extended_hours: bool = False


def load_rules(path=HERE / "guard.toml"):
    with open(path, "rb") as f:
        rules = tomllib.load(f)
    for name, mode in rules["hours"].items():
        if mode not in MODES:
            raise ValueError(f"guard.toml: hours.{name} must be on or off, not {mode!r}")
    return rules


def spread_pct(bid, ask):
    """The gap between the best seller and the best buyer, as a percent of the middle price."""
    mid = (bid + ask) / 2
    return (ask - bid) / mid * 100


def quote_line(quote, feed):
    """The quote as one line - or that there is none: a closed market's feed can show a buyer and no seller."""
    bid, ask = quote["bid"], quote["ask"]
    if bid <= 0 or ask <= 0 or ask < bid:
        return f"none right now   ({feed} feed)"
    return f"{bid:.2f} / {ask:.2f}   spread {spread_pct(bid, ask):.2f}%   ({feed} feed)"


def check(order, session, rules, quote=None, night_tradable=None):
    """Decide one order. order: {'side', 'symbol', 'qty', 'limit' (None for a market order)}.
    quote: {'bid', 'ask'} from the feed for this session, if known."""
    if session == "closed":
        return Decision(False, "the market is closed: nothing trades now")
    if session == "pause":
        return Decision(False, "8 to 9 pm is the daily pause: nothing trades now")
    outside = session != "normal"
    if outside and rules["hours"].get(session, "off") != "on":
        return Decision(False, f"{session} trading is off in guard.toml")
    if outside and order.get("limit") is None:
        return Decision(False, f"no price: outside normal hours every order needs a limit price")
    if session == "night" and night_tradable is False:
        return Decision(False, f"{order['symbol']} does not trade at night at this broker")
    if quote and order.get("limit") is not None:
        bid, ask, limit = quote["bid"], quote["ask"], order["limit"]
        if bid <= 0 or ask <= 0 or ask < bid:
            return Decision(False, "no usable quote: wait for a buyer and a seller")
        gap = spread_pct(bid, ask)
        if gap > rules["prices"]["max_spread"]:
            return Decision(False, f"the spread is {gap:.2f}%: wider than the {rules['prices']['max_spread']}% you allow")
        mid = (bid + ask) / 2
        past = (limit - mid) / mid * 100 if order["side"] == "buy" else (mid - limit) / mid * 100
        if past > rules["prices"]["max_from_mid"]:
            return Decision(False, f"{limit:.2f} is {past:.2f}% past the middle ({mid:.2f}): more than the {rules['prices']['max_from_mid']}% you allow")
    return Decision(True, "ok", extended_hours=outside)


def job_session(at, calendar, day):
    """Which session a daily job at HH:MM falls in, on a given trading day."""
    hh, mm = map(int, at.split(":"))
    moment = datetime(day.year, day.month, day.day, hh, mm, tzinfo=sessions.NEW_YORK)
    return sessions.session_at(moment, calendar)


def plan(rules, moment, calendar, settings=None, positions=()):
    """The checklist, answered: the lines `guard.py --plan` prints."""
    s = sessions.session_at(moment, calendar)
    day = min(d for d in calendar if d >= sessions.trade_date(moment))
    hours = ", ".join(f"{k} {v}" for k, v in rules["hours"].items())
    out = ["Your checklist, answered by the code", ""]
    out.append(f"  1 session    now: {s}   trade date {sessions.trade_date(moment):%a %d %b}")
    out.append(f"  2 prices     outside normal hours: limit orders only   ({hours})")
    out.append(f"  3 close      rules use the {rules['close']['uses']} close   the date turns at 8:00 pm")
    for i, job in enumerate(rules.get("jobs", [])):
        where = job_session(job["at"], calendar, day)
        note = "  <- inside trading hours" if where in ("early", "late", "night") else ""
        out.append(f"  {'4 jobs' if i == 0 else '      '}       {job['name']:<20} {job['at']}  {where}{note}")
    default = rules["overnight"].get("default", "close")
    if positions:
        for i, (sym, qty) in enumerate(positions):
            what = rules["overnight"].get(sym, default)
            out.append(f"  {'5 overnight' if i == 0 else '           '}  {sym:<6} {qty:g} shares  -> {what}")
    else:
        out.append(f"  5 overnight  no open positions   (default: {default})")
    if settings is not None:
        on = "off" if settings.get("disable_overnight_trading") else "on"
        out.append(f"  6 broker     overnight trading {on}   margin multiplier {settings.get('max_margin_multiplier')}")
    return out


def _now():
    return datetime.now(sessions.NEW_YORK)


def main(argv):
    p = argparse.ArgumentParser(description="Check an order against the session before it reaches the broker.")
    p.add_argument("side", nargs="?", choices=("buy", "sell"))
    p.add_argument("symbol", nargs="?")
    p.add_argument("qty", nargs="?", type=float)
    p.add_argument("--limit", type=float, help="your price; without it this is a market order")
    p.add_argument("--at", help='pretend it is this New York time, "YYYY-MM-DD HH:MM" (checks only, never sends)')
    p.add_argument("--cancel", action="store_true", help="cancel the order a few seconds after it is accepted")
    p.add_argument("--plan", action="store_true", help="answer the checklist")
    a = p.parse_args(argv)
    rules = load_rules()
    moment = datetime.strptime(a.at, "%Y-%m-%d %H:%M").replace(tzinfo=sessions.NEW_YORK) if a.at else _now()
    import broker
    calendar = sessions.calendar_from_alpaca(moment.date() - timedelta(days=7), moment.date() + timedelta(days=14))
    if a.plan:
        print("\n".join(plan(rules, moment, calendar, broker.account_settings(), broker.positions())))
        return 0
    if not (a.side and a.symbol and a.qty):
        p.error("give side, symbol and qty, or --plan")
    s = sessions.session_at(moment, calendar)
    order = {"side": a.side, "symbol": a.symbol.upper(), "qty": a.qty, "limit": a.limit}
    feed = "overnight" if s == "night" else "iex"
    quote = None if a.at else broker.quote(order["symbol"], feed)
    night_ok = broker.asset(order["symbol"]).get("overnight_tradable") if s == "night" else None
    print(f"  session   {s}")
    if quote:
        print("  quote     " + quote_line(quote, feed))
    price = f"limit {a.limit:.2f}" if a.limit is not None else "no price (market order)"
    print(f"  order     {a.side} {a.qty:g} {order['symbol']}, {price}")
    d = check(order, s, rules, quote, night_ok)
    if not d.ok:
        print(f"  REFUSED   {d.reason}")
        return 1
    if a.at:
        print("  OK        (checks only: --at never sends)")
        return 0
    try:
        sent = broker.limit_order(order["symbol"], a.side, a.qty, a.limit, d.extended_hours)
    except Exception as e:   # the broker said no: show its words, not a traceback
        print(f"  BROKER    refused it: {broker.reason(e)}")
        return 2
    print(f"  SENT      extended_hours={d.extended_hours}   status: {sent['status']}")
    time.sleep(3)
    st = broker.order_status(sent["id"])
    print(f"  now       status: {st['status']}   filled {st['filled_qty']}")
    if a.cancel and st["status"] not in ("filled",):
        broker.cancel(sent["id"])
        print("  cancelled (this was a demonstration)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
