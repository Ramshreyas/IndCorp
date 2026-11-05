# munim demo — Space (DRAFT)

Target: **ZeroGPU** (D10) — free, H200-backed, quota-throttled, $0 idle cost.

## Planned UX

Paste or upload a DRHP section → get the validated JSON object with
`schema_version`, `evidence` spans rendered as highlights, `disclosure_gaps`, and the
`reconciliation` check results.

The interesting part of the demo is **not** the extraction. It is:

1. Click a value → jump to the highlighted quote in the source. (Provenance.)
2. The reconciliation panel: which cross-chapter checks pass, and which disagree.
3. Refusal: ask for a field the filing never discloses, and watch the model put it in
   `disclosure_gaps` rather than inventing a number.

## TODO before publish

- [ ] `app.py` with `@spaces.GPU`
- [ ] `requirements.txt`, pinned
- [ ] Load model from the Hub; respect ZeroGPU duration limits
- [ ] Constrained decoding so the demo *cannot* emit invalid JSON
- [ ] Sample documents bundled (small, licence-checked excerpts)
- [ ] Rate-limit messaging that is honest about quotas
