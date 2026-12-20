"""Excel workbook for one or more saved analyses, with native Excel charts.

Sheets: Summary (one row per analysis), one sheet per analysis (key figures,
data tables and a chart), Regions (all 13 regions), About. Arabic workbooks
are right-to-left.
"""
from __future__ import annotations

import io
from datetime import datetime, timezone

from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from app.ml.regions import REGION_SITES, REGIONS
from app.services import region_profiles
from app.services.reports import (
    YIELD_REGIONAL_CROPS,
    Ctx,
    _summary_rows,
    analysis_region,
    headline,
    method_volumes,
    monthly_water,
    regional_yields,
    stage_water,
    yield_meta,
)

HEAD_FILL = PatternFill("solid", fgColor="14532D")
BAND_FILL = PatternFill("solid", fgColor="F0FDF4")
HL_FILL = PatternFill("solid", fgColor="FEF3C7")
HEAD_FONT = Font(bold=True, color="FFFFFF")
TITLE_FONT = Font(bold=True, size=14, color="14532D")
SUB_FONT = Font(bold=True, size=11, color="1F2937")
MUTED_FONT = Font(italic=True, size=9, color="6B7280")
THIN = Border(bottom=Side(style="thin", color="E5E7EB"))


class SheetWriter:
    def __init__(self, ws, ctx: Ctx):
        self.ws, self.ctx, self.r = ws, ctx, 1
        ws.sheet_view.rightToLeft = ctx.rtl
        ws.sheet_view.showGridLines = False

    def title(self, s: str, sub: str | None = None):
        self.ws.cell(self.r, 1, s).font = TITLE_FONT
        self.r += 1
        if sub:
            self.ws.cell(self.r, 1, sub).font = MUTED_FONT
            self.r += 1
        self.r += 1

    def heading(self, s: str):
        self.ws.cell(self.r, 1, s).font = SUB_FONT
        self.r += 1

    def kv(self, rows: list[tuple[str, object]]):
        for k, v in rows:
            a = self.ws.cell(self.r, 1, k)
            a.font = Font(color="6B7280")
            b = self.ws.cell(self.r, 2, v)
            b.font = Font(bold=True)
            b.alignment = Alignment(vertical="top", horizontal="right" if self.ctx.rtl else "left")
            a.border = b.border = THIN
            self.r += 1
        self.r += 1

    def table(self, header: list[str], rows: list[list], formats: dict[int, str] | None = None,
              highlight: set[int] = frozenset()) -> tuple[int, int]:
        """Write a table; returns (header row, last row)."""
        h = self.r
        for j, name in enumerate(header, 1):
            c = self.ws.cell(h, j, name)
            c.font, c.fill = HEAD_FONT, HEAD_FILL
            c.alignment = Alignment(wrap_text=True, vertical="center")
        for i, row in enumerate(rows):
            rr = h + 1 + i
            for j, v in enumerate(row, 1):
                c = self.ws.cell(rr, j, v)
                if formats and (j - 1) in formats and isinstance(v, (int, float)):
                    c.number_format = formats[j - 1]
                if i in highlight:
                    c.fill = HL_FILL
                elif i % 2:
                    c.fill = BAND_FILL
        self.r = h + len(rows) + 2
        return h, h + len(rows)

    def widths(self, ws_widths: list[float]):
        for j, w in enumerate(ws_widths, 1):
            self.ws.column_dimensions[get_column_letter(j)].width = w

    def chart(self, chart, anchor_col: int = 1, rows_tall: int = 16):
        self.ws.add_chart(chart, f"{get_column_letter(anchor_col)}{self.r}")
        self.r += rows_tall


def _bar(title: str, y_title: str, horizontal=False, width=18.0, height=8.0) -> BarChart:
    ch = BarChart()
    ch.type = "bar" if horizontal else "col"
    ch.title, ch.y_axis.title = title, y_title
    ch.width, ch.height = width, height
    ch.style = 10
    return ch


def _sheet_name(ctx: Ctx, a, used: set[str]) -> str:
    base = f"{a.id} {ctx.t(f'kind.{a.kind}')}"[:31]
    name, n = base, 2
    for ch in '[]:*?/\\':
        name = name.replace(ch, " ")
    while name in used:
        name = f"{base[:28]} {n}"
        n += 1
    used.add(name)
    return name


