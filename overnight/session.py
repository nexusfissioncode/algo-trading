"""Which trading session is it? Night, early, normal, late, the pause, or closed.

From Sunday 6 December 2026, US stocks trade 23 hours a day. Asking a broker "is the market open?"
only answers for normal hours (9:30 to 4:00 New York). A bot needs the session's name.

The day, in New York time:
    night   9:00 pm - 4:00 am   (belongs to the NEXT trading day)
    early   4:00 am - 9:30 am
    normal  9:30 am - 4:00 pm   (earlier on a half day)
    late    4:00 pm - 8:00 pm   (four hours after the close)
    pause   8:00 pm - 9:00 pm   (clearing, and the date rolls over)
The week runs from Sunday 9:00 pm to Friday 8:00 pm. There is no night before a market holiday.

Run it:  uv run session.py            (now)
         uv run session.py "2026-12-07 21:30"
"""
import sys
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

NEW_YORK = ZoneInfo("America/New_York")
NIGHT_OPENS = time(21, 0)
PAUSE_STARTS = time(20, 0)
NIGHT_ENDS = time(4, 0)
NORMAL_OPENS = time(9, 30)
NORMAL_CLOSES = time(16, 0)
LATE_HOURS = timedelta(hours=4)

SESSIONS = ("night", "early", "normal", "late", "pause", "closed")


@dataclass(frozen=True)
class Day:
    """One trading day: when normal hours open and close (a half day closes at 1:00 pm)."""
    opens: time = NORMAL_OPENS
    closes: time = NORMAL_CLOSES


def weekdays(start, end):
    """Every Monday-Friday from start to end: a calendar with no holidays, for when there is no broker."""
    d, out = start, {}
    while d <= end:
        if d.weekday() < 5:
            out[d] = Day()
        d += timedelta(days=1)
    return out


def trade_date(moment):
    """The trading date a trade at this moment belongs to: after 8:00 pm it is already tomorrow."""
    ny = moment.astimezone(NEW_YORK)
    return ny.date() + timedelta(days=1) if ny.time() >= PAUSE_STARTS else ny.date()


def session_at(moment, calendar):
    """The session at a moment. calendar maps each trading date to its Day; any other date is closed."""
    ny = moment.astimezone(NEW_YORK)
    today, now = ny.date(), ny.time()
    if now >= NIGHT_OPENS:
        return "night" if (today + timedelta(days=1)) in calendar else "closed"
    if now >= PAUSE_STARTS:
        # between two trading days the market pauses; before a weekend or holiday it is shut
        return "pause" if today in calendar and (today + timedelta(days=1)) in calendar else "closed"
    day = calendar.get(today)
    if day is None:
        return "closed"
    if now < NIGHT_ENDS:
        return "night"
    if now < day.opens:
        return "early"
    if now < day.closes:
        return "normal"
    late_ends = (datetime.combine(today, day.closes) + LATE_HOURS).time()
    return "late" if now < min(late_ends, PAUSE_STARTS) else "closed"


def calendar_from_alpaca(start, end):
    """Trading days from Alpaca's market calendar (holidays and half days included)."""
    import broker
    return {d: Day(opens, closes) for d, opens, closes in broker.calendar(start, end)}


def describe(moment, calendar, alpaca_open=None):
    """The lines `session.py` prints."""
    ny = moment.astimezone(NEW_YORK)
    lines = [f"  New York time   {ny:%a %d %b %Y, %I:%M %p}"]
    if alpaca_open is not None:
        lines.append(f"  Alpaca clock    is_open = {alpaca_open}   (normal hours only)")
    lines.append(f"  our session     {session_at(moment, calendar)}")
    lines.append(f"  trade date      {trade_date(moment):%a %d %b}")
    return lines


def main(argv):
    moment = (datetime.strptime(argv[0], "%Y-%m-%d %H:%M").replace(tzinfo=NEW_YORK) if argv
              else datetime.now(NEW_YORK))
    start, end = moment.date() - timedelta(days=7), moment.date() + timedelta(days=14)
    alpaca_open = None
    try:
        calendar = calendar_from_alpaca(start, end)
        if not argv:   # Alpaca's clock only knows about now
            import broker
            alpaca_open = broker.clock_is_open()
    except KeyError:   # no keys: a plain weekday calendar
        calendar = weekdays(start, end)
    print("\n".join(describe(moment, calendar, alpaca_open)))


if __name__ == "__main__":
    main(sys.argv[1:])
