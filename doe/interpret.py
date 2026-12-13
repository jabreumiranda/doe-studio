"""Plain-language interpretation of a fitted model."""
from __future__ import annotations

import numpy as np
from scipy import stats

from .analysis import FitResult
from .designs import NUMERIC
from .i18n import T, tr
from .model import degree, is_linear_mixture_term, term_display


def _p(p: float) -> str:
    return "< 0.0001" if p < 1e-4 else f"{p:.4f}"


def interpret(fit: FitResult, bc: dict | None = None) -> list[tuple[str, str]]:
    """List of (level, message); level is 'success', 'info', 'warning' or 'error'."""
    out: list[tuple[str, str]] = []
    a = fit.alpha
    rows = fit.anova.set_index("Fonte")
    s = fit.stats

    if "Modelo" in rows.index and np.isfinite(rows.loc["Modelo", "p-valor"]):
        pm = rows.loc["Modelo", "p-valor"]
        F = rows.loc["Modelo", "F"]
        if pm < a:
            out.append(("success", T(
                f"**O modelo é significativo** (F = {F:.4g}, p = {_p(pm)}): há apenas {100 * pm:.2g}% de chance de "
                "um F tão grande ocorrer só por ruído. Os fatores realmente influenciam a resposta.",
                f"**The model is significant** (F = {F:.4g}, p = {_p(pm)}): there is only a {100 * pm:.2g}% chance "
                "that an F this large happens due to noise. The factors really affect the response.")))
        else:
            out.append(("error", T(
                f"**O modelo não é significativo** (p = {_p(pm)} ≥ α = {a:g}): com estes dados não dá para "
                "distinguir os efeitos do ruído. Verifique a faixa dos fatores, o erro de medição ou adicione corridas.",
                f"**The model is not significant** (p = {_p(pm)} ≥ α = {a:g}): with these data the effects cannot "
                "be told apart from noise. Check the factor ranges and measurement error, or add runs.")))
    elif fit.p_method == "Lenth":
        out.append(("info", T("Sem graus de liberdade para o erro: a significância foi estimada pelo método de Lenth.",
                              "No degrees of freedom for error: significance estimated with Lenth's method.")))

    sig, ns = [], []
    for t, pv in zip(fit.terms, fit.term_p):
        if is_linear_mixture_term(t, fit.factors) or not np.isfinite(pv):
            continue
        (sig if pv < a else ns).append((pv, term_display(t, fit.factors)))
    if sig:
        out.append(("info", T("**Termos significativos** (do mais para o menos importante): ",
                              "**Significant terms** (most to least important): ")
                    + ", ".join(f"{name} (p = {_p(pv)})" for pv, name in sorted(sig))))
    if ns:
        out.append(("info", T("Termos não significativos: ", "Non-significant terms: ")
                    + ", ".join(name for _, name in sorted(ns))
                    + T(". Podem ser removidos (marque a remoção automática), desde que não sejam necessários "
                        "para manter a hierarquia.",
                        ". They can be removed (tick automatic removal) unless needed to keep the hierarchy.")))

    if not fit.mixture:
        coefs = dict(zip([c.term for c in fit.columns], fit.beta[: fit.n_pred]))
        for t, pv in zip(fit.terms, fit.term_p):
            if degree(t) != 1 or not np.isfinite(pv) or pv >= a:
                continue
            i = int(np.argmax(t))
            f = fit.factors[i]
            if f.kind != NUMERIC or t not in coefs:
                continue
            b = coefs[t]
            quad = tuple(2 if m == i else 0 for m in range(fit.k))
            curv = T(" (o efeito é curvo: veja o termo quadrático)", " (the effect is curved: see the squared term)") \
                if quad in fit.terms else ""
            out.append(("info", T(
                f"Aumentar **{f.name}** de {f.low:g} para {f.high:g} {'aumenta' if b > 0 else 'diminui'} "
                f"{fit.response} em cerca de {abs(2 * b):.4g} (2 × coeficiente codificado){curv}.",
                f"Raising **{f.name}** from {f.low:g} to {f.high:g} {'increases' if b > 0 else 'decreases'} "
                f"{fit.response} by about {abs(2 * b):.4g} (2 × coded coefficient){curv}.")))

    lof_key = "  Falta de ajuste"
    if lof_key in rows.index:
        pl = rows.loc[lof_key, "p-valor"]
        if pl < a:
            out.append(("warning", T(
                f"**Falta de ajuste significativa** (p = {_p(pl)}): a diferença entre o modelo e as médias dos "
                "pontos é maior que o erro das réplicas. Tente um modelo de ordem maior, uma transformação ou "
                "verifique pontos atípicos.",
                f"**Significant lack of fit** (p = {_p(pl)}): the gap between the model and the point means is "
                "larger than the replicate error. Try a higher-order model, a transform, or check outliers.")))
        else:
            out.append(("success", T(
                f"**Falta de ajuste não significativa** (p = {_p(pl)}): o modelo descreve bem os dados (é o "
                "resultado desejado).",
                f"**Lack of fit not significant** (p = {_p(pl)}): the model fits the data well (this is what you "
                "want).")))
    elif fit.df_resid > 0:
        out.append(("info", T("Falta de ajuste não pôde ser testada (sem réplicas ou sem graus de liberdade "
                              "suficientes). Réplicas/pontos centrais permitem esse teste.",
                              "Lack of fit could not be tested (no replicates or not enough degrees of freedom). "
                              "Replicates/center points make this test possible.")))

    r2, r2a, r2p, adeq = s["R²"], s["R² ajustado"], s["R² predito"], s["Precisão adequada"]
    if np.isfinite(r2):
        msg = T(f"O modelo explica **{100 * r2:.1f}%** da variação da resposta (R²); ajustado ao número de "
                f"termos: {100 * r2a:.1f}%.",
                f"The model explains **{100 * r2:.1f}%** of the response variation (R²); adjusted for the number "
                f"of terms: {100 * r2a:.1f}%.") if np.isfinite(r2a) else ""
        if np.isfinite(r2p):
            gap = r2a - r2p
            msg += T(f" R² predito = {100 * r2p:.1f}%", f" Predicted R² = {100 * r2p:.1f}%") + (
                T(" (concorda com o ajustado: bom poder de previsão).",
                  " (agrees with the adjusted one: good predictive power).") if gap <= 0.2 else
                T(" (bem abaixo do ajustado: o modelo pode estar superajustado ou há outliers).",
                  " (well below the adjusted one: the model may be overfitted or there are outliers)."))
        if msg:
            out.append(("success" if np.isfinite(r2p) and r2a - r2p <= 0.2 and r2p > 0.5 else "info", msg))
    if np.isfinite(adeq):
        # Success only when strictly greater than 4 (same rule as analysis.py warnings).
        out.append(("success" if adeq > 4 else "warning", T(
            f"Precisão adequada = {adeq:.2f} " + ("(> 4: sinal suficiente; o modelo pode ser usado para navegar "
                                                   "no espaço do planejamento)." if adeq > 4 else
                                                   "(≤ 4: sinal fraco em relação ao ruído)."),
            f"Adequate precision = {adeq:.2f} " + ("(> 4: adequate signal; the model can be used to navigate the "
                                                    "design space)." if adeq > 4 else
                                                    "(≤ 4: weak signal compared with the noise)."))))

    rt = fit.residual_table()
    stud = rt["Resíduo studentizado"].to_numpy()
    if np.all(np.isfinite(stud)) and 3 <= len(stud) <= 5000 and np.std(stud) > 0:
        w, pw = stats.shapiro(stud)
        if pw < 0.05:
            out.append(("warning", T(
                f"Os resíduos **não parecem normais** (Shapiro-Wilk p = {_p(pw)}). Veja o gráfico normal e o "
                "Box-Cox: uma transformação pode ajudar.",
                f"The residuals **do not look normal** (Shapiro-Wilk p = {_p(pw)}). Check the normal plot and "
                "Box-Cox: a transform may help.")))
        else:
            out.append(("success", T(f"Resíduos compatíveis com a distribuição normal (Shapiro-Wilk p = {_p(pw)}).",
                                     f"Residuals consistent with a normal distribution (Shapiro-Wilk p = {_p(pw)}).")))
        out_runs = rt.loc[np.abs(stud) > 3, "Ordem Execução"].tolist()
        if out_runs:
            out.append(("warning", T(
                f"Possíveis outliers (resíduo studentizado fora de ±3) nas corridas {out_runs}. Verifique se houve "
                "erro de execução ou de digitação antes de excluí-las.",
                f"Possible outliers (studentized residual outside ±3) in runs {out_runs}. Check for execution or "
                "typing errors before excluding them.")))
        cook = rt["Distância de Cook"].to_numpy()
        infl = rt.loc[cook > 1, "Ordem Execução"].tolist()
        if infl:
            out.append(("warning", T(
                f"Corridas muito influentes (distância de Cook > 1): {infl}. O modelo muda bastante sem elas.",
                f"Highly influential runs (Cook's distance > 1): {infl}. The model changes a lot without them.")))

    if bc is not None:
        rec = bc["recommended"]
        if abs(bc["recommended_lambda"] - bc["current"]) > 1e-9:
            out.append(("warning", T(
                f"Box-Cox: o λ ótimo é {bc['best']:.2f} (IC {bc['low']:.2f} a {bc['high']:.2f}). A transformação "
                f"recomendada é **{tr(rec)}** (λ = {bc['recommended_lambda']:g}); mude em 'Transformação da resposta'.",
                f"Box-Cox: the best λ is {bc['best']:.2f} (CI {bc['low']:.2f} to {bc['high']:.2f}). The recommended "
                f"transform is **{tr(rec)}** (λ = {bc['recommended_lambda']:g}); change it in 'Response transform'.")))
        else:
            out.append(("success", T(
                f"Box-Cox: a transformação atual está dentro do intervalo de confiança de λ "
                f"({bc['low']:.2f} a {bc['high']:.2f}); não é preciso mudar.",
                f"Box-Cox: the current transform is inside the confidence interval of λ "
                f"({bc['low']:.2f} to {bc['high']:.2f}); no change needed.")))
    return out