def _rec_sheet(w: SheetWriter, a):
    ctx, t, o = w.ctx, w.ctx.t, a.outputs
    res = o.get("results", [])
    header = [t("crop"), t("score"), t("class"), t("planting"), t("water_need"), t("season_temp"),
              t("f.temperature"), t("f.salinity"), t("f.ph"), t("f.texture")]
    rows = []
    for r in res:
        f = r.get("factors", {})
        rows.append([ctx.crop(r.get("crop"), r.get("name_en", "")), r["score"], ctx.cls(r["class"]), r.get("planting_date"),
                     r.get("water_need_m3_ha"), r.get("season_temp_c"),
                     f.get("temperature"), f.get("salinity"), f.get("ph"), f.get("texture")])
    w.heading(t("rec.table"))
    h, last = w.table(header, rows, {1: "0.0", 4: "#,##0", 5: "0.0", 6: "0.00", 7: "0.00", 8: "0.00", 9: "0.00"})
    if rows:
        ch = _bar(t("rec.chart"), t("score"), horizontal=True, height=max(7.0, 0.6 * len(rows)))
        ch.add_data(Reference(w.ws, min_col=2, min_row=h, max_row=last), titles_from_data=True)
        ch.set_categories(Reference(w.ws, min_col=1, min_row=h + 1, max_row=last))
        ch.y_axis.scaling.min, ch.y_axis.scaling.max = 0, 100
        ch.legend = None
        w.chart(ch, rows_tall=max(15, int(1.3 * len(rows))))
    notes = []
    for r in res[:3]:
        notes += [f"{r.get('name_en', '')}: {lim}" for lim in r.get("limitations", [])]
    notes += [ctx.note(n) for n in o.get("advice", [])]
    _notes(w, notes + ([ctx.note(o["method"])] if o.get("method") else []))


def _yield_sheet(w: SheetWriter, a):
    t, o = w.ctx.t, a.outputs
    hist = yield_meta().get("saudi_history", {}).get(o.get("crop"), {})
    if hist:
        rows = [[int(y), float(v), None, None, None] for y, v in sorted(hist.items())]
        rows.append([o["harvest_year"], None, o["yield_t_ha"], o["interval_t_ha"][0], o["interval_t_ha"][1]])
        w.heading(t("y.chart"))
        h, last = w.table([t("x.year"), t("y.history"), t("y.forecast"), f"{t('y.range')} min", f"{t('y.range')} max"],
                          rows, {1: "0.00", 2: "0.00", 3: "0.00", 4: "0.00"})
        ch = LineChart()
        ch.title, ch.y_axis.title = t("y.chart"), t("t_ha")
        ch.width, ch.height, ch.style = 18, 8, 12
        ch.add_data(Reference(w.ws, min_col=2, max_col=5, min_row=h, max_row=last), titles_from_data=True)
        ch.set_categories(Reference(w.ws, min_col=1, min_row=h + 1, max_row=last))
        for s in ch.series[1:]:
            s.marker.symbol = "circle"
            s.graphicalProperties.line.noFill = True
        w.chart(ch)
    if o.get("crop") in YIELD_REGIONAL_CROPS:
        vals, _, _ = regional_yields(o["crop"], o.get("national_yield_t_ha"))
        if vals:
            here = analysis_region(a)
            names = list(REGIONS)
            w.heading(t("r.map_yield", crop=w.ctx.crop(o["crop"], short=True)))
            h, last = w.table([t("region"), t("r.yield", crop=w.ctx.crop(o["crop"], short=True))],
                              [[w.ctx.region(r), vals.get(r)] for r in names], {1: "0.00"},
                              {i for i, r in enumerate(names) if r == here})
            ch = _bar(t("r.map_yield", crop=w.ctx.crop(o["crop"], short=True)), t("t_ha"))
            ch.add_data(Reference(w.ws, min_col=2, min_row=h, max_row=last), titles_from_data=True)
            ch.set_categories(Reference(w.ws, min_col=1, min_row=h + 1, max_row=last))
            ch.legend = None
            w.chart(ch)
    _notes(w, o.get("caveats", []))


