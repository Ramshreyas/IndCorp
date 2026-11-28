"""Consistency tests for the R6 down-weighting policy.

The policy exists in two places on purpose:

* `indcorp.ingest.shingle.para_weight` — the scalar, tested contract (stdlib only).
* `scripts/14_boilerplate_minhash.py:para_weights` — a numpy vectorisation, needed to
  weight 3.6M paragraphs without a Python loop.

Duplicated logic drifts silently, so this test pins them together: every spread in a
realistic range must agree to float32 tolerance, including the exact-floor case.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from indcorp.ingest.shingle import para_weight  # noqa: E402

_SCRIPT = ROOT / "scripts" / "14_boilerplate_minhash.py"


def _load_script():
    spec = importlib.util.spec_from_file_location("boilerplate_minhash", _SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    # dataclasses resolve the defining module through sys.modules, so register first.
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def mod():
    return _load_script()


def test_vectorised_matches_scalar_across_range(mod):
    spreads = np.arange(1, 60, dtype=np.int64)
    for alpha in (0.0, 0.15, 0.3, 0.5, 0.9, 1.0):
        for min_docs in (2, 5, 10, 50):
            vec = mod.para_weights(spreads, alpha=alpha, min_docs=min_docs)
            for s, v in zip(spreads, vec, strict=True):
                assert v == pytest.approx(para_weight(int(s), alpha=alpha, min_docs=min_docs))


def test_vectorised_hits_exact_floor(mod):
    # the float32 cast in the script must not drift off the exact floor
    vec = mod.para_weights(np.array([10, 11, 500]), alpha=0.3, min_docs=10)
    assert np.allclose(vec.astype(np.float32), np.float32(0.3))


def test_vectorised_rejects_bad_parameters(mod):
    with pytest.raises(ValueError):
        mod.para_weights(np.array([1]), alpha=1.5, min_docs=10)
    with pytest.raises(ValueError):
        mod.para_weights(np.array([1]), alpha=0.3, min_docs=1)
