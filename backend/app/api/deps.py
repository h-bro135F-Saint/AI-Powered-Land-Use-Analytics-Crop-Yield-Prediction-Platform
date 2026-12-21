from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import decode_token
from app.database.session import get_db
from app.models import Analysis, User

oauth2 = OAuth2PasswordBearer(tokenUrl="/api/auth/token")
oauth2_optional = OAuth2PasswordBearer(tokenUrl="/api/auth/token", auto_error=False)


def current_user(token: str = Depends(oauth2), db: Session = Depends(get_db)) -> User:
    try:
        payload = decode_token(token)
        user = db.get(User, int(payload["sub"]))
    except Exception:
        user = None
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token", headers={"WWW-Authenticate": "Bearer"})
    return user


def optional_user(token: str | None = Depends(oauth2_optional), db: Session = Depends(get_db)) -> User | None:
    """The logged-in user, or None for visitors (a bad token also gives None)."""
    if not token:
        return None
    try:
        return db.get(User, int(decode_token(token)["sub"]))
    except Exception:
        return None


def is_admin(user: User) -> bool:
    admins = {e.strip().lower() for e in settings.admin_emails}
    return user.role == "admin" or user.email.lower() in admins


def require_admin(user: User = Depends(current_user)) -> User:
    if not is_admin(user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Not allowed for your role")
    return user


def require_role(*roles: str):
    def check(user: User = Depends(current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Not allowed for your role")
        return user

    return check


def own_analysis(db: Session, user: User, analysis_id: int, kind: str | None = None) -> Analysis:
    a = db.get(Analysis, analysis_id)
    if a is None or (a.user_id != user.id and user.role != "admin") or (kind and a.kind != kind):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Analysis not found")
    return a


def save_analysis(db: Session, user: User, kind: str, title: str, body, outputs: dict, model_version: str | None = None) -> Analysis:
    a = Analysis(
        user_id=user.id,
        farm_id=getattr(body, "farm_id", None),
        kind=kind,
        title=title,
        latitude=getattr(body, "latitude", None),
        longitude=getattr(body, "longitude", None),
        inputs=body.model_dump(mode="json", exclude={"save"}),
        outputs=outputs,
        model_version=model_version,
    )
    db.add(a)
    db.commit()
    db.refresh(a)
    return a
