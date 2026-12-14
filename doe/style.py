"""Chart appearance: global style (fonts, colors, palettes) and per-chart overrides (titles, colors)."""
from __future__ import annotations

import re
import threading

import numpy as np
import plotly.colors as pcol
import plotly.graph_objects as go


COLORSCALES = ["Viridis", "Plasma", "Inferno", "Magma", "Cividis", "Turbo", "Jet", "Rainbow", "Portland", "Hot",
               "Blackbody", "Electric", "Bluered", "RdBu", "RdYlBu", "RdYlGn", "Spectral", "Picnic", "Blues",
               "Greens", "Reds", "Greys", "YlOrRd", "YlGnBu", "Earth", "Thermal", "Haline", "Ice", "IceFire",
               "Balance", "Tealrose", "Sunset", "Agsunset"]
PALETTES = ["Plotly", "D3", "G10", "T10", "Set1", "Set2", "Dark2", "Bold", "Vivid", "Safe", "Pastel", "Prism",
            "Antique", "Alphabet", "Dark24", "Light24"]
FONTS = ["Arial", "Helvetica", "Times New Roman", "Georgia", "Garamond", "Calibri", "Cambria", "Verdana", "Tahoma",
         "Trebuchet MS", "Segoe UI", "Courier New", "Consolas"]
TEMPLATES = ["plotly_white", "simple_white", "plotly", "ggplot2", "seaborn", "presentation", "plotly_dark", "none"]
EXPORT_FORMATS = ["png", "svg", "jpeg", "webp"]

DEFAULT_STYLE = {
    "colorscale": "Viridis", "reverse_scale": False, "desir_scale": "RdYlGn", "contour_labels": True,
    "palette": "Plotly", "sig_color": "#d62728", "ns_color": "#1f77b4", "point_color": "#d62728",
    "ref_color": "#555555",
    "font_family": "Arial", "font_color": "#2a2a2a", "font_size": 13,
    "title_size": 17, "title_color": "#2a2a2a", "title_bold": False,
    "axis_title_size": 14, "axis_title_color": "#2a2a2a", "axis_title_bold": False,
    "tick_size": 12, "tick_color": "#444444",
    "axis_color": "#444444", "axis_width": 1, "show_axis_line": True, "mirror": False, "ticks_outside": True,
    "grid": True, "grid_color": "#e5e5e5",
    "template": "plotly_white", "custom_bg": False, "plot_bg": "#ffffff", "paper_bg": "#ffffff",
    "marker_size": 9, "line_width": 3,
    "export_format": "png", "export_scale": 3,
}

_local = threading.local()


def set_style(values: dict) -> None:
    _local.style = {**DEFAULT_STYLE, **{k: v for k, v in values.items() if k in DEFAULT_STYLE}}


def S(key: str):
    return getattr(_local, "style", DEFAULT_STYLE).get(key, DEFAULT_STYLE[key])


def colorscale(kind: str = "response") -> str:
    name = S("desir_scale") if kind == "desirability" else S("colorscale")
    return name + ("_r" if S("reverse_scale") and kind != "desirability" else "")


def palette() -> list[str]:
    return [to_hex(c) for c in getattr(pcol.qualitative, S("palette"), pcol.qualitative.Plotly)]


def colorscale_sample(name: str, n: int = 8) -> list[str]:
    """n hex colors sampled along a continuous Plotly colorscale (empty name → [])."""
    if not name:
        return []
    try:
        return [to_hex(c) for c in pcol.sample_colorscale(name, n)]
    except (ValueError, TypeError, AttributeError):
        return ["#888888"] * n


def qualitative_sample(name: str, n: int = 8) -> list[str]:
    """First n hex colors from a Plotly qualitative palette."""
    if not name:
        return []
    seq = getattr(pcol.qualitative, name, None) or pcol.qualitative.Plotly
    return [to_hex(c) for c in list(seq)[:n]]


def _color_square_emoji(hex_color: str) -> str:
    """Nearest colored-square emoji for a hex color (usable inside Streamlit selectbox labels)."""
    h = to_hex(hex_color)
    r, g, b = int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16)
    mx, mn = max(r, g, b), min(r, g, b)
    if mx < 45:
        return "⬛"
    if mn > 220:
        return "⬜"
    if mx - mn < 28:
        return "⬛" if mx < 140 else "⬜"
    # Hue in degrees (HSV-like).
    if mx == r:
        hue = (60 * ((g - b) / max(mx - mn, 1)) + 360) % 360
    elif mx == g:
        hue = 60 * ((b - r) / max(mx - mn, 1)) + 120
    else:
        hue = 60 * ((r - g) / max(mx - mn, 1)) + 240
    if hue < 20 or hue >= 340:
        return "🟥"
    if hue < 45:
        return "🟧"
    if hue < 70:
        return "🟨"
    if hue < 160:
        return "🟩"
    if hue < 255:
        return "🟦"
    if hue < 310:
        return "🟪"
    return "🟥"


