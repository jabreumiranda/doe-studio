"""Interactive Plotly charts for DoE analysis (colors and fonts come from doe.style)."""
from __future__ import annotations

from typing import Callable

import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from scipy import stats

from .analysis import TRANSFORMS, FitResult
from .designs import LETTERS, MIXTURE, Factor, mixture_idx
from .i18n import T, tr
from .optimize import Goal, overall_desirability
from .style import S, colorscale, palette, rgba

SQ3 = np.sqrt(3) / 2


def _axis_title(f: Factor) -> str:
    return f"{f.name} ({f.unit})" if f.unit else f.name


def _layout(fig: go.Figure, **kw) -> go.Figure:
    fig.update_layout(template=S("template"), **kw)
    return fig


def _empty(msg: str) -> go.Figure:
    fig = go.Figure()
    fig.add_annotation(text=msg, showarrow=False, font=dict(size=15))
    return _layout(fig, height=250, xaxis_visible=False, yaxis_visible=False)


def _points(**kw) -> dict:
    return dict(color=S("point_color"), size=S("marker_size"), line=dict(color="#ffffff", width=1), **kw)


# --------------------------------------------------------------------------- #
# Effects
# --------------------------------------------------------------------------- #
def significance_heatmap(
    responses: list[str],
    terms: list[str],
    p_matrix: np.ndarray,
    *,
    title: str | None = None,
    alpha: float = 0.05,
) -> go.Figure:
    """Heatmap of −log10(p) for terms × responses.

    Absent / non-significant cells are coded as **0** (and 0 is on the colorbar via ``zmin=0``).
    """
    if len(responses) == 0 or len(terms) == 0 or p_matrix.size == 0:
        return _empty(T("Sem termos com p-valor para o mapa.",
                        "No terms with p-values for the map."))
    P = np.asarray(p_matrix, float)
    z = np.where(np.isfinite(P), -np.log10(np.clip(P, 1e-16, 1.0)), 0.0)
    zmax = float(np.nanmax(z)) if np.any(z > 0) else 1.0
    y_labels = [r if len(r) < 42 else r[:40] + "…" for r in responses]
    # Hover: show p when present; for zeros (n.s. / absent) say so explicitly.
    absent = T("n.s. / ausente (= 0)", "n.s. / absent (= 0)")
    custom = np.empty(P.shape, dtype=object)
    for i in range(P.shape[0]):
        for j in range(P.shape[1]):
            custom[i, j] = f"{P[i, j]:.4g}" if np.isfinite(P[i, j]) else absent
    fig = go.Figure(go.Heatmap(
        z=z,
        x=list(terms),
        y=y_labels,
        zmin=0,
        zmax=zmax,
        colorscale="YlOrRd",
        colorbar=dict(title="−log₁₀ p"),
        hovertemplate=(
            T("Resposta", "Response") + ": %{y}<br>"
            + T("Termo", "Term") + ": %{x}<br>"
            + "−log₁₀ p = %{z:.2f}<br>"
            + "p = %{customdata}<extra></extra>"
        ),
        customdata=custom,
    ))
    # Reference: −log10(alpha) — user can compare intensity to the α threshold.
    thr = -np.log10(max(alpha, 1e-16))
    return _layout(
        fig,
        title=title or T("Quais fatores são significativos em quais respostas?",
                         "Which factors are significant for which responses?"),
        xaxis=dict(tickangle=-35),
        height=max(420, 28 * len(responses) + 160),
        margin=dict(l=160, r=80, t=60, b=100),
        annotations=[dict(
            text=T(f"Escala: −log₁₀ p de 0 a {zmax:.2f} (α = {alpha:g} → limiar ≈ {thr:.2f}; "
                   f"célula vazia = 0)",
                   f"Scale: −log₁₀ p from 0 to {zmax:.2f} (α = {alpha:g} → threshold ≈ {thr:.2f}; "
                   f"empty cell = 0)"),
            xref="paper", yref="paper", x=0, y=1.08, showarrow=False,
            font=dict(size=11, color=S("axis_title_color")),
        )],
    )


def pareto_chart(fit: FitResult) -> go.Figure:
    names = fit.pareto_names
    vals = np.asarray(fit.pareto_values, float)
    if len(vals) == 0 or not np.any(np.isfinite(vals)):
        return _empty(T("Sem termos para o gráfico de Pareto (modelo linear de mistura ou sem erro).",
                        "No terms for the Pareto chart (linear mixture model or no error)."))
    order = np.argsort(np.nan_to_num(vals, nan=-1))
    ref = fit.pareto_ref
    colors = [S("sig_color") if np.isfinite(ref) and vals[i] > ref else S("ns_color") for i in order]
    fig = go.Figure(go.Bar(x=vals[order], y=[names[i] for i in order], orientation="h", marker_color=colors))
    xlab = {"t": T("Efeito padronizado |t|", "Standardized effect |t|"),
            "Lenth": T("|Efeito| / PSE (Lenth)", "|Effect| / PSE (Lenth)")}.get(fit.p_method, "|t|")
    if np.isfinite(ref):
        fig.add_vline(x=ref, line_dash="dash", line_color=S("ref_color"),
                      annotation_text=f"{ref:.3f} (α = {fit.alpha:g})", annotation_position="top")
    return _layout(fig, title=T(f"Gráfico de Pareto dos efeitos padronizados - {fit.response}",
                                f"Pareto chart of standardized effects - {fit.response}"),
                   xaxis_title=xlab, yaxis_title=T("Termo", "Term"), height=max(350, 28 * len(names) + 150),
                   showlegend=False)


