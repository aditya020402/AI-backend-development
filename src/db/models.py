from datetime import datetime
from sqlalchemy import Boolean, DateTime, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from pgvector.sqlalchemy import Vector
from src.config import settings


class Base(DeclarativeBase):
    pass


class TroubleshootingKnowledgeBase(Base):
    __tablename__ = "troubleshooting_knowledge_base"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(500))
    content: Mapped[str] = mapped_column(Text)
    alert_type: Mapped[str] = mapped_column(String(200))
    embedding: Mapped[list] = mapped_column(Vector(settings.embedding_dimensions))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class OperatorRegistry(Base):
    __tablename__ = "operator_registry"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    operator_name: Mapped[str] = mapped_column(String(200), unique=True)
    operator_class: Mapped[str] = mapped_column(String(500))
    capabilities: Mapped[dict] = mapped_column(JSONB)
    parameters_schema: Mapped[dict] = mapped_column(JSONB)
    is_destructive: Mapped[bool] = mapped_column(Boolean, default=False)
    description: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list] = mapped_column(Vector(settings.embedding_dimensions))


class IncidentPattern(Base):
    __tablename__ = "incident_patterns"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    pattern_name: Mapped[str] = mapped_column(String(200))
    alert_type: Mapped[str] = mapped_column(String(200))
    yaml_blueprint: Mapped[str] = mapped_column(Text)
    description: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list] = mapped_column(Vector(settings.embedding_dimensions))


class LessonLearned(Base):
    __tablename__ = "lessons_learned"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    incident_type: Mapped[str] = mapped_column(String(200))
    failure_mode: Mapped[str] = mapped_column(Text)
    corrective_action: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list] = mapped_column(Vector(settings.embedding_dimensions))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
