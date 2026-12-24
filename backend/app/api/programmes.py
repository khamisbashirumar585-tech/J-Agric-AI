from datetime import date, datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import require_roles
from app.core.audit import record_audit
from app.core.database import get_db
from app.models.entities import (
    AgriculturalProgramme,
    FarmerProfile,
    Notification,
    ProgrammeApplication,
    ProgrammeStatus,
    User,
    UserRole,
)


router = APIRouter(prefix="/programmes", tags=["agricultural programmes"])


class ProgrammeCreate(BaseModel):
    title: str = Field(min_length=5, max_length=200)
    description: str = Field(min_length=20)
    eligibility: str | None = Field(default=None, max_length=4000)
    application_instructions: str | None = Field(default=None, max_length=4000)
    opening_date: date | None = None
    closing_date: date | None = None
    responsible_department: str = Field(min_length=2, max_length=200)
    official_contact: str | None = Field(default=None, max_length=255)
    publish: bool = False


class ProgrammeResponse(BaseModel):
    id: str
    title: str
    description: str
    eligibility: str | None
    application_instructions: str | None
    opening_date: date | None
    closing_date: date | None
    responsible_department: str
    official_contact: str | None
    status: str
    published_at: datetime | None


class ApplicationCreate(BaseModel):
    application_data: str | None = Field(default=None, max_length=4000)


class ApplicationResponse(BaseModel):
    id: str
    programme_id: str
    farmer_profile_id: str
    status: str
    application_data: str | None


def serialize_programme(programme: AgriculturalProgramme) -> ProgrammeResponse:
    return ProgrammeResponse(
        id=str(programme.id),
        title=programme.title,
        description=programme.description,
        eligibility=programme.eligibility,
        application_instructions=programme.application_instructions,
        opening_date=programme.opening_date,
        closing_date=programme.closing_date,
        responsible_department=programme.responsible_department,
        official_contact=programme.official_contact,
        status=programme.status.value,
        published_at=programme.published_at,
    )


def notify_farmers_of_programme(db: Session, programme: AgriculturalProgramme) -> None:
    for user_id in db.scalars(select(FarmerProfile.user_id)).all():
        db.add(Notification(
            user_id=user_id,
            title="Agricultural programme published",
            message=f"A new programme is available: {programme.title}.",
            type="programme_published",
            related_entity_type="programme",
            related_entity_id=programme.id,
        ))


@router.get("/public", response_model=list[ProgrammeResponse])
def public_programmes(db: Session = Depends(get_db)):
    today = date.today()
    programmes = db.scalars(
        select(AgriculturalProgramme)
        .where(
            AgriculturalProgramme.status == ProgrammeStatus.PUBLISHED,
            (AgriculturalProgramme.closing_date.is_(None))
            | (AgriculturalProgramme.closing_date >= today),
        )
        .order_by(AgriculturalProgramme.published_at.desc())
    ).all()
    return [serialize_programme(programme) for programme in programmes]


@router.post("", response_model=ProgrammeResponse, status_code=status.HTTP_201_CREATED)
def create_programme(
    request: ProgrammeCreate,
    http_request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(
        UserRole.STATE_ADMIN,
        UserRole.SUPER_ADMIN,
    )),
):
    if request.opening_date and request.closing_date and request.closing_date < request.opening_date:
        raise HTTPException(status_code=400, detail="Closing date cannot precede opening date.")
    programme_status = ProgrammeStatus.PUBLISHED if request.publish else ProgrammeStatus.DRAFT
    programme = AgriculturalProgramme(
        title=request.title.strip(),
        description=request.description.strip(),
        eligibility=request.eligibility,
        application_instructions=request.application_instructions,
        opening_date=request.opening_date,
        closing_date=request.closing_date,
        responsible_department=request.responsible_department.strip(),
        official_contact=request.official_contact,
        status=programme_status,
        created_by_id=current_user.id,
        published_at=datetime.now(timezone.utc) if request.publish else None,
    )
    db.add(programme)
    db.flush()
    if request.publish:
        notify_farmers_of_programme(db, programme)
    record_audit(
        db, action="programme.publish" if request.publish else "programme.create", entity_type="programme",
        actor_id=current_user.id, entity_id=programme.id, request=http_request,
    )
    db.commit()
    db.refresh(programme)
    return serialize_programme(programme)


@router.post("/{programme_id}/publish", response_model=ProgrammeResponse)
def publish_programme(
    programme_id: UUID,
    http_request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(
        UserRole.STATE_ADMIN,
        UserRole.SUPER_ADMIN,
    )),
):
    programme = db.get(AgriculturalProgramme, programme_id)
    if programme is None:
        raise HTTPException(status_code=404, detail="Programme not found.")
    if programme.status == ProgrammeStatus.CANCELLED:
        raise HTTPException(status_code=400, detail="A cancelled programme cannot be published.")
    already_published = programme.status == ProgrammeStatus.PUBLISHED
    programme.status = ProgrammeStatus.PUBLISHED
    if not already_published:
        programme.published_at = datetime.now(timezone.utc)
        notify_farmers_of_programme(db, programme)
        record_audit(db, action="programme.publish", entity_type="programme", actor_id=current_user.id, entity_id=programme.id, request=http_request)
    db.commit()
    db.refresh(programme)
    return serialize_programme(programme)


