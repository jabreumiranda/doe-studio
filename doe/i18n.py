"""English display labels.

Stored data keys (column names, ANOVA sources, point types) keep their original spelling.
`tr` and `tr_df` translate those keys to English for the interface and for exports.
The interface language is English only.
"""
from __future__ import annotations

import re

import pandas as pd


def set_lang(lang: str | None = None) -> None:
    """Accepted for compatibility. The interface does not switch language."""
    return None


def get_lang() -> str:
    return "en"


_EN: dict[str, str] = {
    # design table
    "Ordem Padrão": "Std Order", "Ordem Execução": "Run Order", "Tipo de Ponto": "Point Type", "Bloco": "Block",
    "Bloco (aumento)": "Block (augment)",
    "Fatorial": "Factorial", "Central": "Center", "Axial": "Axial", "Aresta": "Edge", "Vértice": "Vertex",
    "Centroide global": "Overall centroid", "Centroide": "Centroid", "Interior": "Interior", "Modelo": "Model",
    "Falta de ajuste": "Lack of fit", "Réplica": "Replicate", "Fold-over": "Fold-over",
    "Aumento D-ótimo": "D-optimal augment",
    # ANOVA
    "Fonte": "Source", "SQ": "Sum of Squares", "GL": "df", "QM": "Mean Square", "F": "F-value",
    "p-valor": "p-value", "Significativo?": "Significant?", "Sim": "Yes", "Não": "No", "Blocos": "Blocks",
    "Mistura linear": "Linear mixture", "Resíduo": "Residual", "  Falta de ajuste": "  Lack of fit",
    "  Erro puro": "  Pure error", "Total (corrigido)": "Cor. total",
    # coefficients, residuals, predictions
    "Termo": "Term", "Coeficiente": "Coefficient", "Erro padrão": "Std. error", "t": "t-value",
    "Intercepto": "Intercept", "Previsto": "Predicted", "Observado": "Actual",
    "Resíduo studentizado": "Studentized residual", "Alavancagem": "Leverage", "Distância de Cook": "Cook's distance",
    # fit statistics
    "Estatística": "Statistic", "Valor": "Value", "R² ajustado": "Adjusted R²", "R² predito": "Predicted R²",
    "Precisão adequada": "Adeq. precision", "Desvio padrão": "Std. dev.", "Média": "Mean", "CV %": "C.V. %",
    "Corridas usadas": "Runs used", "Coeficientes no modelo": "Model coefficients", "GL do resíduo": "Residual df",
    # optimization
    "Solução": "Solution", "Desejabilidade": "Desirability", "Viável?": "Feasible?",
    "Média (smearing)": "Mean (smearing)", "Média (normal)": "Mean (normal)", "Resposta": "Response", "Objetivo": "Goal",
    "Limite inferior": "Lower limit", "Limite superior": "Upper limit", "Alvo": "Target", "Peso": "Weight",
    "Importância": "Importance", "Maximizar": "Maximize", "Minimizar": "Minimize", "Dentro da faixa": "In range",
    "Nenhum": "None", "Componente": "Component", "Fator": "Factor", "Mínimo": "Minimum", "Máximo": "Maximum",
    # factor tables
    "Nome": "Name", "Unidade": "Unit", "Tipo": "Type", "Mínimo (-1)": "Low (-1)", "Máximo (+1)": "High (+1)",
    "Níveis (categóricos)": "Levels (categorical)", "Numérico": "Numeric", "Categórico": "Categorical",
    "Mistura": "Mixture",
    # workbook / report
    "Equação": "Equation", "Estatísticas": "Statistics", "Coeficientes": "Coefficients", "Equações": "Equations",
    "Resíduos": "Residuals", "Otimização": "Optimization", "Planejamento": "Design", "Fatores": "Factors",
    "Respostas": "Responses", "Projeto": "Project", "Tipo de experimento": "Experiment type",
    "Total da mistura": "Mixture total", "Coluna de bloco": "Block column", "Mistura + processo": "Mixture + process",
    "Processo": "Process", "Corridas": "Runs", "Nota": "Note", "Confundimento": "Alias",
    # transforms
    "Nenhuma": "None", "raiz(y)": "sqrt(y)",
    # robustness criteria table; the stored column key stays Ativo
    "Ativo": "Active",
}

_PATTERNS = [
    (re.compile(r"^(IC|IP) (\d+%) (inf|sup)$"),
     lambda m: f"{m[2]} {'CI' if m[1] == 'IC' else 'PI'} {'low' if m[3] == 'inf' else 'high'}"),
    (re.compile(r"^Bloco (.+)$"), lambda m: f"Block {m[1]}"),
]


def register(mapping: dict[str, str]) -> None:
    """Adds Portuguese -> English translations of labels defined in other modules."""
    _EN.update(mapping)


def tr(label):
    """Translate a stored label to the English text shown to the user."""
    if not isinstance(label, str):
        return label
    if label in _EN:
        return _EN[label]
    for pat, rep in _PATTERNS:
        m = pat.match(label)
        if m:
            return rep(m)
    return label


_VALUE_COLS = ("Fonte", "Significativo?", "Tipo de Ponto", "Estatística", "Termo", "Item", "Objetivo", "Tipo",
               "Transformação")


def _is_text(s: pd.Series) -> bool:
    return not (pd.api.types.is_numeric_dtype(s) or pd.api.types.is_bool_dtype(s))


def tr_df(df: pd.DataFrame) -> pd.DataFrame:
    """Copy of df with English column names and English values in the label columns."""
    out = df.copy()
    for c in _VALUE_COLS:
        if c in out.columns and _is_text(out[c]):
            out[c] = out[c].map(tr)
    return out.rename(columns={c: tr(c) for c in out.columns})


def from_label(label):
    """English label -> internal (Portuguese) key; unknown labels are returned unchanged."""
    if not isinstance(label, str):
        return label
    rev = {v: k for k, v in _EN.items()}
    if label in rev:
        return rev[label]
    m = re.match(r"^Block (.+)$", label)
    return f"Bloco {m[1]}" if m else label


def to_internal(df: pd.DataFrame, columns, value_cols=()) -> pd.DataFrame:
    """Undo tr_df for imported spreadsheets: English headers that map to one of `columns` (internal keys) are
    renamed back, and the labels in `value_cols` are converted too. Other columns (factor names) are untouched."""
    out = df.rename(columns={c: from_label(str(c)) for c in df.columns if from_label(str(c)) in columns})
    for c in value_cols:
        if c in out.columns and _is_text(out[c]):
            out[c] = out[c].map(from_label)
    return out