def _water_sheet(w: SheetWriter, a):
    t, o = w.ctx.t, a.outputs
    daily = o.get("daily") or []
    if daily:
        months = monthly_water(daily, w.ctx.lang)
        w.heading(t("w.chart"))
        h, last = w.table([t("w.month"), f"{t('w.etc')} ({t('mm')})", f"{t('w.eff_rain')} ({t('mm')})", f"{t('w.net')} ({t('mm')})"],
                          [list(m) for m in months], {1: "0.0", 2: "0.0", 3: "0.0"})
        ch = _bar(t("w.chart"), t("mm"))
        ch.add_data(Reference(w.ws, min_col=2, max_col=4, min_row=h, max_row=last), titles_from_data=True)
        ch.set_categories(Reference(w.ws, min_col=1, min_row=h + 1, max_row=last))
        w.chart(ch)
        w.heading(t("w.stage_table"))
        w.table([t("w.stage"), t("w.days"), f"{t('w.etc')} ({t('mm')})", f"{t('w.net')} ({t('mm')})"],
                [[t(f"stage.{s}"), d, e, n] for s, d, e, n in stage_water(daily)], {2: "0.0", 3: "0.0"})
    area = (a.inputs or {}).get("area_ha")
    cur = o.get("irrigation_efficiency")
    vols = method_volumes(o.get("net_irrigation_mm") or 0, area)
    w.heading(t("w.method_table"))
    w.table([t("w.method"), t("w.efficiency"), t("w.per_ha"), t("w.total")],
            [[t(f"m.{m}"), eff, per_ha, total] for m, eff, per_ha, total in vols], {1: "0%", 2: "#,##0", 3: "#,##0"},
            {i for i, v in enumerate(vols) if cur is not None and abs(v[1] - cur) < 1e-6})
    if daily:
        cols = [("date", t("x.date")), ("stage", t("w.stage")), ("kc", t("x.kc")), ("et0_mm", f"ET0 ({t('mm')})"),
                ("etc_mm", f"ETc ({t('mm')})"), ("effective_rain_mm", f"{t('w.eff_rain')} ({t('mm')})"),
                ("net_irrigation_mm", f"{t('w.net')} ({t('mm')})")]
        w.heading(t("x.daily"))
        w.table([c[1] for c in cols],
                [[t(f"stage.{r[k]}") if k == "stage" else r.get(k) for k, _ in cols] for r in daily],
                {2: "0.000", 3: "0.00", 4: "0.00", 5: "0.00", 6: "0.00"})
    _notes(w, [w.ctx.note(n) for n in o.get("caveats", [])])


def _land_sheet(w: SheetWriter, a):
    t, o = w.ctx.t, a.outputs
    classes = o.get("classes", [])
    if classes:
        w.heading(t("l.chart"))
        h, last = w.table([t("class"), "%"], [[t(f"lc.{c['class']}"), round(c["share"] * 100, 2)] for c in classes], {1: "0.0"})
        ch = _bar(t("l.chart"), "%", horizontal=True, height=6)
        ch.add_data(Reference(w.ws, min_col=2, min_row=h, max_row=last), titles_from_data=True)
        ch.set_categories(Reference(w.ws, min_col=1, min_row=h + 1, max_row=last))
        ch.legend = None
        w.chart(ch, rows_tall=13)
    nd = o.get("ndvi") or {}
    w.kv([("NDVI mean", nd.get("mean")), ("NDVI median", nd.get("median")), ("NDVI p90", nd.get("p90"))])
    _notes(w, [o["method"]] if o.get("method") else [])


def _notes(w: SheetWriter, notes: list[str]):
    notes = [n for n in notes if n]
    if not notes:
        return
    w.heading(w.ctx.t("notes"))
    for n in notes:
        c = w.ws.cell(w.r, 1, n)
        c.font = MUTED_FONT
        w.r += 1


SHEETS = {"recommendation": _rec_sheet, "yield": _yield_sheet, "water": _water_sheet, "land": _land_sheet}


