import uuid
from datetime import date, datetime
from enum import Enum

from sqlalchemy import Boolean, Date, DateTime, Enum as SqlEnum, ForeignKey, Index, Integer, LargeBinary, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class UserRole(str, Enum):
    FARMER = "farmer"
    EXTENSION_OFFICER = "extension_officer"
    LGA_ADMIN = "lga_admin"
    STATE_ADMIN = "state_admin"
    SUPER_ADMIN = "super_admin"


class ComplaintStatus(str, Enum):
    SUBMITTED = "submitted"
    UNDER_REVIEW = "under_review"
    ASSIGNED = "assigned"
    INVESTIGATION_IN_PROGRESS = "investigation_in_progress"
    ACTION_REQUIRED = "action_required"
    RESOLVED = "resolved"
    REJECTED = "rejected"


class ProgrammeStatus(str, Enum):
    DRAFT = "draft"
    PUBLISHED = "published"
    CLOSED = "closed"
    CANCELLED = "cancelled"


class User(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "users"

    phone: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[UserRole] = mapped_column(SqlEnum(UserRole, name="user_role"), index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(200))
    email: Mapped[str | None] = mapped_column(String(320), unique=True, index=True)
    managed_lga_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("local_government_areas.id"),
        index=True,
        nullable=True,
    )

    farmer_profile: Mapped["FarmerProfile | None"] = relationship(back_populates="user")
    extension_officer_profile: Mapped["ExtensionOfficer | None"] = relationship(back_populates="user")


class LocalGovernmentArea(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "local_government_areas"

    name: Mapped[str] = mapped_column(String(100), unique=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    wards: Mapped[list["Ward"]] = relationship(back_populates="lga")
    farmer_profiles: Mapped[list["FarmerProfile"]] = relationship(back_populates="lga")


class Ward(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "wards"

    lga_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("local_government_areas.id"), index=True)
    name: Mapped[str] = mapped_column(String(100))

    lga: Mapped["LocalGovernmentArea"] = relationship(back_populates="wards")
    farmer_profiles: Mapped[list["FarmerProfile"]] = relationship(back_populates="ward")

    __table_args__ = (Index("ix_wards_lga_name", "lga_id", "name", unique=True),)


class FarmerProfile(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "farmer_profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), unique=True, index=True)
    farmer_number: Mapped[str] = mapped_column(String(30), unique=True, index=True)
    lga_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("local_government_areas.id"), index=True)
    ward_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("wards.id"), index=True)
    community: Mapped[str] = mapped_column(String(150))
    gender: Mapped[str | None] = mapped_column(String(20))
    farm_location: Mapped[str | None] = mapped_column(String(255))
    farming_type: Mapped[str] = mapped_column(String(100))
    farm_size: Mapped[str | None] = mapped_column(String(50))
    primary_crops: Mapped[str | None] = mapped_column(String(255))
    profile_photo_url: Mapped[str | None] = mapped_column(String(500))

    user: Mapped["User"] = relationship(back_populates="farmer_profile")
    lga: Mapped["LocalGovernmentArea"] = relationship(back_populates="farmer_profiles")
    ward: Mapped["Ward"] = relationship(back_populates="farmer_profiles")


class ExtensionOfficer(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "extension_officers"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), unique=True, index=True)
    employee_number: Mapped[str] = mapped_column(String(30), unique=True, index=True)
    lga_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("local_government_areas.id"), index=True)
    department: Mapped[str | None] = mapped_column(String(150))

    user: Mapped["User"] = relationship(back_populates="extension_officer_profile")


class Complaint(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "complaints"

    tracking_number: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    farmer_profile_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("farmer_profiles.id"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(String(100), index=True)
    description: Mapped[str] = mapped_column(Text)
    lga_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("local_government_areas.id"), index=True)
    ward_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("wards.id"))
    community: Mapped[str | None] = mapped_column(String(150))
    location: Mapped[str | None] = mapped_column(String(255))
    status: Mapped[ComplaintStatus] = mapped_column(
        SqlEnum(ComplaintStatus, name="complaint_status"),
        default=ComplaintStatus.SUBMITTED,
        index=True,
    )
    rejection_reason: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (
        Index("ix_complaints_lga_status", "lga_id", "status"),
        Index("ix_complaints_category_created", "category", "created_at"),
    )


