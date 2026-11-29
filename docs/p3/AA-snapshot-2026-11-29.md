# Artificial Analysis snapshot — 2026-11-29 (D32 panel selection, run 2)

Captured by reading the public leaderboard (`https://artificialanalysis.ai/leaderboards/models`)
via the web tool, then joining it against the live OpenRouter catalogue
(`GET https://openrouter.ai/api/v1/models`). **No API key required** for the AA side.

This supersedes `AA-snapshot-2026-11-28.md` for panel selection. D32 binds the *snapshot*, so
the panel named in Amendment 2 is fixed by this file and cannot be re-chosen after any v0.4.0
verdict is seen.

Labels: `OBSERVED` = read from a source, quoted; `DERIVED` = computed from observations;
`JUDGEMENT` = a selection decision.

## 1. AA Intelligence Index, top of the board (2026-11-29) — OBSERVED

| # | model | family | AA index |
|---|---|---|---|
| 1 | Claude Fable 5.2 | Anthropic | 64.8 |
| 2 | GPT-6.2 Astra | OpenAI | 62.2 |
| 3 | Gemini 4 Neon | Google | 61.5 |
| 4 | Gemini 4 Carbon | Google | 60.1 |
| 5 | Claude Opus 5.5 | Anthropic | 59.1 |
| 6 | GPT-6.2 Sol | OpenAI | 57.3 |
| 7 | GPT-6 Astra | OpenAI | 56.9 |
| 8 | Claude Sonnet 5.5 | Anthropic | 54.7 |
| 9 | GPT-6.1 Sol | OpenAI | 54.7 |
| 10 | Gemini 4 Hydrogen | Google | 54.1 |
| 11 | GPT-6.1 Terra | OpenAI | 51.4 |
| 12 | Gemini 4 Argon | Google | 50.5 |
| 14 | Kimi K3.1 Pro | Moonshot | 46.6 |
| 17 | Muse Wonder | Meta | 43.7 |
| 18 | Qwen4 Max | Alibaba | 42.8 |
| 22 | Grok 4.7 | xAI | 35.4 |
| 25 | **DeepSeek V4.1 Flash 1017** | **DeepSeek** | **32.4** |
| 27 | GLM 5.3 | Z.ai | 31.6 |
| 28 | Grok 4.6 | xAI | 31.0 |

**Quoted for context, excluded from the panel by D31 binding 1 (OBSERVED):** the assistant
writing this schema is `deepseek-flash`; AA scores `DeepSeek V4.1 Flash 1017` at **32.4**,
rank 25 of 65. The draftsman is mid-table and does not sit on its own jury.

**Caveat on the numbers (JUDGEMENT).** AA publishes per-configuration scores (`Max`, `Xhigh`,
`High`); the leaderboard mixes them and some rows are labelled "Default Fallback". The values
above are the single best published row per model, scraped from a rendered page. They are
adequate for *ranking* families, which is all D32 uses them for, and must not be read as a
like-for-like effort-matched comparison. A mirror (`llmbenchmark.ai`) publishes the same board
and agreed with AA on the rows cross-checked; AA is cited as the primary source.

## 2. The join that changed: AA's catalogue has caught up — OBSERVED

The 2026-11-28 snapshot's central finding was that **none of AA's top six appeared on
OpenRouter**, making panel selection a two-source join where availability, not quality, set
the ceiling. **That is no longer true.** Queried 2026-11-29, OpenRouter (439 models) exposes:

| AA top-6 model | OpenRouter id | available |
|---|---|---|
| Claude Fable 5.2 | `anthropic/claude-fable-5.2` | **yes** |
| GPT-6.2 Astra | `openai/gpt-6.2-astra` | **yes** |
| Gemini 4 Neon | `google/gemini-4-neon` | **yes** |
| Gemini 4 Carbon | `google/gemini-4-carbon` | **yes** |
| Claude Opus 5.5 | `anthropic/claude-opus-5.5` | **yes** |
| GPT-6.2 Sol | `openai/gpt-6.2-sol` | **yes** |

Also available: `moonshotai/kimi-k3.1-pro` (#14), `meta/muse-wonder` (#17),
`qwen/qwen4-max` (#18), `x-ai/grok-4.7` (#22), `z-ai/glm-5.3` (#27).

**DERIVED.** The availability constraint that justified the weaker 2026-11-28 panel no longer
exists. Yesterday's panel (weakest member `x-ai/grok-4.6`, AA 31.0) cannot be defended as
"the strongest currently available" against today's snapshot.

## 3. Two panels, priced — DERIVED

Strongest model per family (D31 requires distinct families, excludes DeepSeek):

| family | strongest available | AA |
|---|---|---|
| Anthropic | `anthropic/claude-fable-5.2` | 64.8 |
| OpenAI | `openai/gpt-6.2-astra` | 62.2 |
| Google | `google/gemini-4-neon` | 61.5 |
| Moonshot | `moonshotai/kimi-k3.1-pro` | 46.6 |
| Meta | `meta/muse-wonder` | 43.7 |

| | panel A (run-1, pre-registered) | panel B (D32 re-selected) |
|---|---|---|
| members | opus-5.5 / gpt-5.5 / gemini-3.1-pro / grok-4.6 / qwen3.7-max | fable-5.2 / gpt-6.2-astra / gemini-4-neon / kimi-k3.1-pro / muse-wonder |
| weakest member (AA) | **31.0** | **43.7** |
| mean AA (approx) | ~38 | ~56 |
| est. 90-call cost | **~$4.69** | **~$7.81** |

**Smoke-tested at the real probe size** (24k chars, `max_tokens=5000`), 2026-11-29 — all five
members of panel B returned HTTP 200, `finish_reason=stop`, valid JSON, no in-flight-budget
402: `fable-5.2` $0.108, `gpt-6.2-astra` $0.062, `gemini-4-neon` $0.028, `kimi-k3.1-pro`
$0.024, `muse-wonder` $0.042.

## 4. What this obliges

1. **§2 of the 2026-11-28 pre-registration named panel A.** D32 binding 1 says the panel is
   fixed by a snapshot committed before any verdict. If the panel changes, it changes in a
   *new dated amendment*, not by silently editing §2 — which is what Amendment 2 does.
2. **The two panels are not interchangeable.** Panel A ran the void run 1; panel B has never
   judged this schema. Run 1's calibration numbers therefore do **not** transfer, and run 2
   is a fresh calibration, not a re-score.
3. **D32's open-weight-caps-strength limitation is moot for this gate.** The HF Inference
   Providers fallback (Qwen / Kimi / GLM / Llama) was proposed because OpenRouter was blocked
   and because open-weight was the only route left. Neither holds: OpenRouter is unblocked and
   serves the frontier tier. The disclosure in the release should say the quorum was
   frontier-class, not that it was capped.
