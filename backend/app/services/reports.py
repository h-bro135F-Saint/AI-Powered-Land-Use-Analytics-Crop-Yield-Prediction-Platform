"""PDF and Excel reports for saved analyses, in English or Arabic.

Each PDF has a cover section with key figures and a map of where the analysis
sits in Saudi Arabia, a chart and tables for its kind, notes, and a regional
page comparing all 13 regions. The Excel workbook has a summary sheet, one
sheet per analysis with native Excel charts, a 13-region sheet and an About
sheet. Arabic output uses a right-to-left layout and an Arabic font.
"""
from __future__ import annotations

import base64
import io
import json
from collections import OrderedDict
from datetime import datetime, timezone
from functools import lru_cache

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.platypus import (
    BaseDocTemplate,
    CondPageBreak,
    Flowable,
    Frame,
    Image,
    KeepTogether,
    PageBreak,
    PageTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.core.config import settings
from app.ml.regions import REGION_SITES, REGIONS, nearest_region
from app.models import Analysis
from app.services import region_profiles
from app.services import report_graphics as g
from app.services.crops import CROPS
from app.services.report_i18n import FIXED_NOTES_AR, LANGS, MONTHS, SITES_AR, TEXTURES, tr
from app.services.water import IRRIGATION_EFFICIENCY

KIND_TITLES = {k: tr("en")(f"kind.{k}") for k in ("recommendation", "yield", "water", "land")}
DISCLAIMER = tr("en")("disclaimer")
YIELD_REGIONAL_CROPS = ("wheat", "barley", "date_palm")


# ---------------------------------------------------------------- context ---
class Ctx:
    def __init__(self, lang: str):
        self.lang = lang if lang in LANGS else "en"
        self.t = tr(self.lang)
        self.rtl = self.lang == "ar"

    def crop(self, key: str | None, fallback: str = "", short: bool = False) -> str:
        c = CROPS.get(key or "")
        if not c:
            return fallback or (key or "")
        if self.rtl:
            return c.name_ar
        return c.name_en.split(" (")[0] if short else c.name_en

    def region(self, name: str | None) -> str:
        if not name or name not in REGIONS:
            return name or ""
        return REGIONS[name][0] if self.rtl else name

    def site(self, label: str) -> str:
        return SITES_AR.get(label, label) if self.rtl else label

    def title(self, a) -> str:
        """The analysis title; in Arabic, rebuilt from its parts since saved titles are English."""
        if not self.rtl:
            return a.title
        o = a.outputs or {}
        parts = [self.t(f"kind.{a.kind}")]
        region = analysis_region(a)
        if a.kind == "recommendation" and o.get("results"):
            parts.append(self.region(region))
            parts.append(f"{self.t('rec.top')}: {self.crop(o['results'][0].get('crop'))}")
        elif a.kind == "yield":
            parts += [self.crop(o.get("crop")), self.region(region), f"{_num(o.get('area_ha'))} {self.t('ha')}"]
        elif a.kind == "water":
            parts += [self.crop(o.get("crop")), f"{self.t('planting')} {o.get('planting_date', '')}"]
        else:
            parts.append(self.region(region))
        return " · ".join(p for p in parts if p)

    def zone(self, z: str | None) -> str:
        return self.t(f"zone.{z}") if z else ""

    def texture(self, key: str | None) -> str:
        return TEXTURES[self.lang].get(key or "", (key or "").replace("_", " "))

    def note(self, s: str) -> str:
        return FIXED_NOTES_AR.get(s, s) if self.rtl else s

    def cls(self, c: str) -> str:
        return self.t(f"class.{c}")

    def row(self, cells: list) -> list:
        return cells[::-1] if self.rtl else cells


def _num(v, nd=1, unit=""):
    if v is None:
        return "–"
    s = f"{v:,.{nd}f}" if isinstance(v, (int, float)) else str(v)
    return f"{s} {unit}".strip()


# ---------------------------------------------------------------- text ------
class TextBlock(Flowable):
    """Wrapped text that handles Arabic: shaped, bidi-ordered line by line, right aligned."""

    def __init__(self, s: str, size: float = 9, bold: bool = False, colour=g.INK, align: str | None = None,
                 leading: float | None = None, space_after: float = 0):
        super().__init__()
        self.s = "" if s is None else str(s)
        self.size, self.bold, self.colour = size, bold, colour
        self.font = g.FONT_BOLD if bold else g.FONT
        self.align = align or ("right" if g.has_arabic(self.s) else "left")
        self.leading = leading or size * 1.45
        self.space_after = space_after
        self.lines: list[str] = []

    def wrap(self, aw, ah):
        self.width = aw
        self.lines = g.wrap_lines(self.s, aw, self.font, self.size)
        return aw, len(self.lines) * self.leading + self.space_after

    def draw(self):
        c = self.canv
        c.setFont(self.font, self.size)
        c.setFillColor(self.colour)
        y = len(self.lines) * self.leading - self.size * 1.05 + self.space_after
        for line in self.lines:
            v = g.visual(line)
            if self.align == "right":
                c.drawRightString(self.width, y, v)
            elif self.align == "center":
                c.drawCentredString(self.width / 2, y, v)
            else:
                c.drawString(0, y, v)
            y -= self.leading


def H(ctx: Ctx, s: str, size=13, colour=g.GREEN, space=4) -> Flowable:
    return TextBlock(s, size, True, colour, "right" if ctx.rtl else "left", space_after=space)


def P(ctx: Ctx, s: str, size=8.5, colour=g.INK, bold=False) -> Flowable:
    align = "right" if (ctx.rtl and g.has_arabic(s)) else "left"
    return TextBlock(s, size, bold, colour, align, space_after=2)


def cell(ctx: Ctx, s, bold=False, size=8, colour=g.INK, num=False) -> Flowable:
    s = "" if s is None else str(s)
    if num:
        align = "left" if ctx.rtl else "right"
    else:
        align = "right" if ctx.rtl else "left"
    return TextBlock(s, size, bold, colour, align)


# ---------------------------------------------------------------- tables ----
def data_table(ctx: Ctx, header: list[str], rows: list[list], widths: list[float], numeric: set[int] = frozenset(),
               highlight_rows: set[int] = frozenset()) -> Table:
    data = [ctx.row([cell(ctx, h, True, 7.5, colors.white, i in numeric) for i, h in enumerate(header)])]
    for r in rows:
        data.append(ctx.row([cell(ctx, v, False, 7.5, g.INK, i in numeric) for i, v in enumerate(r)]))
    t = Table(data, colWidths=ctx.row(list(widths)), repeatRows=1)
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), g.GREEN),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, g.GREEN_LIGHT]),
        ("LINEBELOW", (0, 0), (-1, -1), 0.3, g.GRID),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]
    for r in highlight_rows:
        style.append(("BACKGROUND", (0, r + 1), (-1, r + 1), g.SAND))
    t.setStyle(TableStyle(style))
    return t


