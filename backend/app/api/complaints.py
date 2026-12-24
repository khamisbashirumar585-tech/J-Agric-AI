import secrets
from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.access import require_manage, require_view
from app.api.dependencies import require_roles
from app.core.audit import record_audit
from app.core.config import settings
from app.core.database import get_db
from app.models.entities import (
    Complaint,
    ComplaintAssignment,
    ComplaintAttachment,
    ComplaintStatus,
    ComplaintUpdate,
    ExtensionOfficer,
    FarmerProfile,
    FieldInspectionReport,
    LocalGovernmentArea,
    Notification,
    User,
    UserRole,
    Ward,
)


router = APIRouter(prefix="/complaints", tags=["complaints"])

ALL_ROLES = (
    UserRole.FARMER,
    UserRole.EXTENSION_OFFICER,
    UserRole.LGA_ADMIN,
    UserRole.STATE_ADMIN,
    UserRole.SUPER_ADMIN,
)
# Officers record field progress; assigning, rejecting and re-opening belong to administrators.
OFFICER_STATUSES = {
    ComplaintStatus.INVESTIGATION_IN_PROGRESS,
    ComplaintStatus.ACTION_REQUIRED,
    ComplaintStatus.RESOLVED,
}

ALLOWED_UPLOADS = {
    "image/jpeg": (".jpg", ".jpeg"),
    "image/png": (".png",),
    "image/webp": (".webp",),
    "application/pdf": (".pdf",),
}


def detect_content_type(content: bytes) -> str | None:
    """Identify the real file type from its first bytes instead of trusting the client's claim."""
    if content.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return "image/webp"
    if content.startswith(b"%PDF-"):
        return "application/pdf"
    return None


class ComplaintCreate(BaseModel):
    title: str = Field(min_length=5, max_length=200)
    category: str = Field(min_length=2, max_length=100)
    description: str = Field(min_length=20, max_length=5000)
    lga_id: UUID
    ward_id: UUID | None = None
    community: str | None = Field(default=None, max_length=150)
    location: str | None = Field(default=None, max_length=255)


class ComplaintStatusUpdate(BaseModel):
    # Leave status out to add a note or reply without changing the status.
    status: str | None = None
    note: str = Field(min_length=5, max_length=4000)
    visible_to_farmer: bool = True


class ComplaintResponse(BaseModel):
    id: str
    tracking_number: str
    title: str
    category: str
    description: str
    lga_id: str
    ward_id: str | None
    community: str | None
    location: str | None
    status: str
    rejection_reason: str | None
    created_at: datetime


class ComplaintUpdateResponse(BaseModel):
    id: str
    status: str | None
    note: str
    is_visible_to_farmer: bool
    created_at: datetime


class AttachmentResponse(BaseModel):
    id: str
    file_name: str
    content_type: str
    file_size: int


class PublicTimelineEntry(BaseModel):
    status: str | None
    created_at: datetime


class PublicTrackResponse(BaseModel):
    """What anyone holding a tracking number may see. Notes, location and farmer details stay private."""

    tracking_number: str
    title: str
    category: str
    status: str
    lga_name: str | None
    created_at: datetime
    last_updated_at: datetime
    timeline: list[PublicTimelineEntry]


def new_tracking_number(db: Session) -> str:
    year = datetime.now().year
    while True:
        number = f"JAGC-{year}-{secrets.token_hex(5).upper()}"
        if db.scalar(select(Complaint.id).where(Complaint.tracking_number == number)) is None:
            return number


def serialize_complaint(complaint: Complaint) -> ComplaintResponse:
    return ComplaintResponse(
        id=str(complaint.id),
        tracking_number=complaint.tracking_number,
        title=complaint.title,
        category=complaint.category,
        description=complaint.description,
        lga_id=str(complaint.lga_id),
        ward_id=str(complaint.ward_id) if complaint.ward_id else None,
        community=complaint.community,
        location=complaint.location,
        status=complaint.status.value,
        rejection_reason=complaint.rejection_reason,
        created_at=complaint.created_at,
    )


def farmer_profile_for(db: Session, user: User) -> FarmerProfile | None:
    return db.scalar(select(FarmerProfile).where(FarmerProfile.user_id == user.id))


