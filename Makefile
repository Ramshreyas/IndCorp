.PHONY: setup lint fmt test snapshot probe clean check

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

clean:
	rm -rf .pytest_cache .ruff_cache **/__pycache__
