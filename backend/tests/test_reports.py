"""Report building blocks: Arabic text order, monthly water, regional yields, workbook sheets."""
import io
from datetime import datetime, timezone
from types import SimpleNamespace

from openpyxl import load_workbook

from app.services import report_graphics as g
from app.services import reports


def test_arabic_text_keeps_numbers_and_dates_in_order():
    out = g.visual("تاريخ الإنشاء 2026-12-20 · الموقع 26.3300, 43.9700")
    assert "2026-12-20" in out and "26.3300, 43.9700" in out
    assert g.visual("Plain English 12") == "Plain English 12"


def test_monthly_and_stage_water():
    daily = [
        {"date": f"2027-0{m}-{d:02d}", "stage": "initial" if m == 1 else "mid-season", "etc_mm": 2.0,
         "effective_rain_mm": 0.5, "net_irrigation_mm": 1.5}
        for m in (1, 2) for d in range(1, 11)
    ]
    months = reports.monthly_water(daily, "en")
    assert months == [("Jan", 20.0, 5.0, 15.0), ("Feb", 20.0, 5.0, 15.0)]
    assert reports.monthly_water(daily, "ar")[0][0] == "يناير"
    assert reports.stage_water(daily) == [("initial", 10, 20.0, 15.0), ("mid-season", 10, 20.0, 15.0)]


def test_method_volumes_scale_with_efficiency():
    vols = {m: (per_ha, total) for m, _eff, per_ha, total in reports.method_volumes(450, 10)}
    assert vols["drip"] == (5000, 50000)
    assert vols["surface"] == (7500, 75000)


def test_regional_yields_use_model_metadata(monkeypatch):
    meta = {"saudi_history": {"wheat": {"2023": 6.0, "2024": 6.5}},
            "regional_factors": {"wheat": {"Hail": {"factor": 1.2, "year": 2021}}}}
    monkeypatch.setattr(reports, "yield_meta", lambda: meta)
    vals, year, nat = reports.regional_yields("wheat")
    assert year == 2024 and nat == 6.5 and vals["Hail"] == 7.8 and vals["Riyadh"] is None
    vals, _, _ = reports.regional_yields("wheat", national=5.0)
    assert vals["Hail"] == 6.0
    assert reports.regional_yields("tomato") == ({}, None, None)


def _land_analysis():
    from app.services import land
    import numpy as np

    cls = np.full((50, 50), 4, np.uint8)
    cls[10:30, 10:30] = 1
    return SimpleNamespace(
        id=7, kind="land", title="Land analysis Qassim 26.330, 43.970", latitude=26.33, longitude=43.97,
        created_at=datetime(2026, 12, 20, tzinfo=timezone.utc), inputs={},
        outputs={"scene": {"id": "S2", "datetime": "2026-12-01T00:00:00Z", "cloud_cover": 1.0}, "window_m": 2000,
                 "ndvi": {"mean": 0.2, "median": 0.1, "p90": 0.6}, "vegetation_cover": 0.16,
                 "classes": land.class_shares(cls), "valid_pixel_share": 1.0,
                 "overlay": {"png": land.overlay_png(cls), "bounds": [[26.32, 43.96], [26.34, 43.98]]},
                 "region": {"name": "Qassim", "zone": "central"}, "method": "Index thresholds."},
    )


def test_land_pdf_and_workbook_in_both_languages():
    a = _land_analysis()
    for lang in ("en", "ar"):
        pdf = reports.pdf_report(a, lang)
        assert pdf[:4] == b"%PDF" and len(pdf) > 20_000  # map image and embedded font
        wb = load_workbook(io.BytesIO(reports.excel_report([a], lang)))
        assert len(wb.sheetnames) == 4
        assert wb[wb.sheetnames[0]].sheet_view.rightToLeft is (lang == "ar")
    assert reports.Ctx("ar").title(a).startswith("تحليل")
    assert reports.regions_pdf("ar")[:4] == b"%PDF"