@router.post("", response_model=ComplaintResponse, status_code=status.HTTP_201_CREATED)
def submit_complaint(
    request: ComplaintCreate,
    http_request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.FARMER)),
):
    profile = farmer_profile_for(db, current_user)
    if profile is None:
        raise HTTPException(status_code=400, detail="Create a farmer profile before submitting a complaint.")
    lga = db.get(LocalGovernmentArea, request.lga_id)
    if lga is None or not lga.is_active:
        raise HTTPException(status_code=400, detail="The selected Local Government Area is unavailable.")
    if request.ward_id:
        ward = db.get(Ward, request.ward_id)
        if ward is None or ward.lga_id != lga.id:
            raise HTTPException(status_code=400, detail="The selected ward does not belong to the chosen LGA.")

    complaint = Complaint(
        tracking_number=new_tracking_number(db),
        farmer_profile_id=profile.id,
        title=request.title.strip(),
        category=request.category.strip(),
        description=request.description.strip(),
        lga_id=lga.id,
        ward_id=request.ward_id,
        community=request.community.strip() if request.community else None,
        location=request.location.strip() if request.location else None,
    )
    db.add(complaint)
    db.flush()
    db.add(ComplaintUpdate(
        complaint_id=complaint.id,
        author_id=current_user.id,
        status=complaint.status,
        note="Complaint submitted successfully.",
        is_visible_to_farmer=True,
    ))
    db.add(Notification(
        user_id=current_user.id,
        title="Complaint received",
        message=f"Your complaint {complaint.tracking_number} was submitted.",
        type="complaint_received",
        related_entity_type="complaint",
        related_entity_id=complaint.id,
    ))
    record_audit(db, action="complaint.submit", entity_type="complaint", actor_id=current_user.id, entity_id=complaint.id, request=http_request)
    db.commit()
    db.refresh(complaint)
    return serialize_complaint(complaint)


@router.get("/mine", response_model=list[ComplaintResponse])
def my_complaints(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.FARMER)),
):
    profile = farmer_profile_for(db, current_user)
    if profile is None:
        return []
    complaints = db.scalars(
        select(Complaint)
        .where(Complaint.farmer_profile_id == profile.id)
        .order_by(Complaint.created_at.desc())
    ).all()
    return [serialize_complaint(item) for item in complaints]


@router.get("/track/{tracking_number}", response_model=PublicTrackResponse)
def track_complaint(tracking_number: str, db: Session = Depends(get_db)):
    complaint = db.scalar(
        select(Complaint).where(Complaint.tracking_number == tracking_number.strip().upper())
    )
    if complaint is None:
        raise HTTPException(status_code=404, detail="No complaint matches this tracking number.")
    lga = db.get(LocalGovernmentArea, complaint.lga_id)
    updates = db.scalars(
        select(ComplaintUpdate)
        .where(ComplaintUpdate.complaint_id == complaint.id, ComplaintUpdate.is_visible_to_farmer.is_(True))
        .order_by(ComplaintUpdate.created_at.asc())
    ).all()
    return PublicTrackResponse(
        tracking_number=complaint.tracking_number,
        title=complaint.title,
        category=complaint.category,
        status=complaint.status.value,
        lga_name=lga.name if lga else None,
        created_at=complaint.created_at,
        last_updated_at=updates[-1].created_at if updates else complaint.created_at,
        timeline=[
            PublicTimelineEntry(status=item.status.value if item.status else None, created_at=item.created_at)
            for item in updates
            if item.status is not None
        ],
    )


