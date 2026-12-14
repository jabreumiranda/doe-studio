"""Publication figures drawn with Matplotlib from results DoE Studio already computed.

Interactive charts stay in ``doe.plots`` (Plotly). This module does not fit models,
does not search for an optimum, and does not reimplement acceptance or desirability.
Surfaces call ``FitResult.predict``. Desirability grids call ``overall_desirability``.
Acceptance maps call ``evaluate_design_space``. Effects, observed-versus-fitted,
OFAT, and operating-point figures read the tables those calculations already returned.
"""
from __future__ import annotations

import io
from dataclasses import dataclass

import matplotlib
matplotlib.use("Agg", force=True)
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import ListedColormap
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from mpl_toolkits.mplot3d import Axes3D  # noqa: F401

from . import robustness as rob
from .analysis import FitResult, coded_data
from .designs import LETTERS, NUMERIC, Factor
from .i18n import tr
from .model import degree, term_display
from .optimize import overall_desirability

BLUE = "#0072B2"
ORANGE = "#E69F00"
VERMILION = "#D55E00"
GRAY = "#7A7A7A"
INK = "#222222"
PALE = "#F4F1EA"
EDGE = "#8A8A8A"

_TYPE_ORDER = ("Fatorial", "Axial", "Central")
_TYPE_MARKER = {"Fatorial": "o", "Axial": "s", "Central": "D"}
_TYPE_COLOR = {"Fatorial": BLUE, "Axial": ORANGE, "Central": VERMILION}
_KIND_COLOR = {"main": BLUE, "interaction": ORANGE, "quadratic": VERMILION, "higher": GRAY}
_KIND_LABEL = {
    "main": "Main effect",
    "interaction": "Interaction",
    "quadratic": "Quadratic",
    "higher": "Higher-order",
}


class PublicationError(ValueError):
    """The current results are not enough to draw the requested figure."""


@dataclass
class PublicationStyle:
    width: float = 7.2
    height: float = 4.6
    font_size: float = 9.0


def _rc(style: PublicationStyle) -> dict:
    size = float(style.font_size)
    return {
        "font.family": "DejaVu Sans",
        "font.size": size,
        "axes.labelsize": size,
        "axes.titlesize": size,
        "axes.edgecolor": INK,
        "axes.labelcolor": INK,
        "xtick.color": INK,
        "ytick.color": INK,
        "text.color": INK,
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "savefig.facecolor": "white",
        "svg.fonttype": "path",
        "pdf.fonttype": 42,
        "axes.grid": False,
        "axes.linewidth": 0.6,
    }


def figure_bytes(fig: plt.Figure, fmt: str, dpi: int = 600) -> bytes:
    """Export a figure. PNG uses the requested dpi. PDF and SVG are vector."""
    kind = fmt.lower().lstrip(".")
    if kind not in {"png", "pdf", "svg"}:
        raise PublicationError(f"Unsupported export format: {fmt}")
    if kind == "png" and int(dpi) not in (300, 600):
        raise PublicationError("PNG export supports 300 and 600 dpi.")
    buf = io.BytesIO()
    kwargs = {"format": kind, "bbox_inches": "tight", "facecolor": "white", "pad_inches": 0.12}
    if kind == "png":
        kwargs["dpi"] = int(dpi)
    fig.savefig(buf, **kwargs)
    return buf.getvalue()


def _styled(fn):
    """Draw the whole figure under the publication style."""
    def wrapped(*args, **kwargs):
        style = kwargs.get("style") or PublicationStyle()
        kwargs["style"] = style
        with plt.rc_context(_rc(style)):
            return fn(*args, **kwargs)
    wrapped.__name__ = fn.__name__
    wrapped.__doc__ = fn.__doc__
    return wrapped


def _numeric_positions(factors: list[Factor]) -> list[int]:
    return [i for i, f in enumerate(factors) if f.kind == NUMERIC and not f.is_categorical]


def _letter(index: int) -> str:
    return LETTERS[index] if index < len(LETTERS) else f"X{index + 1}"


def _panel(ax: plt.Axes, letter: str, title: str) -> None:
    ax.set_title(f"{letter})  {title}", loc="left", color=INK, pad=8)


def _point_types(df: pd.DataFrame, coded: np.ndarray) -> np.ndarray:
    if "Tipo de Ponto" in df.columns:
        return df["Tipo de Ponto"].astype(str).to_numpy()
    types = []
    for row in coded:
        if np.allclose(row, 0.0, atol=1e-8):
            types.append("Central")
        elif np.all(np.abs(np.abs(row) - 1.0) < 1e-6):
            types.append("Fatorial")
        elif np.sum(np.abs(row) > 1e-8) == 1:
            types.append("Axial")
        else:
            types.append("Other")
    return np.array(types, dtype=object)


