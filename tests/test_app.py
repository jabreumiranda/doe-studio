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
from doe.i18n import set_lang  # noqa: E402
from doe.mixture import MIXTURE_DESIGNS  # noqa: E402
from doe import session_persist as sp  # noqa: E402


def _prefs_portuguese() -> None:
    """Keep interface tests off the machine's saved language and recovery draft."""
    sp.save_prefs({"lang": "pt"})
    sp.clear_recovery()


_prefs_portuguese()


# Language the current widget tree was built in. AppTest formats option labels
# on this thread; the script's set_lang() does not always stick here.
_built_lang: dict[int, str] = {}


def _run(at: AppTest) -> AppTest:
    # Skip the startup language dialog and any recovery prompt left by an
    # earlier test, so AppTest can drive the rest of the UI.
    at.session_state["lang_welcome_done"] = True
    at.session_state["recovery_prompt_done"] = True
    if "lang" not in at.session_state:
        _prefs_portuguese()
    built = _built_lang.get(id(at))
    if built in ("pt", "en"):
        set_lang(built)
    at.run(timeout=180)
    assert not at.exception, [e.message for e in at.exception]
    lang = at.session_state.get("lang")
    if lang in ("pt", "en"):
        _built_lang[id(at)] = lang
        set_lang(lang)
    return at


def _box(at, label):
    return next(s for s in at.selectbox if s.label == label)


def test_every_process_design_previews():
    at = _run(AppTest.from_file(APP, default_timeout=180))
    for kind in DESIGN_TYPES:
        _box(at, "Planejamento").set_value(kind)
        _run(at)
        assert not at.error, (kind, [e.value for e in at.error])
        assert any("corridas" in m.value for m in at.info), kind
    at.text_area[0].set_value("Temperatura + 2*Tempo <= 120")
    _run(at)
    assert not at.error, [e.value for e in at.error]
    _box(at, "Planejamento").set_value("full2")
    _run(at)
    _box(at, "Blocos").set_value(2)
    _run(at)
    assert any("confundidos com blocos" in w.value for w in at.warning)


def _number(at, label):
    return next(n for n in at.number_input if n.label == label)


def _example_button(at, index: int = 0):
    """Click one of the three built-in example buttons (by Portuguese or English label)."""
    labels = (
        ("Exemplo: processo", "Example: process"),
        ("Exemplo: mistura (elongação", "Example: mixture (yarn"),
        ("Exemplo: mistura + processo", "Example: mixture + process"),
    )
    pt, en = labels[index]
    btn = next(b for b in at.sidebar.button if (b.label or "").startswith(pt) or (b.label or "").startswith(en))
    btn.click()


def test_blocked_d_optimal_preview():
    at = _run(AppTest.from_file(APP, default_timeout=180))
    _box(at, "Planejamento").set_value("dopt")
    _run(at)
    _number(at, "Blocos").set_value(3)
    _run(at)
    assert not at.error, [e.value for e in at.error]
    assert any("3 blocos" in w.value for w in at.warning)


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
            _box(at, "Planejamento de mistura").set_value(kind)
            _run(at)
            assert not at.error, (kind, with_process, [e.value for e in at.error])
            assert any("corridas" in m.value for m in at.info), kind
            if with_process:
                assert any("processo" in m.value or "Modelo" in m.value or "D-ótimo" in m.value for m in at.info)
        if with_process:
            _number(at, "Blocos").set_value(2)
            _run(at)
            assert not at.error, [e.value for e in at.error]
            assert any("2 blocos" in w.value for w in at.warning)


