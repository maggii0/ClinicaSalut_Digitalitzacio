import json
import os
import secrets
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from .database import AsyncSessionLocal
from .models import Cita, EstatCita, Pacient, Metge
from .seed import seed_if_empty
from .routes import cites, pacients, metges, chatbot, telegram, stats

TEMPLATES_DIR = os.path.join(os.path.dirname(__file__), "..", "templates")
STATIC_DIR = os.path.join(os.path.dirname(__file__), "..", "static")

templates = Jinja2Templates(directory=TEMPLATES_DIR)

DASHBOARD_USER = os.getenv("DASHBOARD_USER", "admin")
DASHBOARD_PASSWORD = os.getenv("DASHBOARD_PASSWORD", "changeme")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Alembic upgrade head runs before uvicorn starts (see Dockerfile CMD)
    # so the schema is already in place; just seed if the DB is empty
    async with AsyncSessionLocal() as db:
        await seed_if_empty(db)
    yield


app = FastAPI(
    title="ClinicaSalut Integration Hub v2",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

for router in [cites.router, pacients.router, metges.router, chatbot.router, telegram.router, stats.router]:
    app.include_router(router)


def _check_auth(request: Request) -> bool:
    import base64
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Basic "):
        return False
    try:
        decoded = base64.b64decode(auth[6:]).decode()
        user, pw = decoded.split(":", 1)
        return (
            secrets.compare_digest(user, DASHBOARD_USER)
            and secrets.compare_digest(pw, DASHBOARD_PASSWORD)
        )
    except Exception:
        return False


def require_auth(request: Request):
    if not _check_auth(request):
        raise HTTPException(
            status_code=401,
            headers={"WWW-Authenticate": 'Basic realm="ClinicaSalut Dashboard"'},
        )


@app.get("/", include_in_schema=False)
async def root():
    return RedirectResponse(url="/booking")


@app.get("/booking", include_in_schema=False)
async def booking_page(request: Request):
    async with AsyncSessionLocal() as db:
        p_res = await db.execute(select(Pacient).order_by(Pacient.cognom))
        m_res = await db.execute(select(Metge).order_by(Metge.cognom))
        pacients_list = p_res.scalars().all()
        metges_list = m_res.scalars().all()
    return templates.TemplateResponse("booking.html", {
        "request": request,
        "pacients": pacients_list,
        "metges": metges_list,
    })


@app.get("/dashboard", include_in_schema=False)
async def dashboard_page(request: Request, _=Depends(require_auth)):
    async with AsyncSessionLocal() as db:
        q = select(Cita).options(
            selectinload(Cita.pacient), selectinload(Cita.metge)
        ).order_by(Cita.data_hora.desc())
        result = await db.execute(q)
        cites_list = result.scalars().all()

    stats_data = {
        "total": len(cites_list),
        "pendent": sum(1 for c in cites_list if c.estat == EstatCita.pendent),
        "confirmada": sum(1 for c in cites_list if c.estat == EstatCita.confirmada),
        "cancellada": sum(1 for c in cites_list if c.estat == EstatCita.cancellada),
        "completada": sum(1 for c in cites_list if c.estat == EstatCita.completada),
        "email_enviats": sum(1 for c in cites_list if c.recordatori_email_enviat),
        "telegram_enviats": sum(1 for c in cites_list if c.recordatori_telegram_enviat),
    }
    return templates.TemplateResponse("dashboard.html", {
        "request": request,
        "cites": cites_list,
        "stats": stats_data,
    })


@app.get("/dashboard/cita/{cita_id}", include_in_schema=False)
async def doctor_view(cita_id: int, request: Request, _=Depends(require_auth)):
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(Cita)
            .options(selectinload(Cita.pacient), selectinload(Cita.metge))
            .where(Cita.id == cita_id)
        )
        cita = result.scalar_one_or_none()

    if not cita:
        raise HTTPException(status_code=404, detail="Cita no trobada")

    summary = None
    if cita.chatbot_summary:
        try:
            summary = json.loads(cita.chatbot_summary)
        except json.JSONDecodeError:
            summary = {"resum_per_metge": cita.chatbot_summary}

    return templates.TemplateResponse("doctor_view.html", {
        "request": request,
        "cita": cita,
        "summary": summary,
    })