class ComplaintAttachment(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "complaint_attachments"

    complaint_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("complaints.id"), index=True)
    file_name: Mapped[str] = mapped_column(String(255))
    file_url: Mapped[str] = mapped_column(String(500))
    content_type: Mapped[str] = mapped_column(String(100))
    file_size: Mapped[int] = mapped_column(Integer)
    # Stored in the database so uploads survive redeploys on hosts with ephemeral disks.
    content: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True, deferred=True)


class ComplaintAssignment(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "complaint_assignments"

    complaint_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("complaints.id"), index=True)
    officer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("extension_officers.id"), index=True)
    assigned_by_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    status: Mapped[str] = mapped_column(String(30), default="active")
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ComplaintUpdate(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "complaint_updates"

    complaint_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("complaints.id"), index=True)
    author_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    status: Mapped[ComplaintStatus | None] = mapped_column(
        SqlEnum(ComplaintStatus, name="complaint_status"),
        nullable=True,
    )
    note: Mapped[str] = mapped_column(Text)
    is_visible_to_farmer: Mapped[bool] = mapped_column(Boolean, default=True)


class FieldInspectionReport(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "field_inspection_reports"

    complaint_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("complaints.id"), index=True)
    officer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("extension_officers.id"), index=True)
    findings: Mapped[str] = mapped_column(Text)
    recommendations: Mapped[str] = mapped_column(Text)
    inspection_date: Mapped[date] = mapped_column(Date)
    photographs: Mapped[str | None] = mapped_column(Text)
    resolution_summary: Mapped[str | None] = mapped_column(Text)


class AgriculturalProgramme(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "agricultural_programmes"

    title: Mapped[str] = mapped_column(String(200), index=True)
    description: Mapped[str] = mapped_column(Text)
    eligibility: Mapped[str | None] = mapped_column(Text)
    application_instructions: Mapped[str | None] = mapped_column(Text)
    opening_date: Mapped[date | None] = mapped_column(Date)
    closing_date: Mapped[date | None] = mapped_column(Date)
    responsible_department: Mapped[str] = mapped_column(String(200))
    official_contact: Mapped[str | None] = mapped_column(String(255))
    status: Mapped[ProgrammeStatus] = mapped_column(
        SqlEnum(ProgrammeStatus, name="programme_status"),
        default=ProgrammeStatus.DRAFT,
        index=True,
    )
    created_by_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ProgrammeApplication(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "programme_applications"

    programme_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("agricultural_programmes.id"), index=True)
    farmer_profile_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("farmer_profiles.id"), index=True)
    status: Mapped[str] = mapped_column(String(30), default="submitted", index=True)
    application_data: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (
        Index(
            "ix_programme_applications_unique",
            "programme_id",
            "farmer_profile_id",
            unique=True,
        ),
    )


class Notification(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "notifications"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    message: Mapped[str] = mapped_column(Text)
    type: Mapped[str] = mapped_column(String(50), index=True)
    related_entity_type: Mapped[str | None] = mapped_column(String(50))
    related_entity_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (Index("ix_notifications_user_read", "user_id", "read_at"),)


class ChatbotConversation(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "chatbot_conversations"

    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), index=True)
    language: Mapped[str] = mapped_column(String(10), default="en")
    title: Mapped[str | None] = mapped_column(String(200))


class ChatbotMessage(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "chatbot_messages"

    conversation_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("chatbot_conversations.id"), index=True)
    role: Mapped[str] = mapped_column(String(20))
    content: Mapped[str] = mapped_column(Text)
    provider: Mapped[str | None] = mapped_column(String(50))


class AuditLog(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "audit_logs"

    actor_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), index=True)
    action: Mapped[str] = mapped_column(String(100), index=True)
    entity_type: Mapped[str] = mapped_column(String(100), index=True)
    entity_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    ip_address: Mapped[str | None] = mapped_column(String(45))
    details: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (Index("ix_audit_logs_created_at", "created_at"),)
