# Schema v0.3 — findings and decisions

Change record for `docs/schema/v0.3/drhp.py`. This resolves the v0.2 open item:
`Offer` had no field for a stated fresh-issue / OFS share *count*.

## The change

`Offer` gains three optional fields (`int | None`), all sibling to the existing crore
amounts:

| Field | Evidence |
|---|---|
| `fresh_issue_shares` | D2 p111: "a Fresh Issue of up to **10,453,575** Equity Shares, aggregating up to ₹ [●] million" |
| `offer_for_sale_shares` | D2 p111: "an Offer for Sale of up to **5,638,620** Equity Shares"; D3 p1: "Up to **7,786,120** Equity Shares" |
| `total_issue_shares` | D2 cover: "Up to **16,092,195** Equity Shares" (= 10,453,575 + 5,638,620) |

## Why this is a minor bump, not a patch

The versioning rules allow an additive-optional change as a patch, but `docs/roadmap.md`
`§4 O3` and both prior findings notes labelled this "v0.3 candidate", and adding fields
*changes the extraction grammar and the JSON-Schema the constrained decoder is built
from*. Old labels for other fields remain valid, but any metric recorded against v0.2
is not comparable to v0.3 — so per rule 3 (a field is added → minor), this is `0.3.0`.

## Why the fields are `int | None`, not a `Value` wrapper

A `[●]` count is represented as `None` plus an entry in the `placeholders` channel,
exactly like every other leaf (W9). D1 leaves all three counts `[●]`; D2/D3 state them
as real numbers. The distinction lives in the channels, not in a per-field type.

## Deliberately deferred

A share-count reconciliation check — `total_issue_shares == fresh_issue_shares +
offer_for_sale_shares`, computable on D2 (16,092,195 = 10,453,575 + 5,638,620) — would
mirror the money check `ISSUE_SIZE_FRESH_PLUS_OFS`, and would actually be *computable*
on D2 where the money check is not (D2's amounts are `[●]`). It is not added here
because `ReconciliationCheck` only carries `value_a_crore` / `value_b_crore`. Adding a
share-count check means generalising that model beyond money — do it when pass-2
reconciliation is built (P3 gold-set work), not as schema-only scaffolding.

## Still not converged

n=3 remains too few to promote to v1. The bar is unchanged: **a new, unread,
stratified document must force zero schema changes.**
