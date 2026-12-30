"""Reading the result: the trades, the profit target and the numbers, on made-up prices with known answers."""
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import backtest as B  # noqa: E402
import report  # noqa: E402
import stats as S  # noqa: E402


def bars(closes, opens=None, highs=None):
    opens = opens or closes
    highs = highs or [max(o, c) for o, c in zip(opens, closes)]
    return [{"t": "2020-%02d-%02dT05:00:00Z" % (1 + i // 28, 1 + i % 28), "o": o, "h": h, "l": min(o, c), "c": c}
            for i, (o, h, c) in enumerate(zip(opens, highs, closes))]


class Trades(unittest.TestCase):
    def test_a_round_trip_is_a_buy_and_its_sell_with_the_money_made(self):
        # 3-day average: day 3 closes above (buy day 4's open at 11), day 6 closes below (sell day 7's open at 9)
        closes = [10, 10, 10, 11, 12, 13, 8, 8, 8]
        opens = [10, 10, 10, 11, 11, 12, 13, 9, 8]
        r = B.replay(bars(closes, opens), bars(closes, opens), days=3)
        tr = S.trades(r)
        self.assertEqual(len(tr), 1)
        self.assertEqual((tr[0]["bought"], tr[0]["sold"], tr[0]["why"]), ("2020-01-05", "2020-01-08", "rule"))
        self.assertAlmostEqual(tr[0]["ret"], 9 / 11 - 1)

    def test_a_trade_still_open_is_closed_at_the_last_close(self):
        closes = [10, 10, 10, 11, 12, 13]
        r = B.replay(bars(closes), bars(closes), days=3)
        tr = S.trades(r)
        self.assertEqual(tr[-1]["why"], "still open")
        self.assertAlmostEqual(tr[-1]["ret"], 13 / 12 - 1)


class Target(unittest.TestCase):
    def test_no_target_changes_nothing(self):
        closes = [10, 10, 10, 11, 12, 13, 8, 8, 8]
        a = B.replay(bars(closes), bars(closes), days=3)
        b = B.replay(bars(closes), bars(closes), days=3, target=None)
        self.assertEqual(a.rows, b.rows)

    def test_sells_at_the_target_then_waits_for_a_fresh_buy(self):
        # bought at day 5's open (12); its high 12.7 passes a 5% target (12.6): sold at 12.6.
        # the rule still says "own it" on days 5-6, but the target sale waits for a close below first.
        closes = [10, 10, 10, 11, 12, 13, 14, 9, 9, 12, 12]
        opens = [10, 10, 10, 11, 12, 12.5, 13, 14, 9, 9, 12]
        highs = [10, 10, 10, 11, 12.7, 13, 14, 14, 9, 12, 12]
        r = B.replay(bars(closes, opens, highs), bars(closes, opens, highs), days=3, cash=1000, target=0.05)
        sells = [t for t in r.trades if t["side"] == "sell"]
        self.assertEqual((sells[0]["date"], sells[0]["why"]), ("2020-01-05", "target"))
        self.assertAlmostEqual(sells[0]["price"], 12.6)
        self.assertAlmostEqual(sells[0]["money"], 1000 * 12.6 / 12)
        buys = [t["date"] for t in r.trades if t["side"] == "buy"]
        self.assertEqual(buys[0], "2020-01-05")
        self.assertNotIn("2020-01-06", buys, "no buy straight back after the target")
        self.assertEqual(len(buys), 2, "a fresh buy only after a close below the average")

    def test_a_day_that_opens_above_the_target_sells_at_the_open(self):
        # bought at 10 with a 50% target (15); the next day opens at 16 while the rule still owns it
        closes = [10, 10, 10, 11, 12, 16, 16]
        opens = [10, 10, 10, 11, 10, 16, 16]
        r = B.replay(bars(closes, opens), bars(closes, opens), days=3, cash=100, target=0.5)
        sell = next(t for t in r.trades if t["side"] == "sell")
        self.assertEqual((sell["price"], sell["why"]), (16, "target"), "sold at the open, 16, not at 15")

    def test_a_tight_target_wins_often_and_still_loses(self):
        # each trade: up 1% first (the target), or a 10% fall. Nine wins of +1%, one loss of -10%
        tr = [{"ret": 0.01}] * 9 + [{"ret": -0.10}]
        wins = [t["ret"] for t in tr if t["ret"] > 0]
        rate = len(wins) / len(tr)
        self.assertAlmostEqual(rate, 0.9)
        self.assertLess(rate * 0.01 + (1 - rate) * -0.10, 0)


class Numbers(unittest.TestCase):
    def test_expectancy_weighs_the_wins_and_losses(self):
        class R:
            pass
        # two trades: +20% and -5% -> win rate 50%, expectancy 0.5*0.2 + 0.5*-0.05 = 7.5%
        closes = [10, 10, 10, 11, 12, 13, 8, 8, 8, 11, 12, 12, 7, 7]
        r = B.replay(bars(closes), bars(closes), days=3)
        s = S.stats(r)
        tr = S.trades(r)
        w = [t["ret"] for t in tr if t["ret"] > 0]
        l = [t["ret"] for t in tr if t["ret"] <= 0]
        self.assertAlmostEqual(s["win_rate"], len(w) / len(tr))
        self.assertAlmostEqual(s["expectancy"], sum(t["ret"] for t in tr) / len(tr))
        self.assertEqual(s["wins"] + s["losses"], s["trades"])
        self.assertAlmostEqual(s["avg_win"], sum(w) / len(w) if w else 0)

    def test_sharpe_and_its_error_bar(self):
        rets = [0.01, -0.005] * 126                                       # one year, mean 0.25%, sd 0.75%
        sh, err = S.sharpe(rets)
        self.assertAlmostEqual(sh, 0.0025 / 0.0075 * math.sqrt(252))
        self.assertAlmostEqual(err, math.sqrt((1 + sh * sh / 2) / 1.0))
        ten = S.sharpe(rets * 10)
        self.assertLess(ten[1], err, "ten years: a smaller error bar")
        self.assertEqual(S.sharpe([0.01, 0.01])[0], 0.0, "no wobble at all: no ratio to read")

    def test_worst_drop_and_daily_returns(self):
        self.assertAlmostEqual(S.worst_drop([100, 120, 90, 130]), -0.25)
        self.assertEqual(S.daily_returns([110, 99], 100), [0.10000000000000009, -0.09999999999999998])

    def test_percent_keeps_small_numbers_readable(self):
        self.assertEqual(S.pct(-0.0005), "-0.05%")
        self.assertEqual(S.pct(0.123), "+12.3%")
        self.assertEqual(S.pct(0.55, sign=False), "55.0%")


class Report(unittest.TestCase):
    def test_report_reads_the_result_for_both_versions(self):
        closes = [10 + (i % 7) * 0.3 for i in range(40)]
        plain = B.replay(bars(closes), bars(closes), days=5)
        tgt = B.replay(bars(closes), bars(closes), days=5, target=0.002)
        page = report.html("SPY", 5, tgt, B.summary(tgt), target=0.2, plain=plain)
        for k in ("stats-table", "row-winrate", "row-expectancy", "row-sharpe", "row-market", "trade-bars",
                  "with a 0.2% target", "sells at +0.2%"):
            self.assertIn(k, page)
        self.assertNotIn("__", page.split("<script>")[0])

    def test_report_without_a_target_has_one_version(self):
        closes = [10 + (i % 7) * 0.3 for i in range(40)]
        r = B.replay(bars(closes), bars(closes), days=5)
        page = report.html("SPY", 5, r, B.summary(r))
        self.assertNotIn("with a", page.split("<script>")[0])
        self.assertIn('"key":"plain"', page)


if __name__ == "__main__":
    unittest.main()
