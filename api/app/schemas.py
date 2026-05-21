from datetime import datetime
from typing import Any
from pydantic import BaseModel, ConfigDict, EmailStr, field_validator
from .models import EstatCita, PreferenciaContacte


class PacientCreate(BaseModel):
    nom: str
    cognom: str
    data_naixement: str | None = None
    email: str
    telefon: str | None = None
    telegram_username: str | None = None
    language_preference: str = "ca"


class PacientUpdate(BaseModel):
    nom: str | None = None
    cognom: str | None = None
    data_naixement: str | None = None
    email: str | None = None
    telefon: str | None = None
    telegram_username: str | None = None
    language_preference: str | None = None


class PacientRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nom: str
    cognom: str
    data_naixement: str | None
    email: str
    telefon: str | None
    telegram_username: str | None
    telegram_chat_id: str | None
    language_preference: str
    created_at: datetime


class MetgeCreate(BaseModel):
    nom: str
    cognom: str
    especialitat: str
    email: str


class MetgeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nom: str
    cognom: str
    especialitat: str
    email: str
    created_at: datetime


class CitaCreate(BaseModel):
    pacient_id: int
    metge_id: int
    data_hora: datetime
    durada_minuts: int = 30
    motiu: str | None = None
    estat: EstatCita = EstatCita.pendent
    preferencia_contacte: PreferenciaContacte = PreferenciaContacte.email


class CitaUpdate(BaseModel):
    data_hora: datetime | None = None
    durada_minuts: int | None = None
    motiu: str | None = None
    estat: EstatCita | None = None
    preferencia_contacte: PreferenciaContacte | None = None
    chatbot_summary: str | None = None


class CitaRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    pacient_id: int
    metge_id: int
    data_hora: datetime
    durada_minuts: int
    motiu: str | None
    estat: EstatCita
    preferencia_contacte: PreferenciaContacte
    chatbot_summary: str | None
    recordatori_email_enviat: bool
    recordatori_telegram_enviat: bool
    created_at: datetime
    pacient: PacientRead | None = None
    metge: MetgeRead | None = None


class ChatbotMessage(BaseModel):
    role: str
    content: str


class ChatbotRequest(BaseModel):
    cita_id: int
    messages: list[ChatbotMessage]
    language: str = "ca"


class ChatbotSummaryUpdate(BaseModel):
    summary: str
    transcript: list[dict[str, Any]]


class TelegramLinkRequest(BaseModel):
    pacient_id: int


class TelegramConfirmRequest(BaseModel):
    code: str
    chat_id: str
    username: str | None = None


class StatsRead(BaseModel):
    total_cites: int
    per_estat: dict[str, int]
    properes_24h: int
    recordatoris_email_enviats: int
    recordatoris_telegram_enviats: int
