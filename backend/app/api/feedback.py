"""In-app feedback: anyone can send it, admins read it."""
import csv
import io
import time
from collections import defaultdict, deque

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import optional_user, require_admin
from app.database.session import get_db
from app.models import Feedback, User
from app.schemas import FeedbackIn, FeedbackOut, FeedbackStatusIn

router = APIRouter(prefix="/api/feedback", tags=["feedback"])

# Per-IP limit on top of the global one, so one visitor cannot flood the inbox.
# The IP is only held in memory for this window and never stored.
SEND_LIMIT, SEND_WINDOW_S = 5, 600
_sent: dict[str, deque] = defaultdict(deque)


def _too_many(ip: str) -> bool:
    now = time.monotonic()
    q = _sent[ip]
    while q and now - q[0] > SEND_WINDOW_S:
        q.popleft()
    if len(q) >= SEND_LIMIT:
        return True
    q.append(now)
    return False


@router.post("", status_code=201)
def send_feedback(body: FeedbackIn, request: Request, db: Session = Depends(get_db), user: User | None = Depends(optional_user)):
    if body.website:  # honeypot filled in: accept quietly, keep nothing
        return {"ok": True}
    if _too_many(request.client.host if request.client else "unknown"):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many requests, slow down.")
    fb = Feedback(
        user_id=user.id if user else None,
        rating=body.rating,
        category=body.category,
        message=body.message.strip(),
        contact=(body.contact or "").strip() or None,
        page=body.page,
        lang=body.lang,
        status="new",
    )
    db.add(fb)
    db.commit()
    return {"ok": True, "id": fb.id}


def _rows(db: Session, limit: int, category: str | None, state: str | None) -> list[FeedbackOut]:
    q = select(Feedback, User).outerjoin(User, Feedback.user_id == User.id).order_by(Feedback.created_at.desc(), Feedback.id.desc())
    if category:
        q = q.where(Feedback.category == category)
    if state:
        q = q.where(Feedback.status == state)
    out = []
    for fb, u in db.execute(q.limit(limit)).all():
        row = FeedbackOut.model_validate(fb)
        row.user_email, row.user_role = (u.email, u.role) if u else (None, None)
        out.append(row)
    return out


@router.get("", response_model=list[FeedbackOut])
def list_feedback(
    limit: int = Query(200, ge=1, le=1000),
    category: str | None = None,
    state: str | None = Query(None, alias="status"),
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    return _rows(db, limit, category, state)


@router.get("/summary")
def feedback_summary(db: Session = Depends(get_db), _: User = Depends(require_admin)):
    total = db.scalar(select(func.count(Feedback.id))) or 0
    new = db.scalar(select(func.count(Feedback.id)).where(Feedback.status == "new")) or 0
    avg = db.scalar(select(func.avg(Feedback.rating)))
    by_cat = dict(db.execute(select(Feedback.category, func.count(Feedback.id)).group_by(Feedback.category)).all())
    return {"total": total, "new": new, "avg_rating": round(float(avg), 2) if avg is not None else None, "by_category": by_cat}


@router.get("/export.csv")
def export_feedback(db: Session = Depends(get_db), _: User = Depends(require_admin)):
    buf = io.StringIO()
    w = csv.writer(buf)
    cols = ["id", "created_at", "rating", "category", "message", "contact", "page", "lang", "status", "user_email", "user_role"]
    w.writerow(cols)
    for r in _rows(db, 100000, None, None):
        w.writerow([getattr(r, c) for c in cols])
    # BOM so Excel opens Arabic text correctly.
    return Response("\ufeff" + buf.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="terrayeld-feedback.csv"'})


@router.patch("/{feedback_id}", response_model=FeedbackOut)
def set_status(feedback_id: int, body: FeedbackStatusIn, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    fb = db.get(Feedback, feedback_id)
    if fb is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Feedback not found")
    fb.status = body.status
    db.commit()
    row = FeedbackOut.model_validate(fb)
    u = db.get(User, fb.user_id) if fb.user_id else None
    row.user_email, row.user_role = (u.email, u.role) if u else (None, None)
    return row