def kv_table(ctx: Ctx, rows: list[tuple[str, str]], width: float) -> Table:
    lw = width * 0.42
    data = [ctx.row([cell(ctx, k, False, 7.8, g.MUTED), cell(ctx, v, True, 7.8)]) for k, v in rows]
    t = Table(data, colWidths=ctx.row([lw, width - lw]))
    t.setStyle(TableStyle([
        ("LINEBELOW", (0, 0), (-1, -1), 0.3, g.GRID),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
    ]))
    return t


def kpi_row(ctx: Ctx, items: list[tuple[str, str, str]], width: float) -> Table:
    """Tiles of (label, value, sub)."""
    w = width / len(items)
    cells = []
    for label, value, sub in items:
        cells.append([
            cell(ctx, label, False, 7.5, g.MUTED),
            cell(ctx, value, True, 14, g.GREEN),
            cell(ctx, sub, False, 7, g.MUTED),
        ])
    t = Table([ctx.row(cells)], colWidths=[w] * len(items))
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), g.GREEN_LIGHT),
        ("LINEAFTER", (0, 0), (-2, -1), 2, colors.white),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
    ]))
    return t


def side_by_side(ctx: Ctx, left, right, widths: list[float]) -> Table:
    t = Table([ctx.row([left, right])], colWidths=ctx.row(list(widths)))
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                           ("RIGHTPADDING", (0, 0), (-1, -1), 6)]))
    return t


# ---------------------------------------------------------------- data ------
@lru_cache(maxsize=1)
def _yield_meta_cached(path: str, mtime: float) -> dict:
    return json.loads(open(path, encoding="utf-8").read())


def yield_meta() -> dict:
    p = settings.models_dir / "yield_model.json"
    try:
        return _yield_meta_cached(str(p), p.stat().st_mtime)
    except (OSError, ValueError):
        return {}


def regional_yields(crop: str, national: float | None = None) -> tuple[dict[str, float | None], int | None, float | None]:
    """Per-region yield for a crop: national × GASTAT ratio. (values, base year, national)."""
    meta = yield_meta()
    factors = meta.get("regional_factors", {}).get(crop)
    if not factors:
        return {}, None, None
    year = None
    if national is None:
        hist = meta.get("saudi_history", {}).get(crop, {})
        if not hist:
            return {}, None, None
        year = max(int(y) for y in hist)
        national = float(hist[str(year)])
    vals = {r: (round(national * factors[r]["factor"], 2) if r in factors else None) for r in REGIONS}
    return vals, year, national


