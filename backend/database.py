"""Database connection, session lifecycle, and initial empty project seeding."""

from datetime import datetime, timezone
from typing import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from backend.config import settings


def utc_now() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""


def _build_engine(database_url: str):
    connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
    return create_engine(database_url, connect_args=connect_args, echo=False)


engine = _build_engine(settings.database_url)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    """Yield a scoped SQLAlchemy session per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create all database tables if they do not exist."""
    import backend.models  # noqa: F401

    Base.metadata.create_all(bind=engine)


def seed_default_project(db: Session | None = None) -> None:
    """Seed the default empty project shell if the database has no projects yet."""
    from backend.models import Project

    owns_session = db is None
    session = db or SessionLocal()
    try:
        existing = session.query(Project).first()
        if existing is None:
            default_project = Project(
                name="支付网关 V2.0 架构重构",
                description=(
                    "核心支付网关 V2.0 架构升级与高可用重构项目。"
                    "本沙盒项目已就绪，请直接在「会后审核台」新建会议并粘贴或上传连续会议转写稿进行实测。"
                ),
                current_stage="架构设计与方案评审期",
            )
            session.add(default_project)
            session.commit()
    finally:
        if owns_session:
            session.close()