@router.get("/{complaint_id}")
def complaint_detail(
    complaint_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ALL_ROLES)),
):
    """Full case file for the people entitled to it: the owning farmer and the responsible staff."""
    complaint = db.get(Complaint, complaint_id)
    if complaint is None:
        raise HTTPException(status_code=404, detail="Complaint not found.")
    require_view(db, current_user, complaint)
    is_farmer = current_user.role == UserRole.FARMER

    updates = db.scalars(
        select(ComplaintUpdate).where(ComplaintUpdate.complaint_id == complaint.id).order_by(ComplaintUpdate.created_at.asc())
    ).all()
    if is_farmer:
        updates = [item for item in updates if item.is_visible_to_farmer]
    attachments = db.scalars(
        select(ComplaintAttachment).where(ComplaintAttachment.complaint_id == complaint.id).order_by(ComplaintAttachment.created_at.asc())
    ).all()
    lga = db.get(LocalGovernmentArea, complaint.lga_id)
    ward = db.get(Ward, complaint.ward_id) if complaint.ward_id else None

    detail: dict = serialize_complaint(complaint).model_dump()
    detail.update({
        "lga_name": lga.name if lga else None,
        "ward_name": ward.name if ward else None,
        "updates": [
            ComplaintUpdateResponse(
                id=str(item.id),
                status=item.status.value if item.status else None,
                note=item.note,
                is_visible_to_farmer=item.is_visible_to_farmer,
                created_at=item.created_at,
            ).model_dump()
            for item in updates
        ],
        "attachments": [
            AttachmentResponse(id=str(a.id), file_name=a.file_name, content_type=a.content_type, file_size=a.file_size).model_dump()
            for a in attachments
        ],
    })

    if not is_farmer:
        profile = db.get(FarmerProfile, complaint.farmer_profile_id)
        farmer_user = db.get(User, profile.user_id) if profile else None
        detail["farmer"] = {
            "farmer_number": profile.farmer_number if profile else None,
            "full_name": farmer_user.full_name if farmer_user else None,
            "phone": farmer_user.phone if farmer_user else None,
            "community": profile.community if profile else None,
        }
        assignment = db.scalar(
            select(ComplaintAssignment)
            .where(ComplaintAssignment.complaint_id == complaint.id, ComplaintAssignment.status == "active")
            .order_by(ComplaintAssignment.created_at.desc())
        )
        officer = db.get(ExtensionOfficer, assignment.officer_id) if assignment else None
        officer_user = db.get(User, officer.user_id) if officer else None
        detail["assigned_officer"] = (
            {"officer_id": str(officer.id), "full_name": officer_user.full_name if officer_user else None, "employee_number": officer.employee_number}
            if officer else None
        )
        reports = db.scalars(
            select(FieldInspectionReport)
            .where(FieldInspectionReport.complaint_id == complaint.id)
            .order_by(FieldInspectionReport.inspection_date.desc())
        ).all()
        detail["field_reports"] = [
            {
                "id": str(r.id),
                "findings": r.findings,
                "recommendations": r.recommendations,
                "inspection_date": r.inspection_date.isoformat(),
                "resolution_summary": r.resolution_summary,
            }
            for r in reports
        ]
    return detail


@router.get("/{complaint_id}/updates", response_model=list[ComplaintUpdateResponse])
def complaint_updates(
    complaint_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ALL_ROLES)),
):
    complaint = db.get(Complaint, complaint_id)
    if complaint is None:
        raise HTTPException(status_code=404, detail="Complaint not found.")
    require_view(db, current_user, complaint)
    updates = db.scalars(
        select(ComplaintUpdate)
        .where(ComplaintUpdate.complaint_id == complaint_id)
        .order_by(ComplaintUpdate.created_at.asc())
    ).all()
    if current_user.role == UserRole.FARMER:
        updates = [item for item in updates if item.is_visible_to_farmer]
    return [
        ComplaintUpdateResponse(
            id=str(item.id),
            status=item.status.value if item.status else None,
            note=item.note,
            is_visible_to_farmer=item.is_visible_to_farmer,
            created_at=item.created_at,
        )
        for item in updates
    ]


