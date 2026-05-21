import enum
from datetime import datetime
from sqlalchemy import (
    Integer, String, Text, Boolean, DateTime, ForeignKey,
    Enum as SAEnum, JSON, func
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .database import Base


class EstatCita(str, enum.Enum):
    pendent = "pendent"
    confirmada = "confirmada"
    cancellada = "cancellada"
    completada = "completada"


class PreferenciaContacte(str, enum.Enum):
    email = "email"
    telegram = "telegram"


class Pacient(Base):
    __tablename__ = "pacients"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nom: Mapped[str] = mapped_column(String(100))
    cognom: Mapped[str] = mapped_column(String(100))
    data_naixement: Mapped[str | None] = mapped_column(String(20), nullable=True)
    # RGPD: PII field — never log to stdout
    email: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    # RGPD: PII field
    telefon: Mapped[str | None] = mapped_column(String(30), nullable=True)
    telegram_username: Mapped[str | None] = mapped_column(String(100), nullable=True)
    # RGPD: stored only after explicit patient consent
    telegram_chat_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    telegram_link_code: Mapped[str | None] = mapped_column(String(10), nullable=True)
    telegram_link_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    language_preference: Mapped[str] = mapped_column(String(5), default="ca")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    cites: Mapped[list["Cita"]] = relationship("Cita", back_populates="pacient")


class Metge(Base):
    __tablename__ = "metges"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nom: Mapped[str] = mapped_column(String(100))
    cognom: Mapped[str] = mapped_column(String(100))
    especialitat: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    cites: Mapped[list["Cita"]] = relationship("Cita", back_populates="metge")


class Cita(Base):
    __tablename__ = "cites"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    pacient_id: Mapped[int] = mapped_column(Integer, ForeignKey("pacients.id"))
    metge_id: Mapped[int] = mapped_column(Integer, ForeignKey("metges.id"))
    data_hora: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    durada_minuts: Mapped[int] = mapped_column(Integer, default=30)
    motiu: Mapped[str | None] = mapped_column(Text, nullable=True)
    estat: Mapped[EstatCita] = mapped_column(SAEnum(EstatCita), default=EstatCita.pendent)
    preferencia_contacte: Mapped[PreferenciaContacte] = mapped_column(
        SAEnum(PreferenciaContacte), default=PreferenciaContacte.email
    )
    chatbot_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    # RGPD: transcript stored locally in DB, never sent to external APIs (Ollama is local)
    chatbot_transcript: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    recordatori_email_enviat: Mapped[bool] = mapped_column(Boolean, default=False)
    recordatori_telegram_enviat: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    pacient: Mapped["Pacient"] = relationship("Pacient", back_populates="cites")
    metge: Mapped["Metge"] = relationship("Metge", back_populates="cites")
