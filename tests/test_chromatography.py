"""Resolution and theoretical-plate helpers, with synthetic peak measurements."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from doe.chromatography import resolution_half_height, theoretical_plates_half_height  # noqa: E402


def test_resolution_independent_of_elution_order():
    tr1, w1 = 4.0, 0.20
    tr2, w2 = 5.5, 0.25
    forward = resolution_half_height(tr1, w1, tr2, w2)
    swapped = resolution_half_height(tr2, w2, tr1, w1)
    assert forward is not None and swapped is not None
    assert np.isclose(forward, swapped)
    expected = 1.18 * abs(tr2 - tr1) / (w1 + w2)
    assert np.isclose(forward, expected)
    wrong_width = resolution_half_height(tr1, w1, tr2, 0.80)
    assert not np.isclose(forward, wrong_width)


def test_theoretical_plates_half_height():
    n = theoretical_plates_half_height(8.0, 0.40)
    assert n is not None and np.isclose(n, 5.54 * (8.0 / 0.40) ** 2)
    assert theoretical_plates_half_height(1.0, 0.0) is None
    assert theoretical_plates_half_height(None, 0.05) is None


if __name__ == "__main__":
    for name, fn in sorted((n, v) for n, v in globals().items() if n.startswith("test_") and callable(v)):
        fn()
        print("ok", name)
