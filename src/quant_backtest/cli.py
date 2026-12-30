"""CLI entrypoint for quant-backtest-tearsheet."""

from __future__ import annotations

import argparse
from typing import Sequence

from .data import generate_regime_switching_bars, load_csv_bars
from .engine import BacktestConfig, BacktestEngine
from .lm_studio import generate_tearsheet_review
from .strategies import BollingerMeanReversion, DualMovingAverageStrategy, VolTargetTrendStrategy
from .tearsheet import generate_tearsheet_html


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="quant-backtest", description="Quantitative Strategy Backtester & Tearsheet CLI.")
    parser.add_argument("--csv", type=str, default=None, help="Optional OHLCV CSV file path.")
    parser.add_argument("--strategy", choices=["dual_ma", "bollinger", "vol_target_trend"], default="vol_target_trend")
    parser.add_argument("--days", type=int, default=756)
    parser.add_argument("--capital", type=float, default=100_000.0)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--report", type=str, default=None)
    parser.add_argument("--lm-studio", action="store_true", help="Generate PM Tearsheet Review via local LM Studio")
    parser.add_argument("--lm-studio-url", type=str, default="http://localhost:1234/v1")
    parser.add_argument("--model", type=str, default="local-model")
    args = parser.parse_args(argv)

    bars = load_csv_bars(args.csv) if args.csv else generate_regime_switching_bars(n_days=args.days, seed=args.seed)
    strat_map = {
        "dual_ma": DualMovingAverageStrategy(20, 60),
        "bollinger": BollingerMeanReversion(20, 1.8, 0.25),
        "vol_target_trend": VolTargetTrendStrategy(50, 20, 0.12, 1.5),
    }
    res = BacktestEngine(BacktestConfig(initial_capital=args.capital)).run(bars, strat_map[args.strategy])
    m = res.metrics
    print(f"=== {res.strategy_name} ({res.dates[0]} -> {res.dates[-1]}) ===")
    print(f"Total Return: {m.total_return:+.2%} | CAGR: {m.cagr:+.2%} | Ann Vol: {m.annualized_vol:.2%}")
    print(f"Sharpe: {m.sharpe_ratio:.2f} | Sortino: {m.sortino_ratio:.2f} | MaxDD: {m.max_drawdown:.2%} ({m.max_drawdown_days}d)")
    print(f"Alpha: {m.annualized_alpha:+.2%} | Beta: {m.beta:.2f} | Trades: {len(res.trades)} | Costs: ${res.total_costs:,.2f}")
    if args.lm_studio:
        memo = generate_tearsheet_review(res, base_url=args.lm_studio_url, model=args.model)
        print(f"\n--- PM Tearsheet Review [{memo.source} / {memo.model}] ---")
        print(memo.memo_markdown)
    if args.report:
        generate_tearsheet_html(res, output_path=args.report)
        print(f"Saved HTML tearsheet to {args.report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
