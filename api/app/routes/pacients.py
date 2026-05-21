from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from ..database import get_db
from ..models import Pacient
from ..schemas import PacientCreate, PacientUpdate, PacientRead

router = APIRouter(prefix="/api/pacients", tags=["pacients"])


@router.get("", response_model=list[PacientRead])
async def list_pacients(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Pacient).order_by(Pacient.cognom))
    return result.scalars().all()


@router.post("", response_model=PacientRead, status_code=201)
async def create_pacient(body: PacientCreate, db: AsyncSession = Depends(get_db)):
    pacient = Pacient(**body.model_dump())
    db.add(pacient)
    await db.commit()
    await db.refresh(pacient)
    return pacient


@router.get("/{pacient_id}", response_model=PacientRead)
async def get_pacient(pacient_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Pacient).where(Pacient.id == pacient_id))
    pacient = result.scalar_one_or_none()
    if not pacient:
        raise HTTPException(status_code=404, detail="Pacient no trobat")
    return pacient


@router.put("/{pacient_id}", response_model=PacientRead)
async def update_pacient(pacient_id: int, body: PacientUpdate, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Pacient).where(Pacient.id == pacient_id))
    pacient = result.scalar_one_or_none()
    if not pacient:
        raise HTTPException(status_code=404, detail="Pacient no trobat")
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(pacient, k, v)
    await db.commit()
    await db.refresh(pacient)
    return pacient
