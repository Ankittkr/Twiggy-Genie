# Free Deployment Guide — Twiggy Genie

This guide walks through deploying the full **Twiggy Genie** stack at **$0/month** using free tiers that work directly with this repository.

---

## Recommended Free Stack

| Component | Service | Plan | Status in Repo |
| --- | --- | --- | --- |
| **PostgreSQL Database** | [Neon](https://neon.tech) | Free | Already migrated & seeded (`120` restaurants, `3,000` dishes) |
| **LLM Provider** | [Groq](https://console.groq.com) | Free API tier | Already configured (`openai/gpt-oss-20b`) |
| **Backend + `/mcp` + Agent** | [Render](https://render.com) | Free Web Service | Single service (`MCP_MOUNT_IN_API=true` mounts `/mcp` inside FastAPI) |
| **Frontend (React + Vite)** | [Vercel](https://vercel.com) | Hobby (Free) | Uses `VITE_API_BASE_URL` in [api.ts](../frontend/src/lib/api.ts) |

> **Alternatives:** For the frontend, you can also use **Cloudflare Pages** or **Netlify** with the same build command (`npm run build`) and output directory (`dist`). For the backend, **Koyeb** free tier or **Hugging Face Spaces (Docker)** also work.

---

## Step 1 — Push Your Project to GitHub

Your `.gitignore` already excludes `.env`, `.venv/`, `node_modules/`, and `frontend/dist/`. **Double-check `.env` is never committed.**

1. Open PowerShell in `e:\twiggy-genie`:
   ```powershell
   git init
   git add .
   git status
   ```
   Verify that **`.env` does NOT appear** in `git status`. (Only `.env.example` should appear.)

2. Commit and push to a new GitHub repository:
   ```powershell
   git commit -m "Initial commit: Twiggy Genie MVP"
   git branch -M main
   git remote add origin https://github.com/<your-username>/twiggy-genie.git
   git push -u origin main
   ```

---

## Step 2 — Generate a Strong Production `JWT_SECRET_KEY`

Do not reuse the dev default in production. Generate a 48-character random secret locally:

```powershell
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
```

Save this value — you will paste it into Render in Step 3.

---

## Step 3 — Deploy Backend (FastAPI + MCP + Agent) on Render

Because `MCP_MOUNT_IN_API=true` mounts the authenticated `/mcp` server inside FastAPI, you only need **one** Render Web Service.

1. Sign in at [render.com](https://render.com) → **New +** → **Web Service**.
2. Connect your GitHub repository (`twiggy-genie`).
3. Configure the service:
   - **Name**: `twiggy-genie-api`
   - **Region**: Choose the closest region to your Neon DB (`Singapore` if your Neon host is `ap-southeast-1`)
   - **Branch**: `main`
   - **Root Directory**: *(leave blank — repo root)*
   - **Runtime**: `Python 3`
   - **Build Command**:
     ```bash
     pip install -r backend/requirements.txt
     ```
   - **Start Command**:
     ```bash
     alembic -c backend/alembic.ini upgrade head && python -m backend.app.services.seed && uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT
     ```
     > Both `alembic upgrade head` and `seed.py` are idempotent, so running them on startup is safe and skips already-seeded records.
   - **Instance Type**: `Free`
   - **Health Check Path**: `/health`

4. Under **Environment Variables**, add:

   | Key | Value |
   | --- | --- |
   | `PYTHON_VERSION` | `3.13.3` |
   | `DATABASE_URL` | Your Neon connection URL from `.env` (`postgresql://...`) |
   | `JWT_SECRET_KEY` | The random secret generated in Step 2 |
   | `APP_ENV` | `production` |
   | `LOG_LEVEL` | `INFO` |
   | `LLM_PROVIDER` | `groq` *(or `gemini`)* |
   | `GROQ_API_KEY` | Your Groq API key from `.env` |
   | `GROQ_MODEL` | `openai/gpt-oss-20b` |
   | `GEMINI_API_KEY` | *(only needed if `LLM_PROVIDER=gemini`)* |
   | `MCP_MOUNT_IN_API` | `true` |
   | `CORS_ORIGINS` | `http://localhost:5173` *(update with your Vercel URL in Step 5)* |
   | `AVG_TRAVEL_SPEED_KMH` | `25` |
   | `FALLBACK_TRAVEL_MINUTES` | `15` |
   | `DELIVERY_FEE_BASE` | `30` |
   | `HIGH_VALUE_THRESHOLD` | `2000` |
   | `UNKNOWN_ALLERGEN_POLICY` | `reject` |

5. Click **Create Web Service** and wait for the deploy to turn **Live**.
6. Copy your backend URL, e.g.:
   ```text
   https://twiggy-genie-api.onrender.com
   ```

> **If using Render's Docker runtime instead:** Use `backend/Dockerfile`, and override the Docker Command to bind Render's `$PORT`:
> ```bash
> sh -c "alembic -c backend/alembic.ini upgrade head && python -m backend.app.services.seed && uvicorn backend.app.main:app --host 0.0.0.0 --port ${PORT:-8000}"
> ```

---

## Step 4 — Deploy Frontend (React + Vite + TS) on Vercel

1. Sign in at [vercel.com](https://vercel.com) → **Add New…** → **Project**.
2. Import the same `twiggy-genie` GitHub repository.
3. Configure the project:
   - **Framework Preset**: `Vite`
   - **Root Directory**: `frontend` *(important!)*
   - **Build Command**: `npm run build`
   - **Output Directory**: `dist`
4. Add **Environment Variable**:
   - **Key**: `VITE_API_BASE_URL`
   - **Value**: `https://twiggy-genie-api.onrender.com` *(your exact Render URL, **no trailing slash**)*
5. Click **Deploy**.
6. Copy your live frontend URL, e.g.:
   ```text
   https://twiggy-genie.vercel.app
   ```

> **Important:** Vite bakes `VITE_*` variables into the bundle at build time. If you ever change `VITE_API_BASE_URL`, trigger a **Redeploy** on Vercel.

---

## Step 5 — Update `CORS_ORIGINS` on Render

1. Go back to your Render service (`twiggy-genie-api`) → **Environment**.
2. Update `CORS_ORIGINS` to include your live Vercel URL (no trailing slash, comma-separated if keeping localhost):
   ```text
   https://twiggy-genie.vercel.app,http://localhost:5173
   ```
3. Save changes (Render will automatically restart the service).

---

## Step 6 — Verify the Live Deployment

Run these checks once both services are live:

1. **Backend health & DB connection**:
   Open `https://twiggy-genie-api.onrender.com/health`
   Expect:
   ```json
   {
     "status": "ok",
     "service": "Twiggy Genie Commerce API",
     "database_connected": true,
     "llm_provider": "groq"
   }
   ```
2. **OpenAPI docs**:
   Open `https://twiggy-genie-api.onrender.com/docs`
3. **MCP auth enforcement**:
   ```powershell
   curl -i -X POST https://twiggy-genie-api.onrender.com/mcp/ -H "Content-Type: application/json" -d "{}"
   ```
   Expect HTTP **`401 Unauthorized`** (proving `/mcp` requires a bearer token).
4. **End-to-end UI flow**:
   Open `https://twiggy-genie.vercel.app`:
   - Click **Create Profile & Start** (calls `POST /api/eval/token`)
   - Send `"what is the weather in delhi?"` (verify polite `off_topic` refusal with `0` MCP tool calls in Developer Trace)
   - Send `"Find vegetarian food under ₹300"` or `"add chole bhature to the cart"`
   - Add an item → **Preview Order & ETA** → **Confirm & Place Order**
   - Verify the **Order Tracking** timeline and **Developer Trace** (no JWT/tokens exposed)

---

## Free-Tier Caveats & Tips

- **Render cold starts**: Free web services spin down after ~15 minutes of inactivity. The first request after sleep takes **30–60 seconds** while the container wakes up.
- **In-memory agent sessions**: Multi-turn chat state lives in process memory (`agent/runner.py`), so restarting or sleeping the Render instance clears active chat history (orders, carts, profiles, and confirmations remain safely persisted in Neon PostgreSQL).
- **Keep data safe**: Because Neon is free and persistent, never delete the Neon project; migrations and seeding skip existing rows automatically.
- **GitHub Actions CI**: Pushing to `main` automatically runs `.github/workflows/ci.yml` (`pytest` + `tsc --noEmit` + `vite build`).

---

## Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| `POST .../api/eval/token 404` on Vercel | `VITE_API_BASE_URL` missing or not rebuilt | Set `VITE_API_BASE_URL=https://<render-url>` (no trailing slash) in Vercel and click **Redeploy** |
| Browser console CORS error | Frontend origin not in `CORS_ORIGINS` | Add exact `https://<app>.vercel.app` (no trailing slash) to Render `CORS_ORIGINS` |
| Render deploy times out on port scan | Wrong port binding | Ensure Start Command uses `--port $PORT` (not hardcoded `8000`) |
| Groq `404 model_not_found` | Account lacks access to configured model | Set `GROQ_MODEL=openai/gpt-oss-20b` (or `openai/gpt-oss-120b` / `qwen/qwen3.8-27b`) |
| First request fails/hangs after idle | Render free-tier sleep or Neon auto-suspend | Wait ~45 seconds and retry once the service wakes up |
