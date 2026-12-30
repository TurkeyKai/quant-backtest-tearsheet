"""Event-driven quantitative backtesting & performance tearsheet engine."""

from .data import Bar, generate_regime_switching_bars, load_csv_bars
from .engine import BacktestConfig, BacktestEngine, BacktestResult, TradeRecord
from .lm_studio import TearsheetReviewMemo, build_tearsheet_prompt, generate_tearsheet_review
from .metrics import PerformanceMetrics, compute_performance_metrics
from .strategies import (
    BollingerMeanReversion,
    DualMovingAverageStrategy,
    Strategy,
    VolTargetTrendStrategy,
)
from .tearsheet import generate_tearsheet_html

__all__ = [
    "Bar",
    "load_csv_bars",
    "generate_regime_switching_bars",
    "Strategy",
    "DualMovingAverageStrategy",
    "BollingerMeanReversion",
    "VolTargetTrendStrategy",
    "BacktestConfig",
    "BacktestEngine",
    "BacktestResult",
    "TradeRecord",
    "PerformanceMetrics",
    "compute_performance_metrics",
    "TearsheetReviewMemo",
    "build_tearsheet_prompt",
    "generate_tearsheet_review",
    "generate_tearsheet_html",
]
