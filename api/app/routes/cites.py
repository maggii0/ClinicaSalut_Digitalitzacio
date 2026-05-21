from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from ..database import get_db
from ..models import Cita, EstatCita
from ..schemas import CitaCreate, CitaUpdate, CitaRead

router = APIRouter(prefix="/api/cites", tags=["cites"])


@router.get("", response_model=list[CitaRead])
async def list_cites(
    metge_id: int | None = Query(None),
    estat: EstatCita | None = Query(None),
    data_from: datetime | None = Query(None),
    data_to: datetime | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    q = select(Cita).options(selectinload(Cita.pacient), selectinload(Cita.metge))
    if metge_id:
        q = q.where(Cita.metge_id == metge_id)
    if estat:
        q = q.where(Cita.estat == estat)
    if data_from:
        q = q.where(Cita.data_hora >= data_from)
    if data_to:
        q = q.where(Cita.data_hora <= data_to)
    q = q.order_by(Cita.data_hora)
    result = await db.execute(q)
    return result.scalars().all()


@router.post("", response_model=CitaRead, status_code=201)
async def create_cita(body: CitaCreate, db: AsyncSession = Depends(get_db)):
    cita = Cita(**body.model_dump())
    db.add(cita)
    await db.commit()
    await db.refresh(cita)
    result = await db.execute(
        select(Cita).options(selectinload(Cita.pacient), selectinload(Cita.metge)).where(Cita.id == cita.id)
    )
    return result.scalar_one()


@router.get("/{cita_id}", response_model=CitaRead)
async def get_cita(cita_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Cita).options(selectinload(Cita.pacient), selectinload(Cita.metge)).where(Cita.id == cita_id)
    )
    cita = result.scalar_one_or_none()
    if not cita:
        raise HTTPException(status_code=404, detail="Cita no trobada")
    return cita


@router.put("/{cita_id}", response_model=CitaRead)
async def update_cita(cita_id: int, body: CitaUpdate, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Cita).where(Cita.id == cita_id))
    cita = result.scalar_one_or_none()
    if not cita:
        raise HTTPException(status_code=404, detail="Cita no trobada")
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(cita, k, v)
    await db.commit()
    result = await db.execute(
        select(Cita).options(selectinload(Cita.pacient), selectinload(Cita.metge)).where(Cita.id == cita_id)
    )
    return result.scalar_one()


@router.delete("/{cita_id}", status_code=204)
async def delete_cita(cita_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Cita).where(Cita.id == cita_id))
    cita = result.scalar_one_or_none()
    if not cita:
        raise HTTPException(status_code=404, detail="Cita no trobada")
    cita.estat = EstatCita.cancellada
    await db.commit()
