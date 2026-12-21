# JobPilot AI — Initial Deployment & Performance Baseline

> **Status:** Module 6 complete — Frontend, Backend API, Authentication, and PostgreSQL Database are live on a ₹0 free-tier stack.

---

## 1. Deployed Stack (Free-First)

| Layer | Platform | Plan | Configuration Notes |
|---|---|---|---|
| **Frontend** | Vercel | Hobby (`$0`) | Root Directory: `frontend`, Next.js 16 (Static `/` + Partial Prerender `/dashboard`) |
| **Backend API** | Render | Free Web Service (`$0`) | Root Directory: `backend`, Region: Frankfurt (`eu-central-1`), Health Check: `/health` |
| **Auth & DB** | Supabase | Free Tier (`$0`) | PostgreSQL 17 (`eu-central-1`), IPv4 Session Pooler (`asyncpg`), RLS enabled |

- **Frontend URL:** `https://jobpilot-ai-psi-ten.vercel.app`
- **Backend API URL:** `https://jobpilot-ai-api-tpbo.onrender.com`

---

## 2. Environment Variables Checklist (Names Only)

### Vercel (`frontend`)
- `NEXT_PUBLIC_API_URL` (`Config` type, no trailing slash)
- `NEXT_PUBLIC_SUPABASE_URL`
- `NEXT_PUBLIC_SUPABASE_ANON_KEY` (publishable key)

> Note: `NEXT_PUBLIC_*` values are baked into the client bundle at build time; always trigger a clean **Redeploy** (without build cache) after updating them.

### Render (`backend`)
- `PYTHON_VERSION` (`3.12.1`)
- `APP_ENV` (`production`)
- `APP_NAME` (`JobPilot AI API`)
- `API_V1_PREFIX` (`/api/v1`)
- `CORS_ORIGINS` (comma-separated origins, no trailing slash)
- `SUPABASE_URL`
- `DATABASE_URL` (Supabase Session Pooler IPv4 URI)

---

## 3. Measured Performance & Bottleneck Notes

Measured on initial deployment (`curl.exe` from India):
- **Vercel Static Landing Page (`/`):** DNS `0.12s`, Connect `0.16s`, First-hit TTFB `1.13s`, Total `1.21s`.
- **Render FastAPI (`/api/v1/health`, warm):** TTFB `0.43s`, Total `0.43s`.

### Optimizations Applied & Free-Tier Trade-offs
1. **Colocated Region:** Render backend and Supabase PostgreSQL are both in Frankfurt (`eu-central-1`) to minimize DB round-trip latency.
2. **Cached Auth & Config:** FastAPI caches `Settings` (`@lru_cache`) and Supabase JWKS public signing keys (`1h` TTL via `PyJWKClient`).
3. **Static Landing Page:** `/` makes zero backend or Supabase API requests.
4. **Known Free-Tier Limits:**
   - Render Free Web Service spins down after 15 minutes of inactivity (~30–50s cold start on wake).
   - Supabase Free Tier pauses inactive projects after 7 days.