def _design_coordinates(df: pd.DataFrame, factors: list[Factor], axes: tuple[int, int, int] | None):
    numeric = _numeric_positions(factors)
    if len(numeric) < 3:
        raise PublicationError("The design cube needs at least three numeric factors.")
    chosen = tuple(axes) if axes is not None else tuple(numeric[:3])
    if len(chosen) != 3 or any(i not in numeric for i in chosen):
        raise PublicationError("Choose three numeric factors for the design cube.")
    coded = coded_data(df, factors)[:, list(chosen)]
    if len(coded) == 0:
        raise PublicationError("The design has no runs.")
    return chosen, coded, _point_types(df, coded)


def _cube_edges(ax, points: np.ndarray) -> None:
    for i in range(len(points)):
        for j in range(i + 1, len(points)):
            if np.sum(np.abs(points[i] - points[j]) > 1e-8) == 1:
                ax.plot(
                    [points[i, 0], points[j, 0]],
                    [points[i, 1], points[j, 1]],
                    [points[i, 2], points[j, 2]],
                    color=EDGE, lw=0.8, zorder=1,
                )


def _finish_cube(ax, factors, chosen) -> None:
    labels = [f"{_letter(i)}: {factors[i].name} (coded)" for i in chosen]
    ax.set_xlabel(labels[0], labelpad=8)
    ax.set_ylabel(labels[1], labelpad=8)
    ax.set_zlabel(labels[2], labelpad=8)
    ax.set_xlim(-1.15, 1.15)
    ax.set_ylim(-1.15, 1.15)
    ax.set_zlim(-1.15, 1.15)
    ax.view_init(elev=22, azim=-60)
    ax.grid(False)
    for axis in (ax.xaxis, ax.yaxis, ax.zaxis):
        axis.pane.set_facecolor((1, 1, 1, 0))
        axis.pane.set_edgecolor(EDGE)


@_styled
def design_cube(
    df: pd.DataFrame,
    factors: list[Factor],
    *,
    scheme: str = "screening",
    axes: tuple[int, int, int] | None = None,
    style: PublicationStyle | None = None,
) -> plt.Figure:
    """3D design in coded units.

    ``scheme='screening'`` is the factorial cube (factorial runs, center points, edges).
    ``scheme='ccd'`` distinguishes factorial, axial, and center points.
    """
    if scheme not in {"screening", "ccd"}:
        raise PublicationError(f"Unknown design scheme: {scheme}")
    style = style or PublicationStyle()
    chosen, coded, types = _design_coordinates(df, factors, axes)
    fig = plt.figure(figsize=(style.width, style.height), facecolor="white")
    ax = fig.add_subplot(111, projection="3d")
    factorial = types == "Fatorial"
    _cube_edges(ax, coded[factorial] if np.any(factorial) else coded)
    present = [name for name in _TYPE_ORDER if np.any(types == name)]
    present += [name for name in pd.unique(types) if name not in present]
    handles = []
    plotted = []
    for name in present:
        mask = types == name
        marker = _TYPE_MARKER.get(name, "^")
        color = _TYPE_COLOR.get(name, GRAY)
        ax.scatter(
            coded[mask, 0], coded[mask, 1], coded[mask, 2],
            c=color, marker=marker, s=36, depthshade=False, zorder=3,
        )
        count = int(mask.sum())
        label = tr(name) if name in _TYPE_MARKER else str(name)
        if name == "Central" and np.allclose(coded[mask], 0.0, atol=1e-8):
            label = f"{label} ({count}, at origin)"
        else:
            label = f"{label} ({count})"
        handles.append(Line2D([0], [0], marker=marker, color="none", markerfacecolor=color,
                              markeredgecolor=color, markersize=7, label=label))
        plotted.append({"type": name, "n": count, "coded": coded[mask].tolist()})
    if scheme == "screening":
        handles.append(Line2D([0], [0], color=EDGE, lw=1.2, label="Factorial cube edge"))
    _finish_cube(ax, factors, chosen)
    fig.legend(handles=handles, loc="upper center", ncol=min(4, len(handles)), frameon=False,
               bbox_to_anchor=(0.5, 0.98))
    fig.tight_layout(rect=(0, 0, 1, 0.90))
    fig.pub = {
        "kind": "design_cube",
        "scheme": scheme,
        "axes": list(chosen),
        "coded": coded.tolist(),
        "types": types.tolist(),
        "groups": plotted,
    }
    return fig


