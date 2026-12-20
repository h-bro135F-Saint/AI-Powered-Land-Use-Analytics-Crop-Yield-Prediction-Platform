"""Fonts, Arabic shaping, maps and charts for the PDF reports (ReportLab only).

Everything is drawn with ReportLab's own graphics so the serverless bundle
needs no plotting library. Arabic text is shaped (arabic-reshaper) and put in
visual order (python-bidi) one line at a time, because ReportLab draws glyphs
left to right as given.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

from reportlab.graphics.shapes import Circle, Drawing, Group, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

ASSETS = Path(__file__).resolve().parent / "report_assets"
FONT, FONT_BOLD = "PlexArabic", "PlexArabic-Bold"

GREEN = colors.HexColor("#14532d")
GREEN_MID = colors.HexColor("#16a34a")
GREEN_LIGHT = colors.HexColor("#f0fdf4")
SAND = colors.HexColor("#fef3c7")
INK = colors.HexColor("#1f2937")
MUTED = colors.HexColor("#6b7280")
GRID = colors.HexColor("#e5e7eb")
BLUE = colors.HexColor("#2563eb")
AMBER = colors.HexColor("#d97706")

# Sequential greens for choropleths, light to dark.
SEQ = ["#f0fdf4", "#bbf7d0", "#86efac", "#4ade80", "#16a34a", "#166534"]

LAND_COLOURS = {
    "water": "#2563eb", "dense_vegetation": "#15803d", "sparse_vegetation": "#84cc16",
    "built_up": "#78716c", "bare": "#d9b478",
}

CLASS_COLOURS = {
    "Highly Suitable": "#15803d", "Suitable": "#4ade80", "Moderately Suitable": "#facc15",
    "Low Suitability": "#fb923c", "Unsuitable": "#ef4444",
}

_LTR_RUN = re.compile(r"[0-9A-Za-z][0-9A-Za-z.,:\-/ ²³%]*[0-9A-Za-z%²³]|[0-9A-Za-z]")
_ARABIC = re.compile(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")


@lru_cache(maxsize=1)
def register_fonts() -> None:
    from reportlab.lib.fonts import addMapping

    pdfmetrics.registerFont(TTFont(FONT, str(ASSETS / "IBMPlexSansArabic-Regular.ttf")))
    pdfmetrics.registerFont(TTFont(FONT_BOLD, str(ASSETS / "IBMPlexSansArabic-Bold.ttf")))
    addMapping(FONT, 0, 0, FONT)
    addMapping(FONT, 1, 0, FONT_BOLD)
    addMapping(FONT, 0, 1, FONT)
    addMapping(FONT, 1, 1, FONT_BOLD)


def has_arabic(s: str) -> bool:
    return bool(_ARABIC.search(s or ""))


def visual(s: str) -> str:
    """One line of text in the order ReportLab must draw it."""
    if not has_arabic(s):
        return s
    import arabic_reshaper
    from bidi.algorithm import get_display

    # Embed Latin and number runs (dates, coordinates, units) left to right so
    # bidi does not reverse their parts.
    s = _LTR_RUN.sub(lambda m: "\u202a" + m.group(0) + "\u202c", s)
    out = get_display(arabic_reshaper.reshape(s), base_dir="R")
    return out.replace("\u202a", "").replace("\u202c", "")


def wrap_lines(s: str, width: float, font: str, size: float) -> list[str]:
    """Greedy word wrap in logical order (before bidi), so line order stays right."""
    out: list[str] = []
    for para in str(s).split("\n"):
        line = ""
        for word in para.split(" "):
            cand = f"{line} {word}" if line else word
            if line and pdfmetrics.stringWidth(_shape_only(cand), font, size) > width:
                out.append(line)
                line = word
            else:
                line = cand
        out.append(line)
    return out


def _shape_only(s: str) -> str:
    if not has_arabic(s):
        return s
    import arabic_reshaper

    return arabic_reshaper.reshape(s)


def text(x, y, s, size=8, font=FONT, colour=INK, anchor="start") -> String:
    return String(x, y, visual(str(s)), fontName=font, fontSize=size, fillColor=colour, textAnchor=anchor)


@lru_cache(maxsize=1)
def region_shapes() -> dict[str, list[list[list[float]]]]:
    return json.loads((ASSETS / "saudi_regions.json").read_text())["regions"]


BBOX = (34.4, 16.3, 55.8, 32.3)  # lon min, lat min, lon max, lat max


def shade(value: float | None, lo: float, hi: float) -> colors.Color:
    if value is None:
        return colors.HexColor("#f3f4f6")
    f = 0.0 if hi <= lo else (value - lo) / (hi - lo)
    return colors.HexColor(SEQ[min(int(f * len(SEQ)), len(SEQ) - 1)])


def saudi_map(
    width: float,
    highlight: str | None = None,
    point: tuple[float, float] | None = None,
    values: dict[str, float | None] | None = None,
    labels: dict[str, str] | None = None,
    legend_title: str | None = None,
    value_fmt: str = "{:.0f}",
) -> Drawing:
    """Saudi Arabia by region.

    With ``values`` it is a choropleth (darker = higher) labelled with each
    value; otherwise regions are plain and ``highlight`` is filled green.
    ``point`` is (lat, lon) and draws a marker.
    """
    from app.ml.regions import REGIONS

    lon0, lat0, lon1, lat1 = BBOX
    sx = width / (lon1 - lon0)
    legend_h = 26 if values else 0
    height = (lat1 - lat0) * sx + legend_h
    d = Drawing(width, height)

    def xy(lon, lat):
        return (lon - lon0) * sx, (lat - lat0) * sx + legend_h

    vals = [v for v in (values or {}).values() if v is not None]
    lo, hi = (min(vals), max(vals)) if vals else (0, 1)
    for name, rings in region_shapes().items():
        if values is not None:
            fill = shade(values.get(name), lo, hi)
        else:
            fill = colors.HexColor("#86efac") if name == highlight else colors.HexColor("#f5f5f4")
        for ring in rings:
            pts = [c for lon, lat in ring for c in xy(lon, lat)]
            d.add(Polygon(pts, fillColor=fill, strokeColor=colors.HexColor("#a8a29e"), strokeWidth=0.5))
    if highlight and values is not None:
        for ring in region_shapes().get(highlight, []):
            pts = [c for lon, lat in ring for c in xy(lon, lat)]
            d.add(Polygon(pts, fillColor=None, strokeColor=AMBER, strokeWidth=1.6))

    fs = max(5.0, width / 70)
    for name, (_ar, _z, lat, lon) in REGIONS.items():
        x, y = xy(lon, lat)
        lab = (labels or {}).get(name, name)
        if values is not None:
            v = values.get(name)
            dark = v is not None and hi > lo and (v - lo) / (hi - lo) >= 4 / len(SEQ)
            ink = colors.white if dark else INK
            d.add(text(x, y + 1, lab, fs, colour=ink, anchor="middle"))
            d.add(text(x, y - fs, value_fmt.format(v) if v is not None else "–", fs, FONT_BOLD, ink, "middle"))
        elif name == highlight or not point:
            d.add(text(x, y - fs / 3, lab, fs, FONT_BOLD if name == highlight else FONT, INK if name == highlight else MUTED, "middle"))
    if point:
        x, y = xy(point[1], point[0])
        d.add(Circle(x, y, 4.2, fillColor=colors.HexColor("#dc2626"), strokeColor=colors.white, strokeWidth=1.2))
    if values is not None and vals:
        steps = len(SEQ)
        bw = min(26.0, (width - 20) / steps)
        x0 = (width - bw * steps) / 2
        for i, c in enumerate(SEQ):
            d.add(Rect(x0 + i * bw, 8, bw, 7, fillColor=colors.HexColor(c), strokeColor=None))
        d.add(text(x0, 0, value_fmt.format(lo), 6, colour=MUTED, anchor="start"))
        d.add(text(x0 + bw * steps, 0, value_fmt.format(hi), 6, colour=MUTED, anchor="end"))
        if legend_title:
            d.add(text(width / 2, 18, legend_title, 6.5, colour=MUTED, anchor="middle"))
    return d


def _nice_max(v: float) -> tuple[float, float]:
    """Axis top and tick step for values up to v."""
    import math

    if v <= 0:
        return 1.0, 0.25
    mag = 10 ** math.floor(math.log10(v))
    for m in (1, 2, 2.5, 5, 10):
        step = m * mag / 4
        top = step * math.ceil(v / step)
        if top / step <= 5:
            return top, step
    return v, v / 4


def hbar_chart(width: float, rows: list[tuple[str, float, str]], vmax: float = 100, rtl: bool = False, fmt="{:.0f}") -> Drawing:
    """Horizontal bars: (label, value, hex colour)."""
    bar_h, gap = 11, 4
    label_w = width * 0.32
    height = len(rows) * (bar_h + gap) + 14
    d = Drawing(width, height)
    plot_w = width - label_w - 28
    for i in range(0, 5):
        v = vmax * i / 4
        x = width - label_w - plot_w * (v / vmax) if rtl else label_w + plot_w * (v / vmax)
        d.add(Line(x, 10, x, height, strokeColor=GRID, strokeWidth=0.5))
        d.add(text(x, 1, fmt.format(v), 6, colour=MUTED, anchor="middle"))
    for i, (lab, val, col) in enumerate(rows):
        y = height - (i + 1) * (bar_h + gap)
        w = plot_w * max(0.0, min(val, vmax)) / vmax
        if rtl:
            d.add(Rect(width - label_w - w, y, w, bar_h, fillColor=colors.HexColor(col), strokeColor=None))
            d.add(text(width, y + 3, lab, 7.5, anchor="end"))
            d.add(text(width - label_w - w - 3, y + 3, fmt.format(val), 7, FONT_BOLD, anchor="end"))
        else:
            d.add(Rect(label_w, y, w, bar_h, fillColor=colors.HexColor(col), strokeColor=None))
            d.add(text(0, y + 3, lab, 7.5))
            d.add(text(label_w + w + 3, y + 3, fmt.format(val), 7, FONT_BOLD))
    return d


def column_chart(
    width: float,
    height: float,
    categories: list[str],
    series: list[tuple[str, list[float], str]],
    rtl: bool = False,
) -> Drawing:
    """Grouped vertical bars with a legend: series = (name, values, hex)."""
    d = Drawing(width, height)
    left, bottom, top_pad = 30, 16, 18
    plot_w, plot_h = width - left - 6, height - bottom - top_pad
    vmax, step = _nice_max(max([max(v) for _, v, _ in series if v] + [1]))
    n = len(categories)
    group_w = plot_w / max(n, 1)
    bw = group_w * 0.8 / max(len(series), 1)
    y = 0.0
    while y <= vmax + 1e-9:
        py = bottom + plot_h * y / vmax
        d.add(Line(left, py, left + plot_w, py, strokeColor=GRID, strokeWidth=0.5))
        d.add(text(left - 3, py - 2, f"{y:,.0f}", 6, colour=MUTED, anchor="end"))
        y += step
    order = list(range(n))[::-1] if rtl else list(range(n))
    for slot, i in enumerate(order):
        gx = left + slot * group_w + group_w * 0.1
        for j, (_name, vals, col) in enumerate(series):
            h = plot_h * vals[i] / vmax
            d.add(Rect(gx + j * bw, bottom, bw * 0.92, h, fillColor=colors.HexColor(col), strokeColor=None))
        d.add(text(gx + group_w * 0.4, bottom - 9, categories[i], 6.5, colour=MUTED, anchor="middle"))
    lx = left
    for name, _vals, col in series:
        d.add(Rect(lx, height - 10, 8, 7, fillColor=colors.HexColor(col), strokeColor=None))
        d.add(text(lx + 11, height - 9, name, 7))
        lx += 16 + _text_w(name, 7)
    return d


def _text_w(s: str, size: float) -> float:
    return pdfmetrics.stringWidth(visual(s), FONT, size)


def history_chart(
    width: float,
    height: float,
    history: dict[int, float],
    forecast: tuple[int, float, float, float] | None,
    national: tuple[int, float] | None,
    names: tuple[str, str],
) -> Drawing:
    """National yield history line, plus the forecast point with its range."""
    d = Drawing(width, height)
    left, bottom, top_pad = 30, 16, 18
    plot_w, plot_h = width - left - 10, height - bottom - top_pad
    years = sorted(history)
    if forecast:
        years_all = years + [forecast[0]]
    else:
        years_all = years
    x0, x1 = min(years_all), max(years_all)
    top = max(list(history.values()) + ([forecast[3]] if forecast else []))
    vmax, step = _nice_max(top * 1.05)

    def px(yr):
        return left + plot_w * (yr - x0) / max(x1 - x0, 1)

    def py(v):
        return bottom + plot_h * v / vmax

    y = 0.0
    while y <= vmax + 1e-9:
        d.add(Line(left, py(y), left + plot_w, py(y), strokeColor=GRID, strokeWidth=0.5))
        d.add(text(left - 3, py(y) - 2, f"{y:g}", 6, colour=MUTED, anchor="end"))
        y += step
    for yr in years_all:
        if (yr - x0) % 2 == 0 or yr == x1:
            d.add(text(px(yr), bottom - 9, str(yr), 6, colour=MUTED, anchor="middle"))
    g = Group()
    for a, b in zip(years, years[1:]):
        g.add(Line(px(a), py(history[a]), px(b), py(history[b]), strokeColor=GREEN_MID, strokeWidth=1.6))
    for yr in years:
        g.add(Circle(px(yr), py(history[yr]), 1.6, fillColor=GREEN_MID, strokeColor=None))
    d.add(g)
    if national and national[0] != years[-1]:
        d.add(Line(px(years[-1]), py(history[years[-1]]), px(national[0]), py(national[1]), strokeColor=GREEN_MID,
                   strokeWidth=1, strokeDashArray=[2, 2]))
    if forecast:
        yr, v, lo, hi = forecast
        x = px(yr)
        d.add(Line(x, py(lo), x, py(hi), strokeColor=AMBER, strokeWidth=1.4))
        d.add(Line(x - 3, py(lo), x + 3, py(lo), strokeColor=AMBER, strokeWidth=1.4))
        d.add(Line(x - 3, py(hi), x + 3, py(hi), strokeColor=AMBER, strokeWidth=1.4))
        d.add(Circle(x, py(v), 3.2, fillColor=AMBER, strokeColor=colors.white, strokeWidth=0.8))
    d.add(Rect(left, height - 10, 8, 3, fillColor=GREEN_MID, strokeColor=None))
    d.add(text(left + 11, height - 10, names[0], 7))
    lx = left + 24 + _text_w(names[0], 7)
    d.add(Circle(lx + 3, height - 8.5, 3, fillColor=AMBER, strokeColor=None))
    d.add(text(lx + 9, height - 10, names[1], 7))
    return d


def legend_rows(width: float, items: list[tuple[str, str]], rtl: bool = False) -> Drawing:
    """A two-column colour legend: (label, hex)."""
    per_col = (len(items) + 1) // 2
    d = Drawing(width, per_col * 11 + 2)
    col_w = width / 2
    for i, (lab, col) in enumerate(items):
        c, r = divmod(i, per_col)
        y = d.height - (r + 1) * 11
        if rtl:
            x = width - c * col_w
            d.add(Rect(x - 8, y, 8, 7, fillColor=colors.HexColor(col), strokeColor=None))
            d.add(text(x - 11, y, lab, 7, anchor="end"))
        else:
            x = c * col_w
            d.add(Rect(x, y, 8, 7, fillColor=colors.HexColor(col), strokeColor=None))
            d.add(text(x + 11, y, lab, 7))
    return d
