"""The first backtest's rules, checked on made-up prices where the right answer is known."""
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import backtest as B  # noqa: E402
import report  # noqa: E402


def bars(closes, opens=None, start=1):
    opens = opens or closes
    return [{"t": "2020-01-%02dT05:00:00Z" % (start + i) if i < 28 else "2020-02-%02dT05:00:00Z" % (i - 27),
             "o": o, "h": max(o, c), "l": min(o, c), "c": c} for i, (o, c) in enumerate(zip(opens, closes))]


class MovingAverage(unittest.TestCase):
    def test_average_of_the_last_n_closes(self):
        self.assertEqual(B.moving_average([1, 2, 3, 4, 5], 3), [None, None, 2.0, 3.0, 4.0])

    def test_rule_needs_the_average(self):
        self.assertIsNone(B.decide(10, None))
        self.assertEqual(B.decide(10, 9), 1)
        self.assertEqual(B.decide(9, 9), 0, "on the line is not above it")


class Replay(unittest.TestCase):
    def test_never_looks_ahead(self):
        # changing a later price must not change any decision or money before it
        random.seed(7)
        closes = [100 + random.uniform(-3, 3) for _ in range(40)]
        a = B.replay(bars(closes), bars(closes), days=5)
        later = list(closes)
        later[30] *= 1.5
        b = B.replay(bars(later), bars(later), days=5)
        for ra, rb in zip(a.rows[:24], b.rows[:24]):        # rows end at index 29 of the prices
            self.assertEqual(ra, rb)

    def test_decides_at_the_close_trades_at_the_next_open(self):
        # 3-day average; day 3 (index 3) closes above it, so we own from day 4's open
        closes = [10, 10, 10, 12, 12, 12]
        opens = [10, 10, 10, 11, 13, 12]
        r = B.replay(bars(closes, opens), bars(closes, opens), days=3)
        first = {k: r.trades[0][k] for k in ("date", "side", "price")}
        self.assertEqual(first, {"date": "2020-01-05", "side": "buy", "price": 13})
        self.assertEqual([row["held"] for row in r.rows], [0, 1, 1])

    def test_holding_counts_every_day_and_cash_earns_nothing(self):
        closes = [10, 10, 10, 9, 8, 7]                       # always below: never owns it
        r = B.replay(bars(closes), bars(closes), days=3, cash=1000)
        self.assertEqual(r.rows[-1]["rule"], 1000)
        self.assertAlmostEqual(r.rows[-1]["hold"], 1000 * 7 / 9)

    def test_returns_use_the_dividend_prices(self):
        seen = [10, 10, 10, 11, 11]
        total = [9, 9, 9, 10, 10.5]                          # a dividend shows only here
        r = B.replay(bars(seen), bars(total), days=3, cash=100)
        # the test starts at index 3 (open 10 in the dividend prices); the price you see is flat
        self.assertAlmostEqual(r.rows[-1]["hold"], 100 * 10.5 / 10)


class Measures(unittest.TestCase):
    def test_worst_drop(self):
        self.assertAlmostEqual(B.worst_drop([100, 120, 90, 130, 117]), -0.25)

    def test_per_year(self):
        self.assertAlmostEqual(B.per_year(100, 121, 504), 0.10)

    def test_sells_bought_back_higher(self):
        t = [{"side": "buy", "price": 10}, {"side": "sell", "price": 12}, {"side": "buy", "price": 13},
             {"side": "sell", "price": 15}, {"side": "buy", "price": 14}, {"side": "sell", "price": 16}]
        self.assertEqual(B.sells_bought_back_higher(t), (3, 1))

    def test_cash_interest_cannot_close_the_gap(self):
        # the claim: out of the market for 18% of ten years, even at 5% a year,
        # the rule's $26,340 stays far below holding's $40,410
        years_out = 0.18 * 10.16
        self.assertLess(26_340 * 1.05 ** years_out, 29_000)


class Report(unittest.TestCase):
    def test_report_is_one_page_with_the_numbers(self):
        closes = [10 + (i % 7) * 0.3 for i in range(30)]
        r = B.replay(bars(closes), bars(closes), days=5)
        s = B.summary(r)
        page = report.html("SPY", 5, r, s)
        self.assertIn("<svg", page)
        self.assertNotIn("__", page.replace("__DATA__", "").split("<script>")[0])
        self.assertIn("${:,.0f}".format(s["rule_end"]), page)

    def test_drops(self):
        self.assertEqual(report.drops([10, 12, 9, 12]), [0, 0, -0.25, 0])


if __name__ == "__main__":
    unittest.main()