def _effect_kind(term: tuple) -> str:
    active = [e for e in term if e]
    if degree(term) == 1:
        return "main"
    if len(active) == 2 and all(e == 1 for e in active):
        return "interaction"
    if len(active) == 1 and active[0] >= 2:
        return "quadratic"
    return "higher"


def _effects_of(fit: FitResult) -> list[dict]:
    rows = []
    t_values = fit.coef_table["t"].to_numpy(float)
    for col, t_value in zip(fit.columns, t_values[: fit.n_pred]):
        if col.term is None or not np.isfinite(t_value):
            continue
        rows.append({
            "term": term_display(col.term, fit.factors),
            "abs_t": abs(float(t_value)),
            "kind": _effect_kind(tuple(col.term)),
        })
    if not rows:
        raise PublicationError(f"{fit.response} has no standardized effects to plot.")
    return rows


@_styled
def standardized_effects(
    fits: dict[str, FitResult],
    responses: list[str] | None = None,
    *,
    style: PublicationStyle | None = None,
) -> plt.Figure:
    """Horizontal |t| bars. |t| and the critical value come from the fitted model."""
    style = style or PublicationStyle()
    names = [r for r in (responses or list(fits)) if r in fits]
    if not names:
        raise PublicationError("Fit at least one response before drawing standardized effects.")
    panels = [(name, _effects_of(fits[name]), fits[name]) for name in names]
    letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    fig, axes = plt.subplots(1, len(panels), figsize=(style.width, style.height), squeeze=False)
    payload = []
    legend_kinds: list[str] = []
    for ax, letter, (name, rows, fit) in zip(axes[0], letters, panels):
        y = np.arange(len(rows))[::-1]
        colors = [_KIND_COLOR[row["kind"]] for row in rows]
        ax.barh(y, [row["abs_t"] for row in rows], color=colors, height=0.72, zorder=2)
        ax.set_yticks(y)
        ax.set_yticklabels([row["term"] for row in rows])
        ax.set_xlabel("Standardized effect, |t|")
        ref = float(fit.pareto_ref)
        if np.isfinite(ref):
            ax.axvline(ref, color=INK, ls="--", lw=0.8, zorder=1)
            note = f"Critical |t| = {ref:.3f}"
            if fit.p_method == "Lenth":
                note += " (Lenth)"
            else:
                note += f" (α = {fit.alpha:g}, residual df = {fit.df_resid})"
            ax.text(0.98, 0.02, note, transform=ax.transAxes, ha="right", va="bottom", fontsize=style.font_size - 1)
        _panel(ax, letter, name)
        ax.set_xlim(0, max(1.0, max(row["abs_t"] for row in rows) * 1.12))
        payload.append({"response": name, "effects": rows, "critical_abs_t": ref})
        for row in rows:
            if row["kind"] not in legend_kinds:
                legend_kinds.append(row["kind"])
    fig.legend(
        handles=[Patch(facecolor=_KIND_COLOR[k], edgecolor="none", label=_KIND_LABEL[k]) for k in legend_kinds],
        loc="upper center", ncol=len(legend_kinds), frameon=False, bbox_to_anchor=(0.5, 1.02),
    )
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    fig.pub = {"kind": "standardized_effects", "panels": payload}
    return fig


def _types_for_fit(fit: FitResult, design: pd.DataFrame | None) -> np.ndarray:
    resid = fit.residual_table()
    if design is None or "Tipo de Ponto" not in design.columns or "Ordem Execução" not in design.columns:
        return np.array(["Run"] * len(resid), dtype=object)
    lookup = design.drop_duplicates("Ordem Execução").set_index("Ordem Execução")["Tipo de Ponto"].astype(str)
    mapped = resid["Ordem Execução"].map(lookup)
    return mapped.fillna("Run").to_numpy(dtype=object)


