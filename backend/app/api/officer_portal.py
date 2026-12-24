from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.access import active_assignment, require_view
from app.api.dependencies import require_roles
from app.core.audit import record_audit
from app.core.database import get_db
from app.models.entities import (
    Complaint,
    ComplaintAssignment,
    ComplaintStatus,
    ComplaintUpdate,
    ExtensionOfficer,
    FarmerProfile,
    FieldInspectionReport,
    Notification,
    User,
    UserRole,
)


router = APIRouter(prefix="/officer", tags=["extension officer portal"])


class AssignmentRequest(BaseModel):
    officer_id: UUID


class FieldReportRequest(BaseModel):
    findings: str = Field(min_length=10)
    recommendations: str = Field(min_length=10)
    inspection_date: date
    photographs: str | None = Field(default=None, max_length=4000)
    resolution_summary: str | None = Field(default=None, max_length=4000)
    update_status: str = "investigation_in_progress"
    visible_to_farmer: bool = True


class ReportResponse(BaseModel):
    id: str
    complaint_id: str
    officer_id: str
    findings: str
    recommendations: str
    inspection_date: date
    photographs: str | None
    resolution_summary: str | None


def get_officer(db: Session, user: User) -> ExtensionOfficer:
    officer = db.scalar(select(ExtensionOfficer).where(ExtensionOfficer.user_id == user.id))
    if officer is None:
        raise HTTPException(status_code=403, detail="An extension officer profile is required.")
    return officer


@router.get("/officers")
def list_officers(
    lga_id: UUID | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(
        UserRole.LGA_ADMIN,
        UserRole.STATE_ADMIN,
        UserRole.SUPER_ADMIN,
    )),
):
    """Officers an administrator may assign work to (an LGA admin only sees their own LGA)."""
    query = select(ExtensionOfficer, User).join(User, User.id == ExtensionOfficer.user_id).where(User.is_active.is_(True))
    if current_user.role == UserRole.LGA_ADMIN:
        if current_user.managed_lga_id is None:
            raise HTTPException(status_code=403, detail="No LGA jurisdiction is assigned to this account.")
        query = query.where(ExtensionOfficer.lga_id == current_user.managed_lga_id)
    elif lga_id:
        query = query.where(ExtensionOfficer.lga_id == lga_id)
    rows = db.execute(query.order_by(User.full_name)).all()
    return [
        {
            "officer_id": str(officer.id),
            "full_name": user.full_name,
            "phone": user.phone,
            "employee_number": officer.employee_number,
            "lga_id": str(officer.lga_id),
        }
        for officer, user in rows
    ]


@router.post("/complaints/{complaint_id}/assign")
def assign_complaint(
    complaint_id: UUID,
    request: AssignmentRequest,
    http_request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(
        UserRole.LGA_ADMIN,
        UserRole.STATE_ADMIN,
        UserRole.SUPER_ADMIN,
    )),
):
    complaint = db.get(Complaint, complaint_id)
    officer = db.get(ExtensionOfficer, request.officer_id)
    if complaint is None:
        raise HTTPException(status_code=404, detail="Complaint not found.")
    if officer is None:
        raise HTTPException(status_code=404, detail="Extension officer not found.")
    if current_user.role == UserRole.LGA_ADMIN and current_user.managed_lga_id != complaint.lga_id:
        raise HTTPException(status_code=403, detail="This complaint is outside your LGA jurisdiction.")
    if officer.lga_id != complaint.lga_id:
        raise HTTPException(status_code=400, detail="The officer is not assigned to this complaint jurisdiction.")
    officer_user = db.get(User, officer.user_id)
    if officer_user is None or not officer_user.is_active:
        raise HTTPException(status_code=400, detail="This officer account is not active.")

    previous = active_assignment(db, complaint_id)
    if previous:
        previous.status = "released"

    assignment = ComplaintAssignment(
        complaint_id=complaint.id,
        officer_id=officer.id,
        assigned_by_id=current_user.id,
        status="active",
    )
    db.add(assignment)
    complaint.status = ComplaintStatus.ASSIGNED
    db.add(ComplaintUpdate(
        complaint_id=complaint.id,
        author_id=current_user.id,
        status=complaint.status,
        note=f"Complaint assigned to extension officer {officer.employee_number}.",
        is_visible_to_farmer=True,
    ))
    farmer_profile = db.get(FarmerProfile, complaint.farmer_profile_id)
    if farmer_profile:
        db.add(Notification(
            user_id=farmer_profile.user_id,
            title="Complaint assigned",
            message=f"Complaint {complaint.tracking_number} has been assigned to an extension officer.",
            type="complaint_assigned",
            related_entity_type="complaint",
            related_entity_id=complaint.id,
        ))
    db.add(Notification(
        user_id=officer.user_id,
        title="New complaint assigned",
        message=f"Complaint {complaint.tracking_number} has been assigned to you.",
        type="officer_assignment",
        related_entity_type="complaint",
        related_entity_id=complaint.id,
    ))
    record_audit(
        db, action="complaint.assign", entity_type="complaint", actor_id=current_user.id,
        entity_id=complaint.id, request=http_request, details={"officer_id": str(officer.id)},
    )
    db.commit()
    db.refresh(assignment)
    return {
        "assignment_id": str(assignment.id),
        "complaint_id": str(complaint.id),
        "officer_id": str(officer.id),
        "status": complaint.status.value,
    }


