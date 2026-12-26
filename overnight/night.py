"""What the night really looks like: one night's quotes for a few stocks, against the same stocks
the next morning.

For each stock it prints the spread - the gap between the best buyer and the best seller - at night
(two minutes from each hour, 9:30 pm to 2:30 am New York, from the night venue's feed) and in the
morning (10:00 to 10:02, from the consolidated feed), and how much wider the night was.

Run it:  uv run night.py AAPL SPY NVDA                 the last weeknight
         uv run night.py AAPL --night 2026-11-11       the night that starts on that evening
"""
import argparse
import statistics
import sys
from datetime import date, datetime, time, timedelta

import session as sessions

NY = sessions.NEW_YORK


def spreads(pairs):
    """Median spread of (bid, ask) pairs, in dollars and in percent of the middle price."""
    good = [(b, a) for b, a in pairs if b > 0 and a > 0 and a >= b]
    if not good:
        return None
    dollars = statistics.median(a - b for b, a in good)
    pct = statistics.median((a - b) / ((a + b) / 2) * 100 for b, a in good)
    return {"dollars": dollars, "pct": pct, "quotes": len(good)}


def windows(evening):
    """Two minutes from each hour of the night that starts on this evening (9:30 pm to 2:30 am),
    and two minutes of the next morning (10:00 - 10:02)."""
    nights = []
    for k in range(6):
        start = datetime.combine(evening, time(21, 30), NY) + timedelta(hours=k)
        nights.append((start, start + timedelta(minutes=2)))
    morning = (datetime.combine(evening + timedelta(days=1), time(10, 0), NY),
               datetime.combine(evening + timedelta(days=1), time(10, 2), NY))
    return nights, morning


def last_weeknight(today):
    """The latest evening (Sun-Thu) whose night and next morning are both over."""
    d = today - timedelta(days=2)
    while d.weekday() in (4, 5):   # Friday and Saturday evenings have no night session
        d -= timedelta(days=1)
    return d


def row(symbol, night, day):
    if not night or not day:
        return f"  {symbol:<6} no quotes"
    wider = night["dollars"] / day["dollars"] if day["dollars"] else float("inf")
    return (f"  {symbol:<6} night ${night['dollars']:>6.2f} ({night['pct']:.3f}%)   "
            f"morning ${day['dollars']:>5.2f} ({day['pct']:.3f}%)   {wider:>4.1f}x wider")


def main(argv):
    p = argparse.ArgumentParser()
    p.add_argument("symbols", nargs="+")
    p.add_argument("--night", type=date.fromisoformat, help="the evening the night starts on")
    a = p.parse_args(argv)
    import broker
    evening = a.night or last_weeknight(datetime.now(NY).date())
    nights, (d0, d1) = windows(evening)
    print(f"  the night of {evening:%a %d %b} (9:30 pm - 2:30 am), against {d0:%a %d %b} 10:00 - 10:02")
    print()
    for s in a.symbols:
        s = s.upper()
        night = [q for n0, n1 in nights for q in broker.quotes(s, n0, n1, "boats")]
        print(row(s, spreads(night), spreads(broker.quotes(s, d0, d1, "sip"))))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