@_styled
def observed_versus_fitted(
    fits: dict[str, FitResult],
    responses: list[str] | None = None,
    *,
    design: pd.DataFrame | None = None,
    style: PublicationStyle | None = None,
) -> plt.Figure:
    """In-sample observed versus fitted values from ``FitResult.residual_table``."""
    style = style or PublicationStyle()
    names = [r for r in (responses or list(fits)) if r in fits]
    if not names:
        raise PublicationError("Fit at least one response before drawing observed versus fitted.")
    letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    fig, axes = plt.subplots(1, len(names), figsize=(style.width, style.height), squeeze=False)
    payload = []
    legend_names: list[str] = []
    for ax, letter, name in zip(axes[0], letters, names):
        fit = fits[name]
        resid = fit.residual_table()
        observed = resid["Observado"].to_numpy(float)
        fitted = resid["Previsto"].to_numpy(float)
        types = _types_for_fit(fit, design)
        for type_name in list(_TYPE_ORDER) + [t for t in pd.unique(types) if t not in _TYPE_ORDER]:
            mask = types == type_name
            if not np.any(mask):
                continue
            marker = _TYPE_MARKER.get(type_name, "o")
            color = _TYPE_COLOR.get(type_name, BLUE)
            ax.scatter(observed[mask], fitted[mask], c=color, marker=marker, s=28, zorder=3)
            if type_name not in legend_names:
                legend_names.append(type_name)
        lo = float(np.nanmin([observed.min(), fitted.min()]))
        hi = float(np.nanmax([observed.max(), fitted.max()]))
        pad = 0.05 * (hi - lo if hi > lo else 1.0)
        lo, hi = lo - pad, hi + pad
        ax.plot([lo, hi], [lo, hi], ls="--", color=INK, lw=0.8, zorder=1)
        ax.set_xlim(lo, hi)
        ax.set_ylim(lo, hi)
        ax.set_aspect("equal", adjustable="box")
        ax.set_xlabel(f"Observed {name}")
        ax.set_ylabel(f"Fitted {name}")
        _panel(ax, letter, name)
        payload.append({
            "response": name,
            "observed": observed.tolist(),
            "fitted": fitted.tolist(),
            "types": types.tolist(),
        })
    fig.legend(
        handles=[
            Line2D([0], [0], color=INK, ls="--", label="Identity line"),
        ] + [
            Line2D([0], [0], marker=_TYPE_MARKER.get(n, "o"), color="none",
                   markerfacecolor=_TYPE_COLOR.get(n, BLUE), markersize=6,
                   label=tr(n) if n in _TYPE_MARKER else str(n))
            for n in legend_names
        ],
        loc="upper center", ncol=4, frameon=False, bbox_to_anchor=(0.5, 1.04),
    )
    fig.text(0.5, -0.02, "In-sample fitted values from the current model.", ha="center", va="top",
             fontsize=style.font_size - 1)
    fig.tight_layout(rect=(0, 0.04, 1, 0.90))
    fig.pub = {"kind": "observed_versus_fitted", "panels": payload}
    return fig


def _span(values: np.ndarray) -> tuple[float, float]:
    lo, hi = float(np.min(values)), float(np.max(values))
    if hi - lo < 1e-9:
        return -1.0, 1.0
    return lo, hi


def _mesh(ref: np.ndarray, ix: int, iy: int, lo_x, hi_x, lo_y, hi_y, n: int):
    a = np.linspace(lo_x, hi_x, int(n))
    b = np.linspace(lo_y, hi_y, int(n))
    aa, bb = np.meshgrid(a, b)
    grid = np.tile(np.asarray(ref, float), (aa.size, 1))
    grid[:, ix] = aa.ravel()
    grid[:, iy] = bb.ravel()
    return a, b, aa, bb, grid


def response_surface_grid(fit: FitResult, ix: int, iy: int, ref: np.ndarray, grid_n: int = 41):
    """Prediction grid from ``FitResult.predict``. Returns coded axes and the surface."""
    lo_x, hi_x = _span(fit.Xc[:, ix])
    lo_y, hi_y = _span(fit.Xc[:, iy])
    a, b, aa, bb, grid = _mesh(ref, ix, iy, lo_x, hi_x, lo_y, hi_y, grid_n)
    surface = np.asarray(fit.predict(grid), float).reshape(aa.shape)
    return a, b, surface


