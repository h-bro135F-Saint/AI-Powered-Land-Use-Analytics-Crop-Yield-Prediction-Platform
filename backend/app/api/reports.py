from collections import Counter

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import current_user, own_analysis
from app.database.session import get_db
from app.models import Analysis, Farm, User
from app.services import reports, yield_service

router = APIRouter(prefix="/api", tags=["reports"])


Lang = Literal["en", "ar"]


class ExcelIn(BaseModel):
    analysis_ids: list[int] = Field(min_length=1, max_length=200)
    lang: Lang = "en"


@router.get("/reports/regions/pdf")
def report_regions_pdf(lang: Lang = Query("en"), user: User = Depends(current_user)):
    """All 13 regions on one page: elevation and regional yield maps, soil and yield table."""
    return Response(
        reports.regions_pdf(lang),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="terrayeld-regions-{lang}.pdf"'},
    )


@router.get("/reports/{analysis_id}/pdf")
def report_pdf(analysis_id: int, lang: Lang = Query("en"), user: User = Depends(current_user), db: Session = Depends(get_db)):
    a = own_analysis(db, user, analysis_id)
    return Response(
        reports.pdf_report(a, lang),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="terrayeld-{a.kind}-{a.id}.pdf"'},
    )


@router.post("/reports/excel")
def report_excel(body: ExcelIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    items = [own_analysis(db, user, i) for i in body.analysis_ids]
    return Response(
        reports.excel_report(items, body.lang),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="terrayeld-analyses.xlsx"'},
    )


@router.get("/dashboard/summary")
def dashboard(user: User = Depends(current_user), db: Session = Depends(get_db)):
    farms = db.scalars(select(Farm).where(Farm.user_id == user.id)).all()
    counts = dict(db.execute(select(Analysis.kind, func.count()).where(Analysis.user_id == user.id).group_by(Analysis.kind)).all())
    recent = db.scalars(select(Analysis).where(Analysis.user_id == user.id).order_by(Analysis.created_at.desc()).limit(8)).all()

    recs = db.scalars(select(Analysis).where(Analysis.user_id == user.id, Analysis.kind == "recommendation")).all()
    top = Counter(a.outputs["results"][0]["name_en"] for a in recs if a.outputs.get("results"))
    scores = [a.outputs["results"][0]["score"] for a in recs if a.outputs.get("results")]
    water = db.scalars(select(Analysis).where(Analysis.user_id == user.id, Analysis.kind == "water")).all()
    return {
        "farms": len(farms),
        "farm_area_ha": round(sum(f.area_hectares or 0 for f in farms), 1),
        "analyses": counts,
        "top_recommended_crops": top.most_common(5),
        "avg_top_suitability": round(sum(scores) / len(scores), 1) if scores else None,
        "avg_gross_irrigation_m3_ha": round(sum(a.outputs["gross_irrigation_m3_per_ha"] for a in water) / len(water)) if water else None,
        "yield_model": yield_service.model_info().get("trained", False),
        "recent": [
            {"id": a.id, "kind": a.kind, "title": a.title, "created_at": a.created_at.isoformat(), "latitude": a.latitude, "longitude": a.longitude}
            for a in recent
        ],
        "farm_points": [{"id": f.id, "name": f.farm_name, "latitude": f.latitude, "longitude": f.longitude} for f in farms],
    }


import os as _os

if _os.environ.get("VERCEL_ENV") == "preview":  # TEMPORARY: preview-only check, removed before merge

    @router.get("/_preview/report-check")
    def _preview_report_check():
        import time

        t0 = time.monotonic()
        pdf = reports.regions_pdf("ar")
        xl = reports.excel_report([], "ar")
        return {"pdf_bytes": len(pdf), "pdf_ok": pdf[:4] == b"%PDF", "xlsx_bytes": len(xl), "xlsx_ok": xl[:2] == b"PK",
                "seconds": round(time.monotonic() - t0, 2)}