def palette_option_label(
    name: str,
    *,
    kind: str = "colorscale",
    empty: str | None = None,
    n: int = 6,
) -> str:
    """Selectbox label with a color swatch prefix, then the palette name."""
    if not name:
        return empty if empty is not None else ("(default)")
    colors = colorscale_sample(name, n) if kind == "colorscale" else qualitative_sample(name, n)
    if not colors:
        return name
    return f"{''.join(_color_square_emoji(c) for c in colors)}  {name}"


def palette_swatch_html(name: str, *, kind: str = "colorscale", n: int = 24, height: int = 14) -> str:
    """HTML strip of the palette (for a precise preview under the selectbox)."""
    if not name:
        return ""
    colors = colorscale_sample(name, n) if kind == "colorscale" else qualitative_sample(name, min(n, 12))
    if not colors:
        return ""
    cells = "".join(
        f'<span style="flex:1;background:{c};min-width:4px;height:{height}px;"></span>' for c in colors
    )
    return (
        f'<div style="display:flex;width:100%;border:1px solid #ccc;border-radius:3px;'
        f'overflow:hidden;margin:0.15rem 0 0.35rem 0;">{cells}</div>'
    )


_NAMED = {"red": "#ff0000", "black": "#000000", "white": "#ffffff", "gray": "#808080", "grey": "#808080",
          "blue": "#0000ff", "green": "#008000", "orange": "#ffa500"}


def to_hex(color, default: str = "#1f77b4") -> str:
    if not isinstance(color, str):
        return default
    c = color.strip().lower()
    if re.fullmatch(r"#[0-9a-f]{6}", c):
        return c
    if re.fullmatch(r"#[0-9a-f]{3}", c):
        return "#" + "".join(ch * 2 for ch in c[1:])
    m = re.match(r"rgba?\(([\d.]+),\s*([\d.]+),\s*([\d.]+)", c)
    if m:
        return "#" + "".join(f"{int(float(v)):02x}" for v in m.groups())
    return _NAMED.get(c, default)


def rgba(color: str, alpha: float) -> str:
    h = to_hex(color)
    return f"rgba({int(h[1:3], 16)},{int(h[3:5], 16)},{int(h[5:7], 16)},{alpha})"


# --------------------------------------------------------------------------- #
# Global style
# --------------------------------------------------------------------------- #
def _font(size_key: str, color_key: str, bold_key: str | None = None) -> dict:
    f = dict(family=S("font_family"), size=S(size_key), color=S(color_key))
    if bold_key:
        f["weight"] = "bold" if S(bold_key) else "normal"
    return f


def apply_global(fig: go.Figure) -> go.Figure:
    title_font = _font("title_size", "title_color", "title_bold")
    axis_font = _font("axis_title_size", "axis_title_color", "axis_title_bold")
    tick_font = _font("tick_size", "tick_color")
    fig.update_layout(template=S("template"), title_font=title_font,
                      font=dict(family=S("font_family"), size=S("font_size"), color=S("font_color")))
    if S("custom_bg"):
        fig.update_layout(plot_bgcolor=S("plot_bg"), paper_bgcolor=S("paper_bg"))
    axis = dict(title_font=axis_font, tickfont=tick_font, showline=S("show_axis_line"), linecolor=S("axis_color"),
                linewidth=S("axis_width"), mirror=S("mirror"), showgrid=S("grid"), gridcolor=S("grid_color"),
                ticks="outside" if S("ticks_outside") else "", tickcolor=S("axis_color"))
    fig.update_xaxes(**axis)
    fig.update_yaxes(**axis)
    if _scenes(fig):
        scene_axis = dict(title_font=axis_font, tickfont=tick_font, gridcolor=S("grid_color"),
                          linecolor=S("axis_color"), showgrid=S("grid"))
        fig.update_scenes(xaxis=scene_axis, yaxis=scene_axis, zaxis=scene_axis)
    for tr in fig.data:
        if tr.type in ("contour", "surface", "heatmap") and tr.colorbar is not None:
            tr.colorbar.title.font = axis_font
            tr.colorbar.tickfont = tick_font
    for a in fig.layout.annotations:
        a.font.family = S("font_family")
        if a.font.color is None:
            a.font.color = S("axis_title_color")
    return fig


