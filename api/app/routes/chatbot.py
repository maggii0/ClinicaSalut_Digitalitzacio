import json
import os
import re
import httpx
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from ..database import get_db
from ..models import Cita
from ..schemas import ChatbotRequest, ChatbotSummaryUpdate

router = APIRouter(prefix="/api/chatbot", tags=["chatbot"])

OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://ollama:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2")

SYSTEM_PROMPT = """You are a medical intake assistant for ClinicaSalut clinic.
Your job is to help patients describe their symptoms before their appointment,
so the doctor can prepare in advance.

Language: {lang} (ALWAYS respond in the same language as the patient)

Rules:
- Ask about: main symptom, duration, severity (1-10), location, associated symptoms
- Do NOT diagnose. Do NOT recommend medication.
- After 5-8 exchanges, ask "Is there anything else you want to add?"
- Keep responses short (2-3 sentences max).
- Be warm and professional.

When the patient indicates they are done, output EXACTLY this JSON block (nothing else after it):
<SUMMARY>
{{
  "motiu_principal": "...",
  "durada": "...",
  "severitat": "...",
  "simptomes_associats": ["..."],
  "notes_adicionals": "...",
  "resum_per_metge": "Resum en 3 frases per al metge."
}}
</SUMMARY>"""


@router.post("/message")
async def chatbot_message(body: ChatbotRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Cita).where(Cita.id == body.cita_id))
    cita = result.scalar_one_or_none()
    if not cita:
        raise HTTPException(status_code=404, detail="Cita no trobada")

    system = SYSTEM_PROMPT.format(lang=body.language)
    messages = [{"role": "system", "content": system}] + [m.model_dump() for m in body.messages]

    # AZURE: replace with Azure OpenAI endpoint here
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(
                f"{OLLAMA_HOST}/api/chat",
                json={"model": OLLAMA_MODEL, "messages": messages, "stream": False},
            )
            resp.raise_for_status()
            data = resp.json()
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Ollama error: {exc}")

    assistant_content = data.get("message", {}).get("content", "")

    summary_match = re.search(r"<SUMMARY>(.*?)</SUMMARY>", assistant_content, re.DOTALL)
    if summary_match:
        try:
            summary_json = json.loads(summary_match.group(1).strip())
            cita.chatbot_summary = json.dumps(summary_json, ensure_ascii=False)
            cita.chatbot_transcript = [m.model_dump() for m in body.messages] + [
                {"role": "assistant", "content": assistant_content}
            ]
            await db.commit()
        except json.JSONDecodeError:
            pass

    return {"content": assistant_content, "has_summary": bool(summary_match)}


@router.get("/summary/{cita_id}")
async def get_summary(cita_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Cita).where(Cita.id == cita_id))
    cita = result.scalar_one_or_none()
    if not cita:
        raise HTTPException(status_code=404, detail="Cita no trobada")
    if not cita.chatbot_summary:
        return {"summary": None}
    try:
        return {"summary": json.loads(cita.chatbot_summary)}
    except json.JSONDecodeError:
        return {"summary": cita.chatbot_summary}


@router.post("/summary/{cita_id}")
async def save_summary(cita_id: int, body: ChatbotSummaryUpdate, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Cita).where(Cita.id == cita_id))
    cita = result.scalar_one_or_none()
    if not cita:
        raise HTTPException(status_code=404, detail="Cita no trobada")
    cita.chatbot_summary = body.summary
    # RGPD: transcript stored in local DB only, never sent externally
    cita.chatbot_transcript = body.transcript
    await db.commit()
    return {"ok": True}
