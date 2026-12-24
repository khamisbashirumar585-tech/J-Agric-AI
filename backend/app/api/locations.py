from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.entities import LocalGovernmentArea, Ward


router = APIRouter(prefix="/locations", tags=["locations"])


class LgaResponse(BaseModel):
    id: str
    name: str
    code: str


class WardResponse(BaseModel):
    id: str
    name: str


@router.get("/lgas", response_model=list[LgaResponse])
def list_lgas(db: Session = Depends(get_db)) -> list[LgaResponse]:
    lgas = db.scalars(
        select(LocalGovernmentArea)
        .where(LocalGovernmentArea.is_active.is_(True))
        .order_by(LocalGovernmentArea.name)
    ).all()
    return [LgaResponse(id=str(lga.id), name=lga.name, code=lga.code) for lga in lgas]


@router.get("/lgas/{lga_id}/wards", response_model=list[WardResponse])
def list_wards(lga_id: UUID, db: Session = Depends(get_db)) -> list[WardResponse]:
    lga = db.get(LocalGovernmentArea, lga_id)
    if lga is None or not lga.is_active:
        raise HTTPException(status_code=404, detail="Local Government Area not found.")
    wards = db.scalars(
        select(Ward).where(Ward.lga_id == lga_id).order_by(Ward.name)
    ).all()
    return [WardResponse(id=str(ward.id), name=ward.name) for ward in wards]
