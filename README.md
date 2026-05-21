# ClinicaSalut Integration Hub v2 (CSIH-2)

Sistema de gestió de cites mèdiques amb chatbot d'intel·ligència artificial per a la recollida de símptomes, recordatoris per correu electrònic i notificacions opcionals per Telegram.

## Posada en marxa ràpida

```bash
cp .env.example .env   # editar si cal
docker compose up --build
```

Això és tot. Tots els serveis s'inicien automàticament (vegeu la seqüència d'arrencada més avall).

## Punts d'accés

| Servei | URL | Credencials |
|---|---|---|
| Reserva de cites (pacient) | http://localhost:5000/booking | — |
| Tauler de control (admin) | http://localhost:5000/dashboard | admin / changeme |
| Documentació API | http://localhost:5000/docs | — |
| Mailpit (interfície email) | http://localhost:8025 | — |
| n8n | http://localhost:5678 | admin / changeme |
| API Ollama | http://localhost:11434 | — |

## Seqüència d'arrencada

1. **postgres** s'inicia → el healthcheck passa
2. **api** s'inicia → executa `alembic upgrade head` → pobla la BD si és buida → serveix al :5000
3. **worker** s'inicia → APScheduler comprova recordatoris cada 5 min
4. **ollama** s'inicia → **ollama-init** descarrega `llama3.2` (primera execució: ~2 GB)
5. **mailpit** s'inicia → SMTP al :1025, interfície web al :8025
6. **n8n** s'inicia → `import.sh` importa els workflows un per un → interfície al :5678

> **Nota:** La primera descàrrega de `ollama-init` pot trigar alguns minuts segons la connexió.

## Script de demo (5 minuts)

1. Obrir **http://localhost:5000/booking** — reservar una cita com a nou pacient.
2. El widget del chatbot apareix després de la reserva. Descriure símptomes en català. Canviar a castellà amb el toggle CA/ES i observar com es reinicia la conversa.
3. Acabar la conversa (dir "ja he acabat" / "ya he terminado"). El resum es desa automàticament.
4. Obrir **http://localhost:5000/dashboard** (admin / changeme) — veure la nova cita a la taula.
5. Clicar la fila de la cita → veure el resum estructurat del chatbot amb la barra de severitat, etiquetes de símptomes i la targeta de resum per al metge.
6. Obrir **http://localhost:8025** (Mailpit) — per forçar un recordatori de forma immediata, crear una cita de prova 24 h endavant:
   ```bash
   curl -s -X POST http://localhost:5000/api/cites \
     -H "Content-Type: application/json" \
     -d '{"pacient_id":1,"metge_id":1,"data_hora":"'$(date -d '+24 hours' --iso-8601=seconds)'","preferencia_contacte":"email"}'
   ```
   El worker comprova cada 5 minuts i envia el recordatori.
7. *(Opcional)* Definir `TELEGRAM_BOT_TOKEN` al `.env` i reiniciar `n8n`. Usar `/start <codi>` al bot per provar el flux de vinculació de Telegram.

## Configuració de Telegram (opcional)

1. Crear un bot via @BotFather → obtenir el token.
2. Definir `TELEGRAM_BOT_TOKEN=<token>` al `.env`.
3. `docker compose up -d n8n` per recarregar n8n amb el token.
4. A la pàgina de reserva, introduir el nom d'usuari de Telegram i triar "Telegram" com a preferència de contacte.
5. Després de la reserva, cridar l'API de codi de vinculació:
   ```bash
   curl -X POST http://localhost:5000/api/telegram/link-code \
     -H "Content-Type: application/json" \
     -d '{"pacient_id": 1}'
   ```
6. Enviar `/start <codi>` al bot → el chat_id queda desat.

## Desplegament a Azure

Vegeu [`azure/README_azure.md`](azure/README_azure.md).

> **RGPD:** Ollama s'executa localment — les transcripcions del chatbot dels pacients mai surten de la vostra infraestructura.
> Per a Azure, substituir Ollama per Azure OpenAI (regió westeurope).
> Vegeu els comentaris `# AZURE:` a `api/app/routes/chatbot.py`.

## Stack tecnològic

| Capa | Tecnologia |
|---|---|
| API | Python 3.11 + FastAPI |
| BD | PostgreSQL 16 + migracions Alembic |
| Chatbot IA | Ollama + llama3.2 (local) |
| Notificacions | Email (Mailpit en local) + Telegram via n8n |
| Tasques en segon pla | APScheduler (contenidor worker) |
| Infraestructura | Docker Compose / Azure Container Apps |
