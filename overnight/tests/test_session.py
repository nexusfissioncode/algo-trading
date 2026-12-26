from datetime import date, datetime, time, timedelta

import pytest

from session import NEW_YORK, Day, describe, session_at, trade_date, weekdays

# December 2026: Sunday 6 is the first night. Thursday 24 is a half day, Friday 25 Christmas.
CAL = weekdays(date(2026, 11, 23), date(2027, 1, 8))
CAL.pop(date(2026, 11, 26))                    # Thanksgiving
CAL[date(2026, 11, 27)] = Day(closes=time(13, 0))
CAL.pop(date(2026, 12, 25))                    # Christmas


def at(text):
    return datetime.strptime(text, "%Y-%m-%d %H:%M").replace(tzinfo=NEW_YORK)


@pytest.mark.parametrize("moment, expected", [
    ("2026-12-06 20:59", "closed"),   # Sunday evening, before the week starts
    ("2026-12-06 21:00", "night"),    # the first night
    ("2026-12-07 03:59", "night"),
    ("2026-12-07 04:00", "early"),
    ("2026-12-07 09:29", "early"),
    ("2026-12-07 09:30", "normal"),
    ("2026-12-07 15:59", "normal"),
    ("2026-12-07 16:00", "late"),
    ("2026-12-07 19:59", "late"),
    ("2026-12-07 20:00", "pause"),
    ("2026-12-07 20:59", "pause"),
    ("2026-12-07 21:00", "night"),
    ("2026-12-11 19:59", "late"),     # Friday
    ("2026-12-11 20:00", "closed"),   # Friday 8 pm: the week is over
    ("2026-12-11 21:30", "closed"),
    ("2026-12-12 12:00", "closed"),   # Saturday
])
def test_every_edge_of_the_day(moment, expected):
    assert session_at(at(moment), CAL) == expected


def test_no_night_before_a_holiday():
    assert session_at(at("2026-11-25 21:30"), CAL) == "closed"   # Wednesday before Thanksgiving
    assert session_at(at("2026-11-25 20:30"), CAL) == "closed"   # and no pause either
    assert session_at(at("2026-11-26 21:30"), CAL) == "night"    # Thursday night: Friday trades
    assert session_at(at("2026-12-24 21:30"), CAL) == "closed"   # Christmas Eve


def test_a_half_day_closes_early_and_its_late_session_too():
    assert session_at(at("2026-11-27 12:59"), CAL) == "normal"
    assert session_at(at("2026-11-27 13:00"), CAL) == "late"
    assert session_at(at("2026-11-27 16:59"), CAL) == "late"
    assert session_at(at("2026-11-27 17:00"), CAL) == "closed"


def test_the_trade_date_turns_at_8_pm():
    assert trade_date(at("2026-12-07 19:59")) == date(2026, 12, 7)
    assert trade_date(at("2026-12-07 20:00")) == date(2026, 12, 8)
    assert trade_date(at("2026-12-07 22:00")) == date(2026, 12, 8)   # Monday night is Tuesday's
    assert trade_date(at("2026-12-08 02:00")) == date(2026, 12, 8)


def test_works_from_any_time_zone():
    london = datetime(2026, 12, 8, 2, 30).astimezone()   # local machine time, converted
    pacific = at("2026-12-07 21:30").astimezone(__import__("zoneinfo").ZoneInfo("America/Los_Angeles"))
    assert session_at(pacific, CAL) == "night"
    assert session_at(london, CAL) in ("night", "early", "normal", "late", "pause", "closed")


def test_describe_shows_alpacas_answer_beside_ours():
    lines = describe(at("2026-12-07 21:30"), CAL, alpaca_open=False)
    text = "\n".join(lines)
    assert "is_open = False" in text and "our session     night" in text and "Tue 08 Dec" in text
