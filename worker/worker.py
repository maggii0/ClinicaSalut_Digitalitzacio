"""Background reminder worker — runs APScheduler every 5 minutes."""
import asyncio
import logging
import os
import smtplib
from datetime import datetime, timedelta, timezone
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import httpx
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import selectinload

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

DATABASE_URL = (
    f"postgresql+asyncpg://{os.getenv('POSTGRES_USER', 'csih_user')}:"
    f"{os.getenv('POSTGRES_PASSWORD', 'changeme')}@"
    f"{os.getenv('POSTGRES_HOST', 'postgres')}:"
    f"{os.getenv('POSTGRES_PORT', '5432')}/"
    f"{os.getenv('POSTGRES_DB', 'csih')}"
)

SMTP_HOST = os.getenv("SMTP_HOST", "mailpit")
SMTP_PORT = int(os.getenv("SMTP_PORT", "1025"))
SMTP_FROM = os.getenv("SMTP_FROM", "noreply@clinicasalut.local")
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
N8N_WEBHOOK_URL = os.getenv("N8N_WEBHOOK_URL", "http://n8n:5678/webhook/system-reminder")

engine = create_async_engine(DATABASE_URL, echo=False, pool_pre_ping=True)
Session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


def _build_email_html(cita) -> str:
    """Plain HTML email. PII used only in email body, not logged."""
    dt = cita.data_hora.strftime("%d/%m/%Y a les %H:%M")
    doctor = f"Dr/a {cita.metge.nom} {cita.metge.cognom}" if cita.metge else "el vostre metge"
    # RGPD: patient PII only in email body — not logged to stdout
    return f"""<!DOCTYPE html>
<html lang="ca">
<head><meta charset="UTF-8"/><title>Recordatori de cita</title></head>
<body style="font-family:Inter,sans-serif;max-width:520px;margin:auto;padding:2rem;background:#f8f9fa;">
  <div style="background:#3d9e9e;color:#fff;padding:1.5rem;border-radius:8px 8px 0 0;">
    <h1 style="margin:0;font-size:1.4rem;">ClinicaSalut</h1>
  </div>
  <div style="background:#fff;padding:2rem;border-radius:0 0 8px 8px;border:1px solid #dde8e8;">
    <p>Hola, {cita.pacient.nom if cita.pacient else "pacient"},</p>
    <p>Us recordem que teniu una cita programada per <strong>{dt}</strong> amb <strong>{doctor}</strong>.</p>
    <div style="background:#e8f5f5;border-left:3px solid #3d9e9e;padding:1rem;border-radius:0 6px 6px 0;margin:1.5rem 0;">
      <strong>Adreça de la clínica:</strong><br/>
      ClinicaSalut · Carrer Exemple 123, Barcelona
    </div>
    <p>Si necessiteu cancel·lar la cita, si us plau contacteu-nos amb antelació.</p>
    <p style="color:#6b8080;font-size:0.85rem;margin-top:2rem;">Aquest és un missatge automàtic. No responeu a aquest correu.</p>
  </div>
</body>
</html>"""


def _send_email(cita) -> None:
    msg = MIMEMultipart("alternative")
    msg["Subject"] = "Recordatori de cita — ClinicaSalut"
    msg["From"] = SMTP_FROM
    # RGPD: patient email used in transport only, not logged
    msg["To"] = cita.pacient.email
    msg.attach(MIMEText(_build_email_html(cita), "html"))
    with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
        if SMTP_USER:
            server.login(SMTP_USER, SMTP_PASSWORD)
        server.sendmail(SMTP_FROM, [cita.pacient.email], msg.as_string())


async def _post_telegram_webhook(cita) -> None:
    payload = {
        "cita_id": cita.id,
        "chat_id": cita.pacient.telegram_chat_id,
        "data_hora": cita.data_hora.isoformat(),
        "doctor": f"Dr/a {cita.metge.nom} {cita.metge.cognom}" if cita.metge else "",
    }
    async with httpx.AsyncClient(timeout=10.0) as client:
        r = await client.post(N8N_WEBHOOK_URL, json=payload)
        r.raise_for_status()


async def check_reminders() -> None:
    log.info("Running reminder check")
    now = datetime.now(timezone.utc)
    window_start = now + timedelta(hours=23)
    window_end = now + timedelta(hours=25)

    from sqlalchemy import text
    try:
        async with Session() as db:
            result = await db.execute(
                text("""
                    SELECT c.id, c.pacient_id, c.metge_id, c.data_hora, c.estat,
                           c.preferencia_contacte,
                           c.recordatori_email_enviat, c.recordatori_telegram_enviat,
                           p.nom AS p_nom, p.email AS p_email, p.telegram_chat_id,
                           m.nom AS m_nom, m.cognom AS m_cognom
                    FROM cites c
                    JOIN pacients p ON p.id = c.pacient_id
                    LEFT JOIN metges m ON m.id = c.metge_id
                    WHERE c.data_hora BETWEEN :start AND :end
                      AND c.estat IN ('pendent', 'confirmada')
                """),
                {"start": window_start, "end": window_end},
            )
            rows = result.mappings().all()
    except Exception as exc:
        log.error("Reminder check failed (DB not ready?): %s", exc)
        return

    for row in rows:
        cita_id = row["id"]
        try:
            if not row["recordatori_email_enviat"]:
                # Build a lightweight proxy for _send_email
                class _Proxy:
                    pass
                cita = _Proxy()
                cita.id = cita_id
                cita.data_hora = row["data_hora"]
                class _Pacient(_Proxy):
                    pass
                cita.pacient = _Pacient()
                cita.pacient.nom = row["p_nom"]
                cita.pacient.email = row["p_email"]  # RGPD: PII — not logged
                cita.pacient.telegram_chat_id = row["telegram_chat_id"]
                class _Metge(_Proxy):
                    pass
                cita.metge = _Metge()
                cita.metge.nom = row["m_nom"] or ""
                cita.metge.cognom = row["m_cognom"] or ""

                _send_email(cita)
                async with Session() as db:
                    await db.execute(
                        text("UPDATE cites SET recordatori_email_enviat = true WHERE id = :id"),
                        {"id": cita_id},
                    )
                    await db.commit()
                log.info("Email reminder sent for cita %d", cita_id)

            if (
                row["preferencia_contacte"] == "telegram"
                and row["telegram_chat_id"]
                and not row["recordatori_telegram_enviat"]
            ):
                class _Proxy2:
                    pass
                cita2 = _Proxy2()
                cita2.id = cita_id
                cita2.data_hora = row["data_hora"]
                cita2.pacient = type("P", (), {"telegram_chat_id": row["telegram_chat_id"]})()
                cita2.metge = type("M", (), {"nom": row["m_nom"] or "", "cognom": row["m_cognom"] or ""})()

                await _post_telegram_webhook(cita2)
                async with Session() as db:
                    await db.execute(
                        text("UPDATE cites SET recordatori_telegram_enviat = true WHERE id = :id"),
                        {"id": cita_id},
                    )
                    await db.commit()
                log.info("Telegram reminder sent for cita %d", cita_id)

        except Exception as exc:
            log.error("Failed reminder for cita %d: %s", cita_id, exc)


async def main() -> None:
    scheduler = AsyncIOScheduler()
    scheduler.add_job(check_reminders, "interval", minutes=5, next_run_time=datetime.now())
    scheduler.start()
    log.info("Worker started — checking reminders every 5 minutes")
    try:
        while True:
            await asyncio.sleep(60)
    except (KeyboardInterrupt, SystemExit):
        scheduler.shutdown()


if __name__ == "__main__":
    asyncio.run(main())
