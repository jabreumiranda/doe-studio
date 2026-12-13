"""About / scientific references: inventory matches code; DOIs only from verified allowlist.

Run with:  .venv\\Scripts\\python.exe tests\\test_about.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from doe import about as ab  # noqa: E402
from doe.i18n import set_lang  # noqa: E402
from doe.version import __version__  # noqa: E402

DOI = re.compile(r"10\.\d{4,9}/[-._;()/:A-Z0-9]+", re.I)


def test_methods_resolve_to_real_code():
    errors = ab.verify_methods()
    assert not errors, errors


def test_dois_are_only_verified_allowlist():
    """Every DOI in REFERENCES and About markdown must be in VERIFIED_DOIS (no invented IDs)."""
    for rid, ref in ab.REFERENCES.items():
        doi = ref.get("doi")
        if doi:
            assert doi in ab.VERIFIED_DOIS, (rid, doi)
            assert doi in ref["citation"], rid
        for match in DOI.findall(ref["citation"]):
            assert match in ab.VERIFIED_DOIS, (rid, match)
    for lang in ("pt", "en"):
        set_lang(lang)
        text = ab.about_markdown()
        for match in DOI.findall(text):
            assert match in ab.VERIFIED_DOIS, (lang, match)
        assert __version__ in text
        assert "statsmodels" in text.lower()
        assert "requirements-dev" in text or "reference tests" in text.lower() or "testes de referência" in text.lower()


def test_statsmodels_documented_as_test_dependency_not_runtime():
    set_lang("en")
    try:
        text = ab.about_markdown().lower()
        assert "not the application's fitting library" in text or ("not" in text and "fitting library" in text)
        req = (Path(__file__).resolve().parents[1] / "requirements.txt").read_text(encoding="utf-8").lower()
        assert "statsmodels" not in req
        assert ab.REFERENCES["statsmodels_docs"]["kind"] == "validation_tool"
    finally:
        set_lang("pt")


def test_citation_gaps_and_technical_review_are_explicit():
    gaps = ab.citation_gaps()
    # Still incomplete: augmentation literature, VIF threshold source, FDS naming, interpretation heuristics.
    for required in ("augment", "vif", "power_fds", "interpretation"):
        assert required in gaps, gaps
    # These now have verified journal citations (may still be technical_review).
    for resolved in ("pb", "bbd", "box_cox", "desirability", "lenth", "breusch_pagan", "scheffe_models"):
        assert resolved not in gaps, resolved
    set_lang("pt")
    text = ab.about_markdown()
    for g in gaps:
        assert g in text
    assert "SCIENTIFIC_AUDIT" in text or "scientific_audit" in text.lower()


def test_theory_vs_computational_kinds_separated():
    kinds = {ref["kind"] for ref in ab.REFERENCES.values()}
    assert "theory" in kinds and "computational" in kinds and "validation_tool" in kinds
    assert ab.REFERENCES["numpy_docs"]["kind"] == "computational"
    assert ab.REFERENCES["lenth_1989"]["kind"] == "theory"


def test_about_accessible_in_both_languages():
    for lang in ("pt", "en"):
        set_lang(lang)
        md = ab.about_markdown()
        assert len(md) > 500
        assert "Montgomery" in md or "montgomery" in md.lower()
        assert "Lenth" in md
        assert "10.1080/00401706.1989.10488595" in md


def test_scientific_audit_report_exists():
    path = Path(__file__).resolve().parents[1] / "docs" / "SCIENTIFIC_AUDIT.md"
    assert path.is_file()
    text = path.read_text(encoding="utf-8")
    assert "Montgomery" in text and "statsmodels" in text
    assert "technical review" in text.lower() or "revisão técnica" in text.lower()
    assert "doi.org/10.1080/00401706.1989.10488595" in text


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
    sys.exit(1 if failed else 0)