@_styled
def response_surfaces(
    fits: dict[str, FitResult],
    responses: list[str] | None = None,
    *,
    ix: int = 0,
    iy: int = 1,
    ref: np.ndarray | None = None,
    grid_n: int = 41,
    style: PublicationStyle | None = None,
) -> plt.Figure:
    """Fitted response surfaces. The height is ``FitResult.predict`` on the coded grid."""
    style = style or PublicationStyle()
    names = [r for r in (responses or list(fits)) if r in fits]
    if not names:
        raise PublicationError("Fit at least one response before drawing response surfaces.")
    sample = fits[names[0]]
    if ix == iy or max(ix, iy) >= sample.k:
        raise PublicationError("Choose two different factors for the response surface.")
    if ref is None:
        ref = sample.reference()
    ref = np.asarray(ref, float)
    letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    held = [j for j in range(sample.k) if j not in (ix, iy)]
    held_txt = ", ".join(f"{_letter(j)} = {ref[j]:.3g}" for j in held) or "no factor held"
    fig = plt.figure(figsize=(style.width, style.height), facecolor="white")
    payload = []
    for p, (letter, name) in enumerate(zip(letters, names), start=1):
        fit = fits[name]
        ax = fig.add_subplot(1, len(names), p, projection="3d")
        a, b, surface = response_surface_grid(fit, ix, iy, ref, grid_n)
        aa, bb = np.meshgrid(a, b)
        ax.plot_surface(aa, bb, surface, cmap="viridis", linewidth=0, antialiased=True, shade=True)
        on_slice = np.ones(len(fit.Xc), dtype=bool)
        for j in held:
            on_slice &= np.abs(fit.Xc[:, j] - ref[j]) <= 1e-6
        if np.any(on_slice):
            ax.scatter(
                fit.Xc[on_slice, ix], fit.Xc[on_slice, iy],
                fit.predict(fit.Xc[on_slice]),
                c=INK, s=12, depthshade=False,
            )
        ax.set_xlabel(f"{_letter(ix)}: {fit.factors[ix].name} (coded)")
        ax.set_ylabel(f"{_letter(iy)}: {fit.factors[iy].name} (coded)")
        ax.set_zlabel(name)
        ax.set_title(f"{letter})  {name}\n{held_txt}", loc="left", color=INK, fontsize=style.font_size)
        ax.grid(False)
        payload.append({"response": name, "x": a.tolist(), "y": b.tolist(), "z": surface.tolist()})
    fig.tight_layout()
    fig.pub = {"kind": "response_surfaces", "ix": ix, "iy": iy, "ref": ref.tolist(), "panels": payload}
    return fig


def desirability_grid(fits, goals, ix: int, iy: int, ref: np.ndarray, grid_n: int = 41):
    """Overall desirability from ``overall_desirability`` on one coded plane."""
    lo_x, hi_x = -1.0, 1.0
    lo_y, hi_y = -1.0, 1.0
    a, b, aa, bb, grid = _mesh(ref, ix, iy, lo_x, hi_x, lo_y, hi_y, grid_n)
    overall, parts = overall_desirability(fits, goals, grid)
    return a, b, np.asarray(overall, float).reshape(aa.shape), {k: np.asarray(v, float) for k, v in parts.items()}


def _fmt_number(value: float) -> str:
    magnitude = abs(float(value))
    if magnitude >= 1000:
        return f"{value:,.1f}"
    if magnitude >= 10:
        return f"{value:.2f}"
    return f"{value:.4g}"


@_styled
def desirability_contour(
    fits: dict[str, FitResult],
    goals: dict,
    factors: list[Factor],
    coded_point: np.ndarray,
    *,
    ix: int = 0,
    iy: int = 1,
    grid_n: int = 41,
    style: PublicationStyle | None = None,
) -> plt.Figure:
    """Desirability on one plane. Other factors stay at the selected coded point."""
    style = style or PublicationStyle()
    if not fits or not goals:
        raise PublicationError("Desirability needs fitted models and optimization goals.")
    coded_point = np.asarray(coded_point, float).reshape(-1)
    if coded_point.size != len(factors):
        raise PublicationError("The selected point does not match the factor list.")
    a, b, overall, _parts = desirability_grid(fits, goals, ix, iy, coded_point, grid_n)
    point_d, point_parts = overall_desirability(fits, goals, coded_point.reshape(1, -1))
    lines = ["Selected point"]
    for j, factor in enumerate(factors):
        actual = float(np.asarray(factor.to_real(coded_point[j])).reshape(-1)[0])
        unit = f" {factor.unit}" if factor.unit else ""
        lines.append(f"{_letter(j)} = {coded_point[j]:.3f} ({_fmt_number(actual)}{unit})")
    predictions = {}
    individuals = {}
    for name, fit in fits.items():
        if name not in goals or goals[name].kind == "none":
            continue
        yhat = float(fit.predict(coded_point.reshape(1, -1))[0])
        predictions[name] = yhat
        d_value = float(point_parts[name][0]) if name in point_parts else float("nan")
        individuals[name] = d_value
        lines.append(f"{name}: {_fmt_number(yhat)}   d = {d_value:.3f}")
    d_overall = float(point_d[0])
    lines.append(f"D = {d_overall:.3f}")
    fig, axes = plt.subplots(1, 2, figsize=(style.width, style.height),
                             gridspec_kw={"width_ratios": [1.35, 1]})
    aa, bb = np.meshgrid(a, b)
    sheet = axes[0].contourf(aa, bb, overall, levels=np.linspace(0, 1, 11), cmap="cividis")
    axes[0].plot(coded_point[ix], coded_point[iy], marker="*", color="white", markeredgecolor=INK,
                 markersize=14, markeredgewidth=0.6, linestyle="none")
    axes[0].set_xlim(-1, 1)
    axes[0].set_ylim(-1, 1)
    axes[0].set_aspect("equal")
    axes[0].set_xlabel(f"{_letter(ix)}: {factors[ix].name} (coded)")
    axes[0].set_ylabel(f"{_letter(iy)}: {factors[iy].name} (coded)")
    held = [j for j in range(len(factors)) if j not in (ix, iy)]
    held_txt = ", ".join(f"{_letter(j)} = {coded_point[j]:.3f}" for j in held)
    axes[0].set_title(f"Overall desirability" + (f", {held_txt}" if held_txt else ""))
    fig.colorbar(sheet, ax=axes[0], fraction=0.046, pad=0.04).set_label("D")
    axes[1].axis("off")
    axes[1].text(0.0, 0.95, "\n".join(lines), va="top", ha="left", fontsize=style.font_size,
                 family="DejaVu Sans", color=INK)
    fig.tight_layout()
    fig.pub = {
        "kind": "desirability",
        "x": a.tolist(),
        "y": b.tolist(),
        "D": overall.tolist(),
        "coded_point": coded_point.tolist(),
        "predictions": predictions,
        "individual_desirability": individuals,
        "overall_desirability": d_overall,
    }
    return fig