def analysis_region(a: Analysis) -> str | None:
    r = (a.outputs or {}).get("region")
    if isinstance(r, dict) and r.get("name") in REGIONS:
        return r["name"]
    if a.latitude is not None and a.longitude is not None:
        return nearest_region(a.latitude, a.longitude)
    return None


def monthly_water(daily: list[dict], lang: str) -> list[tuple[str, float, float, float]]:
    """(month label, ETc, effective rain, net irrigation) in season order."""
    acc: OrderedDict[str, list[float]] = OrderedDict()
    for r in daily:
        k = r["date"][:7]
        a = acc.setdefault(k, [0.0, 0.0, 0.0])
        a[0] += r["etc_mm"]
        a[1] += r["effective_rain_mm"]
        a[2] += r["net_irrigation_mm"]
    names = MONTHS.get(lang, MONTHS["en"])
    keys = list(acc)
    dup = len({k[5:] for k in keys}) < len(keys)
    out = []
    for k in keys:
        lab = names[int(k[5:]) - 1] + (f" {k[2:4]}" if dup else "")
        e, rain, net = acc[k]
        out.append((lab, round(e, 1), round(rain, 1), round(net, 1)))
    return out


def stage_water(daily: list[dict]) -> list[tuple[str, int, float, float]]:
    acc: OrderedDict[str, list[float]] = OrderedDict()
    for r in daily:
        a = acc.setdefault(r["stage"], [0, 0.0, 0.0])
        a[0] += 1
        a[1] += r["etc_mm"]
        a[2] += r["net_irrigation_mm"]
    return [(k, int(v[0]), round(v[1], 1), round(v[2], 1)) for k, v in acc.items()]


def method_volumes(net_mm: float, area_ha: float | None) -> list[tuple[str, float, float, float | None]]:
    out = []
    for m, eff in IRRIGATION_EFFICIENCY.items():
        per_ha = net_mm * 10 / eff
        out.append((m, eff, round(per_ha), round(per_ha * area_ha) if area_ha else None))
    return out


# ---------------------------------------------------------------- summary ---
def _summary_rows(a: Analysis, ctx: Ctx | None = None) -> list[tuple[str, str]]:
    """Key figures of an analysis as (item, value) rows."""
    ctx = ctx or Ctx("en")
    t, o = ctx.t, a.outputs or {}
    region = analysis_region(a)
    rows: list[tuple[str, str]] = []
    if region:
        rows.append((t("region"), f"{ctx.region(region)} ({ctx.zone(REGIONS[region][1])})"))
    if a.kind == "recommendation":
        s = o.get("site_used")
        if s:
            rows += [
                (t("soil_ph"), _num(s.get("soil_ph"))),
                (t("soil_ece"), _num(s.get("soil_ece"))),
                (t("texture"), ctx.texture(s.get("soil_texture"))),
                (t("elevation"), _num(s.get("elevation_m"), 0)),
            ]
        rows += [
            (ctx.crop(r.get("crop"), r.get("name_en", "")),
             f"{r['score']} / 100 · {ctx.cls(r['class'])}" + (f" · {t('planting')} {r['planting_date']}" if r.get("planting_date") else ""))
            for r in o.get("results", [])
        ]
    elif a.kind == "yield":
        rows += [
            (t("crop"), ctx.crop(o.get("crop"), o.get("name_en", ""))),
            (t("y.harvest"), str(o.get("harvest_year", ""))),
            (t("y.expected"), f"{_num(o.get('yield_t_ha'), 2)} {t('t_ha')} ({_num(o['interval_t_ha'][0], 2)}–{_num(o['interval_t_ha'][1], 2)})"),
            (t("y.production"), f"{_num(o.get('production_t'))} {t('t')} · {_num(o.get('area_ha'))} {t('ha')}"),
            (t("y.model"), f"{o['model']['name']} {o['model']['version']}"),
        ]
    elif a.kind == "water":
        rows += [
            (t("crop"), ctx.crop(o.get("crop"), o.get("crop_name", ""))),
            (t("planting"), o.get("planting_date", "")),
            (t("w.et0"), _num(o.get("seasonal_et0_mm"), 0, t("mm"))),
            (t("w.etc"), _num(o.get("seasonal_etc_mm"), 0, t("mm"))),
            (t("w.net"), _num(o.get("net_irrigation_mm"), 0, t("mm"))),
            (t("w.gross"), f"{_num(o.get('gross_irrigation_mm'), 0, t('mm'))} = {_num(o.get('gross_irrigation_m3_per_ha'), 0, t('m3_ha'))}"),
            (t("w.peak"), _num(o.get("peak_daily_etc_mm"), 2, t("mm"))),
        ]
    elif a.kind == "land":
        sc = o.get("scene", {})
        rows += [
            (t("l.scene"), f"{sc.get('datetime', '')[:10]} · {t('l.cloud')} {_num(sc.get('cloud_cover'))}%"),
            (t("l.ndvi"), _num((o.get("ndvi") or {}).get("mean"), 3)),
            (t("l.veg"), f"{_num((o.get('vegetation_cover') or 0) * 100)}%"),
        ]
        rows += [(t(f"lc.{c['class']}"), f"{c['share'] * 100:.1f}%") for c in o.get("classes", [])]
    else:
        rows += [(k, str(v)) for k, v in o.items() if not isinstance(v, (list, dict))]
    return rows


