"""Everything that talks to Alpaca, in one place. Paper account only.

Keys come from the environment: ALPACA_API_KEY and ALPACA_SECRET_KEY (paper keys).
Answers are plain values and dicts, so a new field on Alpaca's side never breaks a run."""
import os
from datetime import datetime

from alpaca.data.enums import DataFeed
from alpaca.data.historical.stock import StockHistoricalDataClient
from alpaca.data.requests import StockLatestQuoteRequest, StockQuotesRequest
from alpaca.trading.client import TradingClient
from alpaca.trading.enums import OrderSide, TimeInForce
from alpaca.trading.requests import GetCalendarRequest, LimitOrderRequest


def _keys():
    return os.environ["ALPACA_API_KEY"], os.environ["ALPACA_SECRET_KEY"]


def trading():
    key, secret = _keys()
    return TradingClient(key, secret, paper=True)


def data():
    key, secret = _keys()
    return StockHistoricalDataClient(key, secret)


def clock_is_open():
    """Alpaca's own answer to "is the market open?" - for normal hours only."""
    return bool(trading().get_clock().is_open)


def calendar(start, end):
    """(date, opens, closes) for each trading day from start to end."""
    days = trading().get_calendar(GetCalendarRequest(start=start, end=end))
    return [(d.date, d.open.time(), d.close.time()) for d in days]


def account_settings():
    """The account's settings as a dict (disable_overnight_trading, max_margin_multiplier, ...)."""
    return dict(trading().get("/account/configurations"))


def asset(symbol):
    """One stock's details as Alpaca returns them, including overnight_tradable where it exists."""
    return dict(trading().get(f"/assets/{symbol}"))


def assets_raw():
    """Every active US stock, as plain dicts straight from the API (new fields included)."""
    client = trading()
    return client.get("/assets", {"status": "active", "asset_class": "us_equity"})


def quote(symbol, feed):
    """The latest bid and ask on a feed: 'overnight' (the night venue) or 'iex' / 'sip'."""
    q = data().get_stock_latest_quote(StockLatestQuoteRequest(symbol_or_symbols=symbol, feed=DataFeed(feed)))[symbol]
    return {"bid": float(q.bid_price), "ask": float(q.ask_price), "time": q.timestamp}


def quotes(symbol, start, end, feed, limit=200_000):
    """(bid, ask) pairs from start to end on a feed, at most `limit` of them."""
    req = StockQuotesRequest(symbol_or_symbols=symbol, start=start, end=end, feed=DataFeed(feed), limit=limit)
    rows = data().get_stock_quotes(req).data.get(symbol, [])
    return [(float(r.bid_price), float(r.ask_price)) for r in rows]


def limit_order(symbol, side, qty, limit, extended_hours):
    """Send a limit order. Day orders only; outside normal hours it needs extended_hours=True."""
    order = trading().submit_order(LimitOrderRequest(
        symbol=symbol, qty=qty, side=OrderSide(side), limit_price=limit,
        time_in_force=TimeInForce.DAY, extended_hours=extended_hours))
    return {"id": str(order.id), "status": str(order.status.value), "submitted": order.submitted_at}


def reason(error):
    """The broker's own words from a refused request, on one line."""
    import json
    text = str(error)
    try:
        text = json.loads(text).get("message", text)
    except (ValueError, AttributeError):
        pass
    return " ".join(text.split())[:140]


def order_status(order_id):
    o = trading().get_order_by_id(order_id)
    return {"id": str(o.id), "status": str(o.status.value), "filled_qty": str(o.filled_qty)}


def cancel(order_id):
    trading().cancel_order_by_id(order_id)


def positions():
    """Open positions as (symbol, qty)."""
    return [(p.symbol, float(p.qty)) for p in trading().get_all_positions()]


def now_utc():
    return datetime.now().astimezone()
