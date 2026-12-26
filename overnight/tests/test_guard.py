from datetime import date, datetime

import pytest

import guard
from session import NEW_YORK, weekdays

RULES = {"hours": {"early": "on", "late": "on", "night": "on"},
         "prices": {"max_spread": 1.0, "max_from_mid": 0.25},
         "close": {"uses": "16:00"},
         "jobs": [{"name": "morning brief", "at": "06:30"}, {"name": "end-of-day journal", "at": "16:30"}],
         "overnight": {"default": "close", "AAPL": "hold"}}
BUY = {"side": "buy", "symbol": "AAPL", "qty": 1, "limit": 350.0}
MARKET = {**BUY, "limit": None}
QUOTE = {"bid": 349.9, "ask": 350.1}


def test_a_market_order_is_fine_in_normal_hours():
    d = guard.check(MARKET, "normal", RULES)
    assert d.ok and not d.extended_hours


@pytest.mark.parametrize("session", ["night", "early", "late"])
def test_outside_normal_hours_every_order_needs_a_price(session):
    d = guard.check(MARKET, session, RULES)
    assert not d.ok and "needs a limit price" in d.reason
    priced = guard.check(BUY, session, RULES, QUOTE)
    assert priced.ok and priced.extended_hours


@pytest.mark.parametrize("session", ["closed", "pause"])
def test_nothing_trades_when_closed_or_paused(session):
    assert not guard.check(BUY, session, RULES, QUOTE).ok


def test_the_night_can_be_switched_off():
    off = {**RULES, "hours": {**RULES["hours"], "night": "off"}}
    d = guard.check(BUY, "night", off, QUOTE)
    assert not d.ok and "night trading is off" in d.reason
    assert guard.check(BUY, "early", off, QUOTE).ok


def test_a_wide_spread_is_refused():
    d = guard.check(BUY, "night", RULES, {"bid": 354.94, "ask": 360.00})
    assert not d.ok and "spread is 1.42%" in d.reason


def test_paying_too_far_past_the_middle_is_refused():
    assert not guard.check({**BUY, "limit": 351.0}, "night", RULES, QUOTE).ok   # 0.29% past the middle
    assert guard.check({**BUY, "limit": 350.5}, "night", RULES, QUOTE).ok       # 0.14%
    sell = {**BUY, "side": "sell", "limit": 349.0}
    assert not guard.check(sell, "night", RULES, QUOTE).ok


def test_a_stock_that_does_not_trade_at_night_is_refused():
    d = guard.check(BUY, "night", RULES, QUOTE, night_tradable=False)
    assert not d.ok and "does not trade at night" in d.reason
    assert guard.check(BUY, "night", RULES, QUOTE, night_tradable=None).ok   # not reported: allowed


def test_an_empty_quote_is_refused():
    assert not guard.check(BUY, "night", RULES, {"bid": 0, "ask": 350.1}).ok


def test_spread_pct():
    assert guard.spread_pct(99, 101) == pytest.approx(2.0)


def test_the_shipped_toml_loads_and_bad_modes_are_refused(tmp_path):
    rules = guard.load_rules()
    assert set(rules["hours"]) == {"early", "late", "night"}
    bad = tmp_path / "g.toml"
    bad.write_text('[hours]\nnight = "limit-only"\n')
    with pytest.raises(ValueError):
        guard.load_rules(bad)


def test_the_plan_answers_every_check():
    cal = weekdays(date(2026, 12, 1), date(2026, 12, 31))
    moment = datetime(2026, 12, 7, 21, 30, tzinfo=NEW_YORK)
    lines = guard.plan(RULES, moment, cal, {"disable_overnight_trading": False, "max_margin_multiplier": "4"}, [("AAPL", 1), ("SPY", 2)])
    text = "\n".join(lines)
    assert "now: night" in text and "trade date Tue 08 Dec" in text
    assert "morning brief        06:30  early  <- inside trading hours" in text
    assert "end-of-day journal   16:30  late" in text
    assert "AAPL   1 shares  -> hold" in text and "SPY    2 shares  -> close" in text
    assert "overnight trading on" in text
    for n in "123456":
        assert any(l.strip().startswith(n) for l in lines)


def test_the_brokers_refusal_is_one_line():
    import broker
    assert broker.reason(Exception('{"code": 42210000, "message": "overnight trading is not enabled"}')) == "overnight trading is not enabled"
    assert broker.reason(Exception("plain\nwords")) == "plain words"


def test_a_quote_with_no_seller_is_shown_as_none():
    assert guard.quote_line({"bid": 340.05, "ask": 0.0}, "iex") == "none right now   (iex feed)"
    assert guard.quote_line({"bid": 349.9, "ask": 350.1}, "overnight") == "349.90 / 350.10   spread 0.06%   (overnight feed)"
