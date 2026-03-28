# Agora Agent Studio Demo (GitHub Pages + Render)

This repository contains a minimal voice demo:

- Static frontend in `docs/` (HTML/CSS/JS, publish with GitHub Pages)
- FastAPI backend in `backend/` (deploy to Render Web Service)
- Frontend joins RTC first, backend then starts a published Agora agent into the same channel

## Project Structure

```text
.
├─ docs/
│  ├─ index.html
│  ├─ styles.css
│  ├─ app.js
│  └─ README.md
├─ backend/
│  ├─ app.py
│  ├─ requirements.txt
│  ├─ .env.example
│  └─ README.md
└─ .gitignore
```

## Quick Start (Local)

### 1) Backend

```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn app:app --reload
```

### 2) Frontend

In a new terminal:

```powershell
cd docs
python -m http.server 8085
```

Open `http://localhost:8085`, then set `API_BASE_URL` in `docs/app.js` to your local backend URL:

```js
const API_BASE_URL = "http://127.0.0.1:8000";
```

## Environment Variables

Set these in `backend/.env` (local) or Render dashboard (deploy):

- `AGORA_APP_ID`
- `AGORA_APP_CERTIFICATE`
- `AGORA_AGENT_NAME`
- `AGORA_PIPELINE_ID`
- `FRONTEND_ORIGIN`
- `RTC_TOKEN_EXPIRE_SECONDS`
- `AGORA_AGENT_IDLE_TIMEOUT`
- `AGORA_CONVO_API_BASE_URL`

For Agora REST authentication (choose one mode):

- Mode A: `AGORA_REST_AUTH_TOKEN` (sends `Authorization: agora token=...`)
- Mode B: `AGORA_CUSTOMER_ID` + `AGORA_CUSTOMER_SECRET` (sends Basic auth)

## Deploy Frontend to GitHub Pages

1. Push repository to GitHub.
2. Open repo `Settings` -> `Pages`.
3. In `Build and deployment`:
   - `Source`: Deploy from a branch
   - `Branch`: `main`
   - `Folder`: `/docs`
4. Save and wait for URL generation.
5. Copy the Render backend URL into `docs/app.js` (`API_BASE_URL`) and push again.

## Deploy Backend to Render

1. Create a new `Web Service` in Render.
2. Connect this GitHub repository.
3. Use these settings:
   - Runtime: `Python`
   - Root Directory: `backend`
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `uvicorn app:app --host 0.0.0.0 --port $PORT`
4. Add all required environment variables from `backend/.env.example`.
5. Deploy and verify `GET /health`.

## Troubleshooting

- First request is slow: Render free service may be sleeping.
- Browser cannot use microphone: ensure you are using HTTPS or localhost and grant permission.
- CORS error: check `FRONTEND_ORIGIN` matches your Pages domain.
- Start agent failed: verify `AGORA_PIPELINE_ID`, REST auth (`AGORA_REST_AUTH_TOKEN` or customer credentials), and token env values.