def headline(a: Analysis, ctx: Ctx) -> str:
    o, t = a.outputs or {}, ctx.t
    if a.kind == "recommendation" and o.get("results"):
        r = o["results"][0]
        return f"{ctx.crop(r.get('crop'), r.get('name_en'))}: {r['score']} / 100"
    if a.kind == "yield":
        return f"{_num(o.get('yield_t_ha'), 2)} {t('t_ha')} · {_num(o.get('production_t'))} {t('t')}"
    if a.kind == "water":
        return f"{_num(o.get('gross_irrigation_m3_per_ha'), 0)} {t('m3_ha')}"
    if a.kind == "land":
        return f"{t('l.veg')} {_num((o.get('vegetation_cover') or 0) * 100)}%"
    return ""


# ---------------------------------------------------------------- PDF -------
PAGE_W, PAGE_H = A4
MARGIN = 1.6 * cm
CONTENT_W = PAGE_W - 2 * MARGIN


def _doc(buf, ctx: Ctx, title: str) -> BaseDocTemplate:
    g.register_fonts()
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    def chrome(c, doc):
        c.saveState()
        c.setFillColor(g.GREEN)
        c.rect(0, PAGE_H - 1.25 * cm, PAGE_W, 1.25 * cm, stroke=0, fill=1)
        c.setFillColor(colors.white)
        brand, sub = g.visual(ctx.t("brand")), g.visual(title)
        c.setFont(g.FONT_BOLD, 13)
        if ctx.rtl:
            c.drawRightString(PAGE_W - MARGIN, PAGE_H - 0.82 * cm, brand)
            c.setFont(g.FONT, 9)
            c.drawString(MARGIN, PAGE_H - 0.80 * cm, sub)
        else:
            c.drawString(MARGIN, PAGE_H - 0.82 * cm, brand)
            c.setFont(g.FONT, 9)
            c.drawRightString(PAGE_W - MARGIN, PAGE_H - 0.80 * cm, sub)
        c.setFillColor(g.MUTED)
        c.setFont(g.FONT, 7)
        left = g.visual(f"{ctx.t('generated')}: {generated}")
        right = g.visual(f"{ctx.t('page')} {doc.page}")
        if ctx.rtl:
            left, right = right, left
        c.drawString(MARGIN, 0.8 * cm, left)
        c.drawRightString(PAGE_W - MARGIN, 0.8 * cm, right)
        c.setStrokeColor(g.GRID)
        c.line(MARGIN, 1.1 * cm, PAGE_W - MARGIN, 1.1 * cm)
        c.restoreState()

    doc = BaseDocTemplate(buf, pagesize=A4, leftMargin=MARGIN, rightMargin=MARGIN, topMargin=1.8 * cm,
                          bottomMargin=1.5 * cm, title=f"TerraYeld 2 · {title}", author="TerraYeld 2")
    frame = Frame(MARGIN, 1.5 * cm, CONTENT_W, PAGE_H - 3.3 * cm, id="main", leftPadding=0, rightPadding=0)
    doc.addPageTemplates([PageTemplate(id="page", frames=[frame], onPage=chrome)])
    return doc


def _cover(ctx: Ctx, a: Analysis) -> list:
    t = ctx.t
    loc = f" · {t('location')} {a.latitude:.4f}, {a.longitude:.4f}" if a.latitude is not None else ""
    return [
        TextBlock(t(f"kind.{a.kind}"), 9, True, g.GREEN_MID, "right" if ctx.rtl else "left"),
        TextBlock(ctx.title(a), 16, True, g.INK, "right" if ctx.rtl else "left", space_after=2),
        TextBlock(f"{t('created')} {a.created_at:%Y-%m-%d %H:%M} UTC{loc}", 8, False, g.MUTED,
                  "right" if ctx.rtl else "left", space_after=8),
    ]