@router.patch("/{complaint_id}/status", response_model=ComplaintResponse)
def update_status(
    complaint_id: UUID,
    request: ComplaintStatusUpdate,
    http_request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(
        UserRole.EXTENSION_OFFICER,
        UserRole.LGA_ADMIN,
        UserRole.STATE_ADMIN,
        UserRole.SUPER_ADMIN,
    )),
):
    complaint = db.get(Complaint, complaint_id)
    if complaint is None:
        raise HTTPException(status_code=404, detail="Complaint not found.")
    require_manage(db, current_user, complaint)

    new_status: ComplaintStatus | None = None
    if request.status is not None:
        try:
            new_status = ComplaintStatus(request.status)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid complaint status.")
        if current_user.role == UserRole.EXTENSION_OFFICER and new_status not in OFFICER_STATUSES:
            raise HTTPException(status_code=403, detail="Officers can set: investigation in progress, action required or resolved.")

    previous_status = complaint.status
    if new_status is not None and new_status != complaint.status:
        complaint.status = new_status
        complaint.rejection_reason = request.note if new_status == ComplaintStatus.REJECTED else None

    db.add(ComplaintUpdate(
        complaint_id=complaint.id,
        author_id=current_user.id,
        status=complaint.status if new_status is not None else None,
        note=request.note,
        is_visible_to_farmer=request.visible_to_farmer,
    ))
    profile = db.get(FarmerProfile, complaint.farmer_profile_id)
    if profile and request.visible_to_farmer:
        if new_status is not None and new_status != previous_status:
            db.add(Notification(
                user_id=profile.user_id,
                title="Complaint status updated",
                message=f"{complaint.tracking_number} is now {complaint.status.value.replace('_', ' ')}.",
                type="complaint_status",
                related_entity_type="complaint",
                related_entity_id=complaint.id,
            ))
        else:
            db.add(Notification(
                user_id=profile.user_id,
                title="Response to your complaint",
                message=f"There is a new response on complaint {complaint.tracking_number}.",
                type="complaint_response",
                related_entity_type="complaint",
                related_entity_id=complaint.id,
            ))
    record_audit(
        db, action="complaint.update", entity_type="complaint", actor_id=current_user.id,
        entity_id=complaint.id, request=http_request,
        details={"from": previous_status.value, "to": complaint.status.value},
    )
    db.commit()
    db.refresh(complaint)
    return serialize_complaint(complaint)


@router.post("/{complaint_id}/attachments", status_code=status.HTTP_201_CREATED, response_model=AttachmentResponse)
async def upload_attachment(
    complaint_id: UUID,
    http_request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.FARMER)),
):
    complaint = db.get(Complaint, complaint_id)
    if complaint is None:
        raise HTTPException(status_code=404, detail="Complaint not found.")
    profile = farmer_profile_for(db, current_user)
    if profile is None or complaint.farmer_profile_id != profile.id:
        raise HTTPException(status_code=403, detail="You cannot attach files to this complaint.")

    count = db.scalar(select(func.count(ComplaintAttachment.id)).where(ComplaintAttachment.complaint_id == complaint.id)) or 0
    if count >= settings.max_attachments_per_complaint:
        raise HTTPException(status_code=400, detail=f"A complaint can have at most {settings.max_attachments_per_complaint} attachments.")

    # Read one byte past the limit so an oversized upload is rejected without loading all of it.
    content = await file.read(settings.max_attachment_bytes + 1)
    if len(content) > settings.max_attachment_bytes:
        raise HTTPException(status_code=400, detail=f"Each attachment must be {settings.max_attachment_bytes // (1024 * 1024)} MB or smaller.")
    if not content:
        raise HTTPException(status_code=400, detail="The file is empty.")

    detected = detect_content_type(content)
    if detected is None:
        raise HTTPException(status_code=400, detail="Only JPG, PNG, WEBP and PDF files are accepted.")

    safe_name = (file.filename or "attachment").replace("\\", "/").split("/")[-1][:200] or "attachment"
    attachment = ComplaintAttachment(
        complaint_id=complaint.id,
        file_name=safe_name,
        file_url="database",
        content_type=detected,
        file_size=len(content),
        content=content,
    )
    db.add(attachment)
    db.flush()
    record_audit(db, action="complaint.attach", entity_type="complaint", actor_id=current_user.id, entity_id=complaint.id, request=http_request)
    db.commit()
    return AttachmentResponse(id=str(attachment.id), file_name=attachment.file_name, content_type=attachment.content_type, file_size=attachment.file_size)


@router.get("/{complaint_id}/attachments/{attachment_id}")
def download_attachment(
    complaint_id: UUID,
    attachment_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ALL_ROLES)),
):
    complaint = db.get(Complaint, complaint_id)
    attachment = db.get(ComplaintAttachment, attachment_id)
    if complaint is None or attachment is None or attachment.complaint_id != complaint.id:
        raise HTTPException(status_code=404, detail="Attachment not found.")
    require_view(db, current_user, complaint)
    if attachment.content is None:
        raise HTTPException(status_code=404, detail="The file content is not available.")
    return Response(
        content=attachment.content,
        media_type=attachment.content_type,
        headers={"Content-Disposition": f'inline; filename="{attachment.id}{ALLOWED_UPLOADS[attachment.content_type][0]}"'},
    )
