# Backend (FastAPI)

## Features

- `GET /health`: health check
- `POST /session`: create channel + uid + RTC token for user
- `POST /start-agent`: call Agora Conversational AI `join` API
- `POST /stop-agent`: call Agora Conversational AI `leave` API

## Run Locally

```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn app:app --reload
```

## Required Env Vars

See `backend/.env.example`:

- `AGORA_APP_ID`
- `AGORA_APP_CERTIFICATE`
- `AGORA_PIPELINE_ID`

Agora REST auth supports two modes:

- Preferred for your current setup: `AGORA_REST_AUTH_TOKEN` (uses `Authorization: agora token=...`)
- Alternative: `AGORA_CUSTOMER_ID` + `AGORA_CUSTOMER_SECRET` (uses Basic auth)

## API Examples

### Health

```bash
curl http://127.0.0.1:8000/health
```

### Session

```bash
curl -X POST http://127.0.0.1:8000/session \
  -H "Content-Type: application/json" \
  -d "{\"user_name\":\"test-user\"}"
```

### Start Agent

```bash
curl -X POST http://127.0.0.1:8000/start-agent \
  -H "Content-Type: application/json" \
  -d "{\"channelName\":\"demo-abc123\",\"uid\":12345}"
```