@router.get("/complaints/assigned")
def assigned_complaints(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.EXTENSION_OFFICER)),
):
    officer = get_officer(db, current_user)
    assignments = db.scalars(
        select(ComplaintAssignment)
        .where(
            ComplaintAssignment.officer_id == officer.id,
            ComplaintAssignment.status == "active",
        )
        .order_by(ComplaintAssignment.created_at.desc())
    ).all()
    result = []
    for assignment in assignments:
        complaint = db.get(Complaint, assignment.complaint_id)
        if complaint:
            result.append({
                "assignment_id": str(assignment.id),
                "complaint_id": str(complaint.id),
                "tracking_number": complaint.tracking_number,
                "title": complaint.title,
                "category": complaint.category,
                "status": complaint.status.value,
                "created_at": complaint.created_at,
            })
    return result


@router.post("/complaints/{complaint_id}/reports", response_model=ReportResponse)
def submit_field_report(
    complaint_id: UUID,
    request: FieldReportRequest,
    http_request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.EXTENSION_OFFICER)),
) -> ReportResponse:
    officer = get_officer(db, current_user)
    complaint = db.get(Complaint, complaint_id)
    if complaint is None:
        raise HTTPException(status_code=404, detail="Complaint not found.")
    if complaint.lga_id != officer.lga_id:
        raise HTTPException(status_code=403, detail="This complaint is outside your LGA jurisdiction.")
    assignment = active_assignment(db, complaint_id)
    if assignment is None or assignment.officer_id != officer.id:
        raise HTTPException(status_code=403, detail="This complaint is not assigned to you.")

    allowed_statuses = {
        "investigation_in_progress",
        "action_required",
        "resolved",
    }
    if request.update_status not in allowed_statuses:
        raise HTTPException(status_code=400, detail="Invalid investigation status.")

    report = FieldInspectionReport(
        complaint_id=complaint.id,
        officer_id=officer.id,
        findings=request.findings.strip(),
        recommendations=request.recommendations.strip(),
        inspection_date=request.inspection_date,
        photographs=request.photographs,
        resolution_summary=request.resolution_summary,
    )
    db.add(report)

    complaint.status = ComplaintStatus(request.update_status)
    db.add(ComplaintUpdate(
        complaint_id=complaint.id,
        author_id=current_user.id,
        status=complaint.status,
        note=request.resolution_summary or request.findings.strip(),
        is_visible_to_farmer=request.visible_to_farmer,
    ))
    farmer_profile = db.get(FarmerProfile, complaint.farmer_profile_id)
    if farmer_profile:
        db.add(Notification(
            user_id=farmer_profile.user_id,
            title="Officer field report submitted",
            message=f"A field report was submitted for complaint {complaint.tracking_number}.",
            type="field_report",
            related_entity_type="complaint",
            related_entity_id=complaint.id,
        ))
    record_audit(db, action="complaint.field_report", entity_type="complaint", actor_id=current_user.id, entity_id=complaint.id, request=http_request)
    db.commit()
    db.refresh(report)
    return ReportResponse(
        id=str(report.id),
        complaint_id=str(report.complaint_id),
        officer_id=str(report.officer_id),
        findings=report.findings,
        recommendations=report.recommendations,
        inspection_date=report.inspection_date,
        photographs=report.photographs,
        resolution_summary=report.resolution_summary,
    )


@router.get("/complaints/{complaint_id}/reports", response_model=list[ReportResponse])
def get_field_reports(
    complaint_id: UUID,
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
    require_view(db, current_user, complaint)
    reports = db.scalars(
        select(FieldInspectionReport)
        .where(FieldInspectionReport.complaint_id == complaint_id)
        .order_by(FieldInspectionReport.inspection_date.desc())
    ).all()
    return [
        ReportResponse(
            id=str(report.id),
            complaint_id=str(report.complaint_id),
            officer_id=str(report.officer_id),
            findings=report.findings,
            recommendations=report.recommendations,
            inspection_date=report.inspection_date,
            photographs=report.photographs,
            resolution_summary=report.resolution_summary,
        )
        for report in reports
    ]
