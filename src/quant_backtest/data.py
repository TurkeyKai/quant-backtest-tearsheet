"""OHLCV market data structures, CSV loader, and regime-switching generator."""

from __future__ import annotations

import csv
import datetime as dt
import math
import random
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Bar:
    """Single daily OHLCV market bar."""

    date: str
    open: float
    high: float
    low: float
    close: float
    volume: float = 0.0


def load_csv_bars(path: str | Path) -> list[Bar]:
    """Load daily OHLCV bars from a CSV file with Date,Open,High,Low,Close[,Volume]."""
    bars: list[Bar] = []
    with Path(path).open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            norm = {k.strip().lower(): v.strip() for k, v in row.items() if k}
            close = float(norm["close"])
            bars.append(
                Bar(
                    date=norm["date"],
                    open=float(norm.get("open") or close),
                    high=float(norm.get("high") or close),
                    low=float(norm.get("low") or close),
                    close=close,
                    volume=float(norm.get("volume") or 0.0),
                )
            )
    if not bars:
        raise ValueError("CSV contains no price bars.")
    return bars


def generate_regime_switching_bars(
    n_days: int = 756,
    start_price: float = 100.0,
    start_date: str = "2023-01-03",
    seed: int = 42,
) -> list[Bar]:
    """Generate realistic multi-regime daily OHLCV bars (bull / crisis / sideways)."""
    rng = random.Random(seed)
    cur_date = dt.date.fromisoformat(start_date)
    price = start_price
    regime = 0  # 0=bull, 1=high-vol drawdown, 2=mean-reverting sideways

    # (annualized drift, annualized vol)
    regimes = {
        0: (0.14, 0.14),
        1: (-0.22, 0.34),
        2: (0.04, 0.18),
    }
    trans = {
        0: (0.985, 0.008, 0.007),
        1: (0.020, 0.960, 0.020),
        2: (0.015, 0.008, 0.977),
    }

    bars: list[Bar] = []
    dt_yr = 1.0 / 252.0
    sqrt_dt = math.sqrt(dt_yr)

    for _ in range(n_days):
        while cur_date.weekday() >= 5:
            cur_date += dt.timedelta(days=1)

        u = rng.random()
        p0, p1, _ = trans[regime]
        regime = 0 if u < p0 else (1 if u < p0 + p1 else 2)
        mu, sigma = regimes[regime]

        z = rng.gauss(0.0, 1.0)
        ret = (mu - 0.5 * sigma * sigma) * dt_yr + sigma * sqrt_dt * z
        open_p = price * (1.0 + rng.gauss(0.0, 0.0015))
        close_p = max(1.0, price * math.exp(ret))
        intraday_spread = abs(rng.gauss(0.0, sigma * sqrt_dt * 0.6))
        high_p = max(open_p, close_p) * (1.0 + intraday_spread)
        low_p = min(open_p, close_p) * max(0.01, 1.0 - intraday_spread)
        vol = 1_000_000.0 * (1.0 + abs(z) * 0.8)

        bars.append(
            Bar(
                date=cur_date.isoformat(),
                open=round(open_p, 4),
                high=round(high_p, 4),
                low=round(low_p, 4),
                close=round(close_p, 4),
                volume=round(vol, 0),
            )
        )
        price = close_p
        cur_date += dt.timedelta(days=1)

    return bars
