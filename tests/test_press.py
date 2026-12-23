"""PRESS in fit_model must match explicit leave-one-out SSE on a synthetic plane."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from doe import analysis as an  # noqa: E402
from doe import designs as ds  # noqa: E402
from doe.model import candidate_terms  # noqa: E402


def test_press_matches_leave_one_out_simple():
    factors = [ds.Factor("A", 0, 10), ds.Factor("B", 0, 10)]
    df, _ = ds.build_design("fullgen", factors, ["Y"], levels=[3, 3])
    Xc = an.coded_data(df, factors)
    rng = np.random.default_rng(0)
    y = 5 + Xc[:, 0] - 0.5 * Xc[:, 1] + rng.normal(0, 0.2, len(Xc))
    terms = candidate_terms(factors, "linear")
    fit = an.fit_model(Xc, y, terms, factors, "Y")
    press = 0.0
    for i in range(len(y)):
        mask = np.ones(len(y), bool)
        mask[i] = False
        held_out = an.fit_model(Xc[mask], y[mask], terms, factors, "Y")
        pred = float(held_out.predict(Xc[i:i + 1])[0])
        press += (y[i] - pred) ** 2
    assert np.isfinite(fit.stats["PRESS"])
    assert abs(fit.stats["PRESS"] - press) / max(press, 1e-9) < 0.02


if __name__ == "__main__":
    failed = 0
    for name, fn in sorted((n, v) for n, v in globals().items() if n.startswith("test_") and callable(v)):
        try:
            fn()
            print("ok", name)
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"FAIL {name}: {type(exc).__name__}: {exc}")
    raise SystemExit(1 if failed else 0)