def _site_block(ctx: Ctx, a: Analysis, rows: list[tuple[str, str]]) -> Table:
    region = analysis_region(a)
    map_w = CONTENT_W * 0.42
    point = (a.latitude, a.longitude) if a.latitude is not None else None
    labels = {r: ctx.region(r) for r in REGIONS}
    m = g.saudi_map(map_w, highlight=region, point=point, labels=labels)
    left = [H(ctx, ctx.t("locator"), 9.5, g.INK, 2), m]
    right = [H(ctx, ctx.t("site"), 9.5, g.INK, 2), kv_table(ctx, rows, CONTENT_W - map_w - 12)]
    return side_by_side(ctx, left, right, [map_w + 12, CONTENT_W - map_w - 12])


def _notes(ctx: Ctx, notes: list[str]) -> list:
    notes = [n for n in notes if n]
    if not notes:
        return []
    out = [Spacer(1, 6), H(ctx, ctx.t("notes"), 10.5, g.INK, 2)]
    shown = [ctx.note(n) for n in notes]
    if ctx.rtl and any(not g.has_arabic(n) for n in shown):
        out.append(P(ctx, ctx.t("notes_en_only"), 7.5, g.MUTED))
    out += [P(ctx, "• " + n if not g.has_arabic(n) else n + " •", 8) for n in shown]
    return out


def _rec_section(ctx: Ctx, a: Analysis) -> list:
    t, o = ctx.t, a.outputs
    res = o.get("results", [])
    top = res[0] if res else {}
    s = o.get("site_used", {})
    region = analysis_region(a)
    story = [kpi_row(ctx, [
        (t("rec.top"), ctx.crop(top.get("crop"), top.get("name_en", "")), ctx.cls(top["class"]) if top else ""),
        (t("rec.score"), f"{top.get('score', '–')}", "/ 100"),
        (t("rec.crops_scored"), str(len(res)), ""),
        (t("region"), ctx.region(region), ctx.zone(REGIONS[region][1]) if region else ""),
    ], CONTENT_W), Spacer(1, 10)]
    site_rows = [
        (t("soil_ph"), _num(s.get("soil_ph"))),
        (t("soil_ece"), _num(s.get("soil_ece"))),
        (t("texture"), ctx.texture(s.get("soil_texture"))),
        (t("elevation"), _num(s.get("elevation_m"), 0)),
        (t("irrigation_eff"), f"{round(100 * o['irrigation_efficiency'])}%" if o.get("irrigation_efficiency") else "–"),
    ]
    if a.latitude is not None:
        site_rows.append((t("location"), f"{a.latitude:.4f}, {a.longitude:.4f}"))
    if o.get("climate_source"):
        site_rows.append((t("climate"), o["climate_source"]))
    story += [_site_block(ctx, a, site_rows), Spacer(1, 10)]
    if res:
        bars = [(ctx.crop(r.get("crop"), r.get("name_en", "")), float(r["score"]), g.CLASS_COLOURS.get(r["class"], "#9ca3af")) for r in res]
        story += [KeepTogether([H(ctx, t("rec.chart"), 10.5, g.INK, 3), g.hbar_chart(CONTENT_W, bars, 100, ctx.rtl)]), Spacer(1, 8)]
        header = [t("crop"), t("score"), t("class"), t("planting"), t("water_need"), t("season_temp"),
                  f"{t('f.temperature')} / {t('f.salinity')} / {t('f.ph')} / {t('f.texture')}"]
        rows = []
        for r in res[:6]:
            f = r.get("factors", {})
            rows.append([
                ctx.crop(r.get("crop"), r.get("name_en", "")), _num(r["score"]), ctx.cls(r["class"]),
                r.get("planting_date", "–"), _num(r.get("water_need_m3_ha"), 0), _num(r.get("season_temp_c")),
                " / ".join(_num(f.get(k), 2) for k in ("temperature", "salinity", "ph", "texture")),
            ])
        w = CONTENT_W
        story += [CondPageBreak(5 * cm), H(ctx, t("rec.table"), 10.5, g.INK, 3),
                  data_table(ctx, header, rows, [w * .19, w * .08, w * .15, w * .13, w * .14, w * .11, w * .20], {1, 4, 5})]
    notes = []
    for r in res[:3]:
        notes += [f"{r.get('name_en', '')}: {lim}" for lim in r.get("limitations", [])]
    notes += o.get("advice", []) + o.get("caveats", []) + ([o["method"]] if o.get("method") else [])
    return story + _notes(ctx, notes)


