"""PDF and Excel reports for saved analyses."""
from __future__ import annotations

import io
from datetime import datetime, timezone

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.models import Analysis

GREEN = colors.HexColor("#14532d")
DISCLAIMER = (
    "TerraYeld 2 estimates are decision-support only. They come from open data "
    "(NASA POWER, FAOSTAT, Sentinel-2) and published agronomic references, carry "
    "uncertainty, and are not a certified soil or yield assessment."
)

KIND_TITLES = {
    "recommendation": "Crop recommendation",
    "yield": "Yield prediction",
    "water": "Water requirement",
    "land": "Land analysis",
}


def _summary_rows(a: Analysis) -> list[tuple[str, str]]:
    o = a.outputs
    if a.kind == "recommendation":
        rows = []
        if o.get("region"):
            rows.append(("Region", f"{o['region']['name']} ({o['region']['zone']})"))
        if o.get("site_used"):
            s = o["site_used"]
            rows.append(("Soil used", f"pH {s['soil_ph']} · ECe {s['soil_ece']} dS/m · {s['soil_texture'].replace('_', ' ')} · {s['elevation_m']} m"))
        return rows + [
            (f"{r['name_en']}", f"{r['score']} / 100 · {r['class']} · plant {r.get('planting_date', '')}")
            for r in o.get("results", [])
        ]
    if a.kind == "yield":
        return [
            ("Crop", o["name_en"]),
            ("Harvest year", str(o["harvest_year"])),
            ("Expected yield", f"{o['yield_t_ha']} t/ha ({o['interval_t_ha'][0]}–{o['interval_t_ha'][1]})"),
            ("Expected production", f"{o['production_t']} t on {o['area_ha']} ha"),
            ("Model", f"{o['model']['name']} {o['model']['version']}"),
        ]
    if a.kind == "water":
        return [
            ("Crop", o["crop_name"]),
            ("Planting date", o["planting_date"]),
            ("Seasonal ET0", f"{o['seasonal_et0_mm']} mm"),
            ("Seasonal crop ET (ETc)", f"{o['seasonal_etc_mm']} mm"),
            ("Net irrigation", f"{o['net_irrigation_mm']} mm"),
            ("Gross irrigation", f"{o['gross_irrigation_mm']} mm = {o['gross_irrigation_m3_per_ha']:,.0f} m³/ha"),
            ("Peak daily ETc", f"{o['peak_daily_etc_mm']} mm/day"),
        ]
    if a.kind == "land":
        rows = [
            ("Scene", f"{o['scene']['id']} ({o['scene']['datetime'][:10]}, {o['scene']['cloud_cover']:.1f}% cloud)"),
            ("Mean NDVI", str(o["ndvi"]["mean"])),
            ("Vegetation cover", f"{o['vegetation_cover'] * 100:.1f}%"),
        ]
        rows += [(c["label"], f"{c['share'] * 100:.1f}%") for c in o["classes"]]
        return rows
    return [(k, str(v)) for k, v in o.items() if not isinstance(v, (list, dict))]


def pdf_report(a: Analysis) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=2 * cm)
    ss = getSampleStyleSheet()
    ss["Title"].textColor = GREEN
    story = [
        Paragraph("TerraYeld 2 · Agricultural Analysis Report", ss["Title"]),
        Paragraph(f"<b>{KIND_TITLES.get(a.kind, a.kind)}</b>: {a.title}", ss["Heading2"]),
        Paragraph(
            f"Created {a.created_at:%Y-%m-%d %H:%M} UTC · Location "
            f"{a.latitude:.4f}, {a.longitude:.4f}" if a.latitude is not None else f"Created {a.created_at:%Y-%m-%d %H:%M} UTC",
            ss["Normal"],
        ),
        Spacer(1, 0.5 * cm),
    ]
    rows = [("Item", "Result")] + _summary_rows(a)
    t = Table(rows, colWidths=[6 * cm, 11 * cm])
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), GREEN),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#d1d5db")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f0fdf4")]),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    story += [t, Spacer(1, 0.5 * cm)]

    notes: list[str] = []
    o = a.outputs
    if a.kind == "recommendation":
        for r in o.get("results", [])[:3]:
            notes += [f"{r['name_en']}: {lim}" for lim in r["limitations"]]
        notes += o.get("advice", [])
    notes += o.get("caveats", [])
    if o.get("method"):
        notes.append(o["method"])
    if notes:
        story.append(Paragraph("Notes and limitations", ss["Heading3"]))
        story += [Paragraph("• " + n, ss["Normal"]) for n in notes]
        story.append(Spacer(1, 0.4 * cm))
    story.append(Paragraph(f"<i>{DISCLAIMER}</i>", ss["Italic"]))
    doc.build(story)
    return buf.getvalue()


def excel_report(analyses: list[Analysis]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Summary"
    header = ["ID", "Type", "Title", "Created (UTC)", "Latitude", "Longitude", "Item", "Result"]
    ws.append(header)
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="14532D")
    for a in analyses:
        for item, result in _summary_rows(a):
            ws.append([a.id, KIND_TITLES.get(a.kind, a.kind), a.title, a.created_at.strftime("%Y-%m-%d %H:%M"), a.latitude, a.longitude, item, result])
    for col, width in zip("ABCDEFGH", [6, 20, 30, 18, 10, 10, 34, 50]):
        ws.column_dimensions[col].width = width

    for a in analyses:
        daily = a.outputs.get("daily") if a.kind == "water" else None
        if daily:
            ds = wb.create_sheet(f"Water {a.id}"[:31])
            keys = list(daily[0])
            ds.append(keys)
            for r in daily:
                ds.append([r[k] for k in keys])
    info = wb.create_sheet("About")
    info.append(["Generated", datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")])
    info.append(["Disclaimer", DISCLAIMER])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
