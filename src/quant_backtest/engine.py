"""Event-driven next-bar backtesting engine with realistic costs and slippage."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from .data import Bar
from .metrics import PerformanceMetrics, compute_performance_metrics
from .strategies import Strategy


@dataclass(frozen=True)
class BacktestConfig:
    """Execution parameters for backtest realism."""

    initial_capital: float = 100_000.0
    commission_bps: float = 5.0   # 5 bps per side
    slippage_bps: float = 3.0     # 3 bps market impact/slippage
    risk_free_rate: float = 0.04
    rebalance_threshold: float = 0.02


@dataclass(frozen=True)
class TradeRecord:
    """Recorded execution fill."""

    date: str
    side: str
    shares: float
    fill_price: float
    notional: float
    cost: float


@dataclass
class BacktestResult:
    """Full output of an event-driven backtest run."""

    strategy_name: str
    dates: list[str]
    equity_curve: list[float]
    benchmark_curve: list[float]
    daily_returns: list[float]
    benchmark_returns: list[float]
    weights: list[float]
    trades: list[TradeRecord]
    total_costs: float
    metrics: PerformanceMetrics


class BacktestEngine:
    """Runs target-weight strategies with next-bar open execution (zero look-ahead)."""

    def __init__(self, config: BacktestConfig | None = None) -> None:
        self.config = config or BacktestConfig()

    def run(self, bars: Sequence[Bar], strategy: Strategy) -> BacktestResult:
        if len(bars) < 2:
            raise ValueError("At least 2 bars are required to run a backtest.")

        cfg = self.config
        cash = cfg.initial_capital
        shares = 0.0
        pending_target_w = 0.0
        total_costs = 0.0

        dates: list[str] = []
        equity_curve: list[float] = []
        benchmark_curve: list[float] = []
        weights: list[float] = []
        trades: list[TradeRecord] = []

        bm_shares = cfg.initial_capital / bars[0].close
        cost_rate = (cfg.commission_bps + cfg.slippage_bps) / 10_000.0

        for idx, bar in enumerate(bars):
            # 1. Execute yesterday's target weight at today's open (prevents look-ahead bias)
            open_equity = cash + shares * bar.open
            current_w = (shares * bar.open / open_equity) if open_equity > 0 else 0.0

            if idx > 0 and abs(pending_target_w - current_w) >= cfg.rebalance_threshold and open_equity > 0:
                target_notional = pending_target_w * open_equity
                delta_notional = target_notional - shares * bar.open
                if abs(delta_notional) > 1e-6:
                    side = "BUY" if delta_notional > 0 else "SELL"
                    slip = (cfg.slippage_bps / 10_000.0) * (1.0 if delta_notional > 0 else -1.0)
                    fill_price = bar.open * (1.0 + slip)
                    delta_shares = delta_notional / fill_price
                    fee = abs(delta_notional) * cost_rate
                    cash -= delta_shares * fill_price + fee
                    shares += delta_shares
                    total_costs += fee
                    trades.append(
                        TradeRecord(
                            date=bar.date,
                            side=side,
                            shares=abs(delta_shares),
                            fill_price=fill_price,
                            notional=abs(delta_notional),
                            cost=fee,
                        )
                    )

            # 2. Mark to market at today's close
            close_equity = cash + shares * bar.close
            dates.append(bar.date)
            equity_curve.append(close_equity)
            benchmark_curve.append(bm_shares * bar.close)
            weights.append((shares * bar.close / close_equity) if close_equity > 0 else 0.0)

            # 3. Compute new signal after today's close for tomorrow's open
            pending_target_w = strategy.target_weight(bars[: idx + 1])

        daily_rets = [
            (equity_curve[i] / equity_curve[i - 1]) - 1.0 if equity_curve[i - 1] > 0 else 0.0
            for i in range(1, len(equity_curve))
        ]
        bm_rets = [
            (benchmark_curve[i] / benchmark_curve[i - 1]) - 1.0 if benchmark_curve[i - 1] > 0 else 0.0
            for i in range(1, len(benchmark_curve))
        ]

        metrics = compute_performance_metrics(
            equity_curve=equity_curve,
            daily_returns=daily_rets,
            benchmark_returns=bm_rets,
            risk_free_rate=cfg.risk_free_rate,
        )

        return BacktestResult(
            strategy_name=strategy.name,
            dates=dates,
            equity_curve=equity_curve,
            benchmark_curve=benchmark_curve,
            daily_returns=daily_rets,
            benchmark_returns=bm_rets,
            weights=weights,
            trades=trades,
            total_costs=total_costs,
            metrics=metrics,
        )
