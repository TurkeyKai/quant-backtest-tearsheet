# Quant Backtest & Performance Tearsheet Engine

[![CI](https://github.com/TurkeyKai/quant-backtest-tearsheet/actions/workflows/ci.yml/badge.svg)](https://github.com/TurkeyKai/quant-backtest-tearsheet/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-orange.svg)](LICENSE)

A practical, zero-dependency Python **event-driven backtesting engine** and **institutional performance tearsheet generator** designed for clean, look-ahead-free quantitative strategy evaluation.

Built by **Kai Teng** (University of Toronto — Actuarial Science, Statistics & Quantitative Finance).

---

## Key Capabilities

- **Zero Look-Ahead Execution (`engine.py`)**: Signals computed at bar $t$ close are executed at bar $t+1$ open with configurable **commission (bps)**, **slippage (bps)**, and **rebalance threshold** to prevent over-trading.
- **Built-in Practical Strategies (`strategies.py`)**:
  - `DualMovingAverageStrategy` (fast/slow SMA trend crossover)
  - `BollingerMeanReversion` (Z-score entry/exit mean reversion)
  - `VolTargetTrendStrategy` (institutional CTA volatility-targeted trend following)
- **Full Tearsheet Analytics (`metrics.py`)**: Total Return, CAGR, Annualized Volatility, Sharpe, Sortino, Calmar, Max Drawdown & Drawdown Duration, Win Rate, Profit Factor, CAPM Alpha & Beta, Information Ratio, and Daily Historical VaR/CVaR (95%).
- **CSV Market Data Ready (`data.py`)**: Drop in any daily `Date,Open,High,Low,Close,Volume` CSV file (e.g., exported from Yahoo Finance / Bloomberg) or run the built-in Markov regime-switching simulator.
- **Local LM Studio PM Tearsheet Review (`lm_studio.py`)**: Zero-dependency `urllib.request` client for `http://localhost:1234/v1` diagnosing Sharpe, drawdown duration, beta exposure, and cost drag with automatic offline fallback.
- **Standalone HTML Tearsheet (`tearsheet.py`)**: Exports a warm editorial interactive tearsheet with SVG Equity Curve vs Benchmark and Underwater Drawdown charts (`docs/sample_tearsheet.html`).

---

## Quick Start

```bash
# Run built-in volatility-targeted trend strategy and export HTML tearsheet
PYTHONPATH=src python3 -m quant_backtest --strategy vol_target_trend --days 756 --seed 42 --report docs/sample_tearsheet.html

# Generate local LM Studio PM Tearsheet Review (auto offline fallback)
PYTHONPATH=src python3 -m quant_backtest --strategy vol_target_trend --days 756 --lm-studio

# Or backtest your own OHLCV CSV file
PYTHONPATH=src python3 -m quant_backtest --csv path/to/SPY.csv --strategy dual_ma --report tearsheet.html
```

### Sample Verified Output

```text
=== VolTargetTrend(50d, 12%vol) (2023-01-03 -> 2025-11-25) ===
Total Return: +26.00% | CAGR: +8.02% | Ann Vol: 9.72%
Sharpe: 0.43 | Sortino: 0.66 | MaxDD: -16.47% (365d)
Alpha: +0.19% | Beta: 0.37 | Trades: 220 | Costs: $3,949.03
```

## Running Tests

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```


---

## Beginner-Friendly Step-by-Step Guide (EN + 中文详解)

> **New to Quantitative Backtesting? / 量化策略回测零基础入门指南**

1. **Step 1 — Why "Next-Bar Open" Execution Matters (为什么必须“次日开盘成交”？)**  
   A common beginner mistake is using today's closing price to both compute an indicator AND buy at that same close (**Look-Ahead Bias / 未来函数**). This engine computes signals after today's close and executes at **tomorrow's open** with real commission & slippage.
2. **Step 2 — Compare Three Classic Strategies (对比三大经典实战策略)**  
   Try `--strategy dual_ma`, `--strategy bollinger`, and `--strategy vol_target_trend` to see how trend-following vs. mean-reversion behave across bull, crisis, and sideways regimes.
3. **Step 3 — Inspect Your Warm-Toned Tearsheet (查看你的专属绩效诊断报告)**  
   ```bash
   PYTHONPATH=src python3 -m quant_backtest --strategy vol_target_trend --days 756 --report docs/sample_tearsheet.html
   ```
   Open `docs/sample_tearsheet.html` in any browser to inspect your Equity Curve vs. Buy-and-Hold and Underwater Drawdown chart.