def _yield_section(ctx: Ctx, a: Analysis) -> list:
    t, o = ctx.t, a.outputs
    lo, hi = o["interval_t_ha"]
    plo, phi = o.get("production_interval_t", [None, None])
    reg = o.get("region", {})
    story = [kpi_row(ctx, [
        (t("y.expected"), f"{_num(o['yield_t_ha'], 2)}", t("t_ha")),
        (t("y.interval"), f"{_num(lo, 2)}–{_num(hi, 2)}", f"{t('t_ha')} · {round(100 * o.get('interval_coverage', 0.8))}%"),
        (t("y.production"), _num(o.get("production_t"), 0), f"{t('t')} · {_num(plo, 0)}–{_num(phi, 0)}"),
        (t("y.harvest"), str(o.get("harvest_year", "")), ctx.crop(o.get("crop"), o.get("name_en", ""))),
    ], CONTENT_W), Spacer(1, 10)]
    m = o.get("model", {})
    test = (m.get("test_metrics") or {}).get("mae")
    base = (m.get("baseline_test_metrics") or {}).get("mae")
    rows = [
        (t("crop"), ctx.crop(o.get("crop"), o.get("name_en", ""))),
        (t("region"), f"{ctx.region(reg.get('name'))} ({ctx.zone(reg.get('zone'))})"),
        (t("y.area"), _num(o.get("area_ha"), 1, t("ha"))),
        (t("y.national"), _num(o.get("national_yield_t_ha"), 2, t("t_ha"))),
        (t("y.regional_factor"), f"× {reg.get('factor', 1)}" + (f" (GASTAT {reg['factor_year']})" if reg.get("factor_year") else "")),
        (t("y.salinity"), f"× {o.get('salinity_adjustment', 1)}"),
        (t("y.model"), f"{m.get('name', '')} {m.get('version', '')}"),
    ]
    if test is not None:
        rows.append((t("y.test"), f"{_num(test, 3)}" + (f" · {t('y.baseline')} {_num(base, 3)}" if base is not None else "")))
    story += [_site_block(ctx, a, rows), Spacer(1, 10)]

    hist = {int(y): float(v) for y, v in yield_meta().get("saudi_history", {}).get(o.get("crop"), {}).items()}
    if hist:
        fc = (o["harvest_year"], o["yield_t_ha"], lo, hi)
        nat = (o["harvest_year"], o["national_yield_t_ha"]) if o.get("national_yield_t_ha") is not None else None
        chart = g.history_chart(CONTENT_W, 165, hist, fc, nat, (t("y.history"), t("y.forecast")))
        story += [KeepTogether([H(ctx, t("y.chart"), 10.5, g.INK, 3), chart])]
    notes = [reg.get("note")] if reg.get("note") else []
    notes += o.get("caveats", [])
    if o.get("method"):
        notes.append(o["method"])
    return story + _notes(ctx, notes)


def _water_section(ctx: Ctx, a: Analysis) -> list:
    t, o = ctx.t, a.outputs
    area = (a.inputs or {}).get("area_ha")
    story = [kpi_row(ctx, [
        (t("w.gross"), _num(o.get("gross_irrigation_m3_per_ha"), 0), t("m3_ha")),
        (t("w.net"), _num(o.get("net_irrigation_mm"), 0), t("mm")),
        (t("w.etc"), _num(o.get("seasonal_etc_mm"), 0), t("mm")),
        (t("w.peak"), _num(o.get("peak_daily_etc_mm"), 1), f"{t('mm')} / day" if not ctx.rtl else "ملم / يوم"),
    ], CONTENT_W), Spacer(1, 10)]
    region = analysis_region(a)
    rows = [
        (t("crop"), ctx.crop(o.get("crop"), o.get("crop_name", ""))),
        (t("planting"), o.get("planting_date", "")),
        (t("w.season"), f"{o.get('season_days', '')} {t('w.days')}"),
        (t("region"), ctx.region(region)),
        (t("w.et0"), _num(o.get("seasonal_et0_mm"), 0, t("mm"))),
        (t("w.eff_rain"), _num(o.get("seasonal_eff_rain_mm"), 0, t("mm"))),
        (t("irrigation_eff"), f"{round(100 * o['irrigation_efficiency'])}%" if o.get("irrigation_efficiency") else "–"),
    ]
    if o.get("gross_irrigation_m3_total"):
        rows.append((t("w.total"), _num(o["gross_irrigation_m3_total"], 0, "m³")))
    if o.get("weather_source"):
        rows.append((t("climate"), o["weather_source"]))
    story += [_site_block(ctx, a, rows), Spacer(1, 10)]
    daily = o.get("daily") or []
    if daily:
        months = monthly_water(daily, ctx.lang)
        chart = g.column_chart(CONTENT_W, 170, [m[0] for m in months], [
            (t("w.etc"), [m[1] for m in months], "#16a34a"),
            (t("w.eff_rain"), [m[2] for m in months], "#60a5fa"),
            (t("w.net"), [m[3] for m in months], "#d97706"),
        ], ctx.rtl)
        story += [KeepTogether([H(ctx, t("w.chart"), 10.5, g.INK, 3), chart]), Spacer(1, 8)]
        w = CONTENT_W
        stage_rows = [[t(f"stage.{s}"), d, _num(e), _num(n)] for s, d, e, n in stage_water(daily)]
        st = data_table(ctx, [t("w.stage"), t("w.days"), f"{t('w.etc')} ({t('mm')})", f"{t('w.net')} ({t('mm')})"],
                        stage_rows, [w * .16, w * .07, w * .13, w * .13], {1, 2, 3})
        net = o.get("net_irrigation_mm") or 0
        cur = o.get("irrigation_efficiency")
        mrows, hl = [], set()
        for i, (mname, eff, per_ha, total) in enumerate(method_volumes(net, area)):
            mrows.append([t(f"m.{mname}"), f"{round(eff * 100)}%", _num(per_ha, 0), _num(total, 0)])
            if cur is not None and abs(eff - cur) < 1e-6:
                hl.add(i)
        mt = data_table(ctx, [t("w.method"), t("w.efficiency"), t("w.per_ha"), t("w.total")], mrows,
                        [w * .14, w * .09, w * .11, w * .12], {1, 2, 3}, hl)
        story += [KeepTogether(side_by_side(ctx, [H(ctx, t("w.stage_table"), 10, g.INK, 3), st],
                                            [H(ctx, t("w.method_table"), 10, g.INK, 3), mt], [w * .5, w * .5]))]
    notes = list(o.get("caveats", [])) + ([o["method"]] if o.get("method") else [])
    return story + _notes(ctx, notes)


