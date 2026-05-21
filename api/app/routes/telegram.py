import random
import string
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from ..database import get_db
from ..models import Pacient
from ..schemas import TelegramLinkRequest, TelegramConfirmRequest

router = APIRouter(prefix="/api/telegram", tags=["telegram"])


def _gen_code(length: int = 6) -> str:
    return "".join(random.choices(string.ascii_uppercase + string.digits, k=length))


@router.post("/link-code")
async def generate_link_code(body: TelegramLinkRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Pacient).where(Pacient.id == body.pacient_id))
    pacient = result.scalar_one_or_none()
    if not pacient:
        raise HTTPException(status_code=404, detail="Pacient no trobat")

    code = _gen_code()
    # RGPD: link code has 24h expiry; chat_id only stored after explicit confirmation
    pacient.telegram_link_code = code
    pacient.telegram_link_expires_at = datetime.now(timezone.utc) + timedelta(hours=24)
    await db.commit()
    return {"code": code, "expires_in_hours": 24}


@router.post("/confirm")
async def confirm_telegram(body: TelegramConfirmRequest, db: AsyncSession = Depends(get_db)):
    now = datetime.now(timezone.utc)
    result = await db.execute(
        select(Pacient).where(
            Pacient.telegram_link_code == body.code,
            Pacient.telegram_link_expires_at > now,
        )
    )
    pacient = result.scalar_one_or_none()
    if not pacient:
        raise HTTPException(status_code=400, detail="Codi invàlid o caducat")

    # RGPD: storing chat_id only after patient explicitly completed the link flow
    pacient.telegram_chat_id = body.chat_id
    if body.username:
        pacient.telegram_username = body.username
    pacient.telegram_link_code = None
    pacient.telegram_link_expires_at = None
    await db.commit()
    return {"ok": True}