def _analyse_and_optimize(at: AppTest):
    resp = _box(at, "Resposta")
    for r in resp.options:
        resp.set_value(r)
        _run(at)
        assert at.metric, "metrics should be shown"
    next(c for c in at.checkbox if "automaticamente" in c.label).check()
    _run(at)
    next(b for b in at.button if b.label == "Otimizar").click()
    _run(at)
    assert any("Soluções" in s.value for s in at.subheader)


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
        _box(at, "Método de aumento").set_value(method)
        _run(at)
        next(b for b in at.button if b.label == "Gerar novas corridas").click()
        _run(at)
        if method == "foldover":  # Box-Behnken has no factorial (+-1) runs to mirror
            assert any("fatoriais" in e.value for e in at.error)
            continue
        assert not at.error, (method, [e.value for e in at.error])
        assert any("novas corridas" in m.value for m in at.markdown), method
    next(b for b in at.button if b.label == "Adicionar ao planejamento").click()
    _run(at)
    data = at.session_state["data"]
    assert len(data) > n0 and at.session_state["block_col"] == "Bloco"
    assert set(data["Bloco"]) == {1, 2}


def test_english_interface():
    from doe.i18n import set_lang
    set_lang("en")  # AppTest calls the widgets' format_func from this thread
    try:
        _english_examples()
    finally:
        set_lang("pt")
        _prefs_portuguese()


def _english_examples():
    for example in range(3):
        at = AppTest.from_file(APP, default_timeout=180)
        at.session_state["lang"] = "en"
        _run(at)
        assert any(s.label == "Design" for s in at.selectbox)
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


def test_language_switch_keeps_data():
    at = _run(AppTest.from_file(APP, default_timeout=180))
    _example_button(at, 0)
    _run(at)
    n = len(at.session_state["data"])
    from doe.i18n import set_lang
    _box(at, "🌐 Idioma / Language").set_value("en")
    try:
        _run(at)
        set_lang("en")
        assert len(at.session_state["data"]) == n
        assert any(s.label == "Response" for s in at.selectbox)
        _box(at, "Response").set_value(_box(at, "Response").options[-1])
        _run(at)
    finally:
        set_lang("pt")
        _prefs_portuguese()


def test_transformed_response_estimand_and_power_convention():
    at = _run(AppTest.from_file(APP, default_timeout=180))
    conv = next(r for r in at.radio if r.label == "Definição do efeito para o poder")
    assert conv.value == "range"
    conv.set_value("half")
    _run(at)
    _example_button(at, 0)
    _run(at)
    resp = _box(at, "Resposta")
    for r in resp.options:
        resp.set_value(r)
        _run(at)
    _box(at, "Transformação da resposta").set_value("ln(y)")
    _run(at)
    assert any("mediana condicional" in c.value for c in at.caption)
    est = next(r for r in at.radio if r.label.startswith("Respostas transformadas"))
    est.set_value("smearing")
    _run(at)
    next(b for b in at.button if b.label == "Otimizar").click()
    _run(at)
    assert any("Soluções" in s.value for s in at.subheader)
    assert any(c.value.startswith("Busca: semente 0") for c in at.caption)
    assert at.session_state["opt_result"][5].parameters["estimand"] == "smearing"


def test_chart_override_persists():
    at = _run(AppTest.from_file(APP, default_timeout=180))
    _example_button(at, 0)
    _run(at)
    resp = _box(at, "Resposta").value
    at.session_state["chart_ov"] = {f"pareto_{resp}": {"title": "Meu Pareto", "ax:xaxis": "Efeito"}}
    _run(at)
    titles = [c.proto.spec for c in at.get("plotly_chart")]
    assert any("Meu Pareto" in s and "Efeito" in s for s in titles)


def test_about_tab_and_project_sidebar():
    at = _run(AppTest.from_file(APP, default_timeout=180))
    assert any(t.label and "Sobre" in t.label for t in at.tabs)
    # About markdown is rendered; look for version or Montgomery in markdown bodies.
    bodies = " ".join(getattr(m, "value", "") or "" for m in at.markdown)
    assert "DoE Studio" in bodies
    # Project panel controls in the sidebar
    assert any("Projeto" in (h.value or "") for h in at.sidebar.header)
    assert any(b.label in ("Novo", "New") for b in at.sidebar.button)
    assert any("doestudio" in (u.label or "").lower() or "Abrir projeto" in (u.label or "")
               for u in at.sidebar.get("file_uploader"))


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
