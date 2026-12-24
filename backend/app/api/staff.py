import secrets
from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import require_roles
from app.core.audit import record_audit
from app.core.database import get_db
from app.core.phone import normalize_phone
from app.core.security import hash_password
from app.models.entities import ExtensionOfficer, LocalGovernmentArea, User, UserRole


router = APIRouter(prefix="/staff", tags=["staff accounts"])

STAFF_ROLES = {
    UserRole.EXTENSION_OFFICER,
    UserRole.LGA_ADMIN,
    UserRole.STATE_ADMIN,
    UserRole.SUPER_ADMIN,
}
# Which roles each kind of administrator may create or manage.
CREATABLE = {
    UserRole.SUPER_ADMIN: STAFF_ROLES,
    UserRole.STATE_ADMIN: {UserRole.EXTENSION_OFFICER, UserRole.LGA_ADMIN},
    UserRole.LGA_ADMIN: {UserRole.EXTENSION_OFFICER},
}
MANAGER_ROLES = (UserRole.LGA_ADMIN, UserRole.STATE_ADMIN, UserRole.SUPER_ADMIN)


class StaffCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=200)
    phone: str = Field(min_length=7, max_length=20)
    password: str = Field(min_length=10, max_length=128, description="Initial password; the person should change it after first sign-in.")
    role: UserRole
    lga_id: UUID | None = None
    email: EmailStr | None = None
    department: str | None = Field(default=None, max_length=150)

    @field_validator("phone")
    @classmethod
    def _phone(cls, value: str) -> str:
        return normalize_phone(value)


class StaffUpdate(BaseModel):
    is_active: bool | None = None
    new_password: str | None = Field(default=None, min_length=10, max_length=128)


class StaffResponse(BaseModel):
    id: str
    full_name: str
    phone: str
    email: str | None
    role: UserRole
    is_active: bool
    lga_id: str | None
    lga_name: str | None
    employee_number: str | None
    created_at: datetime


def serialize_staff(db: Session, user: User) -> StaffResponse:
    officer = db.scalar(select(ExtensionOfficer).where(ExtensionOfficer.user_id == user.id))
    lga_id = user.managed_lga_id or (officer.lga_id if officer else None)
    lga = db.get(LocalGovernmentArea, lga_id) if lga_id else None
    return StaffResponse(
        id=str(user.id),
        full_name=user.full_name,
        phone=user.phone,
        email=user.email,
        role=user.role,
        is_active=user.is_active,
        lga_id=str(lga_id) if lga_id else None,
        lga_name=lga.name if lga else None,
        employee_number=officer.employee_number if officer else None,
        created_at=user.created_at,
    )


def staff_lga_id(db: Session, user: User) -> UUID | None:
    if user.managed_lga_id:
        return user.managed_lga_id
    return db.scalar(select(ExtensionOfficer.lga_id).where(ExtensionOfficer.user_id == user.id))


def ensure_can_manage(db: Session, actor: User, target: User) -> None:
    allowed = CREATABLE.get(actor.role, set())
    if target.role not in allowed:
        raise HTTPException(status_code=403, detail="You cannot manage accounts with this role.")
    if actor.role == UserRole.LGA_ADMIN and staff_lga_id(db, target) != actor.managed_lga_id:
        raise HTTPException(status_code=403, detail="This account is outside your LGA jurisdiction.")


@router.get("", response_model=list[StaffResponse])
def list_staff(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*MANAGER_ROLES)),
):
    visible_roles = CREATABLE[current_user.role]
    users = db.scalars(select(User).where(User.role.in_(visible_roles)).order_by(User.full_name)).all()
    if current_user.role == UserRole.LGA_ADMIN:
        users = [item for item in users if staff_lga_id(db, item) == current_user.managed_lga_id]
    return [serialize_staff(db, item) for item in users]


@router.post("", response_model=StaffResponse, status_code=status.HTTP_201_CREATED)
def create_staff(
    request: StaffCreate,
    http_request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*MANAGER_ROLES)),
):
    if request.role not in CREATABLE[current_user.role]:
        raise HTTPException(status_code=403, detail="You cannot create accounts with this role.")

    lga_id = request.lga_id
    if current_user.role == UserRole.LGA_ADMIN:
        lga_id = current_user.managed_lga_id
    if request.role in {UserRole.EXTENSION_OFFICER, UserRole.LGA_ADMIN}:
        if lga_id is None:
            raise HTTPException(status_code=400, detail="An LGA is required for officers and LGA administrators.")
        lga = db.get(LocalGovernmentArea, lga_id)
        if lga is None or not lga.is_active:
            raise HTTPException(status_code=400, detail="The selected Local Government Area is unavailable.")
    else:
        lga_id = None

    if db.scalar(select(User.id).where(User.phone == request.phone)) is not None:
        raise HTTPException(status_code=409, detail="A user with this phone number already exists.")
    if request.email and db.scalar(select(User.id).where(User.email == request.email)) is not None:
        raise HTTPException(status_code=409, detail="A user with this email already exists.")

    user = User(
        full_name=request.full_name.strip(),
        phone=request.phone,
        email=str(request.email) if request.email else None,
        password_hash=hash_password(request.password),
        role=request.role,
        is_active=True,
        managed_lga_id=lga_id if request.role == UserRole.LGA_ADMIN else None,
    )
    db.add(user)
    db.flush()
    if request.role == UserRole.EXTENSION_OFFICER:
        db.add(ExtensionOfficer(
            user_id=user.id,
            employee_number=f"EO-{datetime.now().year}-{secrets.token_hex(3).upper()}",
            lga_id=lga_id,
            department=request.department,
        ))
    record_audit(
        db, action="staff.create", entity_type="user", actor_id=current_user.id, entity_id=user.id,
        request=http_request, details={"role": request.role.value, "lga_id": str(lga_id) if lga_id else None},
    )
    db.commit()
    db.refresh(user)
    return serialize_staff(db, user)


@router.patch("/{user_id}", response_model=StaffResponse)
def update_staff(
    user_id: UUID,
    request: StaffUpdate,
    http_request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*MANAGER_ROLES)),
):
    target = db.get(User, user_id)
    if target is None or target.role not in STAFF_ROLES:
        raise HTTPException(status_code=404, detail="Staff account not found.")
    if target.id == current_user.id:
        raise HTTPException(status_code=400, detail="Use the account settings to change your own details.")
    ensure_can_manage(db, current_user, target)

    changes: dict = {}
    if request.is_active is not None:
        target.is_active = request.is_active
        changes["is_active"] = request.is_active
    if request.new_password:
        target.password_hash = hash_password(request.new_password)
        changes["password_reset"] = True
    if not changes:
        raise HTTPException(status_code=400, detail="Nothing to update.")
    record_audit(db, action="staff.update", entity_type="user", actor_id=current_user.id, entity_id=target.id, request=http_request, details=changes)
    db.commit()
    db.refresh(target)
    return serialize_staff(db, target)
