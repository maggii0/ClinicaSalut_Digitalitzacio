# Azure Deployment — ClinicaSalut CSIH-2

## Prerequisites

- Azure CLI: `az login`
- Azure Developer CLI: `azd` installed
- Docker Desktop running

## Deploy

```bash
# 1. Login
az login
azd auth login

# 2. Provision infrastructure (creates PostgreSQL, Container Apps, ACR, Key Vault)
azd provision

# 3. Build & push images, deploy container apps
azd deploy
```

## Ollama → Azure OpenAI swap

Ollama with llama3.2 is **not deployed to Azure** (too resource-intensive for free tier).

For cloud deployment, replace Ollama with Azure OpenAI:

1. Create an Azure OpenAI resource in `westeurope` (RGPD compliance).
2. Deploy a `gpt-4o` or `gpt-4o-mini` model.
3. In `api/app/routes/chatbot.py`, find the comment `# AZURE: replace with Azure OpenAI endpoint here`
   and swap the `httpx` call to the Azure OpenAI Chat Completions API.
4. Update the `OLLAMA_HOST` env var in `azure/main.bicep` with your Azure OpenAI endpoint.

## Access points (after deploy)

| Service | URL |
|---|---|
| API + UI | Printed by `azd deploy` as `apiUrl` |
| n8n | Printed as `n8nUrl` |
| Mailpit | Use Azure Communication Services in production |

## RGPD notes

- All resources are in `westeurope` (EU data residency).
- PostgreSQL uses Azure Flexible Server with 7-day backup retention.
- Key Vault stores all secrets with soft-delete enabled (90-day retention).
- Email: replace Mailpit with Azure Communication Services (EU region) for production.
- Patient PII never logged to stdout — see `# RGPD:` comments in source.
