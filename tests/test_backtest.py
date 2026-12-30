"""Unit tests for quant-backtest-tearsheet."""

from __future__ import annotations

import io
import json
import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from quant_backtest import (
    BacktestConfig,
    BacktestEngine,
    Bar,
    BollingerMeanReversion,
    DualMovingAverageStrategy,
    VolTargetTrendStrategy,
    build_tearsheet_prompt,
    generate_regime_switching_bars,
    generate_tearsheet_html,
    generate_tearsheet_review,
    load_csv_bars,
)
from quant_backtest.cli import main as cli_main


class TestQuantBacktest(unittest.TestCase):
    def test_all_built_in_strategies_produce_valid_equity_curves(self) -> None:
        bars = generate_regime_switching_bars(n_days=400, seed=42)
        engine = BacktestEngine(BacktestConfig(initial_capital=100_000.0))

        for strat in (
            DualMovingAverageStrategy(15, 45),
            BollingerMeanReversion(20, 1.7, 0.2),
            VolTargetTrendStrategy(40, 20, 0.12, 1.5),
        ):
            res = engine.run(bars, strat)
            self.assertEqual(len(res.equity_curve), len(bars))
            self.assertGreater(res.equity_curve[-1], 0.0)
            self.assertLessEqual(res.metrics.max_drawdown, 0.0)
            self.assertGreaterEqual(res.total_costs, 0.0)
            self.assertTrue(math.isfinite(res.metrics.sharpe_ratio))

    def test_higher_commission_and_slippage_reduces_final_equity(self) -> None:
        bars = generate_regime_switching_bars(n_days=350, seed=19)
        strat = DualMovingAverageStrategy(10, 30)
        low_cost = BacktestEngine(BacktestConfig(initial_capital=100_000.0, commission_bps=0.0, slippage_bps=0.0)).run(bars, strat)
        high_cost = BacktestEngine(BacktestConfig(initial_capital=100_000.0, commission_bps=25.0, slippage_bps=15.0)).run(bars, strat)
        self.assertGreater(high_cost.total_costs, low_cost.total_costs)
        self.assertGreater(low_cost.equity_curve[-1], high_cost.equity_curve[-1])

    def test_reproducibility_with_same_seed(self) -> None:
        b1 = generate_regime_switching_bars(n_days=150, seed=99)
        b2 = generate_regime_switching_bars(n_days=150, seed=99)
        self.assertEqual(b1, b2)

    def test_csv_loader_parses_ohlcv_bars_accurately(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "prices.csv"
            csv_path.write_text(
                "Date,Open,High,Low,Close,Volume\n"
                "2025-01-02,100,102,99,101,1000\n"
                "2025-01-03,101,105,100,104,1200\n"
                "2025-01-06,104,106,103,105,1100\n",
                encoding="utf-8",
            )
            loaded = load_csv_bars(csv_path)
            self.assertEqual(len(loaded), 3)
            self.assertEqual(loaded[0], Bar("2025-01-02", 100.0, 102.0, 99.0, 101.0, 1000.0))
            self.assertEqual(loaded[-1].close, 105.0)

    def test_initial_capital_scaling_preserves_return_percentage(self) -> None:
        bars = generate_regime_switching_bars(n_days=250, seed=7)
        strat = VolTargetTrendStrategy()
        r1 = BacktestEngine(BacktestConfig(initial_capital=50_000.0)).run(bars, strat)
        r2 = BacktestEngine(BacktestConfig(initial_capital=250_000.0)).run(bars, strat)
        self.assertAlmostEqual(r1.metrics.total_return, r2.metrics.total_return, places=5)

    def test_warm_svg_tearsheet_html_generation(self) -> None:
        bars = generate_regime_switching_bars(n_days=300, seed=7)
        res = BacktestEngine().run(bars, VolTargetTrendStrategy())
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "tearsheet.html"
            doc = generate_tearsheet_html(res, output_path=out)
            self.assertTrue(out.exists())
            self.assertIn("<svg", doc)
            self.assertIn("Strategy Performance Tearsheet", doc)

    def test_zero_lookahead_and_flat_market_invariance(self) -> None:
        flat_bars = [Bar(f"2025-01-{d:02d}", 100.0, 100.0, 100.0, 100.0, 1000.0) for d in range(1, 32)]
        res_flat = BacktestEngine(BacktestConfig(initial_capital=100_000.0, commission_bps=0.0, slippage_bps=0.0)).run(
            flat_bars, DualMovingAverageStrategy(5, 15)
        )
        self.assertAlmostEqual(res_flat.metrics.total_return, 0.0, places=8)
        self.assertAlmostEqual(res_flat.metrics.max_drawdown, 0.0, places=8)

        # Perturbing the final bar must not alter any earlier day's equity curve (zero look-ahead)
        bars_a = generate_regime_switching_bars(n_days=120, seed=17)
        bars_b = bars_a[:-1] + [Bar(bars_a[-1].date, bars_a[-1].open, bars_a[-1].high * 1.5, bars_a[-1].low, bars_a[-1].close * 1.5, bars_a[-1].volume)]
        r_a = BacktestEngine().run(bars_a, DualMovingAverageStrategy(10, 30))
        r_b = BacktestEngine().run(bars_b, DualMovingAverageStrategy(10, 30))
        self.assertEqual(r_a.equity_curve[:-1], r_b.equity_curve[:-1])

    def test_lm_studio_tearsheet_review_live_mock(self) -> None:
        bars = generate_regime_switching_bars(n_days=300, seed=42)
        res = BacktestEngine().run(bars, VolTargetTrendStrategy())
        prompt = build_tearsheet_prompt(res)
        self.assertIn("CAPM Alpha", prompt)
        fake_resp = MagicMock()
        fake_resp.read.return_value = json.dumps(
            {
                "model": "qwen2.5-7b-instruct",
                "choices": [{"message": {"content": "- Stress slippage by 2x and run walk-forward validation."}}],
            }
        ).encode("utf-8")
        fake_resp.__enter__.return_value = fake_resp
        with patch("urllib.request.urlopen", return_value=fake_resp):
            memo = generate_tearsheet_review(res, model="qwen2.5-7b-instruct")
        self.assertEqual(memo.source, "lm_studio")
        self.assertEqual(memo.model, "qwen2.5-7b-instruct")
        self.assertIn("walk-forward", memo.memo_markdown)

    def test_lm_studio_tearsheet_review_offline_fallback(self) -> None:
        bars = generate_regime_switching_bars(n_days=300, seed=42)
        res = BacktestEngine().run(bars, VolTargetTrendStrategy())
        with patch("urllib.request.urlopen", side_effect=OSError("connection refused")):
            memo = generate_tearsheet_review(res)
        self.assertEqual(memo.source, "offline_fallback")
        self.assertIn("PM Backtest Tearsheet Review", memo.memo_markdown)

    def test_cli_with_lm_studio_flag_fallback(self) -> None:
        buf = io.StringIO()
        with patch("urllib.request.urlopen", side_effect=OSError("offline")), patch("sys.stdout", buf):
            rc = cli_main(["--days", "250", "--lm-studio"])
        self.assertEqual(rc, 0)
        self.assertIn("PM Tearsheet Review [offline_fallback", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
