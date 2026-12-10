from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import current_user
from app.database.session import get_db
from app.models import Farm, User
from app.schemas import FarmIn, FarmOut

router = APIRouter(prefix="/api/farms", tags=["farms"])


@router.get("", response_model=list[FarmOut])
def list_farms(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return db.scalars(select(Farm).where(Farm.user_id == user.id).order_by(Farm.id)).all()


@router.post("", response_model=FarmOut, status_code=201)
def create_farm(body: FarmIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    farm = Farm(user_id=user.id, **body.model_dump())
    db.add(farm)
    db.commit()
    db.refresh(farm)
    return farm


@router.delete("/{farm_id}", status_code=204)
def delete_farm(farm_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    farm = db.get(Farm, farm_id)
    if not farm or farm.user_id != user.id:
        raise HTTPException(404, "Farm not found")
    db.delete(farm)
    db.commit()