@router.post("/{programme_id}/applications", response_model=ApplicationResponse, status_code=status.HTTP_201_CREATED)
def apply_for_programme(
    programme_id: UUID,
    request: ApplicationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.FARMER)),
):
    programme = db.get(AgriculturalProgramme, programme_id)
    if programme is None:
        raise HTTPException(status_code=404, detail="Programme not found.")
    if programme.status != ProgrammeStatus.PUBLISHED:
        raise HTTPException(status_code=400, detail="This programme is not open for applications.")
    today = date.today()
    if programme.opening_date and today < programme.opening_date:
        raise HTTPException(status_code=400, detail="Applications have not opened.")
    if programme.closing_date and today > programme.closing_date:
        programme.status = ProgrammeStatus.CLOSED
        db.commit()
        raise HTTPException(status_code=400, detail="The application closing date has passed.")

    profile = db.scalar(select(FarmerProfile).where(FarmerProfile.user_id == current_user.id))
    if profile is None:
        raise HTTPException(status_code=400, detail="Create a farmer profile before applying.")
    existing = db.scalar(
        select(ProgrammeApplication).where(
            ProgrammeApplication.programme_id == programme.id,
            ProgrammeApplication.farmer_profile_id == profile.id,
        )
    )
    if existing:
        raise HTTPException(status_code=409, detail="You have already applied to this programme.")

    application = ProgrammeApplication(
        programme_id=programme.id,
        farmer_profile_id=profile.id,
        status="submitted",
        application_data=request.application_data,
    )
    db.add(application)
    db.commit()
    db.refresh(application)
    return ApplicationResponse(
        id=str(application.id),
        programme_id=str(application.programme_id),
        farmer_profile_id=str(application.farmer_profile_id),
        status=application.status,
        application_data=application.application_data,
    )


class ProgrammeStatusChange(BaseModel):
    status: str = Field(pattern="^(closed|cancelled)$")


class ApplicationDecision(BaseModel):
    status: str = Field(pattern="^(approved|rejected|under_review)$")


@router.get("", response_model=list[ProgrammeResponse])
def list_all_programmes(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.STATE_ADMIN, UserRole.SUPER_ADMIN)),
):
    """Every programme including drafts and closed ones, for administrators."""
    programmes = db.scalars(select(AgriculturalProgramme).order_by(AgriculturalProgramme.created_at.desc())).all()
    return [serialize_programme(programme) for programme in programmes]


@router.post("/{programme_id}/status", response_model=ProgrammeResponse)
def change_programme_status(
    programme_id: UUID,
    request: ProgrammeStatusChange,
    http_request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.STATE_ADMIN, UserRole.SUPER_ADMIN)),
):
    programme = db.get(AgriculturalProgramme, programme_id)
    if programme is None:
        raise HTTPException(status_code=404, detail="Programme not found.")
    programme.status = ProgrammeStatus(request.status)
    record_audit(db, action=f"programme.{request.status}", entity_type="programme", actor_id=current_user.id, entity_id=programme.id, request=http_request)
    db.commit()
    db.refresh(programme)
    return serialize_programme(programme)


@router.get("/applications/mine")
def my_applications(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.FARMER)),
):
    profile = db.scalar(select(FarmerProfile).where(FarmerProfile.user_id == current_user.id))
    if profile is None:
        return []
    rows = db.execute(
        select(ProgrammeApplication, AgriculturalProgramme.title)
        .join(AgriculturalProgramme, AgriculturalProgramme.id == ProgrammeApplication.programme_id)
        .where(ProgrammeApplication.farmer_profile_id == profile.id)
        .order_by(ProgrammeApplication.created_at.desc())
    ).all()
    return [
        {"id": str(a.id), "programme_id": str(a.programme_id), "programme_title": title, "status": a.status, "created_at": a.created_at}
        for a, title in rows
    ]


@router.get("/{programme_id}/applications")
def programme_applications(
    programme_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.STATE_ADMIN, UserRole.SUPER_ADMIN)),
):
    if db.get(AgriculturalProgramme, programme_id) is None:
        raise HTTPException(status_code=404, detail="Programme not found.")
    rows = db.execute(
        select(ProgrammeApplication, FarmerProfile, User)
        .join(FarmerProfile, FarmerProfile.id == ProgrammeApplication.farmer_profile_id)
        .join(User, User.id == FarmerProfile.user_id)
        .where(ProgrammeApplication.programme_id == programme_id)
        .order_by(ProgrammeApplication.created_at.desc())
    ).all()
    return [
        {
            "id": str(a.id),
            "status": a.status,
            "application_data": a.application_data,
            "farmer_number": profile.farmer_number,
            "full_name": user.full_name,
            "phone": user.phone,
            "created_at": a.created_at,
        }
        for a, profile, user in rows
    ]


@router.patch("/applications/{application_id}")
def decide_application(
    application_id: UUID,
    request: ApplicationDecision,
    http_request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.STATE_ADMIN, UserRole.SUPER_ADMIN)),
):
    application = db.get(ProgrammeApplication, application_id)
    if application is None:
        raise HTTPException(status_code=404, detail="Application not found.")
    programme = db.get(AgriculturalProgramme, application.programme_id)
    profile = db.get(FarmerProfile, application.farmer_profile_id)
    application.status = request.status
    if profile and programme:
        db.add(Notification(
            user_id=profile.user_id,
            title="Programme application update",
            message=f"Your application to \"{programme.title}\" is now {request.status.replace('_', ' ')}.",
            type="programme_application",
            related_entity_type="programme",
            related_entity_id=programme.id,
        ))
    record_audit(
        db, action="programme.application_decision", entity_type="programme_application", actor_id=current_user.id,
        entity_id=application.id, request=http_request, details={"status": request.status},
    )
    db.commit()
    return {"id": str(application.id), "status": application.status}
