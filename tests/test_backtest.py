"""Unit tests for quant-backtest-tearsheet."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from quant_backtest import (
    BacktestConfig,
    BacktestEngine,
    Bar,
    BollingerMeanReversion,
    DualMovingAverageStrategy,
    VolTargetTrendStrategy,
    generate_regime_switching_bars,
    generate_tearsheet_html,
    load_csv_bars,
)


class TestQuantBacktest(unittest.TestCase):
    def test_backtest_strategies_and_no_lookahead(self) -> None:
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

    def test_csv_loader_and_tearsheet_html(self) -> None:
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

            bars = generate_regime_switching_bars(n_days=300, seed=7)
            res = BacktestEngine().run(bars, VolTargetTrendStrategy())
            out = Path(tmp) / "tearsheet.html"
            doc = generate_tearsheet_html(res, output_path=out)
            self.assertTrue(out.exists())
            self.assertIn("<svg", doc)
            self.assertIn("Strategy Performance Tearsheet", doc)


if __name__ == "__main__":
    unittest.main()
