from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ApiKey(Base):
    __tablename__ = "api_keys"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)
    key_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class YearCounter(Base):
    __tablename__ = "year_counters"

    year: Mapped[int] = mapped_column(Integer, primary_key=True)
    n: Mapped[int] = mapped_column(Integer, default=0)


class Assay(Base):
    __tablename__ = "assays"

    id: Mapped[str] = mapped_column(String(20), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    owner_key_id: Mapped[int] = mapped_column(ForeignKey("api_keys.id"))
    investigator_alias: Mapped[str] = mapped_column(String(80))
    institution: Mapped[str] = mapped_column(String(160), default="")
    email: Mapped[str | None] = mapped_column(String(160), nullable=True)
    consent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    status: Mapped[str] = mapped_column(String(24), default="draft")
    example: Mapped[bool] = mapped_column(Boolean, default=False)


class AssayVersion(Base):
    __tablename__ = "assay_versions"
    __table_args__ = (UniqueConstraint("assay_id", "version"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    assay_id: Mapped[str] = mapped_column(ForeignKey("assays.id"))
    version: Mapped[int] = mapped_column(Integer)
    state: Mapped[str] = mapped_column(String(16), default="draft")
    payload: Mapped[dict] = mapped_column(JSON)
    prediction: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    fit: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    content_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AssayVector(Base):
    __tablename__ = "assay_vectors"
    __table_args__ = (UniqueConstraint("assay_id", "version"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    assay_id: Mapped[str] = mapped_column(ForeignKey("assays.id"))
    version: Mapped[int] = mapped_column(Integer)
    vector: Mapped[list] = mapped_column(JSON)
    title: Mapped[str] = mapped_column(String(180), default="")


class ProvenanceLink(Base):
    __tablename__ = "provenance_links"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    assay_id: Mapped[str] = mapped_column(ForeignKey("assays.id"))
    version: Mapped[int] = mapped_column(Integer)
    arm_name: Mapped[str] = mapped_column(String(80))
    observed: Mapped[dict] = mapped_column(JSON)
    dataset_ref: Mapped[str] = mapped_column(String(200))
    note: Mapped[str] = mapped_column(String(1000), default="")
    result: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AuditLog(Base):
    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    actor: Mapped[str] = mapped_column(String(80))
    action: Mapped[str] = mapped_column(String(40))
    entity: Mapped[str] = mapped_column(String(40))
    detail: Mapped[dict] = mapped_column(JSON, default=dict)
