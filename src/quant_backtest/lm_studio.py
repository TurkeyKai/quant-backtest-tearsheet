"""Zero-dependency local LM Studio PM Backtest Tearsheet & Risk Review Copilot."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass

from .engine import BacktestResult


@dataclass(frozen=True)
class TearsheetReviewMemo:
    """Structured PM backtest review memo via local LM Studio or offline fallback."""

    source: str
    model: str
    memo_markdown: str


def build_tearsheet_prompt(result: BacktestResult) -> str:
    """Build a concise Portfolio Manager tearsheet review prompt."""
    m = result.metrics
    return (
        f"You are a Quantitative Portfolio Manager reviewing a backtest tearsheet for `{result.strategy_name}`.\n"
        f"Period: {result.dates[0]} to {result.dates[-1]} | Trades: {len(result.trades)} | Costs: ${result.total_costs:,.2f}.\n"
        f"Total Return={m.total_return:+.2%}, CAGR={m.cagr:+.2%}, AnnVol={m.annualized_vol:.2%}, "
        f"Sharpe={m.sharpe_ratio:.2f}, Sortino={m.sortino_ratio:.2f}, MaxDD={m.max_drawdown:.2%} ({m.max_drawdown_days}d).\n"
        f"CAPM Alpha={m.annualized_alpha:+.2%}, Beta={m.beta:.2f}.\n\n"
        "Provide 4 concise bullets covering: (1) risk-adjusted quality vs drawdown duration, "
        "(2) alpha/beta market exposure, (3) trading cost drag, and (4) next out-of-sample / PBO validation step."
    )


def _offline_review(result: BacktestResult, model: str, reason: str) -> TearsheetReviewMemo:
    m = result.metrics
    verdict = "PROMISING_CANDIDATE" if m.sharpe_ratio >= 0.60 else "REQUIRES_REFINEMENT"
    cost_pct = result.total_costs / max(result.equity_curve[0], 1.0)
    md = (
        f"### PM Backtest Tearsheet Review — `{verdict}` (Offline Fallback)\n"
        f"- **Risk-Adjusted Return (`{result.strategy_name}`)**: CAGR **{m.cagr:+.2%}** at **{m.annualized_vol:.2%}** vol "
        f"(Sharpe **{m.sharpe_ratio:.2f}**, Sortino **{m.sortino_ratio:.2f}**); max drawdown **{m.max_drawdown:.2%}** "
        f"lasting **{m.max_drawdown_days} trading days**.\n"
        f"- **Factor Exposure & Friction**: CAPM Alpha **{m.annualized_alpha:+.2%}**, Beta **{m.beta:.2f}**; "
        f"{len(result.trades)} trades incurred **${result.total_costs:,.2f}** ({cost_pct:.2%} of starting capital).\n"
        "- **Deployment Gate**: Run walk-forward out-of-sample tests and stress commission/slippage by 2x before live capital allocation.\n"
        f"- *Note: Local LM Studio server unavailable ({reason}); deterministic PM review used.*"
    )
    return TearsheetReviewMemo(source="offline_fallback", model=model, memo_markdown=md)


def generate_tearsheet_review(
    result: BacktestResult,
    base_url: str = "http://localhost:1234/v1",
    model: str = "local-model",
    timeout: float = 15.0,
) -> TearsheetReviewMemo:
    """Query local LM Studio OpenAI-compatible server for a PM tearsheet review with offline fallback."""
    endpoint = base_url.rstrip("/") + "/chat/completions"
    payload = {
        "model": model,
        "temperature": 0.2,
        "max_tokens": 400,
        "messages": [
            {"role": "system", "content": "You are a disciplined quantitative portfolio manager. Be concise."},
            {"role": "user", "content": build_tearsheet_prompt(result)},
        ],
    }
    req = urllib.request.Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer lm-studio"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        content = body["choices"][0]["message"]["content"].strip()
        if not content:
            return _offline_review(result, model, "empty completion")
        return TearsheetReviewMemo(source="lm_studio", model=str(body.get("model") or model), memo_markdown=content)
    except (urllib.error.URLError, TimeoutError, KeyError, IndexError, ValueError, OSError) as exc:
        return _offline_review(result, model, str(exc))
