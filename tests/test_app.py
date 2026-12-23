"""Smoke test of the Streamlit interface (no browser needed).

Run with:  .venv\\Scripts\\python.exe tests\\test_app.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
APP = str(ROOT / "app.py")

from doe.designs import DESIGN_TYPES  # noqa: E402
from doe.mixture import MIXTURE_DESIGNS  # noqa: E402
from doe import session_persist as sp  # noqa: E402


def _clear_local_prefs() -> None:
    """Keep interface tests off a recovery draft left on this machine."""
    sp.clear_recovery()


_clear_local_prefs()


def _run(at: AppTest) -> AppTest:
    # Skip any recovery prompt left by an earlier test.
    at.session_state["recovery_prompt_done"] = True
    at.run(timeout=180)
    assert not at.exception, [e.message for e in at.exception]
    return at


def _box(at, label):
    return next(s for s in at.selectbox if s.label == label)


def test_every_process_design_previews():
    at = _run(AppTest.from_file(APP, default_timeout=180))
    for kind in DESIGN_TYPES:
        _box(at, "Design").set_value(kind)
        _run(at)
        assert not at.error, (kind, [e.value for e in at.error])
        assert any("runs" in m.value for m in at.info), kind
    at.text_area[0].set_value("Temperature + 2*Time <= 120")
    _run(at)
    assert not at.error, [e.value for e in at.error]
    _box(at, "Design").set_value("full2")
    _run(at)
    _box(at, "Blocks").set_value(2)
    _run(at)
    assert any("confounded with blocks" in w.value for w in at.warning)


def _number(at, label):
    return next(n for n in at.number_input if n.label == label)


def _example_button(at, index: int = 0):
    """Click one of the three built-in example buttons."""
    labels = (
        "Example: process",
        "Example: mixture (yarn",
        "Example: mixture + process",
    )
    en = labels[index]
    btn = next(b for b in at.sidebar.button if (b.label or "").startswith(en))
    btn.click()


def test_blocked_d_optimal_preview():
    at = _run(AppTest.from_file(APP, default_timeout=180))
    _box(at, "Design").set_value("dopt")
    _run(at)
    _number(at, "Blocks").set_value(3)
    _run(at)
    assert not at.error, [e.value for e in at.error]
    assert any("3 blocks" in w.value for w in at.warning)


def test_every_mixture_design_previews():
    for with_process in (False, True):
        at = AppTest.from_file(APP, default_timeout=180)
        if with_process:
            at.session_state["mixproc_df"] = pd.DataFrame({
                "Nome": ["Temperatura", "Aditivo"], "Unidade": ["°C", ""], "Tipo": ["Numérico", "Categórico"],
                "Mínimo (-1)": [80.0, np.nan], "Máximo (+1)": [120.0, np.nan], "Níveis (categóricos)": ["", "X; Y"]})
        _run(at)
        at.radio[0].set_value("Mistura")
        _run(at)
        for kind in MIXTURE_DESIGNS:
            _box(at, "Mixture design").set_value(kind)
            _run(at)
            assert not at.error, (kind, with_process, [e.value for e in at.error])
            assert any("runs" in m.value for m in at.info), kind
            if with_process:
                assert any("process" in m.value or "model" in m.value.lower() or "D-optimal" in m.value for m in at.info)
        if with_process:
            _number(at, "Blocks").set_value(2)
            _run(at)
            assert not at.error, [e.value for e in at.error]
            assert any("2 blocks" in w.value for w in at.warning)


def _analyse_and_optimize(at: AppTest):
    resp = _box(at, "Response")
    for r in resp.options:
        resp.set_value(r)
        _run(at)
        assert at.metric, "metrics should be shown"
    next(c for c in at.checkbox if "automatically" in c.label).check()
    _run(at)
    next(b for b in at.button if b.label == "Optimize").click()
    _run(at)
    assert any("Solutions" in s.value for s in at.subheader)


def test_process_example():
    at = _run(AppTest.from_file(APP, default_timeout=180))
    _example_button(at, 0)
    _run(at)
    _analyse_and_optimize(at)


def test_mixture_example():
    at = _run(AppTest.from_file(APP, default_timeout=180))
    _example_button(at, 1)
    _run(at)
    _analyse_and_optimize(at)


def test_combined_example():
    at = _run(AppTest.from_file(APP, default_timeout=180))
    _example_button(at, 2)
    _run(at)
    assert ds_is_combined(at)
    _analyse_and_optimize(at)


def ds_is_combined(at) -> bool:
    from doe.designs import is_combined
    return is_combined(at.session_state["factors"])


def test_augmentation_methods():
    at = _run(AppTest.from_file(APP, default_timeout=180))
    _example_button(at, 0)
    _run(at)
    n0 = len(at.session_state["data"])
    for method in ("axial", "foldover", "center", "replicate", "dopt"):
        _box(at, "Augmentation method").set_value(method)
        _run(at)
        next(b for b in at.button if b.label == "Generate new runs").click()
        _run(at)
        if method == "foldover":  # Box-Behnken has no factorial (+-1) runs to mirror
            assert any("factorial" in e.value for e in at.error)
            continue
        assert not at.error, (method, [e.value for e in at.error])
        assert any("new runs" in m.value for m in at.markdown), method
    next(b for b in at.button if b.label == "Add to the design").click()
    _run(at)
    data = at.session_state["data"]
    assert len(data) > n0 and at.session_state["block_col"] == "Bloco"
    assert set(data["Bloco"]) == {1, 2}


def test_english_interface():
    _english_examples()


def _english_examples():
    for example in range(3):
        at = AppTest.from_file(APP, default_timeout=180)
        _run(at)
        assert any(s.label == "Design" for s in at.selectbox)
        assert not any("Idioma" in (s.label or "") for s in at.selectbox)
        _example_button(at, example)
        _run(at)
        resp = _box(at, "Response")
        for r in resp.options:
            resp.set_value(r)
            _run(at)
            assert at.metric
        next(c for c in at.checkbox if "automatically" in c.label).check()
        _run(at)
        next(b for b in at.button if b.label == "Optimize").click()
        _run(at)
        assert any("Solutions" in s.value for s in at.subheader)
        assert not any("Modelo" == str(v) for df in at.dataframe for v in df.value.get("Source", []))


def test_no_language_selector_and_data_stays():
    at = _run(AppTest.from_file(APP, default_timeout=180))
    _example_button(at, 0)
    _run(at)
    n = len(at.session_state["data"])
    labels = [s.label or "" for s in at.selectbox]
    assert not any("Idioma" in label or label == "Language" for label in labels)
    assert any(s.label == "Response" for s in at.selectbox)
    _box(at, "Response").set_value(_box(at, "Response").options[-1])
    _run(at)
    assert len(at.session_state["data"]) == n


def test_transformed_response_estimand_and_power_convention():
    at = _run(AppTest.from_file(APP, default_timeout=180))
    conv = next(r for r in at.radio if r.label == "Effect definition for power")
    assert conv.value == "range"
    conv.set_value("half")
    _run(at)
    _example_button(at, 0)
    _run(at)
    resp = _box(at, "Response")
    for r in resp.options:
        resp.set_value(r)
        _run(at)
    _box(at, "Response transform").set_value("ln(y)")
    _run(at)
    assert any("conditional median" in c.value for c in at.caption)
    est = next(r for r in at.radio if r.label.startswith("Transformed responses"))
    est.set_value("smearing")
    _run(at)
    next(b for b in at.button if b.label == "Optimize").click()
    _run(at)
    assert any("Solutions" in s.value for s in at.subheader)
    assert any(c.value.startswith("Search: seed 0") for c in at.caption)
    assert at.session_state["opt_result"][5].parameters["estimand"] == "smearing"


def test_chart_override_persists():
    at = _run(AppTest.from_file(APP, default_timeout=180))
    _example_button(at, 0)
    _run(at)
    resp = _box(at, "Response").value
    at.session_state["chart_ov"] = {f"pareto_{resp}": {"title": "Meu Pareto", "ax:xaxis": "Efeito"}}
    _run(at)
    titles = [c.proto.spec for c in at.get("plotly_chart")]
    assert any("Meu Pareto" in s and "Efeito" in s for s in titles)


def test_about_tab_and_project_sidebar():
    at = _run(AppTest.from_file(APP, default_timeout=180))
    assert any(t.label and "About" in t.label for t in at.tabs)
    # About markdown is rendered; look for version or Montgomery in markdown bodies.
    bodies = " ".join(getattr(m, "value", "") or "" for m in at.markdown)
    assert "DoE Studio" in bodies
    # Project panel controls in the sidebar
    assert any("Project" in (h.value or "") for h in at.sidebar.header)
    assert any(b.label == "New" for b in at.sidebar.button)
    assert any("doestudio" in (u.label or "").lower() or "Open project" in (u.label or "")
               for u in at.sidebar.get("file_uploader"))


def test_process_example_matches_design_goals_and_domain():
    at = _run(AppTest.from_file(APP, default_timeout=180))
    _example_button(at, 0)
    _run(at)
    assert _box(at, "Design").value == "bbd"
    assert any("Box-Behnken" in (m.value or "") and "30" in (m.value or "") for m in at.info)
    assert len(at.session_state["data"]) == 30
    resp = _box(at, "Response")
    for r in resp.options:
        resp.set_value(r)
        _run(at)
    goals = at.session_state["_opt_goals_df"]
    by_name = {str(row["Resposta"]): str(row["Objetivo"]) for _, row in goals.iterrows()}
    assert by_name["Yield"] == "Maximizar"
    assert by_name["Impurity"] == "Minimizar"
    next(b for b in at.button if b.label == "Optimize").click()
    _run(at)
    assert any("Solutions" in s.value for s in at.subheader)
    captions = " ".join(c.value or "" for c in at.caption)
    assert "matches the coded domain" in captions
    assert "differ from this solution" not in captions
    goals = at.session_state["opt_result"][2]
    assert goals["Impurity"].kind == "min"


def test_robustness_active_column_is_english():
    from doe.i18n import tr
    assert tr("Ativo") == "Active"


if __name__ == "__main__":
    failed = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            try:
                fn()
                print("ok", name)
            except Exception as exc:  # noqa: BLE001
                failed += 1
                print(f"FAIL {name}: {type(exc).__name__}: {exc}")
    raise SystemExit(1 if failed else 0)
