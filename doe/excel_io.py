"""Excel/CSV export and import of designs and data.

Exports use English sheet names and headers. Imports accept those English headers
and the original stored keys.
"""
from __future__ import annotations

import io

import numpy as np
import pandas as pd

from . import designs as ds
from .i18n import from_label, to_internal, tr, tr_df

META_COLS = ["Ordem Padrão", "Ordem Execução", "Tipo de Ponto", "Bloco"]
FACTOR_COLS = ["Nome", "Unidade", "Tipo", "Mínimo (-1)", "Máximo (+1)", "Níveis (categóricos)"]


def to_excel(sheets: dict[str, pd.DataFrame]) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        for name, df in sheets.items():
            tr_df(df).to_excel(w, sheet_name=tr(name)[:31], index=False)
    return buf.getvalue()


def workbook(df, factors, responses, info=None, block_col=None) -> bytes:
    mixture = ds.is_mixture(factors)
    kind = "Mistura + processo" if ds.is_combined(factors) else ("Mistura" if mixture else "Processo")
    project = {"Item": ["Tipo de experimento", "Total da mistura", "Coluna de bloco"],
               "Valor": [tr(kind), ds.mixture_total(factors) if mixture else "", tr(block_col) if block_col else ""]}
    sheets = {"Planejamento": df, "Fatores": ds.factors_to_frame(factors),
              "Respostas": pd.DataFrame({"Resposta": responses}), "Projeto": pd.DataFrame(project)}
    if info is not None:
        sheets["Info"] = pd.DataFrame({"Item": ["Planejamento", "Corridas"] + ["Nota"] * len(info.notes)
                                       + ["Confundimento"] * len(info.alias),
                                       "Valor": [info.name, info.n_runs] + info.notes + info.alias})
    return to_excel(sheets)


def to_number_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Converts text columns that hold numbers (also with decimal comma) to float."""
    out = df.copy()
    for c in out.columns:
        if not (pd.api.types.is_numeric_dtype(out[c]) or pd.api.types.is_bool_dtype(out[c])):
            conv = pd.to_numeric(out[c].astype(str).str.replace(",", ".", regex=False).str.strip(), errors="coerce")
            if conv.notna().sum() >= max(1, out[c].notna().sum() * 0.8):
                out[c] = conv
    return out


def factors_from_sheet(fdf: pd.DataFrame, project: dict) -> list[ds.Factor]:
    if "Tipo" in fdf and (fdf["Tipo"].astype(str) == "Mistura").any():
        mix = fdf[fdf["Tipo"].astype(str) == "Mistura"]
        try:
            total = float(project["Total da mistura"])
            assert np.isfinite(total)
        except (KeyError, TypeError, ValueError, AssertionError):
            total = float(mix["Máximo (+1)"].sum())
        return ds.frame_to_all_factors(fdf, total)
    return ds.frame_to_factors(fdf)


def read_upload(file):
    """Reads an Excel/CSV file (sheets and headers in Portuguese or English)."""
    factors, responses, block_col = [], [], None
    if file.name.lower().endswith((".xlsx", ".xls")):
        xl = pd.ExcelFile(file)
        sheets = {from_label(s): s for s in xl.sheet_names}
        df = xl.parse(sheets.get("Planejamento", xl.sheet_names[0]))
        project = {}
        if "Projeto" in sheets:
            p = to_internal(xl.parse(sheets["Projeto"]), ["Item", "Valor"], ["Item"])
            project = dict(zip(p["Item"].astype(str), p["Valor"]))
            blk = project.get("Coluna de bloco")
            block_col = from_label(blk) if isinstance(blk, str) and blk else None
        if "Fatores" in sheets:
            try:
                factors = factors_from_sheet(to_internal(xl.parse(sheets["Fatores"]), FACTOR_COLS, ["Tipo"]), project)
            except ValueError:
                factors = []
        if "Respostas" in sheets:
            r = to_internal(xl.parse(sheets["Respostas"]), ["Resposta"])
            responses = [str(v) for v in r["Resposta"].dropna()]
    else:
        df = pd.read_csv(file, sep=None, engine="python")
    df.columns = [str(c).strip() for c in df.columns]
    df = to_internal(df, META_COLS, ["Tipo de Ponto"])
    df = to_number_frame(df)
    for f in factors:
        if f.is_categorical and f.name in df:
            df[f.name] = df[f.name].map(ds.label_str)
    factors = [f for f in factors if f.name in df.columns]
    responses = [r for r in responses if r in df.columns]
    return df, factors, responses, block_col