def acceptance_plane(fits, criteria, factors, design_Xc, ix, iy, ref, mode: str, *,
                     grid_n: int = 40, design_kind: str | None = None, level: float = 0.95):
    """One acceptance plane from ``evaluate_design_space``."""
    a, b, aa, bb, grid = _mesh(ref, ix, iy, -1.0, 1.0, -1.0, 1.0, grid_n)
    result = rob.evaluate_design_space(
        fits, criteria, grid, design_Xc, factors, mode=mode, level=level, design_kind=design_kind,
    )
    mask = np.asarray(result.confidently_robust, dtype=bool).reshape(aa.shape)
    return a, b, mask, result


@_styled
def acceptance_maps(
    fits,
    criteria,
    factors: list[Factor],
    design_Xc: np.ndarray,
    ref: np.ndarray,
    *,
    ix: int = 0,
    iy: int = 1,
    modes: tuple[str, ...] = (rob.MEAN_MODE, rob.CONSERVATIVE_MODE),
    grid_n: int = 40,
    design_kind: str | None = None,
    style: PublicationStyle | None = None,
) -> plt.Figure:
    """Side-by-side acceptance maps. Colors are the module's confidently-robust mask."""
    style = style or PublicationStyle()
    if not fits or not criteria:
        raise PublicationError("Acceptance maps need fitted models and complete acceptance criteria.")
    ref = np.asarray(ref, float).reshape(-1)
    titles = {rob.MEAN_MODE: "Predicted mean", rob.CONSERVATIVE_MODE: "95% prediction interval"}
    planes = []
    for mode in modes:
        a, b, mask, _result = acceptance_plane(
            fits, criteria, factors, design_Xc, ix, iy, ref, mode,
            grid_n=grid_n, design_kind=design_kind,
        )
        planes.append((mode, titles.get(mode, mode), a, b, mask))
    fig, axes = plt.subplots(1, len(planes), figsize=(style.width, style.height), squeeze=False, sharey=True)
    cmap = ListedColormap([VERMILION, BLUE])
    payload = []
    for ax, (mode, title, a, b, mask) in zip(axes[0], planes):
        aa, bb = np.meshgrid(a, b)
        ax.contourf(aa, bb, mask.astype(float), levels=[-0.5, 0.5, 1.5], cmap=cmap)
        ax.plot(ref[ix], ref[iy], marker="*", color="white", markeredgecolor=INK,
                markersize=13, markeredgewidth=0.6, linestyle="none")
        ax.set_xlim(-1, 1)
        ax.set_ylim(-1, 1)
        ax.set_aspect("equal")
        ax.set_xlabel(f"{_letter(ix)}: {factors[ix].name} (coded)")
        n_ok = int(mask.sum())
        ax.set_title(f"{title}\n{n_ok}/{mask.size} nodes acceptable")
        payload.append({"mode": mode, "x": a.tolist(), "y": b.tolist(), "acceptable": mask.tolist()})
    axes[0, 0].set_ylabel(f"{_letter(iy)}: {factors[iy].name} (coded)")
    held = [j for j in range(len(factors)) if j not in (ix, iy)]
    held_txt = ", ".join(f"{_letter(j)} = {ref[j]:.3f}" for j in held)
    fig.legend(
        handles=[
            Patch(facecolor=BLUE, edgecolor="none", label="Acceptable"),
            Patch(facecolor=VERMILION, edgecolor="none", label="Outside the rule"),
            Line2D([0], [0], marker="*", color="none", markerfacecolor="white", markeredgecolor=INK,
                   markersize=10, label="Reference point"),
        ],
        loc="upper center", ncol=3, frameon=False, bbox_to_anchor=(0.5, 1.02),
    )
    fig.suptitle(f"Simultaneous acceptance" + (f", {held_txt}" if held_txt else ""), y=1.08, fontsize=style.font_size + 1)
    fig.text(
        0.5, -0.02,
        "One factor plane from the robustness module. Not a validated design space.",
        ha="center", va="top", fontsize=style.font_size - 1,
    )
    fig.tight_layout(rect=(0, 0.05, 1, 0.88))
    fig.pub = {"kind": "acceptance_maps", "ref": ref.tolist(), "planes": payload}
    return fig


