from datetime import date, datetime, time, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.dependencies import require_roles
from app.core.audit import record_audit
from app.core.database import get_db
from app.models.entities import (
    Complaint,
    ComplaintStatus,
    ExtensionOfficer,
    FarmerProfile,
    LocalGovernmentArea,
    User,
    UserRole,
    Ward,
)


router = APIRouter(prefix="/administration", tags=["administration"])

PENDING = (ComplaintStatus.SUBMITTED, ComplaintStatus.UNDER_REVIEW, ComplaintStatus.ASSIGNED)
INVESTIGATING = (ComplaintStatus.INVESTIGATION_IN_PROGRESS, ComplaintStatus.ACTION_REQUIRED)


class SummaryResponse(BaseModel):
    scope: str
    lga_id: str | None
    lga_name: str | None
    registered_farmers: int
    complaints: int
    pending_complaints: int
    investigations: int
    resolved_complaints: int
    extension_officers: int
    complaints_by_category: dict[str, int]
    complaints_by_status: dict[str, int]


class LgaSummaryResponse(BaseModel):
    lga_id: str
    lga_name: str
    is_active: bool
    farmers: int
    complaints: int
    resolved: int


class LgaActivation(BaseModel):
    is_active: bool


def authorized_lga(db: Session, current_user: User) -> UUID | None:
    if current_user.role in {UserRole.STATE_ADMIN, UserRole.SUPER_ADMIN}:
        return None
    if current_user.role != UserRole.LGA_ADMIN:
        raise HTTPException(status_code=403, detail="Administration access required.")
    if current_user.managed_lga_id is None:
        raise HTTPException(status_code=403, detail="No LGA jurisdiction is assigned to this account.")
    lga = db.get(LocalGovernmentArea, current_user.managed_lga_id)
    if lga is None or not lga.is_active:
        raise HTTPException(status_code=403, detail="Your assigned LGA is not available.")
    return lga.id


def day_start(value: date) -> datetime:
    return datetime.combine(value, time.min, tzinfo=timezone.utc)


def day_end(value: date) -> datetime:
    return datetime.combine(value, time.max, tzinfo=timezone.utc)


def summary(db: Session, lga_id: UUID | None) -> SummaryResponse:
    complaint_filter = [Complaint.lga_id == lga_id] if lga_id else []
    farmer_filter = [FarmerProfile.lga_id == lga_id] if lga_id else []
    officer_filter = [ExtensionOfficer.lga_id == lga_id] if lga_id else []

    by_status = {
        status.value: count
        for status, count in db.execute(
            select(Complaint.status, func.count(Complaint.id)).where(*complaint_filter).group_by(Complaint.status)
        ).all()
    }
    by_category = {
        category: count
        for category, count in db.execute(
            select(Complaint.category, func.count(Complaint.id)).where(*complaint_filter).group_by(Complaint.category)
        ).all()
    }
    farmers = db.scalar(select(func.count(FarmerProfile.id)).where(*farmer_filter)) or 0
    officers = db.scalar(select(func.count(ExtensionOfficer.id)).where(*officer_filter)) or 0

    lga_name = None
    if lga_id:
        lga = db.get(LocalGovernmentArea, lga_id)
        lga_name = lga.name if lga else None

    return SummaryResponse(
        scope="lga" if lga_id else "state",
        lga_id=str(lga_id) if lga_id else None,
        lga_name=lga_name,
        registered_farmers=farmers,
        complaints=sum(by_status.values()),
        pending_complaints=sum(by_status.get(s.value, 0) for s in PENDING),
        investigations=sum(by_status.get(s.value, 0) for s in INVESTIGATING),
        resolved_complaints=by_status.get(ComplaintStatus.RESOLVED.value, 0),
        extension_officers=officers,
        complaints_by_category=by_category,
        complaints_by_status=by_status,
    )


@router.get("/summary", response_model=SummaryResponse)
def administration_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(
        UserRole.LGA_ADMIN,
        UserRole.STATE_ADMIN,
        UserRole.SUPER_ADMIN,
    )),
) -> SummaryResponse:
    return summary(db, authorized_lga(db, current_user))


@router.get("/lga/{lga_id}/summary", response_model=SummaryResponse)
def lga_summary(
    lga_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(
        UserRole.STATE_ADMIN,
        UserRole.SUPER_ADMIN,
    )),
) -> SummaryResponse:
    lga = db.get(LocalGovernmentArea, lga_id)
    if lga is None:
        raise HTTPException(status_code=404, detail="Local Government Area not found.")
    return summary(db, lga.id)


