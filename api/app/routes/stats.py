from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from ..database import get_db
from ..models import Cita, EstatCita
from ..schemas import StatsRead

router = APIRouter(prefix="/api/stats", tags=["stats"])


@router.get("", response_model=StatsRead)
async def get_stats(db: AsyncSession = Depends(get_db)):
    total_result = await db.execute(select(func.count()).select_from(Cita))
    total = total_result.scalar_one()

    per_estat: dict[str, int] = {}
    for estat in EstatCita:
        r = await db.execute(select(func.count()).select_from(Cita).where(Cita.estat == estat))
        per_estat[estat.value] = r.scalar_one()

    now = datetime.now(timezone.utc)
    upcoming_result = await db.execute(
        select(func.count()).select_from(Cita).where(
            Cita.data_hora >= now,
            Cita.data_hora <= now + timedelta(hours=24),
            Cita.estat.in_([EstatCita.pendent, EstatCita.confirmada]),
        )
    )
    properes_24h = upcoming_result.scalar_one()

    email_result = await db.execute(
        select(func.count()).select_from(Cita).where(Cita.recordatori_email_enviat == True)
    )
    telegram_result = await db.execute(
        select(func.count()).select_from(Cita).where(Cita.recordatori_telegram_enviat == True)
    )

    return StatsRead(
        total_cites=total,
        per_estat=per_estat,
        properes_24h=properes_24h,
        recordatoris_email_enviats=email_result.scalar_one(),
        recordatoris_telegram_enviats=telegram_result.scalar_one(),
    )
