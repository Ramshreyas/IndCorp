"""Probe the OpenRouter in-flight budget with the CURRENT key.

Read-only test: does a request at the real calibration size (25k chars section,
max_tokens=5000) get a 200 or a 402 `in_flight_budget_exhausted`?

Cost is tiny: max_tokens only sets the *hold*, not the charge. The prompt asks for the
single word OK, so actual output is a handful of tokens.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import httpx
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
KEY = dotenv_values(ROOT / ".env")["OPENROUTER_API_KEY"]

ENDPOINT = "https://openrouter.ai/api/v1/chat/completions"

# Rough public prices ($ per 1M tokens) to estimate the hold. Used only for reporting.
PRICES = {
    "anthropic/claude-opus-5.5": (4.0, 20.0),
    "openai/gpt-5.5": (3.0, 15.0),
    "google/gemini-3.1-pro-preview": (2.0, 12.0),
    "x-ai/grok-4.6": (3.0, 15.0),
    "qwen/qwen3.7-max": (1.2, 6.0),
}

FILLER = (
    "Our Company filed a suit before the Bombay High Court in July 2015 to recover an "
    "amount of AED 5.97 million, together with interest at the rate of 18% per annum. "
)


def make_prompt(chars: int) -> str:
    body = (FILLER * ((chars // len(FILLER)) + 1))[:chars]
    return f"{body}\n\nReply with the single word OK and nothing else."


def probe(model: str, prompt_chars: int, max_tokens: int) -> dict:
    prompt = make_prompt(prompt_chars)
    approx_in = len(prompt) // 4
    in_p, out_p = PRICES.get(model, (0, 0))
    hold = approx_in / 1e6 * in_p + max_tokens / 1e6 * out_p
    payload = {
        "model": model,
        "max_tokens": max_tokens,
        "messages": [{"role": "user", "content": prompt}],
    }
    try:
        r = httpx.post(
            ENDPOINT,
            headers={"Authorization": f"Bearer {KEY}", "Content-Type": "application/json"},
            json=payload,
            timeout=180,
        )
    except Exception as e:  # noqa: BLE001
        return {"model": model, "in": approx_in, "max": max_tokens,
                "hold": hold, "status": "EXC", "detail": str(e)[:120]}

    out = {"model": model, "in": approx_in, "max": max_tokens, "hold": hold,
           "status": r.status_code}
    if r.status_code == 200:
        d = r.json()
        u = d.get("usage") or {}
        out["cost"] = u.get("cost")
        out["content"] = (d["choices"][0]["message"].get("content") or "")[:40]
        out["actual_in"] = u.get("prompt_tokens")
        out["actual_out"] = u.get("completion_tokens")
    else:
        try:
            meta = r.json().get("error", {})
            out["reason"] = meta.get("metadata", {}).get("reason")
            out["limit_source"] = meta.get("metadata", {}).get("limit_source")
            out["retry_after"] = r.headers.get("Retry-After")
            out["msg"] = (meta.get("message") or "")[:110]
        except Exception:  # noqa: BLE001
            out["msg"] = r.text[:110]
    return out


def main() -> int:
    results = []

    # 1. Sanity: tiny prompt, tiny output — must pass on any account.
    results.append(probe("google/gemini-3.1-pro-preview", 2_000, 200))

    # 2. The real calibration size on the cheapest-ish panel model.
    results.append(probe("google/gemini-3.1-pro-preview", 25_000, 5_000))

    # 3. The same at the most expensive panel model (the historical failure).
    results.append(probe("anthropic/claude-opus-5.5", 25_000, 5_000))

    # 4. The exact shape recorded as 402 in the script notes (30k tok / 8192 max).
    results.append(probe("anthropic/claude-opus-5.5", 120_000, 8_192))

    print(f"\n{'model':32s} {'in_tok':>7s} {'max':>6s} {'hold$':>7s} {'status':>6s}  detail")
    print("-" * 100)
    for r in results:
        detail = ""
        if r["status"] == 200:
            detail = (f"cost=${r.get('cost')} actual_in={r.get('actual_in')} "
                      f"actual_out={r.get('actual_out')} content={r.get('content')!r}")
        else:
            detail = (f"reason={r.get('reason')} src={r.get('limit_source')} "
                      f"retry={r.get('retry_after')} :: {r.get('msg')}")
        print(f"{r['model']:32s} {r['in']:7d} {r['max']:6d} "
              f"${r['hold']:6.3f} {str(r['status']):>6s}  {detail}")

    out = ROOT / "runs" / "2026-11-29-provider-probe"
    out.mkdir(parents=True, exist_ok=True)
    (out / "probe.json").write_text(json.dumps(results, indent=2))
    print(f"\nwrote {out / 'probe.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
