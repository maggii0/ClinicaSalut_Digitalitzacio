# ClinicaSalut Integration Hub v2 (CSIH-2)

Medical clinic appointment system with AI-powered symptom intake chatbot, email reminders, and optional Telegram notifications.

## Quick start

```bash
cp .env.example .env   # edit if needed
docker compose up --build
```

That's it. All services start automatically (see startup sequence below).

## Access points

| Service | URL | Credentials |
|---|---|---|
| Booking (patient) | http://localhost:5000/booking | — |
| Dashboard (admin) | http://localhost:5000/dashboard | admin / changeme |
| API docs | http://localhost:5000/docs | — |
| Mailpit (email UI) | http://localhost:8025 | — |
| n8n | http://localhost:5678 | admin / changeme |
| Ollama API | http://localhost:11434 | — |

## Startup sequence

1. **postgres** starts → healthcheck passes
2. **api** starts → runs `alembic upgrade head` → seeds DB if empty → serves on :5000
3. **worker** starts → APScheduler checks reminders every 5 min
4. **ollama** starts → **ollama-init** pulls `llama3.2` (first run: ~2 GB download)
5. **mailpit** starts → SMTP on :1025, web UI on :8025
6. **n8n** starts → `import.sh` imports workflows one by one → UI on :5678

> **Note:** The first `ollama-init` pull takes several minutes depending on your connection.

## Demo script (5 minutes)

1. Open **http://localhost:5000/booking** — book an appointment as a new patient.
2. The chatbot widget appears after booking. Describe symptoms in Catalan. Toggle to Spanish and watch the language switch reset the conversation gracefully.
3. Complete the conversation (say "ja he acabat" / "ya he terminado"). The summary is saved automatically.
4. Open **http://localhost:5000/dashboard** (admin / changeme) — see the new appointment in the table.
5. Click the appointment row → see the structured chatbot summary with severity bar, symptom tags, and doctor summary card.
6. Open **http://localhost:8025** (Mailpit) — to trigger a reminder email immediately, create a test appointment 24 h ahead:
   ```bash
   curl -s -X POST http://localhost:5000/api/cites \
     -H "Content-Type: application/json" \
     -d '{"pacient_id":1,"metge_id":1,"data_hora":"'$(date -d '+24 hours' --iso-8601=seconds)'","preferencia_contacte":"email"}'
   ```
   The worker checks every 5 minutes and sends the reminder.
7. *(Optional)* Set `TELEGRAM_BOT_TOKEN` in `.env` and restart `n8n`. Use `/start <code>` in the bot to test the Telegram linking flow.

## Telegram setup (optional)

1. Create a bot via @BotFather → get a token.
2. Set `TELEGRAM_BOT_TOKEN=<token>` in `.env`.
3. `docker compose up -d n8n` to reload n8n with the token.
4. In the booking page, enter your Telegram username and choose "Telegram" as contact preference.
5. After booking, call the link-code API:
   ```bash
   curl -X POST http://localhost:5000/api/telegram/link-code \
     -H "Content-Type: application/json" \
     -d '{"pacient_id": 1}'
   ```
6. Send `/start <code>` to the bot → your chat_id is stored.

## Azure deployment

See [`azure/README_azure.md`](azure/README_azure.md).

> **RGPD:** Ollama runs locally — patient chatbot transcripts never leave your infrastructure.
> For Azure, replace Ollama with Azure OpenAI (westeurope region).
> See `# AZURE:` comments in `api/app/routes/chatbot.py`.

## Tech stack

| Layer | Technology |
|---|---|
| API | Python 3.11 + FastAPI |
| DB | PostgreSQL 16 + Alembic migrations |
| AI Chatbot | Ollama + llama3.2 (local) |
| Notifications | Email (Mailpit locally) + Telegram via n8n |
| Background jobs | APScheduler (worker container) |
| Infrastructure | Docker Compose / Azure Container Apps |