def plot_config(filename: str) -> dict:
    """Plotly config: titles, axis titles, legend and annotations editable with a click on the chart."""
    return {
        "displaylogo": False,
        "edits": {"titleText": True, "axisTitleText": True, "legendText": True, "legendPosition": True,
                  "annotationText": True, "annotationPosition": True, "colorbarTitleText": True,
                  "colorbarPosition": True},
        "toImageButtonOptions": {"format": S("export_format"), "scale": S("export_scale"),
                                 "filename": re.sub(r"[^\w-]+", "_", filename)},
    }


# --------------------------------------------------------------------------- #
# Per-chart overrides
# --------------------------------------------------------------------------- #
def _axis_names(fig: go.Figure, pattern: str) -> list[str]:
    lay = fig.layout.to_plotly_json()
    names = [k for k in lay if re.fullmatch(pattern, k)]
    return sorted(names, key=lambda s: (len(s), s))


def _scenes(fig: go.Figure) -> list[str]:
    """3D scenes actually used by a trace (the template alone does not count)."""
    used = {getattr(tr, "scene", None) or "scene" for tr in fig.data if tr.type in ("surface", "scatter3d", "mesh3d")}
    return sorted(used, key=lambda s: (len(s), s))


def text_slots(fig: go.Figure) -> list[tuple[str, str, str]]:
    """Editable texts of a chart: (slot id, label, current text)."""
    slots = [("title", ("Chart title"), fig.layout.title.text or "")]
    cartesian = any(tr.type not in ("surface", "scatter3d", "mesh3d") for tr in fig.data)
    for ax in _axis_names(fig, r"[xy]axis\d*") if cartesian else []:
        a = fig.layout[ax]
        if a.visible is False:
            continue
        text = a.title.text or ""
        if text or ax in ("xaxis", "yaxis"):
            num = ax[5:]
            lab = ("Axis title ") + ax[0].upper() + (f" ({num})" if num else "")
            slots.append((f"ax:{ax}", lab, text))
    for sc in _scenes(fig):
        for ax in ("xaxis", "yaxis", "zaxis"):
            a = fig.layout[sc][ax]
            if a.visible is not False:
                slots.append((f"sc:{sc}:{ax}", ("Axis title ") + ax[0].upper(),
                              a.title.text or ""))
    for i, tr in enumerate(fig.data):
        if tr.type in ("contour", "surface", "heatmap") and tr.showscale is not False:
            slots.append((f"cb:{i}", ("Color bar title"),
                          (tr.colorbar.title.text or "") if tr.colorbar else ""))
    show_legend = fig.layout.showlegend is not False
    for i, tr in enumerate(fig.data):
        if show_legend and tr.name and tr.showlegend is not False and tr.meta != "frame":
            slots.append((f"nm:{i}", ("Legend: ") + str(tr.name)[:30], str(tr.name)))
    for i, a in enumerate(fig.layout.annotations):
        if a.text:
            plain = re.sub(r"<[^>]+>", " ", a.text).strip()
            slots.append((f"an:{i}", ("Text: ") + plain[:30], a.text))
    return slots


def _is_array(v) -> bool:
    return isinstance(v, (list, tuple, np.ndarray))


def color_slots(fig: go.Figure) -> list[tuple[str, str, str]]:
    """Editable colors: one per bar / marked point (array colors) or one per series."""
    slots = []
    for i, tr in enumerate(fig.data):
        if tr.meta == "frame" or tr.type in ("contour", "surface", "heatmap"):
            continue
        if tr.type in ("scatter", "scatter3d") and tr.mode == "text":
            continue
        mc = tr.marker.color if hasattr(tr, "marker") else None
        if tr.type == "bar" or _is_array(mc):
            n = len(tr.x if tr.x is not None else tr.y)
            colors = list(mc) if _is_array(mc) else [mc] * n
            if tr.type == "bar":
                labels = tr.y if tr.orientation == "h" else tr.x
            else:
                labels = tr.text if _is_array(tr.text) else tr.x
            for j in range(n):
                slots.append((f"pc:{i}:{j}", str(labels[j])[:28], to_hex(colors[j])))
            continue
        line = getattr(tr, "line", None)
        color = (line.color if line is not None and line.color else None) or mc
        name = tr.name or (f"Series {i + 1}")
        slots.append((f"tc:{i}", str(name)[:28], to_hex(color)))
    if fig.layout.shapes:
        slots.append(("sh", ("Reference lines"), to_hex(fig.layout.shapes[0].line.color,
                                                                                 S("ref_color"))))
    return slots


