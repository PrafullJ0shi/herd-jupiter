"""Tests for the ported Herd screen. Run: python3 -m unittest discover -s tests"""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "pipeline"))
import screen as S

DAY, H = 86400, 3600
NOW = 1_800_000_000
SOL = "So11111111111111111111111111111111111111112"


def trade(t, action, size, pnl=None, fee=1.0, pk="p1", coll=None, otype="Market", side="long"):
    return {"createdTime": t, "action": action, "size": str(size), "pnl": None if pnl is None else str(pnl), "fee": str(fee), "positionPubkey": pk,
            "collateralUsdDelta": str(-(coll if coll is not None else size / 5) if action == "Increase" else 0), "orderType": otype, "side": side, "mint": SOL}


def swing_trader(days=10, win=300.0):
    out = []
    for d in range(days):
        t0 = NOW - (d + 1) * DAY - 5 * H + d * 977
        pk = f"p{d % 3}"
        out += [trade(t0, "Increase", 10000 + d * 37, coll=3000), trade(t0 + 6 * H, "Decrease", 10000 + d * 37, pnl=win if d % 4 else -win / 3, pk=pk)]
        out[-2]["positionPubkey"] = pk
    return out


class Screen(unittest.TestCase):
    def test_round_trips_and_holds(self):
        trips, holds = S.round_trips(swing_trader(6))
        self.assertEqual(trips, 6)
        self.assertTrue(all(abs(h - 360) < 1e-9 for h in holds))

    def test_window_stats_match_herd_definitions(self):
        s = S.window_stats([(NOW - 2 * DAY, 10.0), (NOW - 2 * DAY + 60, -4.0), (NOW - DAY, 5.0)], 30)
        self.assertEqual(s["buckets"], 2)
        self.assertEqual(s["active_days"], 2)
        self.assertAlmostEqual(s["total"], 11.0)
        self.assertAlmostEqual(s["top_share"], 6 / 11)
        self.assertEqual(s["pf"], None)  # no losing hour

    def test_quality_formula(self):
        s = {"sharpe": 1.5, "pos_day_share": 0.6, "pf": 2.5, "buckets": 25}
        self.assertAlmostEqual(S.composite(s), 0.4 * 0.5 + 0.3 * 0.6 + 0.2 * 0.5 + 0.1 * 0.5)

    def test_small_account_fails_stage_a(self):
        r = S.judge([trade(NOW - DAY, "Increase", 1000, coll=100)], [], NOW)
        self.assertEqual(r["stage"], "A")

    def test_losing_wallet_fails_stage_b(self):
        r = S.judge(swing_trader(8, win=-200.0), [], NOW)
        self.assertEqual(r["stage"], "B")

    def test_steady_swing_trader_passes_strict(self):
        r = S.judge(swing_trader(10), [], NOW)
        self.assertEqual((r["stage"], r["status"]), ("herd", "strict"), r)

    def test_hedger_rejected(self):
        openp = [{"market": "SOL", "side": "long", "size": "10000", "collateral": "2000", "pnlAfterFees": "50"},
                 {"market": "SOL", "side": "short", "size": "9000", "collateral": "2000", "pnlAfterFees": "50"}]
        r = S.judge(swing_trader(10), openp, NOW)
        self.assertEqual(r["reason"], "hedger")

    def test_fast_scalper_rejected_as_market_maker(self):
        ts = []
        for i in range(30):
            t0 = NOW - 20 * DAY + i * 13 * H
            ts += [trade(t0, "Increase", 5000, coll=3000, pk=f"q{i}"), trade(t0 + 120, "Decrease", 5000, pnl=40, pk=f"q{i}")]
        r = S.judge(ts, [], NOW)
        self.assertEqual(r["reason"], "mm_short_holds")

    def test_persistence_needs_both_halves(self):
        self.assertTrue(S.judge(swing_trader(20), [], NOW)["persistent"])
        self.assertFalse(S.judge(swing_trader(5), [], NOW)["persistent"])


if __name__ == "__main__":
    unittest.main()