def _regions_sheet(w: SheetWriter):
    ctx, t = w.ctx, w.ctx.t
    w.title(t("r.title"), t("r.intro"))
    ylds = {c: regional_yields(c) for c in YIELD_REGIONAL_CROPS}
    meta = yield_meta().get("regional_factors", {})
    header = [t("region"), t("zone"), t("r.site"), t("x.lat"), t("x.lon"), t("elevation"), t("r.ph"),
              t("x.sand"), t("x.silt"), t("r.clay"), t("texture")]
    for c in YIELD_REGIONAL_CROPS:
        header += [t(f"x.{c}_factor"), t(f"x.{c}_yield")]
    rows = []
    for r in REGIONS:
        p = region_profiles.REGION_PROFILES[r]
        s = p.get("soil") or {}
        label, lat, lon = REGION_SITES[r]
        row = [ctx.region(r), ctx.zone(REGIONS[r][1]), ctx.site(label), lat, lon, p["elevation_m"], s.get("ph"),
               s.get("sand"), s.get("silt"), s.get("clay"), ctx.texture(s.get("texture"))]
        for c in YIELD_REGIONAL_CROPS:
            f = meta.get(c, {}).get(r)
            row += [f["factor"] if f else None, ylds[c][0].get(r) if ylds[c][0] else None]
        rows.append(row)
    fmts = {3: "0.00", 4: "0.00", 5: "#,##0", 6: "0.0"}
    for i in range(len(YIELD_REGIONAL_CROPS)):
        fmts[11 + 2 * i] = "0.000"
        fmts[12 + 2 * i] = "0.00"
    h, last = w.table(header, rows, fmts)
    for c, (_vals, year, nat) in ylds.items():
        if year:
            w.ws.cell(w.r, 1, t("r.yield_intro", crop=ctx.crop(c, short=True), year=year, nat=f"{nat:.2f}")).font = MUTED_FONT
            w.r += 1
    w.r += 1
    ch = _bar(t("r.map_elev"), t("elevation"))
    ch.add_data(Reference(w.ws, min_col=6, min_row=h, max_row=last), titles_from_data=True)
    ch.set_categories(Reference(w.ws, min_col=1, min_row=h + 1, max_row=last))
    ch.legend = None
    w.chart(ch)
    if any(v[0] for v in ylds.values()):
        ch = _bar(" / ".join(t(f"x.{c}_yield") for c in YIELD_REGIONAL_CROPS), t("t_ha"))
        for i in range(len(YIELD_REGIONAL_CROPS)):
            ch.add_data(Reference(w.ws, min_col=13 + 2 * i, min_row=h, max_row=last), titles_from_data=True)
        ch.set_categories(Reference(w.ws, min_col=1, min_row=h + 1, max_row=last))
        w.chart(ch)
    w.widths([18, 10, 20, 9, 9, 11, 7, 8, 8, 8, 14, 11, 11, 11, 11, 13, 13])


def build_workbook(analyses: list, ctx: Ctx) -> bytes:
    t = ctx.t
    wb = Workbook()
    ws = wb.active
    ws.title = t("x.summary")[:31]
    sw = SheetWriter(ws, ctx)
    sw.title(f"{t('brand')} · {t('report')}", f"{t('generated')}: {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC")
    rows = []
    for a in analyses:
        region = analysis_region(a)
        rows.append([a.id, t(f"kind.{a.kind}"), ctx.title(a), a.created_at.strftime("%Y-%m-%d %H:%M"), ctx.region(region),
                     a.latitude, a.longitude, headline(a, ctx)])
    sw.table([t("x.id"), t("x.type"), t("x.title"), t("x.created"), t("region"), t("x.lat"), t("x.lon"), t("x.headline")],
             rows, {5: "0.0000", 6: "0.0000"})
    sw.widths([7, 20, 44, 17, 16, 10, 10, 32])
    ws.freeze_panes = "A5"

    used = {ws.title}
    for a in analyses:
        s = wb.create_sheet(_sheet_name(ctx, a, used))
        w = SheetWriter(s, ctx)
        sub = f"{t('created')} {a.created_at:%Y-%m-%d %H:%M} UTC"
        if a.latitude is not None:
            sub += f" · {t('location')} {a.latitude:.4f}, {a.longitude:.4f}"
        w.title(ctx.title(a), sub)
        w.heading(t("key_figures"))
        kv = _summary_rows(a, ctx)
        if a.kind == "recommendation":  # the crop table below lists every crop
            kv = kv[: len(kv) - len((a.outputs or {}).get("results", [])) + 3]
        w.kv(kv)
        fn = SHEETS.get(a.kind)
        if fn:
            fn(w, a)
        w.widths([30, 16, 16, 16, 16, 14, 12, 12, 12, 12])

    rs = wb.create_sheet(t("x.regions")[:31])
    _regions_sheet(SheetWriter(rs, ctx))

    info = wb.create_sheet(t("x.about")[:31])
    iw = SheetWriter(info, ctx)
    iw.title(t("brand"), t("tagline"))
    iw.kv([(t("generated"), datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")),
           (t("x.source"), "NASA POWER · FAOSTAT · GASTAT · Sentinel-2 L2A (Earth Search) · ESA WorldCover · ISRIC SoilGrids 2.0 · Copernicus GLO-30 DEM · Natural Earth"),
           ("", t("disclaimer"))])
    iw.widths([24, 110])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
