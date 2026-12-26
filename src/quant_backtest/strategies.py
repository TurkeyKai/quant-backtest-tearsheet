"""Practical trading strategies returning target portfolio weights in [-1, 1]."""

from __future__ import annotations

import math
from abc import ABC, abstractmethod
from typing import Sequence

from .data import Bar


class Strategy(ABC):
    """Base interface for target-weight trading strategies (no look-ahead)."""

    name: str = "BaseStrategy"

    @abstractmethod
    def target_weight(self, history: Sequence[Bar]) -> float:
        """Compute desired portfolio exposure given bars up to and including today."""


class DualMovingAverageStrategy(Strategy):
    """Classic fast/slow SMA trend-following crossover (long-only or long-short)."""

    def __init__(self, fast: int = 20, slow: int = 60, allow_short: bool = False) -> None:
        if fast <= 0 or slow <= fast:
            raise ValueError("Require 0 < fast < slow.")
        self.fast = fast
        self.slow = slow
        self.allow_short = allow_short
        self.name = f"DualMA({fast}/{slow})"

    def target_weight(self, history: Sequence[Bar]) -> float:
        if len(history) < self.slow:
            return 0.0
        closes = [b.close for b in history[-self.slow :]]
        sma_fast = sum(closes[-self.fast :]) / self.fast
        sma_slow = sum(closes) / self.slow
        if sma_fast > sma_slow:
            return 1.0
        return -0.5 if self.allow_short else 0.0


class BollingerMeanReversion(Strategy):
    """Z-Score Bollinger Band mean-reversion strategy with neutral exit band."""

    def __init__(self, window: int = 20, entry_z: float = 1.8, exit_z: float = 0.25) -> None:
        self.window = window
        self.entry_z = entry_z
        self.exit_z = exit_z
        self._pos = 0.0
        self.name = f"BollingerMR(w={window}, z={entry_z})"

    def target_weight(self, history: Sequence[Bar]) -> float:
        if len(history) < self.window:
            return 0.0
        closes = [b.close for b in history[-self.window :]]
        mean = sum(closes) / self.window
        var = sum((c - mean) ** 2 for c in closes) / max(1, self.window - 1)
        std = math.sqrt(max(var, 1e-12))
        z = (closes[-1] - mean) / std
        if z <= -self.entry_z:
            self._pos = 1.0
        elif z >= self.entry_z:
            self._pos = -0.5
        elif abs(z) <= self.exit_z:
            self._pos = 0.0
        return self._pos


class VolTargetTrendStrategy(Strategy):
    """Volatility-targeted trend following (institutional CTA sizing)."""

    def __init__(
        self,
        trend_window: int = 50,
        vol_window: int = 20,
        target_ann_vol: float = 0.12,
        max_leverage: float = 1.5,
    ) -> None:
        self.trend_window = trend_window
        self.vol_window = vol_window
        self.target_ann_vol = target_ann_vol
        self.max_leverage = max_leverage
        self.name = f"VolTargetTrend({trend_window}d, {target_ann_vol:.0%}vol)"

    def target_weight(self, history: Sequence[Bar]) -> float:
        need = max(self.trend_window, self.vol_window + 1)
        if len(history) < need:
            return 0.0
        closes = [b.close for b in history[-need:]]
        sma = sum(closes[-self.trend_window :]) / self.trend_window
        signal = 1.0 if closes[-1] > sma else 0.0
        if signal == 0.0:
            return 0.0

        rets = [
            (closes[i] / closes[i - 1]) - 1.0
            for i in range(len(closes) - self.vol_window, len(closes))
        ]
        mean_r = sum(rets) / len(rets)
        var_r = sum((r - mean_r) ** 2 for r in rets) / max(1, len(rets) - 1)
        ann_vol = math.sqrt(max(var_r, 1e-10) * 252.0)
        raw_w = self.target_ann_vol / ann_vol
        return min(self.max_leverage, max(0.0, raw_w))
