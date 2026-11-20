.PHONY: setup lint fmt test snapshot probe crosscheck crosscheck-dry models clean check

setup:
	uv sync --extra dev
	uv run pre-commit install || true

lint:
	uv run ruff check .
	uv run ruff format --check .

fmt:
	uv run ruff format .

test:
	uv run pytest -q

# Verify the corpus archive against the manifest. Fails on any hash mismatch.
check:
	uv run python scripts/02_verify.py

# P1: crawl sources and write the manifest. Polite by default.
snapshot:
	uv run python scripts/01_snapshot.py run --out data/manifest.jsonl

# Reproducible structural facts for one document (findings notes quote these).
probe:
	@test -n "$(DOC)" || (echo "usage: make probe DOC=data/samples/<file>.pdf"; exit 1)
	uv run python scripts/03_probe.py $(DOC)

# Cross-check the claims ledger with independent HF Inference Provider models (D25).
crosscheck:
	uv run python scripts/04_crosscheck.py docs/schema/claims.jsonl

# Print the prompts only — no API calls, no token needed.
crosscheck-dry:
	uv run python scripts/04_crosscheck.py docs/schema/claims.jsonl --dry-run

# Enumerate what HF Inference Providers serves, so model choice is data-driven (D24).
models:
	uv run python scripts/04_crosscheck.py --list-models

clean:
	rm -rf .pytest_cache .ruff_cache **/__pycache__