def has_colorscale(fig: go.Figure) -> bool:
    return any(tr.type in ("contour", "surface", "heatmap") for tr in fig.data)


def _set_font_size(font, size: int) -> None:
    if font is not None:
        font.size = size


def _apply_font_size(fig: go.Figure, which: str, size: int) -> None:
    """Per-chart font size. ``which`` is title, axis, tick or text."""
    size = max(6, min(int(size), 48))
    if which == "title":
        _set_font_size(fig.layout.title.font, size)
        return
    if which == "axis":
        for name in _axis_names(fig, r"[xy]axis\d*"):
            _set_font_size(fig.layout[name].title.font, size)
        for sc in _scenes(fig):
            for ax in ("xaxis", "yaxis", "zaxis"):
                _set_font_size(fig.layout[sc][ax].title.font, size)
        for tr in fig.data:
            if tr.type in ("contour", "surface", "heatmap") and tr.colorbar is not None:
                _set_font_size(tr.colorbar.title.font, size)
        return
    if which == "tick":
        for name in _axis_names(fig, r"[xy]axis\d*"):
            _set_font_size(fig.layout[name].tickfont, size)
        for sc in _scenes(fig):
            for ax in ("xaxis", "yaxis", "zaxis"):
                _set_font_size(fig.layout[sc][ax].tickfont, size)
        for tr in fig.data:
            if tr.type in ("contour", "surface", "heatmap") and tr.colorbar is not None:
                _set_font_size(tr.colorbar.tickfont, size)
        return
    if which == "text":
        _set_font_size(fig.layout.font, size)
        if fig.layout.legend is not None:
            _set_font_size(fig.layout.legend.font, size)
        for ann in fig.layout.annotations:
            _set_font_size(ann.font, size)


def apply_overrides(fig: go.Figure, ov: dict) -> go.Figure:
    for slot, value in ov.items():
        kind, *rest = slot.split(":")
        try:
            if kind == "title":
                fig.update_layout(title_text=value)
            elif kind == "ax":
                fig.layout[rest[0]].title.text = value
            elif kind == "sc":
                fig.layout[rest[0]][rest[1]].title.text = value
            elif kind == "cb":
                fig.data[int(rest[0])].colorbar.title.text = value
            elif kind == "nm":
                fig.data[int(rest[0])].name = value
            elif kind == "an":
                fig.layout.annotations[int(rest[0])].text = value
            elif kind == "pc":
                tr, j = fig.data[int(rest[0])], int(rest[1])
                n = len(tr.x if tr.x is not None else tr.y)
                mc = tr.marker.color
                colors = list(mc) if _is_array(mc) else [mc] * n
                colors[j] = value
                tr.marker.color = colors
            elif kind == "tc":
                tr = fig.data[int(rest[0])]
                if getattr(tr, "line", None) is not None:
                    tr.line.color = value
                if hasattr(tr, "marker") and not _is_array(tr.marker.color):
                    tr.marker.color = value
                if getattr(tr, "fill", None) in ("toself", "tonexty", "tozeroy"):
                    tr.fillcolor = rgba(value, 0.15)
                if getattr(tr, "error_y", None) is not None and tr.error_y.array is not None:
                    tr.error_y.color = value
            elif kind == "sh":
                for s in fig.layout.shapes:
                    s.line.color = value
            elif kind == "cs" and value:
                rev = ov.get("csr", False)
                for tr in fig.data:
                    if tr.type in ("contour", "surface", "heatmap"):
                        tr.colorscale = value + ("_r" if rev else "")
            elif kind == "csr" and value and not ov.get("cs"):
                for tr in fig.data:
                    if tr.type in ("contour", "surface", "heatmap") and tr.colorscale:
                        tr.colorscale = [[1 - s, c] for s, c in reversed(tr.colorscale)]
            elif kind == "h" and value is not None and value != "":
                # Clamp: a corrupted/tiny height flattens Plotly charts in Streamlit columns.
                h = int(float(value))
                fig.update_layout(height=max(200, min(h, 2000)))
            elif kind == "w" and value not in (None, "", 0):
                w = int(float(value))
                if w > 0:
                    fig.update_layout(width=max(320, min(w, 2400)))
            elif kind in ("fs_title", "fs_axis", "fs_tick", "fs_text") and value not in (None, ""):
                _apply_font_size(fig, kind[3:], int(float(value)))
        except (IndexError, KeyError, ValueError, TypeError, AttributeError):
            continue
    return fig