def _land_section(ctx: Ctx, a: Analysis) -> list:
    t, o = ctx.t, a.outputs
    sc = o.get("scene", {})
    story = [kpi_row(ctx, [
        (t("l.veg"), f"{_num((o.get('vegetation_cover') or 0) * 100)}%", ""),
        (t("l.ndvi"), _num((o.get("ndvi") or {}).get("mean"), 3), f"p90 {_num((o.get('ndvi') or {}).get('p90'), 3)}"),
        (t("l.valid"), f"{_num((o.get('valid_pixel_share') or 0) * 100, 0)}%", ""),
        (t("l.scene"), sc.get("datetime", "")[:10], f"{t('l.cloud')} {_num(sc.get('cloud_cover'))}%"),
    ], CONTENT_W), Spacer(1, 10)]
    reg = o.get("region", {})
    rows = [
        (t("region"), f"{ctx.region(reg.get('name'))} ({ctx.zone(reg.get('zone'))})" if reg else ctx.region(analysis_region(a))),
        (t("l.scene"), sc.get("id", "")),
        (t("l.window"), f"{_num((o.get('window_m') or 0) / 1000, 1)} km × {_num((o.get('window_m') or 0) / 1000, 1)} km · 10 m"),
    ]
    if a.latitude is not None:
        rows.append((t("location"), f"{a.latitude:.4f}, {a.longitude:.4f}"))
    story += [_site_block(ctx, a, rows), Spacer(1, 10)]

    classes = o.get("classes", [])
    legend = [(t(f"lc.{c['class']}"), g.LAND_COLOURS.get(c["class"], "#9ca3af")) for c in classes]
    png = (o.get("overlay") or {}).get("png")
    img_w = CONTENT_W * 0.45
    if png and png.startswith("data:image/png;base64,"):
        raw = base64.b64decode(png.split(",", 1)[1])
        img = Image(io.BytesIO(raw), width=img_w, height=img_w)
        img.hAlign = "CENTER"
        left = [H(ctx, t("l.map"), 10, g.INK, 3), img, Spacer(1, 4), g.legend_rows(img_w, legend, ctx.rtl)]
    else:
        left = [H(ctx, t("l.map"), 10, g.INK, 3), P(ctx, t("l.map_missing"), 8, g.MUTED), Spacer(1, 4),
                g.legend_rows(img_w, legend, ctx.rtl)]
    bars = [(t(f"lc.{c['class']}"), round(c["share"] * 100, 1), g.LAND_COLOURS.get(c["class"], "#9ca3af")) for c in classes]
    right = [H(ctx, t("l.chart"), 10, g.INK, 3), g.hbar_chart(CONTENT_W - img_w - 14, bars, 100, ctx.rtl, "{:.1f}")]
    story.append(KeepTogether(side_by_side(ctx, left, right, [img_w + 14, CONTENT_W - img_w - 14])))
    return story + _notes(ctx, [o.get("method")] if o.get("method") else [])


