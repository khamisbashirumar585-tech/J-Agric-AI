import csv
import io
from collections import defaultdict
from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.administration import authorized_lga, day_end, day_start
from app.api.dependencies import require_roles
from app.core.audit import record_audit
from app.core.database import get_db
from app.models.entities import (
    AgriculturalProgramme,
    Complaint,
    ComplaintStatus,
    ComplaintUpdate,
    ExtensionOfficer,
    FarmerProfile,
    LocalGovernmentArea,
    ProgrammeStatus,
    User,
    UserRole,
)


router = APIRouter(prefix="/reports", tags=["reports"])

ADMIN_ONLY = (UserRole.LGA_ADMIN, UserRole.STATE_ADMIN, UserRole.SUPER_ADMIN)


def csv_safe(value: object) -> str:
    """Stop spreadsheet formula injection: Excel runs cells that start with = + - @ as formulas."""
    text = "" if value is None else str(value)
    return "'" + text if text[:1] in {"=", "+", "-", "@", "\t", "\r"} else text


def scoped_conditions(db: Session, current_user: User, date_from: date | None, date_to: date | None) -> list:
    lga_id = authorized_lga(db, current_user)
    conditions = []
    if lga_id:
        conditions.append(Complaint.lga_id == lga_id)
    if date_from:
        conditions.append(Complaint.created_at >= day_start(date_from))
    if date_to:
        conditions.append(Complaint.created_at <= day_end(date_to))
    return conditions


@router.get("/complaints.csv")
def complaints_csv(
    http_request: Request,
    date_from: date | None = None,
    date_to: date | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ONLY)),
):
    conditions = scoped_conditions(db, current_user, date_from, date_to)
    rows = db.execute(
        select(Complaint, LocalGovernmentArea.name)
        .join(LocalGovernmentArea, LocalGovernmentArea.id == Complaint.lga_id)
        .where(*conditions)
        .order_by(Complaint.created_at.desc())
    ).all()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["tracking_number", "title", "category", "status", "lga", "community", "created_at"])
    for complaint, lga_name in rows:
        writer.writerow([
            csv_safe(complaint.tracking_number),
            csv_safe(complaint.title),
            csv_safe(complaint.category),
            complaint.status.value,
            csv_safe(lga_name),
            csv_safe(complaint.community),
            complaint.created_at.isoformat(),
        ])
    record_audit(db, action="report.export_csv", entity_type="report", actor_id=current_user.id, request=http_request, details={"rows": len(rows)})
    db.commit()
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="jagric-complaints.csv"'},
    )


@router.get("/metrics")
def complaint_metrics(
    date_from: date | None = None,
    date_to: date | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ADMIN_ONLY)),
):
    conditions = scoped_conditions(db, current_user, date_from, date_to)

    complaints = db.execute(
        select(Complaint.id, Complaint.status, Complaint.category, Complaint.lga_id, Complaint.created_at).where(*conditions)
    ).all()
    total = len(complaints)
    resolved = [row for row in complaints if row.status == ComplaintStatus.RESOLVED]

    # Resolution time = time from submission to the first "resolved" entry in the case history.
    resolved_at: dict = {}
    if resolved:
        resolved_at = dict(db.execute(
            select(ComplaintUpdate.complaint_id, func.min(ComplaintUpdate.created_at))
            .where(
                ComplaintUpdate.status == ComplaintStatus.RESOLVED,
                ComplaintUpdate.complaint_id.in_([row.id for row in resolved]),
            )
            .group_by(ComplaintUpdate.complaint_id)
        ).all())

    def aware(moment: datetime) -> datetime:
        return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)

    durations = [
        max(0.0, (aware(resolved_at[row.id]) - aware(row.created_at)).total_seconds() / 86400)
        for row in resolved
        if row.id in resolved_at
    ]

    by_month: dict[str, dict[str, int]] = defaultdict(lambda: {"submitted": 0, "resolved": 0})
    for row in complaints:
        key = aware(row.created_at).strftime("%Y-%m")
        by_month[key]["submitted"] += 1
        if row.status == ComplaintStatus.RESOLVED:
            by_month[key]["resolved"] += 1

    lga_names = dict(db.execute(select(LocalGovernmentArea.id, LocalGovernmentArea.name)).all())
    by_lga: dict[str, int] = defaultdict(int)
    by_category: dict[str, int] = defaultdict(int)
    for row in complaints:
        by_lga[lga_names.get(row.lga_id, "Unknown")] += 1
        by_category[row.category] += 1

    scope_lga = authorized_lga(db, current_user)
    farmer_filter = [FarmerProfile.lga_id == scope_lga] if scope_lga else []
    officer_filter = [ExtensionOfficer.lga_id == scope_lga] if scope_lga else []
    programme_counts = {
        status.value: count
        for status, count in db.execute(
            select(AgriculturalProgramme.status, func.count(AgriculturalProgramme.id)).group_by(AgriculturalProgramme.status)
        ).all()
    }

    now = datetime.now(timezone.utc)
    return {
        "total_complaints": total,
        "resolved_complaints": len(resolved),
        "resolution_rate_percent": round(len(resolved) / total * 100, 1) if total else 0.0,
        "average_resolution_days": round(sum(durations) / len(durations), 1) if durations else 0.0,
        "registered_farmers": db.scalar(select(func.count(FarmerProfile.id)).where(*farmer_filter)) or 0,
        "extension_officers": db.scalar(select(func.count(ExtensionOfficer.id)).where(*officer_filter)) or 0,
        "active_programmes": programme_counts.get(ProgrammeStatus.PUBLISHED.value, 0),
        "complaints_by_lga": dict(sorted(by_lga.items(), key=lambda item: -item[1])),
        "complaints_by_category": dict(sorted(by_category.items(), key=lambda item: -item[1])),
        "monthly": [{"month": month, **values} for month, values in sorted(by_month.items())],
        "date_from": date_from.isoformat() if date_from else None,
        "date_to": date_to.isoformat() if date_to else None,
        "generated_at": now.isoformat(),
    }
