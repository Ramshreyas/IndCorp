# Artificial Analysis snapshot — 2026-11-28 (for D32 panel selection)

Captured by reading the public leaderboard at `https://artificialanalysis.ai/leaderboards/models`
via the web fetch tool. **No API key required** — see §3, which supersedes the "blocked on
`ARTIFICIAL_ANALYSIS_API_KEY`" note in `status.md` and D32.

AA updates continuously. This snapshot is dated and must be re-taken before the panel is
fixed; D32 binds the *snapshot*, not this file's numbers.

## 1. Top of the intelligence index (as published 2026-11-28)

| # | model | intelligence | price $/1M | context |
|---|---|---|---|---|
| 1 | Claude Fable 5.2 (max) | 65 | 26.54 | 1M |
| 2 | Claude Fable 5.2 (xhigh) | 65 | — | 1M |
| 3 | GPT-6.2 Astra (max) | 62 | 4.00 | 1M |
| 4 | Claude Fable 5.2 (high) | 62 | — | 1M |
| 5 | Gemini 4 Neon | 62 | 6.44 | 1M |
| 6 | Gemini 4 Carbon | 60 | 7.76 | 1M |
| 7 | Claude Opus 5.5 | 59 | 10.04 | 1M |
| 8 | GPT-6.2 Sol | 57 | 1.01 | 1M |
| 9 | Claude Sonnet 5.5 | 55 | 10.02 | 1M |
| 10 | Gemini 4 Hydrogen | 54 | 3.16 | 1M |
| 11 | GPT-6.1 Terra | 51 | 0.96 | 1M |
| 12 | Gemini 4 Argon | 51 | 7.06 | 1M |
| 13 | Muse Wonder Full (Meta) | 50 | — | 1M |
| 14 | Kimi K3.1 Pro | 47 | 3.68 | 1M |
| 15 | Qwen4 Max (Alibaba) | 43 | 3.27 | 984k |

Quoted for context, **not for the panel** (D31 binding 1 excludes it): `DeepSeek V4.1 Flash
1017` scores **32**, and `DeepSeek V4 Pro` scores **23**. The assistant writing this schema
sits mid-table, which is the concrete reason the draftsman must not judge its own work.

The two trailing numeric columns on the leaderboard (output speed and time-to-first-token)
were not reliably labelled in the scrape and are **not recorded here** rather than guessed.

## 2. The finding that matters for the panel

**AA's catalogue runs ahead of the OpenRouter catalogue.** AA lists `Claude Fable 5.2`,
`GPT-6.2 Astra`, `Gemini 4 Neon/Carbon/Hydrogen`; OpenRouter (queried the same day) exposes
`claude-opus-5.5`, `gpt-5.5`, `gemini-3.1-pro-preview` — none of AA's top six.

So D32's "select the strongest models" is not a single lookup: it must intersect
*AA's ranking* with *what the serving provider actually exposes*. Two consequences:

1. **Panel selection is a two-source join**, and the join must be recorded — a model chosen
   at rank #8 because ranks #1–#7 are unavailable is a different panel than one chosen at
   rank #1, and the release claim depends on which it was.
2. **The provider choice constrains achievable panel strength.** HF Inference Providers
   (step 2 of the plan) serves open-weight models only, so the best available there is
   roughly the Kimi K3.1 Pro / Qwen4 Max tier, not the Fable/GPT-6.2 tier. That is a real
   cost of the open-weight route and should be stated in the disclosure, not glossed.

## 3. What this changes

* **The API-key blocker is not a blocker.** D32 can be satisfied from the public leaderboard
  via the web tool. `ARTIFICIAL_ANALYSIS_API_KEY` is now *optional* — useful for a
  scriptable, repeatable snapshot, unnecessary for the decision itself.
* **Still required before the panel is fixed:** a fresh snapshot, the availability join
  against the chosen provider, and all of it committed into the next pre-registration
  *before* any verdict (D32 binding 1).
* **Sarvam 105B** (India-focused, score unavailable in this scrape) is worth checking
  explicitly when the fresh snapshot is taken, given the corpus is Indian filings. Not
  evidence of anything yet — a candidate to evaluate, and an easy claim to overstate.