def _ofat_rows(table: pd.DataFrame) -> list[dict]:
    required = {"Fator", "Mín. aceitável", "Máx. aceitável"}
    if table is None or len(table) == 0 or not required.issubset(table.columns):
        raise PublicationError("OFAT figure needs the boundary table produced by the robustness module.")
    rows = []
    for _, row in table.iterrows():
        rows.append({
            "factor": str(row["Fator"]),
            "low": float(row["Mín. aceitável"]),
            "high": float(row["Máx. aceitável"]),
            "low_coded": float(row["Mín. (codificado)"]) if "Mín. (codificado)" in table.columns else float("nan"),
            "high_coded": float(row["Máx. (codificado)"]) if "Máx. (codificado)" in table.columns else float("nan"),
        })
    return rows


@_styled
def ofat_intervals(
    tables: dict[str, pd.DataFrame],
    factors: list[Factor],
    selected_coded: np.ndarray,
    *,
    primary: str | None = None,
    style: PublicationStyle | None = None,
) -> plt.Figure:
    """Factor-wise intervals taken from ``boundary_table`` output. Nothing is recomputed."""
    style = style or PublicationStyle()
    if not tables:
        raise PublicationError("OFAT figure needs at least one boundary table.")
    key = primary if primary in tables else next(iter(tables))
    parsed = {name: _ofat_rows(frame) for name, frame in tables.items()}
    base = parsed[key]
    by_factor = {row["factor"]: row for row in base}
    same = all(
        len(rows) == len(base) and all(
            np.isclose(a["low"], b["low"]) and np.isclose(a["high"], b["high"])
            for a, b in zip(base, rows)
        )
        for rows in parsed.values()
    )
    selected_coded = np.asarray(selected_coded, float).reshape(-1)
    index = {factor.name: i for i, factor in enumerate(factors)}
    fig, axes = plt.subplots(len(base), 1, figsize=(style.width, style.height), squeeze=False)
    payload = []
    for ax, row in zip(axes[:, 0], base):
        factor = factors[index[row["factor"]]]
        selected = float(np.asarray(factor.to_real(selected_coded[index[row["factor"]]])).reshape(-1)[0])
        ax.plot([row["low"], row["high"]], [0, 0], color=BLUE, lw=6, solid_capstyle="butt", zorder=2)
        if not same:
            for offset, (name, rows) in enumerate(parsed.items()):
                if name == key:
                    continue
                other = next(item for item in rows if item["factor"] == row["factor"])
                ax.plot([other["low"], other["high"]], [0.35 + 0.25 * offset] * 2, lw=2, zorder=2, label=name)
        ax.plot(selected, 0, marker="D", color=VERMILION, markersize=7, zorder=3)
        span = row["high"] - row["low"]
        pad = 0.04 * span if span else 1.0
        ax.set_xlim(row["low"] - pad, row["high"] + pad)
        ax.set_ylim(-0.8, 1.2)
        ax.set_yticks([])
        unit = f" ({factor.unit})" if factor.unit else ""
        ax.set_xlabel(f"{row['factor']}{unit}")
        for side in ("left", "right", "top"):
            ax.spines[side].set_visible(False)
        ax.annotate(
            f"Selected {_fmt_number(selected)}",
            xy=(selected, 0), xytext=(selected, 0.55),
            ha="center", va="bottom", fontsize=style.font_size - 1,
            arrowprops={"arrowstyle": "-", "color": INK, "lw": 0.4},
        )
        payload.append({**row, "selected_actual": selected, "units": factor.unit})
    note = "One factor at a time. These intervals are not a joint region."
    if same and len(parsed) > 1:
        note += " Every supplied assessment table returned the same endpoints."
    fig.text(0.5, -0.02, note, ha="center", va="top", fontsize=style.font_size - 1)
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    fig.pub = {"kind": "ofat", "primary": key, "same_endpoints": same, "intervals": payload}
    return fig


