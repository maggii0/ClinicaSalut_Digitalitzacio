from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from ..database import get_db
from ..models import Metge
from ..schemas import MetgeCreate, MetgeRead

router = APIRouter(prefix="/api/metges", tags=["metges"])


@router.get("", response_model=list[MetgeRead])
async def list_metges(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Metge).order_by(Metge.cognom))
    return result.scalars().all()


@router.post("", response_model=MetgeRead, status_code=201)
async def create_metge(body: MetgeCreate, db: AsyncSession = Depends(get_db)):
    metge = Metge(**body.model_dump())
    db.add(metge)
    await db.commit()
    await db.refresh(metge)
    return metge
