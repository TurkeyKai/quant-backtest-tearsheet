"""Standalone HTML Tearsheet generator with SVG equity curve & drawdown chart."""

from __future__ import annotations

import html
from pathlib import Path

from .engine import BacktestResult
from .metrics import compute_drawdown_series


def _equity_svg(res: BacktestResult, width: int = 760, height: int = 260) -> str:
    pad_l, pad_r, pad_t, pad_b = 62, 20, 24, 32
    pw, ph = width - pad_l - pad_r, height - pad_t - pad_b
    n = len(res.equity_curve)
    all_v = res.equity_curve + res.benchmark_curve
    lo, hi = min(all_v) * 0.98, max(all_v) * 1.02
    span = max(hi - lo, 1.0)

    def sx(i: int) -> float:
        return pad_l + (i / max(1, n - 1)) * pw

    def sy(v: float) -> float:
        return pad_t + ph - ((v - lo) / span) * ph

    step = max(1, n // 220)
    idxs = list(range(0, n, step))
    if idxs[-1] != n - 1:
        idxs.append(n - 1)

    eq_pts = " ".join(f"{sx(i):.1f},{sy(res.equity_curve[i]):.1f}" for i in idxs)
    bm_pts = " ".join(f"{sx(i):.1f},{sy(res.benchmark_curve[i]):.1f}" for i in idxs)
    y_ticks = "".join(
        f'<text x="{pad_l - 8}" y="{sy(v) + 4:.1f}" fill="#94a3b8" font-size="11" text-anchor="end">${v:,.0f}</text>'
        for v in (lo, 0.5 * (lo + hi), hi)
    )
    return (
        f'<svg viewBox="0 0 {width} {height}" width="100%" height="auto" '
        f'style="background:#fffaf3;border-radius:12px;border:1px solid rgba(180,83,9,0.16)">'
        f'<line x1="{pad_l}" y1="{pad_t + ph}" x2="{width - pad_r}" y2="{pad_t + ph}" stroke="#d6ccc2" />'
        f'<polyline fill="none" stroke="#78716c" stroke-width="1.8" stroke-dasharray="4 3" points="{bm_pts}" />'
        f'<polyline fill="none" stroke="#c2410c" stroke-width="2.4" points="{eq_pts}" />'
        f"{y_ticks}"
        f'<text x="{width - 170}" y="18" fill="#c2410c" font-size="11" font-weight="600">— Strategy</text>'
        f'<text x="{width - 90}" y="18" fill="#78716c" font-size="11" font-weight="600">--- Benchmark</text>'
        f"</svg>"
    )


def _drawdown_svg(res: BacktestResult, width: int = 760, height: int = 160) -> str:
    dds = compute_drawdown_series(res.equity_curve)
    pad_l, pad_r, pad_t, pad_b = 62, 20, 14, 24
    pw, ph = width - pad_l - pad_r, height - pad_t - pad_b
    n = len(dds)
    min_dd = min(min(dds), -0.02)

    def sx(i: int) -> float:
        return pad_l + (i / max(1, n - 1)) * pw

    def sy(d: float) -> float:
        return pad_t + (d / min_dd) * ph

    step = max(1, n // 220)
    idxs = list(range(0, n, step))
    if idxs[-1] != n - 1:
        idxs.append(n - 1)

    poly = f"{sx(0):.1f},{pad_t:.1f} " + " ".join(f"{sx(i):.1f},{sy(dds[i]):.1f}" for i in idxs) + f" {sx(n - 1):.1f},{pad_t:.1f}"
    return (
        f'<svg viewBox="0 0 {width} {height}" width="100%" height="auto" '
        f'style="background:#fffaf3;border-radius:12px;border:1px solid rgba(180,83,9,0.16)">'
        f'<polygon points="{poly}" fill="#dc2626" fill-opacity="0.22" stroke="#dc2626" stroke-width="1.5" />'
        f'<text x="{pad_l - 8}" y="{pad_t + 4}" fill="#78716c" font-size="11" text-anchor="end">0.0%</text>'
        f'<text x="{pad_l - 8}" y="{pad_t + ph:.1f}" fill="#dc2626" font-size="11" text-anchor="end">{min_dd:.1%}</text>'
        f"</svg>"
    )


def generate_tearsheet_html(res: BacktestResult, output_path: str | Path | None = None) -> str:
    m = res.metrics
    doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Quant Backtest Tearsheet — {html.escape(res.strategy_name)}</title>
  <style>
    body {{ font-family: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: linear-gradient(155deg, #fdfaf5 0%, #fff4e6 55%, #fae8d0 100%); color: #292524; margin: 0; padding: 32px; }}
    .wrap {{ max-width: 1060px; margin: 0 auto; }}
    h1 {{ font-size: 1.85rem; margin: 0 0 6px; color: #7c2d12; }}
    .sub {{ color: #78716c; margin-bottom: 22px; }}
    .card {{ background: rgba(255, 254, 251, 0.9); border: 1px solid rgba(180, 83, 9, 0.16); border-radius: 16px; padding: 24px; margin-bottom: 18px; box-shadow: 0 10px 26px rgba(124, 45, 18, 0.06); }}
    .kpi-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; }}
    .kpi {{ background: #fff7ed; border: 1px solid rgba(234, 88, 12, 0.16); border-radius: 12px; padding: 13px 15px; }}
    .kpi span {{ display: block; font-size: 0.78rem; color: #78716c; margin-bottom: 4px; }}
    .kpi strong {{ font-size: 1.15rem; color: #c2410c; }}
  </style>
</head>
<body>
  <div class="wrap">
    <h1>Strategy Performance Tearsheet</h1>
    <div class="sub">{html.escape(res.strategy_name)} · {res.dates[0]} to {res.dates[-1]} · {len(res.trades)} Trades · Total Costs ${res.total_costs:,.2f}</div>

    <section class="card">
      <div class="kpi-grid">
        <div class="kpi"><span>Total Return / CAGR</span><strong>{m.total_return:+.2%} / {m.cagr:+.2%}</strong></div>
        <div class="kpi"><span>Sharpe / Sortino</span><strong>{m.sharpe_ratio:.2f} / {m.sortino_ratio:.2f}</strong></div>
        <div class="kpi"><span>Max Drawdown ({m.max_drawdown_days}d)</span><strong>{m.max_drawdown:.2%}</strong></div>
        <div class="kpi"><span>Calmar / Ann. Vol</span><strong>{m.calmar_ratio:.2f} / {m.annualized_vol:.2%}</strong></div>
        <div class="kpi"><span>Alpha / Beta</span><strong>{m.annualized_alpha:+.2%} / {m.beta:.2f}</strong></div>
        <div class="kpi"><span>Daily VaR 95% / CVaR</span><strong>{m.var_95_daily:.2%} / {m.cvar_95_daily:.2%}</strong></div>
      </div>
    </section>

    <section class="card">
      <h2>Equity Curve vs Buy-and-Hold Benchmark</h2>
      {_equity_svg(res)}
    </section>

    <section class="card">
      <h2>Underwater Drawdown</h2>
      {_drawdown_svg(res)}
    </section>
  </div>
</body>
</html>
"""
    if output_path is not None:
        p = Path(output_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(doc, encoding="utf-8")
    return doc