def _interval_columns(frame: pd.DataFrame, prefix: str) -> tuple[str, str]:
    low = [c for c in frame.columns if c.startswith(prefix) and c.endswith("inf")]
    high = [c for c in frame.columns if c.startswith(prefix) and c.endswith("sup")]
    if not low or not high:
        raise PublicationError(f"The operating-point table has no {prefix.strip()} interval columns.")
    return low[0], high[0]


@_styled
def operating_point_assessment(
    summary: pd.DataFrame,
    *,
    style: PublicationStyle | None = None,
) -> plt.Figure:
    """Predicted means, intervals, limits, and reliability copied from ``summary_at_point``."""
    style = style or PublicationStyle()
    required = {"Resposta", "Previsto", "Limite inferior", "Limite superior", "Confiabilidade"}
    if summary is None or len(summary) == 0 or not required.issubset(summary.columns):
        raise PublicationError("Operating-point figure needs the robustness summary table.")
    ci_lo, ci_hi = _interval_columns(summary, "IC ")
    pi_lo, pi_hi = _interval_columns(summary, "IP ")
    fig, axes = plt.subplots(len(summary), 1, figsize=(style.width, style.height), squeeze=False)
    payload = []
    for ax, (_, row) in zip(axes[:, 0], summary.iterrows()):
        low, high = float(row["Limite inferior"]), float(row["Limite superior"])
        ax.axhspan(low, high, color=PALE, zorder=0)
        ax.axhline(low, color=INK, lw=0.6)
        ax.axhline(high, color=INK, lw=0.6)
        predicted = float(row["Previsto"]) if pd.notna(row["Previsto"]) else float("nan")
        record = {
            "response": str(row["Resposta"]),
            "predicted": predicted,
            "ci": [float(row[ci_lo]) if pd.notna(row[ci_lo]) else None,
                   float(row[ci_hi]) if pd.notna(row[ci_hi]) else None],
            "pi": [float(row[pi_lo]) if pd.notna(row[pi_lo]) else None,
                   float(row[pi_hi]) if pd.notna(row[pi_hi]) else None],
            "limits": [low, high],
            "reliability": str(row["Confiabilidade"]),
            "status": str(row["Status"]) if "Status" in summary.columns else "",
        }
        if np.isfinite(predicted) and record["pi"][0] is not None and record["ci"][0] is not None:
            ax.errorbar(
                0.32, predicted,
                yerr=[[predicted - record["pi"][0]], [record["pi"][1] - predicted]],
                fmt="none", ecolor=BLUE, elinewidth=1.2, capsize=4,
            )
            ax.errorbar(
                0.32, predicted,
                yerr=[[predicted - record["ci"][0]], [record["ci"][1] - predicted]],
                fmt="o", color=VERMILION, ecolor=VERMILION, elinewidth=2.2, capsize=5, markersize=5,
            )
            detail = (
                f"Predicted {_fmt_number(predicted)}\n"
                f"95% CI {_fmt_number(record['ci'][0])} to {_fmt_number(record['ci'][1])}\n"
                f"95% PI {_fmt_number(record['pi'][0])} to {_fmt_number(record['pi'][1])}\n"
                f"Reliability: {record['reliability']}"
            )
            if record["status"]:
                detail += f"\nAcceptance: {record['status']}"
            ax.text(0.42, predicted, detail, va="center", ha="left", fontsize=style.font_size - 1)
        else:
            ax.text(0.5, (low + high) / 2, f"{record['response']}: not evaluable", ha="center", va="center")
        pad = 0.08 * (high - low if high > low else 1.0)
        ax.set_ylim(low - pad, high + pad)
        ax.set_xlim(0, 1)
        ax.set_xticks([])
        ax.set_ylabel(str(row["Resposta"]))
        payload.append(record)
    fig.legend(
        handles=[
            Line2D([0], [0], marker="o", color=VERMILION, lw=2.2, label="95% confidence interval"),
            Line2D([0], [0], color=BLUE, lw=1.2, label="95% prediction interval"),
            Patch(facecolor=PALE, edgecolor=INK, label="Acceptance limits"),
        ],
        loc="upper center", ncol=3, frameon=False, bbox_to_anchor=(0.5, 1.02),
    )
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    fig.pub = {"kind": "operating_point", "rows": payload}
    return fig
