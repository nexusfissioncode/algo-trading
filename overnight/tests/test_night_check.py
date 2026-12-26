from datetime import date

import pytest

import check
import night


def test_median_spread_in_dollars_and_percent():
    s = night.spreads([(99.0, 101.0), (99.5, 100.5), (0, 100), (100, 99)])   # the last two are not usable
    assert s["quotes"] == 2 and s["dollars"] == pytest.approx(1.5) and s["pct"] == pytest.approx(1.5)
    assert night.spreads([]) is None


def test_the_night_and_morning_windows():
    nights, (d0, d1) = night.windows(date(2026, 11, 11))
    assert len(nights) == 6
    assert (nights[0][0].hour, nights[0][0].minute, nights[0][0].day) == (21, 30, 11)
    assert (nights[-1][0].hour, nights[-1][0].day) == (2, 12)
    assert all((b - a).seconds == 120 for a, b in nights)
    assert (d0.hour, d0.minute, d1.minute, d0.day) == (10, 0, 2, 12)


@pytest.mark.parametrize("today, evening", [
    (date(2026, 11, 14), date(2026, 11, 12)),   # Saturday -> Thursday night
    (date(2026, 11, 16), date(2026, 11, 12)),   # Monday -> Thursday (Sat, Fri evenings skipped)
    (date(2026, 11, 18), date(2026, 11, 16)),   # Wednesday -> Monday night
])
def test_last_weeknight(today, evening):
    assert night.last_weeknight(today) == evening


def test_row_says_how_much_wider():
    r = night.row("AAPL", {"dollars": 0.52, "pct": 0.146, "quotes": 10}, {"dollars": 0.05, "pct": 0.014, "quotes": 10})
    assert "10.4x wider" in r and "$  0.52" in r


def test_check_answers_all_five_questions():
    lines = check.answers({"disable_overnight_trading": False, "max_margin_multiplier": "4"}, {"AAPL": True, "XYZ": None})
    text = "\n".join(lines)
    assert "1 trade at night?     yes" in text and "AAPL   yes" in text and "XYZ    not reported" in text
    assert "5 switch it off?" in text
    off = "\n".join(check.answers({"disable_overnight_trading": True}, {"AAPL": False}))
    assert "no, switched off" in off and "AAPL   no" in off
