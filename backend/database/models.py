"""SQLAlchemy ORM models for PatramGuard AI audit and workflow persistence."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    create_engine,
    event,
    inspect,
    text,
)
from sqlalchemy.engine import make_url
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

from backend.config import get_settings

Base = declarative_base()


class DocumentRecord(Base):
    __tablename__ = "documents"

    document_id = Column(String(64), primary_key=True, index=True)
    owner_id = Column(String(128), nullable=True, index=True)
    filename = Column(String(255), nullable=False)
    content_type = Column(String(64), default="application/octet-stream")
    file_path = Column(Text, nullable=False)
    quarantine_path = Column(Text, nullable=True)
    sha256 = Column(String(64), nullable=False, index=True)
    size_bytes = Column(Integer, default=0)
    page_count = Column(Integer, default=0)
    status = Column(String(32), default="UPLOADED")
    security_status = Column(String(32), default="CLEAN")
    quarantined = Column(Boolean, default=False)
    model_used = Column(String(128), nullable=True)
    execution_mode = Column(String(64), default="heuristic_test_only")
    is_mock_model = Column(Boolean, default=True)
    task = Column(String(64), default="general_extraction")
    metadata_json = Column(Text, default="{}")
    security_json = Column(Text, default="{}")
    raw_model_response = Column(Text, default="")
    processing_time_ms = Column(Float, default=0.0)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    pages = relationship("PageRecord", back_populates="document", cascade="all, delete-orphan")
    fields = relationship("ExtractedFieldRecord", back_populates="document", cascade="all, delete-orphan")
    security_events = relationship("SecurityEventRecord", back_populates="document", cascade="all, delete-orphan")
    audit_logs = relationship("AuditLogRecord", back_populates="document", cascade="all, delete-orphan")


class UserAccountRecord(Base):
    __tablename__ = "user_accounts"

    user_id = Column(String(128), primary_key=True, index=True)
    role = Column(String(32), nullable=False, index=True)
    status = Column(String(32), nullable=False, default="active", index=True)
    display_name = Column(String(160), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    credentials = relationship("CredentialRecord", back_populates="user", cascade="all, delete-orphan")


class CredentialRecord(Base):
    __tablename__ = "credentials"

    credential_id = Column(String(64), primary_key=True, index=True)
    user_id = Column(String(128), ForeignKey("user_accounts.user_id", ondelete="CASCADE"), nullable=False, index=True)
    role = Column(String(32), nullable=False, index=True)
    token_hash = Column(String(64), nullable=False, unique=True, index=True)
    token_prefix = Column(String(24), nullable=False)
    label = Column(String(160), nullable=True)
    expires_at = Column(DateTime, nullable=True, index=True)
    revoked_at = Column(DateTime, nullable=True, index=True)
    last_used_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("UserAccountRecord", back_populates="credentials")


class AuthenticationEventRecord(Base):
    __tablename__ = "authentication_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(String(128), nullable=True, index=True)
    credential_id = Column(String(64), nullable=True, index=True)
    action = Column(String(64), nullable=False, index=True)
    success = Column(Boolean, nullable=False, default=False)
    reason = Column(Text, default="")
    created_at = Column(DateTime, default=datetime.utcnow, index=True)


class PageRecord(Base):
    __tablename__ = "pages"

    id = Column(Integer, primary_key=True, autoincrement=True)
    document_id = Column(String(64), ForeignKey("documents.document_id", ondelete="CASCADE"), index=True)
    page_number = Column(Integer, nullable=False)
    image_path = Column(Text, nullable=False)
    preprocessed_path = Column(Text, nullable=True)
    width = Column(Integer, default=0)
    height = Column(Integer, default=0)
    quality_score = Column(Float, default=0.0)
    quality_grade = Column(String(32), default="unknown")
    quality_json = Column(Text, default="{}")
    preprocessing_json = Column(Text, default="{}")

    document = relationship("DocumentRecord", back_populates="pages")


class ExtractedFieldRecord(Base):
    __tablename__ = "extracted_fields"

    field_id = Column(String(64), primary_key=True, index=True)
    document_id = Column(String(64), ForeignKey("documents.document_id", ondelete="CASCADE"), index=True)
    field_name = Column(String(128), nullable=False)
    field_type = Column(String(64), default="text")
    value = Column(Text, nullable=True)
    masked_value = Column(Text, nullable=True)
    page_number = Column(Integer, default=1)
    criticality = Column(String(32), default="medium")
    decision = Column(String(32), nullable=False, index=True)
    decision_codes_json = Column(Text, default="[]")
    decision_reasons_json = Column(Text, default="[]")
    overall_risk = Column(Float, default=0.0)
    risk_json = Column(Text, default="{}")
    verification_json = Column(Text, default="{}")
    evidence_json = Column(Text, default="[]")
    pii_detected = Column(Boolean, default=False)
    pii_types_json = Column(Text, default="[]")
    model_name = Column(String(128), default="unknown")
    execution_mode = Column(String(64), default="heuristic_test_only")
    is_mock_model = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    document = relationship("DocumentRecord", back_populates="fields")
    review_item = relationship("ReviewItemRecord", back_populates="field", uselist=False, cascade="all, delete-orphan")


class ReviewItemRecord(Base):
    __tablename__ = "review_items"

    review_id = Column(String(64), primary_key=True, index=True)
    document_id = Column(String(64), ForeignKey("documents.document_id", ondelete="CASCADE"), index=True)
    field_id = Column(String(64), ForeignKey("extracted_fields.field_id", ondelete="CASCADE"), unique=True)
    field_name = Column(String(128), nullable=False)
    assigned_reviewer_id = Column(String(128), nullable=True, index=True)
    model_value = Column(Text, nullable=True)
    model_decision = Column(String(32), nullable=False)
    independent_value = Column(Text, nullable=True)
    crop_value = Column(Text, nullable=True)
    overall_risk = Column(Float, default=0.0)
    status = Column(String(32), default="PENDING", index=True)  # PENDING | RESOLVED
    reviewer_action = Column(String(32), nullable=True)  # accept | correct | reject
    reviewer_value = Column(Text, nullable=True)
    reviewer_name = Column(String(128), nullable=True)
    reviewer_notes = Column(Text, default="")
    created_at = Column(DateTime, default=datetime.utcnow)
    reviewed_at = Column(DateTime, nullable=True)

    field = relationship("ExtractedFieldRecord", back_populates="review_item")


class SecurityEventRecord(Base):
    __tablename__ = "security_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    document_id = Column(String(64), ForeignKey("documents.document_id", ondelete="CASCADE"), nullable=True, index=True)
    event_type = Column(String(64), nullable=False)
    severity = Column(String(32), default="info")
    message = Column(Text, nullable=False)
    details_json = Column(Text, default="{}")
    created_at = Column(DateTime, default=datetime.utcnow)

    document = relationship("DocumentRecord", back_populates="security_events")


class AuditLogRecord(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    document_id = Column(String(64), ForeignKey("documents.document_id", ondelete="CASCADE"), nullable=True, index=True)
    agent = Column(String(64), nullable=False)
    stage = Column(String(128), nullable=False)
    status = Column(String(32), nullable=False)
    duration_ms = Column(Float, default=0.0)
    details = Column(Text, default="")
    created_at = Column(DateTime, default=datetime.utcnow)

    document = relationship("DocumentRecord", back_populates="audit_logs")


class EvaluationRunRecord(Base):
    __tablename__ = "evaluation_runs"

    run_id = Column(String(64), primary_key=True, index=True)
    dataset = Column(String(128), nullable=False)
    split = Column(String(32), default="test")
    model_name = Column(String(128), default="unknown")
    is_mock_model = Column(Boolean, default=True)
    total_samples = Column(Integer, default=0)
    summary_json = Column(Text, default="{}")
    experiments_json = Column(Text, default="[]")
    risk_coverage_json = Column(Text, default="[]")
    created_at = Column(DateTime, default=datetime.utcnow)


_ENGINE = None
_SESSION_LOCAL = None


def database_url(value: str):
    url = make_url(value)
    if url.drivername in {"postgres", "postgresql"}:
        return url.set(drivername="postgresql+psycopg")
    return url


def get_engine():
    global _ENGINE
    if _ENGINE is None:
        settings = get_settings()
        url = database_url(settings.database_url)
        is_sqlite = url.get_backend_name() == "sqlite"
        connect_args = {"check_same_thread": False, "timeout": 15} if is_sqlite else {}
        _ENGINE = create_engine(url, connect_args=connect_args, pool_pre_ping=not is_sqlite, hide_parameters=True)
        if is_sqlite:
            @event.listens_for(_ENGINE, "connect")
            def _set_sqlite_pragmas(dbapi_conn, _conn_record):
                cursor = dbapi_conn.cursor()
                cursor.execute("PRAGMA foreign_keys=ON;")
                cursor.execute("PRAGMA journal_mode=WAL;")
                cursor.execute("PRAGMA busy_timeout=5000;")
                cursor.close()
    return _ENGINE


def get_session_factory():
    global _SESSION_LOCAL
    if _SESSION_LOCAL is None:
        _SESSION_LOCAL = sessionmaker(autocommit=False, autoflush=False, bind=get_engine())
    return _SESSION_LOCAL


def init_db() -> None:
    engine = get_engine()
    Base.metadata.create_all(bind=engine)
    with engine.begin() as conn:
        inspector = inspect(conn)
        for table in ("documents", "extracted_fields"):
            cols = {column["name"] for column in inspector.get_columns(table)}
            if "execution_mode" not in cols:
                conn.execute(
                    text(f"ALTER TABLE {table} ADD COLUMN execution_mode VARCHAR(64) DEFAULT 'heuristic_test_only'")
                )
        document_cols = {column["name"] for column in inspector.get_columns("documents")}
        if "owner_id" not in document_cols:
            conn.execute(text("ALTER TABLE documents ADD COLUMN owner_id VARCHAR(128)"))
        review_cols = {column["name"] for column in inspector.get_columns("review_items")}
        if "assigned_reviewer_id" not in review_cols:
            conn.execute(text("ALTER TABLE review_items ADD COLUMN assigned_reviewer_id VARCHAR(128)"))


def get_db():
    SessionLocal = get_session_factory()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
