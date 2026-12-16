from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import JSON, CheckConstraint, DateTime, ForeignKey, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class TrackedPackage(Base):
    __tablename__ = "tracked_packages"
    __table_args__ = (UniqueConstraint("repo_owner", "repo_name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(unique=True)
    repo_owner: Mapped[str]
    repo_name: Mapped[str]
    canary_url: Mapped[str | None]
    health_status: Mapped[str] = mapped_column(default="healthy")
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RawSignal(Base):
    __tablename__ = "raw_signals"
    __table_args__ = (CheckConstraint("source_type IN ('issue', 'release', 'canary')"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    package_id: Mapped[int] = mapped_column(ForeignKey("tracked_packages.id", ondelete="CASCADE"), index=True)
    source_type: Mapped[str]
    external_id: Mapped[str] = mapped_column(unique=True)
    title: Mapped[str]
    body: Mapped[str | None]
    embedding: Mapped[list[float] | None] = mapped_column(Vector(384), deferred=True)
    url: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class IncidentAdvisory(Base):
    __tablename__ = "incident_advisories"

    id: Mapped[int] = mapped_column(primary_key=True)
    package_id: Mapped[int] = mapped_column(ForeignKey("tracked_packages.id", ondelete="CASCADE"), index=True)
    severity: Mapped[str]
    title: Mapped[str]
    root_cause: Mapped[str]
    before_code: Mapped[str | None]
    after_code: Mapped[str | None]
    alternatives: Mapped[list[str]] = mapped_column(JSON, default=list)
    source_urls: Mapped[list[str]] = mapped_column(JSON, default=list)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
