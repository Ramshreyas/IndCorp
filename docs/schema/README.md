# Schema versioning

The extraction contract is versioned and **never mutated in place** once anything has
been measured against it (AGENTS.md rule 4). Any metric recorded anywhere must name the
schema version it was produced under.

| Version | File | Status |
|---|---|---|
| `0.0.0` | `v0/drhp.py` | **Draft, superseded.** Written before any real document was read. Its internal `SCHEMA_VERSION` string said `0.1.0` as a placeholder — ignore it; the directory is the truth. Kept unmodified as the record of what we assumed. |
| `0.1.0` | `v0.1/drhp.py` | **Current draft.** Reviewed page-by-page against JSW Cement RHP (774pp). See `v0/FINDINGS-jsw-cement.md`. Not yet v1 — still needs a financial-services issuer and an OFS-heavy issuer. |

## Rules

1. **Version = `SCHEMA_VERSION` constant in the file.** Directory name matches it.
2. **Patch** (`0.1.0` → `0.1.1`): additive, optional-only, no change to existing field
   semantics. Old labels remain valid.
3. **Minor** (`0.1.x` → `0.2.0`): a field is added, removed, or its semantics change.
   **Invalidates comparisons** — re-run every baseline.
4. **Major** (`0.x` → `1.0`): a change that breaks the constrained-decoding grammar or
   the JSON Pointer layout of `evidence`.
5. **`1.0.0` is frozen at first public release** of `munim-bench`. After that, new
   versions are additive only, and the benchmark pins its version explicitly.

## Evidence pointers are part of the contract

`evidence` is keyed by JSON Pointer into the payload. Renaming a field **silently
renames every pointer that cited it**, so old `evidence` records stop validating. Treat
a field rename as at least a minor bump and migrate pointer keys with it.
