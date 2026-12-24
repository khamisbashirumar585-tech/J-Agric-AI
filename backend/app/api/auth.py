from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.audit import record_audit
from app.core.database import get_db
from app.core.phone import normalize_phone
from app.core.security import create_access_token, hash_password, verify_password
from app.models.entities import User, UserRole


router = APIRouter(prefix="/auth", tags=["authentication"])

# Verifying against this when the phone number is unknown keeps response time similar,
# so attackers cannot tell registered numbers from unregistered ones by timing.
_DUMMY_HASH = hash_password("not-a-real-password")


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=200)
    phone: str = Field(min_length=7, max_length=20)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("phone")
    @classmethod
    def _phone(cls, value: str) -> str:
        return normalize_phone(value)


class LoginRequest(BaseModel):
    phone: str = Field(min_length=7, max_length=20)
    password: str = Field(max_length=128)

    @field_validator("phone")
    @classmethod
    def _phone(cls, value: str) -> str:
        try:
            return normalize_phone(value)
        except ValueError:
            # Report bad credentials rather than a format hint.
            return "invalid"


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: UserRole


class CurrentUserResponse(BaseModel):
    id: str
    full_name: str
    phone: str
    email: str | None
    role: UserRole
    is_active: bool
    managed_lga_id: str | None = None


def serialize_user(user: User) -> CurrentUserResponse:
    return CurrentUserResponse(
        id=str(user.id),
        full_name=user.full_name,
        phone=user.phone,
        email=user.email,
        role=user.role,
        is_active=user.is_active,
        managed_lga_id=str(user.managed_lga_id) if user.managed_lga_id else None,
    )


@router.post("/register", response_model=CurrentUserResponse, status_code=status.HTTP_201_CREATED)
def register(request: RegisterRequest, http_request: Request, db: Session = Depends(get_db)) -> CurrentUserResponse:
    existing = db.scalar(select(User).where(User.phone == request.phone))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this phone number already exists.",
        )

    user = User(
        full_name=request.full_name.strip(),
        phone=request.phone,
        password_hash=hash_password(request.password),
        role=UserRole.FARMER,
        is_active=True,
    )
    db.add(user)
    db.flush()
    record_audit(db, action="user.register", entity_type="user", actor_id=user.id, entity_id=user.id, request=http_request)
    db.commit()
    db.refresh(user)
    return serialize_user(user)


@router.post("/login", response_model=TokenResponse)
def login(request: LoginRequest, http_request: Request, db: Session = Depends(get_db)) -> TokenResponse:
    user = db.scalar(select(User).where(User.phone == request.phone))
    password_ok = verify_password(request.password, user.password_hash if user else _DUMMY_HASH)
    if user is None or not password_ok:
        record_audit(db, action="auth.login_failed", entity_type="user", request=http_request, details={"phone": request.phone})
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid phone number or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been disabled.",
        )

    record_audit(db, action="auth.login", entity_type="user", actor_id=user.id, entity_id=user.id, request=http_request)
    db.commit()
    return TokenResponse(
        access_token=create_access_token(user.id, user.role.value),
        role=user.role,
    )


@router.get("/me", response_model=CurrentUserResponse)
def me(current_user: User = Depends(get_current_user)) -> CurrentUserResponse:
    return serialize_user(current_user)


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    request: ChangePasswordRequest,
    http_request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    if not verify_password(request.current_password, current_user.password_hash):
        raise HTTPException(status_code=400, detail="The current password is incorrect.")
    if request.current_password == request.new_password:
        raise HTTPException(status_code=400, detail="Choose a new password that differs from the current one.")
    current_user.password_hash = hash_password(request.new_password)
    record_audit(db, action="auth.password_changed", entity_type="user", actor_id=current_user.id, entity_id=current_user.id, request=http_request)
    db.commit()
