# Schema v0.2 — findings and decisions

This is the change record for `docs/schema/v0.2/drhp.py`. It implements the six
mechanical corrections listed at the end of `v0.1/FINDINGS-batch2.md` (C1–C5, N1, N4).
Every change is a *removal of invented structure* or a *widening to match what a real
document did* — no new taxonomy was introduced.

## The six changes

| # | Change | Source | What it fixes |
|---|---|---|---|
| 1 | `RiskCategory` enum deleted; `RiskFactor.group_heading: str \| None` records the verbatim heading | C1 | Three issuers, three risk structures; a required enum forces invention |
| 2 | `ISSUE_SIZE_FRESH_PLUS_OFS`, `OFS_TOTAL_EQUALS_SUM_OF_SELLING_SHAREHOLDERS`, `GCP_WITHIN_REGULATORY_CAP` demoted `ALWAYS → CONDITIONAL` | C4 | Their inputs are `[●]` on D2/D3, or GCP doesn't exist at all |
| 3 | `UseOfProceeds.proceeds_received: bool`; money sub-fields made `None`-able; `GapReason.NOT_APPLICABLE_TO_OFFER` added | C5 | A 100%-OFS document has no proceeds — `None`/`False`, not a fabricated ₹0 or a false gap |
| 4 | `SellingShareholder.shareholder_type` documents `promoter_group` | N4 | D3's sellers include "Promoter Group Selling Shareholder" |
| 5 | `BlankToken` enum (`bullet` · `small_bullet` · `dash` · `nil` · `not_applicable` · `zero`); `Placeholder.token` records the glyph | N1 | The blank inventory is `[●]`, `[•]`, `-`, `Nil`, `Not applicable`, `0.00` — not one codepoint |
| 6 | `ShareholdingLine.shares` note corrected to "pre-issue only" | C3 | D1's "amounts known, counts unknown" reverses in D2/D3 |

## Decisions taken during the edit (explicit, not silent)

1. **`OFS_EXCLUDED_FROM_NET_PROCEEDS` stays `ALWAYS`.** C4's "Net" sentence lists only
   four surviving `ALWAYS` checks, but it is written about the *numeric* checks. This
   one is **assertional** (W4): the prose statement "will not receive any proceeds
   [from the OFS]" is present in all three documents, including the pure-OFS D3
   (p21) — so the check is evaluable everywhere. Changing it to `CONDITIONAL` would be
   a change C4's own "Required for v0.2" list does not ask for. Locked by
   `test_only_genuinely_always_checks_survive` so the decision stays reviewable.
2. **`Offer` still has no field for a stated fresh-issue / OFS share *count*.** D2
   (p111: "up to 10,453,575 Equity Shares … ₹ [●] million") and D3 (p1) state counts
   with `[●]` amounts. This is a real representability gap that C3 surfaced, but it was
   *not* in the six required changes, so it is not added to a mechanical revision.
   **Flagged for v0.3 review.**
3. **The old `anyOf` assertion in `test_schema_is_emittable_for_grammar_generation`
   was removed.** It compared `str(schema)` against `'"anyOf"'` — a no-op, because
   `str(dict)` renders keys with single quotes, so the count was always 0 and the
   assertion always passed. Removing it does not weaken the contract; it was never
   testing anything. A real constrained-decoding grammar check belongs in the
   grammar-generation tooling, not a string-grep in a contract test.

## Not converged

n=3 is still too few to promote to v1. The convergence bar remains: **a new, unread,
stratified document must force zero schema changes.** v0.2 is the current *draft*, not
a release. The field set is expected to widen once more when a bank, a loss-making
startup, or a rights issue is read.

## Lint note (pre-existing, not fixed here)

`ruff check` (0.17.5) reports UP042 on every `str, Enum` class in the schema — this
fires identically on `v0.1/drhp.py`. Switching to `enum.StrEnum` changes `str(member)`
behaviour and is a deliberate migration, not a mechanical v0.2 edit. Flagged for a
separate decision; v0.2 keeps the `str, Enum` convention so the two files diff cleanly.