def half_normal_plot(fit: FitResult) -> go.Figure:
    cols = [j for j, c in enumerate(fit.columns) if c.term is not None]
    if fit.mixture or len(cols) < 2:
        return _empty(T("Gráfico meio-normal disponível apenas para planejamentos de processo.",
                        "Half-normal plot is available for process designs only."))
    effects = 2 * fit.beta[cols]
    names = [fit.columns[j].label for j in cols]
    a = np.abs(effects)
    order = np.argsort(a)
    m = len(a)
    q = stats.norm.ppf(0.5 + 0.5 * (np.arange(1, m + 1) - 0.5) / m)
    sig = np.asarray(fit.col_p)[cols] < fit.alpha
    colors = [S("sig_color") if sig[i] else S("ns_color") for i in order]
    fig = go.Figure(go.Scatter(x=a[order], y=q, mode="markers+text", text=[names[i] for i in order],
                               textposition="middle right", marker=dict(size=S("marker_size") + 1, color=colors)))
    small = a[order][: max(1, m // 2)]
    if len(small) and small.max() > 0:
        slope = np.sum(q[: len(small)] * small) / np.sum(small ** 2)
        xs = np.array([0, a.max()])
        fig.add_trace(go.Scatter(x=xs, y=slope * xs, mode="lines", name=T("Reta do ruído", "Noise line"),
                                 line=dict(dash="dash", color=S("ref_color"))))
    return _layout(fig, title=T(f"Gráfico meio-normal dos efeitos - {fit.response}",
                                f"Half-normal plot of effects - {fit.response}"),
                   xaxis_title=T("|Efeito|", "|Effect|"), yaxis_title=T("Quantil meio-normal", "Half-normal quantile"),
                   showlegend=False, height=450)


def _sweep(fit: FitResult, ref: np.ndarray, i: int, n: int = 60) -> tuple[np.ndarray, np.ndarray]:
    lo, hi = fit.coded_range
    xs = np.linspace(lo[i], hi[i], n)
    X = np.tile(ref, (n, 1))
    X[:, i] = xs
    return xs, X


def main_effects_plot(fit: FitResult, ref: np.ndarray | None = None, idx: list[int] | None = None) -> go.Figure:
    """idx: factors to show (default: all; mixture components cannot be varied alone)."""
    idx = [i for i in range(fit.k) if fit.factors[i].kind != MIXTURE] if idx is None else idx
    k = len(idx)
    if k == 0:
        return _empty(T("Não há fatores de processo.", "There are no process factors."))
    ref = fit.reference() if ref is None else ref
    cols = min(k, 4)
    rows = int(np.ceil(k / cols))
    color = S("ns_color")
    fig = make_subplots(rows=rows, cols=cols, shared_yaxes=True,
                        subplot_titles=[_axis_title(fit.factors[i]) for i in idx])
    for n, i in enumerate(idx):
        f = fit.factors[i]
        r, c = n // cols + 1, n % cols + 1
        if f.is_categorical:
            X = np.tile(ref, (len(f.levels), 1))
            X[:, i] = np.arange(len(f.levels))
            iv = fit.intervals(X)
            err = None
            if "IC 95% sup" in iv:
                err = dict(type="data", symmetric=False, array=iv["IC 95% sup"] - iv["Previsto"],
                           arrayminus=iv["Previsto"] - iv["IC 95% inf"], color=color)
            fig.add_trace(go.Scatter(x=f.levels, y=iv["Previsto"], mode="markers+lines", error_y=err,
                                     marker=dict(size=S("marker_size") + 2, color=color),
                                     line=dict(color=color, width=S("line_width")), showlegend=False,
                                     name=f.name), row=r, col=c)
            continue
        xs, X = _sweep(fit, ref, i)
        iv = fit.intervals(X)
        xr = f.to_real(xs)
        if "IC 95% inf" in iv:
            fig.add_trace(go.Scatter(x=np.r_[xr, xr[::-1]], y=np.r_[iv["IC 95% sup"], iv["IC 95% inf"][::-1]],
                                     fill="toself", fillcolor=rgba(color, 0.15), line=dict(width=0),
                                     showlegend=False, hoverinfo="skip", name=T(f"IC 95% {f.name}", f"95% CI {f.name}")),
                          row=r, col=c)
        fig.add_trace(go.Scatter(x=xr, y=iv["Previsto"], mode="lines", line=dict(color=color, width=S("line_width")),
                                 showlegend=False, name=f.name), row=r, col=c)
    fig.update_yaxes(title_text=fit.response, col=1)
    return _layout(fig, title=T(f"Efeitos principais (demais fatores no ponto de referência) - {fit.response}",
                                f"Main effects (other factors at the reference point) - {fit.response}"),
                   height=330 * rows)


def interaction_plot(fit: FitResult, i: int, j: int, ref: np.ndarray | None = None) -> go.Figure:
    ref = fit.reference() if ref is None else ref
    lo, hi = fit.coded_range
    fi, fj = fit.factors[i], fit.factors[j]
    if fj.is_categorical:
        series = [(lv, f"{fj.name} = {name}") for lv, name in enumerate(fj.levels)]
    else:
        series = [(lo[j], f"{fj.name} = {fj.to_real(lo[j]):.4g} ({T('baixo', 'low')})"),
                  (hi[j], f"{fj.name} = {fj.to_real(hi[j]):.4g} ({T('alto', 'high')})")]
    pal = palette()
    fig = go.Figure()
    for s, (level, name) in enumerate(series):
        r = ref.copy()
        r[j] = level
        color = pal[s % len(pal)]
        if fi.is_categorical:
            X = np.tile(r, (len(fi.levels), 1))
            X[:, i] = np.arange(len(fi.levels))
            fig.add_trace(go.Scatter(x=fi.levels, y=fit.predict(X), mode="lines+markers", name=name,
                                     line=dict(color=color, width=S("line_width")),
                                     marker=dict(size=S("marker_size") + 1, color=color)))
        else:
            xs, X = _sweep(fit, r, i)
            fig.add_trace(go.Scatter(x=fi.to_real(xs), y=fit.predict(X), mode="lines", name=name,
                                     line=dict(color=color, width=S("line_width"))))
    return _layout(fig, title=T(f"Interação {fi.name} x {fj.name} - {fit.response}",
                                f"Interaction {fi.name} x {fj.name} - {fit.response}"),
                   xaxis_title=_axis_title(fi), yaxis_title=fit.response, height=450)


def perturbation_plot(fit: FitResult, ref: np.ndarray | None = None) -> go.Figure:
    ref = fit.reference() if ref is None else ref
    pal = palette()
    fig = go.Figure()
    for n, i in enumerate(fit.numeric_idx):
        xs, X = _sweep(fit, ref, i)
        fig.add_trace(go.Scatter(x=xs - ref[i], y=fit.predict(X), mode="lines",
                                 line=dict(width=S("line_width"), color=pal[n % len(pal)]),
                                 name=f"{LETTERS[i]}: {fit.factors[i].name}"))
    return _layout(fig, title=T(f"Gráfico de perturbação - {fit.response}", f"Perturbation plot - {fit.response}"),
                   xaxis_title=T("Desvio do ponto de referência (unidades codificadas)",
                                 "Deviation from the reference point (coded units)"),
                   yaxis_title=fit.response, height=450)


# --------------------------------------------------------------------------- #
# Response surfaces (process factors)
# --------------------------------------------------------------------------- #
def _grid(factors: list[Factor], i: int, j: int, ref: np.ndarray, lo, hi, n: int = 50):
    a = np.linspace(lo[i], hi[i], n)
    b = np.linspace(lo[j], hi[j], n)
    A, B = np.meshgrid(a, b)
    X = np.tile(ref, (A.size, 1))
    X[:, i] = A.ravel()
    X[:, j] = B.ravel()
    return X, factors[i].to_real(a), factors[j].to_real(b), A.shape


def _design_points_mask(fit: FitResult, i: int, j: int, ref: np.ndarray) -> np.ndarray:
    """Observed runs that lie on the plotted slice (categorical factors at the reference level,
    mixture components at the reference blend)."""
    mask = np.ones(len(fit.Xc), bool)
    for m, f in enumerate(fit.factors):
        if m in (i, j):
            continue
        if f.is_categorical:
            mask &= np.round(fit.Xc[:, m]) == np.round(ref[m])
        elif f.kind == MIXTURE:
            mask &= np.abs(fit.Xc[:, m] - ref[m]) < 1e-6
    return mask


def surface_3d(fit: FitResult, i: int, j: int, ref: np.ndarray, show_points: bool = True) -> go.Figure:
    lo, hi = fit.coded_range
    X, xa, xb, shape = _grid(fit.factors, i, j, ref, lo, hi)
    Z = fit.predict(X).reshape(shape)
    fig = go.Figure(go.Surface(x=xa, y=xb, z=Z, colorscale=colorscale(), colorbar=dict(title=fit.response),
                               contours=dict(z=dict(show=True, usecolormap=True, project_z=True))))
    if show_points:
        m = _design_points_mask(fit, i, j, ref)
        fig.add_trace(go.Scatter3d(x=fit.factors[i].to_real(fit.Xc[m, i]), y=fit.factors[j].to_real(fit.Xc[m, j]),
                                   z=fit.y[m], mode="markers", name=T("Observado", "Actual"),
                                   marker=dict(size=max(2, S("marker_size") - 5), color=S("point_color"))))
    return _layout(fig, title=T(f"Superfície de resposta - {fit.response}", f"Response surface - {fit.response}"),
                   scene=dict(xaxis_title=_axis_title(fit.factors[i]), yaxis_title=_axis_title(fit.factors[j]),
                              zaxis_title=fit.response, aspectmode="cube"),
                   height=650, margin=dict(l=0, r=0, t=50, b=0), showlegend=False)


def _contour(factors, i, j, ref, lo, hi, zfunc: Callable, title: str, ztitle: str, **kw) -> go.Figure:
    X, xa, xb, shape = _grid(factors, i, j, ref, lo, hi)
    Z = zfunc(X).reshape(shape)
    fig = go.Figure(go.Contour(x=xa, y=xb, z=Z, colorbar=dict(title=ztitle),
                               contours=dict(showlabels=S("contour_labels"), labelfont=dict(color="white")), **kw))
    return _layout(fig, title=title, xaxis_title=_axis_title(factors[i]), yaxis_title=_axis_title(factors[j]),
                   height=600, showlegend=False)


def contour_plot(fit: FitResult, i: int, j: int, ref: np.ndarray, show_points: bool = True) -> go.Figure:
    lo, hi = fit.coded_range
    fig = _contour(fit.factors, i, j, ref, lo, hi, fit.predict, T(f"Contorno - {fit.response}",
                                                                  f"Contour - {fit.response}"),
                   fit.response, colorscale=colorscale())
    if show_points:
        m = _design_points_mask(fit, i, j, ref)
        fig.add_trace(go.Scatter(x=fit.factors[i].to_real(fit.Xc[m, i]), y=fit.factors[j].to_real(fit.Xc[m, j]),
                                 mode="markers", name=T("Pontos experimentais", "Design points"), marker=_points()))
    return fig


# --------------------------------------------------------------------------- #
# Mixtures
# --------------------------------------------------------------------------- #
def _bary_to_xy(a, b, c):
    """Component a at the top vertex, b bottom-left, c bottom-right."""
    s = a + b + c
    return 0.5 * a / s + c / s, SQ3 * a / s


def _mix_upper(factors: list[Factor]) -> np.ndarray:
    """Upper bound of each mixture component in pseudo units (inf for process factors)."""
    return np.array([(f.high - f.low) / f.mix_scale if f.kind == MIXTURE else np.inf for f in factors])


def _mix_feasible(X: np.ndarray, factors: list[Factor]) -> np.ndarray:
    mix = mixture_idx(factors)
    up = _mix_upper(factors)[mix]
    return np.all(X[:, mix] <= up + 1e-9, axis=1) & np.all(X[:, mix] >= -1e-9, axis=1)


def _remaining(factors: list[Factor], comps, ref: np.ndarray) -> float:
    """Pseudo fraction left for the plotted components when the other components are fixed at ref."""
    return 1.0 - sum(ref[m] for m in mixture_idx(factors) if m not in comps)


def _ternary_grid(fit_factors: list[Factor], comps: tuple[int, int, int], ref: np.ndarray, n: int = 140):
    """Grid over the triangle of comps (others fixed at ref, pseudo units). Returns X (coded), gx, gy, inside."""
    i, j, k = comps
    s = _remaining(fit_factors, comps, ref)
    gx = np.linspace(0, 1, n)
    gy = np.linspace(0, SQ3, n)
    GX, GY = np.meshgrid(gx, gy)
    a = GY / SQ3
    c = GX - a / 2
    b = 1 - a - c
    inside = (a >= -1e-9) & (b >= -1e-9) & (c >= -1e-9)
    X = np.tile(ref, (GX.size, 1))
    X[:, i] = (a * s).ravel()
    X[:, j] = (b * s).ravel()
    X[:, k] = (c * s).ravel()
    feasible = inside.ravel() & _mix_feasible(X, fit_factors)
    return X, gx, gy, feasible.reshape(GX.shape), s


def _triangle_frame(fig: go.Figure, factors: list[Factor], comps, s: float, ref: np.ndarray):
    i, j, k = comps
    edge = dict(color=S("axis_color"), width=2)
    fig.add_trace(go.Scatter(x=[0.5, 0, 1, 0.5], y=[SQ3, 0, 0, SQ3], mode="lines", line=edge, hoverinfo="skip",
                             meta="frame"))
    if S("grid"):
        for v in (0.2, 0.4, 0.6, 0.8):
            for (p1, p2) in (((v, 1 - v, 0), (v, 0, 1 - v)), ((1 - v, v, 0), (0, v, 1 - v)),
                             ((1 - v, 0, v), (0, 1 - v, v))):
                x1, y1 = _bary_to_xy(*p1)
                x2, y2 = _bary_to_xy(*p2)
                fig.add_trace(go.Scatter(x=[x1, x2], y=[y1, y2], mode="lines", hoverinfo="skip", meta="frame",
                                         line=dict(color=rgba(S("grid_color"), 0.8), width=1)))

    def amount(m, frac):
        f = factors[m]
        return f.low + frac * s * f.mix_scale

    labels = [(0.5, SQ3 + 0.06, i), (-0.06, -0.05, j), (1.06, -0.05, k)]
    for x, y, m in labels:
        fig.add_annotation(x=x, y=y, text=f"<b>{LETTERS[m]}: {factors[m].name}</b><br>{amount(m, 1):.4g}",
                           showarrow=False, font=dict(size=S("axis_title_size") - 2))
    fig.update_xaxes(visible=False, range=[-0.15, 1.15])
    fig.update_yaxes(visible=False, range=[-0.12, SQ3 + 0.14], scaleanchor="x")


def ternary_contour(fit: FitResult, comps, ref: np.ndarray | None = None, show_points: bool = True,
                    zfunc: Callable | None = None, title: str | None = None, ztitle: str | None = None,
                    scale_kind: str = "response", zrange: tuple | None = None) -> go.Figure:
    ref = fit.reference() if ref is None else ref
    X, gx, gy, feasible, s = _ternary_grid(fit.factors, comps, ref)
    zfunc = zfunc or fit.predict
    Z = np.where(feasible.ravel(), zfunc(X), np.nan).reshape(feasible.shape)
    kw = dict(zmin=zrange[0], zmax=zrange[1]) if zrange else {}
    fig = go.Figure(go.Contour(x=gx, y=gy, z=Z, colorscale=colorscale(scale_kind),
                               colorbar=dict(title=ztitle or fit.response),
                               contours=dict(showlabels=S("contour_labels"), labelfont=dict(color="white")),
                               connectgaps=False, hovertemplate="%{z:.4g}<extra></extra>", **kw))
    _triangle_frame(fig, fit.factors, comps, s, ref)
    if show_points:
        others = [m for m in range(fit.k) if m not in comps]
        on_slice = (np.all(np.abs(fit.Xc[:, others] - ref[others]) < 1e-6, axis=1) if others
                    else np.ones(len(fit.Xc), bool))
        P = fit.Xc[on_slice][:, list(comps)]
        if len(P):
            x, y = _bary_to_xy(P[:, 0], P[:, 1], P[:, 2])
            fig.add_trace(go.Scatter(x=x, y=y, mode="markers", hoverinfo="skip",
                                     name=T("Pontos experimentais", "Design points"), marker=_points()))
    return _layout(fig, title=title or T(f"Contorno da mistura - {fit.response}", f"Mixture contour - {fit.response}"),
                   height=620, showlegend=False, plot_bgcolor="white")


def ternary_surface(fit: FitResult, comps, ref: np.ndarray | None = None) -> go.Figure:
    ref = fit.reference() if ref is None else ref
    i, j, k = comps
    s = _remaining(fit.factors, comps, ref)
    # Grid laid out along the triangle (rows of constant top fraction) so the edges stay smooth.
    a, t = np.meshgrid(np.linspace(0, 1, 81), np.linspace(0, 1, 81), indexing="ij")
    b, c = (1 - a) * (1 - t), (1 - a) * t
    X = np.tile(ref, (a.size, 1))
    X[:, i], X[:, j], X[:, k] = (a * s).ravel(), (b * s).ravel(), (c * s).ravel()
    Z = np.where(_mix_feasible(X, fit.factors), fit.predict(X), np.nan).reshape(a.shape)
    GX, GY = 0.5 * a + c, SQ3 * a
    fig = go.Figure(go.Surface(x=GX, y=GY, z=Z, colorscale=colorscale(), colorbar=dict(title=fit.response),
                               hovertemplate="%{z:.4g}<extra></extra>"))
    tri = np.array([[0.5, SQ3], [0, 0], [1, 0], [0.5, SQ3]])
    zmin = np.nanmin(Z)
    fig.add_trace(go.Scatter3d(x=tri[:, 0], y=tri[:, 1], z=[zmin] * 4, mode="lines", meta="frame",
                               line=dict(color=S("axis_color"))))
    names = [f"{LETTERS[m]}: {fit.factors[m].name}" for m in comps]
    fig.add_trace(go.Scatter3d(x=[0.5, -0.05, 1.05], y=[SQ3 + 0.05, -0.05, -0.05], z=[zmin] * 3, mode="text",
                               text=names, textfont=dict(color=S("axis_title_color"), size=S("axis_title_size"))))
    pad = 0.1
    xr, yr = [-pad, 1 + pad], [-pad, SQ3 + pad]
    return _layout(fig, title=T(f"Superfície da mistura - {fit.response}", f"Mixture surface - {fit.response}"),
                   height=650, showlegend=False, margin=dict(l=0, r=0, t=50, b=0),
                   scene=dict(xaxis=dict(visible=False, range=xr), yaxis=dict(visible=False, range=yr),
                              zaxis_title=fit.response, aspectmode="manual",
                              aspectratio=dict(x=1, y=(yr[1] - yr[0]) / (xr[1] - xr[0]), z=1)))


def binary_mixture_plot(fit: FitResult, i: int, j: int, ref: np.ndarray) -> go.Figure:
    """Response along the edge between two mixture components (the rest fixed at ref)."""
    f_i, f_j = fit.factors[i], fit.factors[j]
    upper = _mix_upper(fit.factors)
    z = np.linspace(0, 1, 200)
    X = np.tile(ref, (len(z), 1))
    X[:, i], X[:, j] = z, 1 - z
    ok = (z <= upper[i] + 1e-9) & (1 - z <= upper[j] + 1e-9)
    iv = fit.intervals(X[ok])
    color = S("ns_color")
    fig = go.Figure()
    if "IC 95% inf" in iv:
        xr = f_i.to_real(z[ok])
        fig.add_trace(go.Scatter(x=np.r_[xr, xr[::-1]], y=np.r_[iv["IC 95% sup"], iv["IC 95% inf"][::-1]],
                                 fill="toself", fillcolor=rgba(color, 0.15), line=dict(width=0), hoverinfo="skip",
                                 name=T("IC 95%", "95% CI")))
    fig.add_trace(go.Scatter(x=f_i.to_real(z[ok]), y=iv["Previsto"], mode="lines", name=T("Previsto", "Predicted"),
                             line=dict(width=S("line_width"), color=color)))
    on = _design_points_mask(fit, i, j, ref)
    fig.add_trace(go.Scatter(x=f_i.to_real(fit.Xc[on, i]), y=fit.y[on], mode="markers", marker=_points(),
                             name=T("Observado", "Actual")))
    return _layout(fig, title=T(f"Mistura binária - {fit.response}", f"Binary mixture - {fit.response}"),
                   xaxis_title=T(f"{f_i.name} (o restante é {f_j.name})", f"{f_i.name} (the rest is {f_j.name})"),
                   yaxis_title=fit.response, showlegend=False, height=450)


def trace_plot(fit: FitResult, ref: np.ndarray | None = None) -> go.Figure:
    """Cox-direction trace: each component varied from the reference blend, others in fixed ratio."""
    ref = fit.reference() if ref is None else ref
    mix = fit.mixture_idx
    pal = palette()
    fig = go.Figure()
    for n, i in enumerate(mix):
        f = fit.factors[i]
        deltas = np.linspace(-ref[i], 1 - ref[i], 120)
        X = np.tile(ref, (len(deltas), 1))
        X[:, i] = ref[i] + deltas
        rest = 1 - ref[i]
        if rest > 1e-12:
            for j in mix:
                if j != i:
                    X[:, j] = ref[j] - deltas * ref[j] / rest
        ok = _mix_feasible(X, fit.factors)
        if not ok.any():
            continue
        fig.add_trace(go.Scatter(x=deltas[ok] * f.mix_scale, y=fit.predict(X[ok]), mode="lines",
                                 line=dict(width=S("line_width"), color=pal[n % len(pal)]),
                                 name=f"{LETTERS[i]}: {f.name}"))
    return _layout(fig, title=T(f"Traço de Cox (efeito de cada componente) - {fit.response}",
                                f"Cox trace plot (effect of each component) - {fit.response}"),
                   xaxis_title=T("Desvio da mistura de referência (unidades reais)",
                                 "Deviation from the reference blend (actual units)"),
                   yaxis_title=fit.response, height=450)


# --------------------------------------------------------------------------- #
# Diagnostics
# --------------------------------------------------------------------------- #
def residual_plots(fit: FitResult) -> go.Figure:
    rt = fit.residual_table()
    r = rt["Resíduo studentizado"].to_numpy()
    use_raw = not np.all(np.isfinite(r))
    if use_raw:
        r = rt["Resíduo"].to_numpy()
    rlab = T("Resíduo", "Residual") if use_raw else T("Resíduo studentizado", "Studentized residual")
    n = len(r)
    pc, ref = S("ns_color"), S("ref_color")
    mk = dict(color=pc, size=S("marker_size"))
    fig = make_subplots(rows=2, cols=2, subplot_titles=(
        T("Probabilidade normal dos resíduos", "Normal probability of residuals"),
        T("Resíduos vs previstos", "Residuals vs predicted"),
        T("Resíduos vs ordem de execução", "Residuals vs run order"),
        T("Previsto vs observado", "Predicted vs actual")))
    order = np.argsort(r)
    q = stats.norm.ppf((np.arange(1, n + 1) - 0.375) / (n + 0.25))
    fig.add_trace(go.Scatter(x=r[order], y=q, mode="markers", marker=mk, name=T("Resíduos", "Residuals")), row=1, col=1)
    if np.std(r) > 0:
        slope, intercept = np.polyfit(r[order], q, 1)
        xs = np.array([r.min(), r.max()])
        fig.add_trace(go.Scatter(x=xs, y=slope * xs + intercept, mode="lines", name=T("Reta normal", "Normal line"),
                                 line=dict(color=S("sig_color"), dash="dash")), row=1, col=1)
    fig.add_trace(go.Scatter(x=fit.fitted_t, y=r, mode="markers", marker=mk, name=T("vs previstos", "vs predicted")),
                  row=1, col=2)
    fig.add_hline(y=0, line_color=ref, row=1, col=2)
    ro = rt["Ordem Execução"].to_numpy()
    o = np.argsort(ro)
    fig.add_trace(go.Scatter(x=ro[o], y=r[o], mode="lines+markers", marker=mk, line=dict(color=pc),
                             name=T("vs ordem", "vs order")), row=2, col=1)
    fig.add_hline(y=0, line_color=ref, row=2, col=1)
    if not use_raw:
        for row, col in ((1, 2), (2, 1)):
            for lim in (-3, 3):
                fig.add_hline(y=lim, line_dash="dot", line_color=S("sig_color"), row=row, col=col)
    pred = TRANSFORMS[fit.transform][1](fit.fitted_t)
    fig.add_trace(go.Scatter(x=fit.y, y=pred, mode="markers", marker=mk, name=T("Previsto vs observado",
                                                                               "Predicted vs actual")), row=2, col=2)
    lim = [min(fit.y.min(), pred.min()), max(fit.y.max(), pred.max())]
    fig.add_trace(go.Scatter(x=lim, y=lim, mode="lines", name=T("Diagonal", "Diagonal"),
                             line=dict(color=S("sig_color"), dash="dash")), row=2, col=2)
    fig.update_xaxes(title_text=rlab, row=1, col=1)
    fig.update_yaxes(title_text=T("Quantil normal", "Normal quantile"), row=1, col=1)
    fig.update_xaxes(title_text=T("Previsto", "Predicted") + ("" if fit.transform == "Nenhuma"
                                                              else f" ({tr(fit.transform)})"), row=1, col=2)
    fig.update_yaxes(title_text=rlab, row=1, col=2)
    fig.update_xaxes(title_text=T("Ordem de execução", "Run order"), row=2, col=1)
    fig.update_yaxes(title_text=rlab, row=2, col=1)
    fig.update_xaxes(title_text=T("Observado", "Actual"), row=2, col=2)
    fig.update_yaxes(title_text=T("Previsto", "Predicted"), row=2, col=2)
    return _layout(fig, title=T(f"Diagnóstico de resíduos - {fit.response}", f"Residual diagnostics - {fit.response}"),
                   height=750, showlegend=False)


def box_cox_plot(bc: dict, response: str) -> go.Figure:
    fig = go.Figure(go.Scatter(x=bc["lambdas"], y=bc["ln_sse"], mode="lines", name="ln(SSE)",
                               line=dict(color=S("ns_color"), width=S("line_width"))))
    fig.add_hline(y=bc["limit"], line_dash="dot", line_color=S("ref_color"),
                  annotation_text=T("limite do IC 95%", "95% CI limit"), annotation_position="top left")
    for lam, lab, dash in ((bc["low"], T("IC inf", "CI low"), "dot"), (bc["high"], T("IC sup", "CI high"), "dot"),
                           (bc["best"], T("ótimo", "best"), "dash")):
        fig.add_vline(x=lam, line_dash=dash, line_color=S("ref_color"), annotation_text=f"{lab} {lam:.2f}",
                      annotation_position="bottom right")
    cur = bc["current"]
    y_cur = float(np.interp(cur, bc["lambdas"], bc["ln_sse"]))
    fig.add_trace(go.Scatter(x=[cur], y=[y_cur], mode="markers", name=T("atual", "current"),
                             marker=dict(size=S("marker_size") + 5, color=S("sig_color"), symbol="diamond")))
    return _layout(fig, title=T(f"Box-Cox (transformação de potência) - {response}",
                                f"Box-Cox (power transform) - {response}"),
                   xaxis_title="λ", yaxis_title="ln(SSE)", height=450, showlegend=False)


def fds_plot(se_mean: np.ndarray, title: str | None = None) -> go.Figure:
    frac = np.linspace(0, 1, len(se_mean))
    fig = go.Figure(go.Scatter(x=frac, y=se_mean, mode="lines", name="FDS",
                               line=dict(color=S("ns_color"), width=S("line_width"))))
    for q in (0.5, 0.9):
        v = float(np.quantile(se_mean, q))
        fig.add_hline(y=v, line_dash="dot", line_color=S("ref_color"),
                      annotation_text=T(f"{q:.0%} da região ≤ {v:.3f}", f"{q:.0%} of the region ≤ {v:.3f}"),
                      annotation_position="top left")
    return _layout(fig, title=title or T("Fração do espaço do planejamento (FDS)", "Fraction of design space (FDS)"),
                   xaxis_title=T("Fração da região", "Fraction of the region"),
                   yaxis_title=T("Erro padrão da média prevista (em σ)", "Std. error of the predicted mean (in σ)"),
                   height=420, showlegend=False)


# --------------------------------------------------------------------------- #
# Desirability
# --------------------------------------------------------------------------- #
def _star(x, y, color, name) -> go.Scatter:
    return go.Scatter(x=[x], y=[y], mode="markers+text", text=[name], textposition="top center", name=name,
                      marker=dict(symbol="star", size=S("marker_size") + 10, color=color,
                                  line=dict(color="#ffffff", width=1)))


def desirability_contour(fits: dict[str, FitResult], goals: dict[str, Goal], i: int, j: int, ref: np.ndarray,
                         lower: np.ndarray, upper: np.ndarray, best: np.ndarray | None = None) -> go.Figure:
    factors = next(iter(fits.values())).factors

    def zf(X):
        return overall_desirability(fits, goals, X)[0]

    fig = _contour(factors, i, j, ref, lower, upper, zf, T("Desejabilidade global (D)", "Overall desirability (D)"),
                   "D", colorscale=colorscale("desirability"), zmin=0, zmax=1)
    if best is not None:
        fig.add_trace(_star(factors[i].to_real(best[i]), factors[j].to_real(best[j]), "#000000",
                            T("Ótimo", "Optimum")))
    return fig


def desirability_ternary(fits: dict[str, FitResult], goals: dict[str, Goal], comps, ref: np.ndarray,
                         best: np.ndarray | None = None) -> go.Figure:
    fit = next(iter(fits.values()))

    def zf(X):
        return overall_desirability(fits, goals, X)[0]

    fig = ternary_contour(fit, comps, ref, show_points=False, zfunc=zf,
                          title=T("Desejabilidade global (D)", "Overall desirability (D)"), ztitle="D",
                          scale_kind="desirability", zrange=(0, 1))
    if best is not None:
        x, y = _bary_to_xy(*best[list(comps)])
        fig.add_trace(_star(x, y, "#000000", T("Ótimo", "Optimum")))
    return fig


def mark_point(fig: go.Figure, fit: FitResult, point: np.ndarray, axes) -> go.Figure:
    """Adds a star at a coded point on a contour plot (process axes (i, j) or 3 mixture comps)."""
    if len(axes) == 3:
        x, y = _bary_to_xy(*point[list(axes)])
    else:
        i, j = axes
        x, y = fit.factors[i].to_real(point[i]), fit.factors[j].to_real(point[j])
    fig.add_trace(_star(x, y, S("sig_color"), T("Ótimo", "Optimum")))
    return fig


# --------------------------------------------------------------------------- #
# Robustness / design-space maps (acceptance — not desirability)
# --------------------------------------------------------------------------- #
_ACCEPT_COLORS = [
    [0.0, "#b91c1c"],   # unacceptable
    [0.5, "#b91c1c"],
    [0.5, "#15803d"],   # acceptable
    [1.0, "#15803d"],
]
_SUPPORT_COLORS = [
    [0.0, "#9ca3af"],   # extrapolation / unsupported
    [0.33, "#9ca3af"],
    [0.33, "#ca8a04"],  # edge
    [0.66, "#ca8a04"],
    [0.66, "#15803d"],  # supported
    [1.0, "#15803d"],
]


def acceptance_contour(
    factors,
    i: int,
    j: int,
    ref: np.ndarray,
    lower: np.ndarray,
    upper: np.ndarray,
    zfunc,
    title: str,
    *,
    binary: bool = True,
    ztitle: str = "",
    mark: np.ndarray | None = None,
    mark_name: str | None = None,
) -> go.Figure:
    """Two-factor map for predicted response or pass/fail acceptance (green/red)."""
    if binary:
        # Discrete pass/fail via two-stop colorscale (avoid duplicate contours= kw).
        X, xa, xb, shape = _grid(factors, i, j, ref, lower, upper)
        Z = np.asarray(zfunc(X), float).reshape(shape)
        fig = go.Figure(go.Contour(
            x=xa, y=xb, z=Z, zmin=0, zmax=1, colorscale=_ACCEPT_COLORS,
            colorbar=dict(title=ztitle or T("Aceito", "Accept")),
            contours=dict(start=0, end=1, size=1, showlabels=False)))
        fig = _layout(fig, title=title, xaxis_title=_axis_title(factors[i]),
                      yaxis_title=_axis_title(factors[j]), height=600, showlegend=False)
    else:
        fig = _contour(factors, i, j, ref, lower, upper, zfunc, title, ztitle,
                       colorscale=colorscale())
    if mark is not None:
        fig.add_trace(_star(factors[i].to_real(mark[i]), factors[j].to_real(mark[j]),
                            "#000000", mark_name or T("Referência", "Reference")))
    return fig


def support_contour(
    factors,
    i: int,
    j: int,
    ref: np.ndarray,
    lower: np.ndarray,
    upper: np.ndarray,
    zfunc,
    title: str,
) -> go.Figure:
    """Map of design support: 0=extrapolation, 0.5=edge, 1=supported."""
    return _contour(factors, i, j, ref, lower, upper, zfunc, title,
                    T("Suporte", "Support"), colorscale=_SUPPORT_COLORS, zmin=0, zmax=1)