@router.get("/complaints")
def administration_complaints(
    response: Response,
    status: str | None = None,
    category: str | None = None,
    q: str | None = Query(default=None, max_length=100, description="Matches tracking number or title"),
    date_from: date | None = None,
    date_to: date | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(
        UserRole.LGA_ADMIN,
        UserRole.STATE_ADMIN,
        UserRole.SUPER_ADMIN,
    )),
):
    lga_id = authorized_lga(db, current_user)
    conditions = []
    if lga_id:
        conditions.append(Complaint.lga_id == lga_id)
    if status:
        try:
            conditions.append(Complaint.status == ComplaintStatus(status))
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid complaint status filter.")
    if category:
        conditions.append(Complaint.category == category)
    if q:
        pattern = f"%{q.strip()}%"
        conditions.append(or_(Complaint.tracking_number.ilike(pattern), Complaint.title.ilike(pattern)))
    if date_from:
        conditions.append(Complaint.created_at >= day_start(date_from))
    if date_to:
        conditions.append(Complaint.created_at <= day_end(date_to))

    total = db.scalar(select(func.count(Complaint.id)).where(*conditions)) or 0
    response.headers["X-Total-Count"] = str(total)
    rows = db.execute(
        select(Complaint, LocalGovernmentArea.name)
        .join(LocalGovernmentArea, LocalGovernmentArea.id == Complaint.lga_id)
        .where(*conditions)
        .order_by(Complaint.created_at.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return [
        {
            "id": str(item.id),
            "tracking_number": item.tracking_number,
            "title": item.title,
            "category": item.category,
            "status": item.status.value,
            "lga_id": str(item.lga_id),
            "lga_name": lga_name,
            "created_at": item.created_at,
        }
        for item, lga_name in rows
    ]


@router.get("/farmers")
def administration_farmers(
    response: Response,
    q: str | None = Query(default=None, max_length=100, description="Matches name, phone or farmer number"),
    lga_id: UUID | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(
        UserRole.LGA_ADMIN,
        UserRole.STATE_ADMIN,
        UserRole.SUPER_ADMIN,
    )),
):
    scope = authorized_lga(db, current_user)
    conditions = []
    if scope:
        conditions.append(FarmerProfile.lga_id == scope)
    elif lga_id:
        conditions.append(FarmerProfile.lga_id == lga_id)
    if q:
        pattern = f"%{q.strip()}%"
        conditions.append(or_(User.full_name.ilike(pattern), User.phone.ilike(pattern), FarmerProfile.farmer_number.ilike(pattern)))

    base = select(FarmerProfile, User, LocalGovernmentArea.name, Ward.name).join(
        User, User.id == FarmerProfile.user_id
    ).join(
        LocalGovernmentArea, LocalGovernmentArea.id == FarmerProfile.lga_id
    ).join(Ward, Ward.id == FarmerProfile.ward_id).where(*conditions)
    total = db.scalar(
        select(func.count(FarmerProfile.id)).join(User, User.id == FarmerProfile.user_id).where(*conditions)
    ) or 0
    response.headers["X-Total-Count"] = str(total)
    rows = db.execute(base.order_by(FarmerProfile.created_at.desc()).limit(limit).offset(offset)).all()
    return [
        {
            "id": str(profile.id),
            "farmer_number": profile.farmer_number,
            "full_name": user.full_name,
            "phone": user.phone,
            "lga_name": lga_name,
            "ward_name": ward_name,
            "community": profile.community,
            "farming_type": profile.farming_type,
            "farm_size": profile.farm_size,
            "primary_crops": profile.primary_crops,
            "registered_at": profile.created_at,
        }
        for profile, user, lga_name, ward_name in rows
    ]


@router.get("/lgas", response_model=list[LgaSummaryResponse])
def lga_summaries(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(
        UserRole.STATE_ADMIN,
        UserRole.SUPER_ADMIN,
    )),
) -> list[LgaSummaryResponse]:
    lgas = db.scalars(select(LocalGovernmentArea).order_by(LocalGovernmentArea.name)).all()
    farmer_counts = dict(db.execute(select(FarmerProfile.lga_id, func.count(FarmerProfile.id)).group_by(FarmerProfile.lga_id)).all())
    complaint_counts = dict(db.execute(select(Complaint.lga_id, func.count(Complaint.id)).group_by(Complaint.lga_id)).all())
    resolved_counts = dict(db.execute(
        select(Complaint.lga_id, func.count(Complaint.id))
        .where(Complaint.status == ComplaintStatus.RESOLVED)
        .group_by(Complaint.lga_id)
    ).all())
    return [
        LgaSummaryResponse(
            lga_id=str(lga.id),
            lga_name=lga.name,
            is_active=lga.is_active,
            farmers=farmer_counts.get(lga.id, 0),
            complaints=complaint_counts.get(lga.id, 0),
            resolved=resolved_counts.get(lga.id, 0),
        )
        for lga in lgas
    ]


@router.patch("/lgas/{lga_id}")
def set_lga_active(
    lga_id: UUID,
    request: LgaActivation,
    http_request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.STATE_ADMIN, UserRole.SUPER_ADMIN)),
):
    """Switch a Local Government Area on or off for the platform (farmers can only pick active LGAs)."""
    lga = db.get(LocalGovernmentArea, lga_id)
    if lga is None:
        raise HTTPException(status_code=404, detail="Local Government Area not found.")
    lga.is_active = request.is_active
    record_audit(
        db, action="lga.activate" if request.is_active else "lga.deactivate", entity_type="lga",
        actor_id=current_user.id, entity_id=lga.id, request=http_request,
    )
    db.commit()
    return {"lga_id": str(lga.id), "lga_name": lga.name, "is_active": lga.is_active}
