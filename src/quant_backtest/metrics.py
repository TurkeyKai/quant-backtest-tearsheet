"""Institutional portfolio performance & risk metrics."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Sequence


@dataclass(frozen=True)
class PerformanceMetrics:
    """Comprehensive strategy performance tearsheet statistics."""

    total_return: float
    cagr: float
    annualized_vol: float
    sharpe_ratio: float
    sortino_ratio: float
    calmar_ratio: float
    max_drawdown: float
    max_drawdown_days: int
    win_rate: float
    profit_factor: float
    beta: float
    annualized_alpha: float
    information_ratio: float
    var_95_daily: float
    cvar_95_daily: float


def compute_drawdown_series(equity_curve: Sequence[float]) -> list[float]:
    """Return underwater drawdown series in [-1, 0]."""
    peak = equity_curve[0]
    dds: list[float] = []
    for eq in equity_curve:
        if eq > peak:
            peak = eq
        dds.append((eq / peak) - 1.0 if peak > 0 else 0.0)
    return dds


def compute_performance_metrics(
    equity_curve: Sequence[float],
    daily_returns: Sequence[float],
    benchmark_returns: Sequence[float],
    risk_free_rate: float = 0.04,
    periods_per_year: int = 252,
) -> PerformanceMetrics:
    n = len(daily_returns)
    if n == 0:
        raise ValueError("daily_returns cannot be empty.")

    total_ret = (equity_curve[-1] / equity_curve[0]) - 1.0
    years = n / periods_per_year
    cagr = ((equity_curve[-1] / equity_curve[0]) ** (1.0 / max(years, 1e-6))) - 1.0 if equity_curve[-1] > 0 else -1.0

    mean_r = sum(daily_returns) / n
    var_r = sum((r - mean_r) ** 2 for r in daily_returns) / max(1, n - 1)
    ann_vol = math.sqrt(max(var_r, 0.0) * periods_per_year)

    rf_daily = risk_free_rate / periods_per_year
    excess = [r - rf_daily for r in daily_returns]
    mean_ex = sum(excess) / n
    sharpe = (mean_ex * periods_per_year) / ann_vol if ann_vol > 1e-12 else 0.0

    downside = [min(0.0, r - rf_daily) ** 2 for r in daily_returns]
    down_vol = math.sqrt((sum(downside) / n) * periods_per_year)
    sortino = (mean_ex * periods_per_year) / down_vol if down_vol > 1e-12 else 0.0

    dds = compute_drawdown_series(equity_curve)
    max_dd = min(dds)
    cur_dur = 0
    max_dur = 0
    for d in dds:
        if d < 0:
            cur_dur += 1
            max_dur = max(max_dur, cur_dur)
        else:
            cur_dur = 0
    calmar = cagr / abs(max_dd) if abs(max_dd) > 1e-12 else 0.0

    active_days = [r for r in daily_returns if abs(r) > 1e-12]
    wins = [r for r in active_days if r > 0]
    losses = [-r for r in active_days if r < 0]
    win_rate = len(wins) / len(active_days) if active_days else 0.0
    profit_factor = (sum(wins) / sum(losses)) if sum(losses) > 1e-12 else float("inf")

    # CAPM Beta, Alpha & Information Ratio vs benchmark
    bm_mean = sum(benchmark_returns) / n
    bm_var = sum((b - bm_mean) ** 2 for b in benchmark_returns) / max(1, n - 1)
    cov = sum((r - mean_r) * (b - bm_mean) for r, b in zip(daily_returns, benchmark_returns)) / max(1, n - 1)
    beta = cov / bm_var if bm_var > 1e-12 else 0.0
    alpha_ann = ((mean_r - rf_daily) - beta * (bm_mean - rf_daily)) * periods_per_year

    active_rets = [r - b for r, b in zip(daily_returns, benchmark_returns)]
    act_mean = sum(active_rets) / n
    act_var = sum((a - act_mean) ** 2 for a in active_rets) / max(1, n - 1)
    te = math.sqrt(max(act_var, 0.0) * periods_per_year)
    ir = (act_mean * periods_per_year) / te if te > 1e-12 else 0.0

    # Historical daily VaR(95%) & CVaR(95%)
    s_rets = sorted(daily_returns)
    idx5 = max(0, int(math.floor(0.05 * n)))
    var_95 = -s_rets[idx5]
    tail = s_rets[: max(1, idx5 + 1)]
    cvar_95 = -(sum(tail) / len(tail))

    return PerformanceMetrics(
        total_return=total_ret,
        cagr=cagr,
        annualized_vol=ann_vol,
        sharpe_ratio=sharpe,
        sortino_ratio=sortino,
        calmar_ratio=calmar,
        max_drawdown=max_dd,
        max_drawdown_days=max_dur,
        win_rate=win_rate,
        profit_factor=profit_factor,
        beta=beta,
        annualized_alpha=alpha_ann,
        information_ratio=ir,
        var_95_daily=var_95,
        cvar_95_daily=cvar_95,
    )
