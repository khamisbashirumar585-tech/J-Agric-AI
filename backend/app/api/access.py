"""Central jurisdiction rules, so every endpoint answers "who may touch this complaint?" the same way."""

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import (
    Complaint,
    ComplaintAssignment,
    ExtensionOfficer,
    FarmerProfile,
    User,
    UserRole,
)

STATE_LEVEL = {UserRole.STATE_ADMIN, UserRole.SUPER_ADMIN}
ADMIN_ROLES = {UserRole.LGA_ADMIN, UserRole.STATE_ADMIN, UserRole.SUPER_ADMIN}
STAFF_ROLES = ADMIN_ROLES | {UserRole.EXTENSION_OFFICER}


def officer_profile(db: Session, user: User) -> ExtensionOfficer | None:
    return db.scalar(select(ExtensionOfficer).where(ExtensionOfficer.user_id == user.id))


def active_assignment(db: Session, complaint_id) -> ComplaintAssignment | None:
    return db.scalar(
        select(ComplaintAssignment)
        .where(ComplaintAssignment.complaint_id == complaint_id, ComplaintAssignment.status == "active")
        .order_by(ComplaintAssignment.created_at.desc())
    )


def can_manage_complaint(db: Session, user: User, complaint: Complaint) -> bool:
    """Staff who may change this complaint: state-level, the LGA admin of its LGA, or the assigned officer."""
    if user.role in STATE_LEVEL:
        return True
    if user.role == UserRole.LGA_ADMIN:
        return user.managed_lga_id is not None and user.managed_lga_id == complaint.lga_id
    if user.role == UserRole.EXTENSION_OFFICER:
        officer = officer_profile(db, user)
        assignment = active_assignment(db, complaint.id)
        return officer is not None and assignment is not None and assignment.officer_id == officer.id
    return False


def can_view_complaint(db: Session, user: User, complaint: Complaint) -> bool:
    if user.role == UserRole.FARMER:
        profile = db.scalar(select(FarmerProfile).where(FarmerProfile.user_id == user.id))
        return profile is not None and complaint.farmer_profile_id == profile.id
    return can_manage_complaint(db, user, complaint)


def require_manage(db: Session, user: User, complaint: Complaint) -> None:
    if not can_manage_complaint(db, user, complaint):
        raise HTTPException(status_code=403, detail="This complaint is outside your jurisdiction or not assigned to you.")


def require_view(db: Session, user: User, complaint: Complaint) -> None:
    if not can_view_complaint(db, user, complaint):
        raise HTTPException(status_code=403, detail="You cannot view this complaint.")