def _regional_page(ctx: Ctx, highlight: str | None = None, yield_crop: str | None = None,
                   national: float | None = None) -> list:
    t = ctx.t
    labels = {r: ctx.region(r) for r in REGIONS}
    elev = {r: region_profiles.REGION_PROFILES[r]["elevation_m"] for r in REGIONS}
    story = [H(ctx, t("r.title"), 14, g.GREEN, 3), P(ctx, t("r.intro"), 8, g.MUTED), Spacer(1, 6)]

    crops = [yield_crop] if yield_crop else list(YIELD_REGIONAL_CROPS)
    ylds = {}
    for c in crops:
        vals, year, nat = regional_yields(c, national if c == yield_crop else None)
        if vals:
            ylds[c] = (vals, year, nat)

    map_w = CONTENT_W / 2 - 8
    m1 = [P(ctx, t("r.map_elev"), 8.5, g.INK, True),
          g.saudi_map(map_w, highlight=highlight, values=elev, labels=labels, legend_title=t("elevation"))]
    if yield_crop and yield_crop in ylds:
        c = yield_crop
    elif ylds:
        c = next(iter(ylds))
    else:
        c = None
    if c:
        cname = ctx.crop(c, short=True)
        m2 = [P(ctx, t("r.map_yield", crop=cname), 8.5, g.INK, True),
              g.saudi_map(map_w, highlight=highlight, values=ylds[c][0], labels=labels, legend_title=t("t_ha"),
                          value_fmt="{:.1f}")]
        story.append(side_by_side(ctx, m1, m2, [CONTENT_W / 2, CONTENT_W / 2]))
    else:
        story.append(m1[1])
    story.append(Spacer(1, 6))

    header = [t("region"), t("zone"), t("r.site"), t("elevation"), t("r.ph"), t("texture"), t("r.clay")]
    widths = [.17, .10, .19, .10, .07, .14, .08]
    for cc in ylds:
        header.append(t("r.yield", crop=ctx.crop(cc, short=True)))
        widths.append(.15 if len(ylds) == 1 else .09)
    scale = 1 / sum(widths)
    rows, hl = [], set()
    for i, r in enumerate(REGIONS):
        p = region_profiles.REGION_PROFILES[r]
        soil = p.get("soil") or {}
        row = [ctx.region(r), ctx.zone(REGIONS[r][1]), ctx.site(REGION_SITES[r][0]), _num(p["elevation_m"], 0),
               _num(soil.get("ph")), ctx.texture(soil.get("texture")), _num(soil.get("clay"), 0)]
        for cc in ylds:
            v = ylds[cc][0].get(r)
            row.append(_num(v, 2))
        rows.append(row)
        if r == highlight:
            hl.add(i)
    numeric = {3, 4, 6} | set(range(7, 7 + len(ylds)))
    story.append(data_table(ctx, header, rows, [CONTENT_W * w * scale for w in widths], numeric, hl))
    for cc, (vals, year, nat) in ylds.items():
        story.append(P(ctx, t("r.yield_intro", crop=ctx.crop(cc, short=True), year=year or "", nat=_num(nat, 2)), 7.5, g.MUTED))
    return story


SECTIONS = {"recommendation": _rec_section, "yield": _yield_section, "water": _water_section, "land": _land_section}


def pdf_report(a: Analysis, lang: str = "en") -> bytes:
    ctx = Ctx(lang)
    buf = io.BytesIO()
    doc = _doc(buf, ctx, ctx.t(f"kind.{a.kind}"))
    story = _cover(ctx, a)
    section = SECTIONS.get(a.kind)
    if section:
        story += section(ctx, a)
    else:
        story.append(kv_table(ctx, _summary_rows(a, ctx), CONTENT_W))
    o = a.outputs or {}
    story += [PageBreak()]
    if a.kind == "yield" and o.get("crop") in YIELD_REGIONAL_CROPS:
        story += _regional_page(ctx, analysis_region(a), o["crop"], o.get("national_yield_t_ha"))
    else:
        story += _regional_page(ctx, analysis_region(a))
    story += [Spacer(1, 10), P(ctx, ctx.t("disclaimer"), 7.5, g.MUTED)]
    doc.build(story)
    return buf.getvalue()


def regions_pdf(lang: str = "en") -> bytes:
    ctx = Ctx(lang)
    buf = io.BytesIO()
    doc = _doc(buf, ctx, ctx.t("overview"))
    story = [TextBlock(ctx.t("overview"), 16, True, g.INK, "right" if ctx.rtl else "left", space_after=6)]
    story += _regional_page(ctx)
    story += [Spacer(1, 10), P(ctx, ctx.t("disclaimer"), 7.5, g.MUTED)]
    doc.build(story)
    return buf.getvalue()


# ---------------------------------------------------------------- Excel -----
def excel_report(analyses: list[Analysis], lang: str = "en") -> bytes:
    from app.services.report_excel import build_workbook

    return build_workbook(analyses, Ctx(lang))
