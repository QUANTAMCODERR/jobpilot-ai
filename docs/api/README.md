# JobPilot AI — API Reference (`/api/v1`)

All protected endpoints require `Authorization: Bearer <supabase_jwt>` verified via Supabase JWKS (`PyJWKClient` cached 1h) or HS256 secret.

## Health & Auth
- `GET /health` — Service health check
- `GET /api/v1/health` — Versioned API health check
- `GET /api/v1/auth/me` — Verify JWT and return authenticated user claims

## Profile
- `GET /api/v1/profile` — Get or auto-initialize user profile
- `PUT /api/v1/profile` — Update user preferences, target roles/locations, and automation toggle

## Resumes & Career Profile
- `POST /api/v1/resumes/upload` — Upload PDF/DOCX (max 5 MB), validate magic bytes, store privately in Supabase Storage, parse text, extract career profile
- `GET /api/v1/resumes` — List user's uploaded resumes
- `GET /api/v1/resumes/{resume_id}/download-url` — Generate 60-second private signed download URL
- `DELETE /api/v1/resumes/{resume_id}` — Delete resume from DB and private storage
- `GET /api/v1/resumes/career-profile` — Get structured career profile
- `PUT /api/v1/resumes/career-profile` — Save user-verified edits to career profile

## Jobs & Weighted Matching
- `POST /api/v1/jobs/discover` — Query permitted sources independently, deduplicate, cap at 20/day, compute `M = 0.35S + 0.25E + 0.20R + 0.10Q + 0.10L`
- `POST /api/v1/jobs/manual` — Import & score a manual job listing URL/JD
- `GET /api/v1/jobs` — List discovered jobs with match breakdowns
- `GET /api/v1/jobs/runs` — List recent discovery search runs
- `GET /api/v1/jobs/{job_id}` — Detailed job description & score breakdown
- `GET /api/v1/matches` — List recommended jobs (`total_score >= 70%`)
- `PATCH /api/v1/matches/{job_id}/status` — Save or dismiss a match

## Resume Studio
- `POST /api/v1/studio/jobs/{job_id}/generate` — Generate factual tailored resume & cover letter
- `GET /api/v1/studio/jobs/{job_id}` — Fetch tailored materials
- `PUT /api/v1/studio/jobs/{job_id}/resume` — Edit & approve tailored resume
- `PUT /api/v1/studio/jobs/{job_id}/cover-letter` — Edit & approve cover letter
- `GET /api/v1/studio/jobs/{job_id}/resume/pdf` — Download ATS-friendly PDF

## Applications & Backend-Enforced Approvals
- `POST /api/v1/applications/prepare` — Prepare application preview (blocks duplicates `409`)
- `GET /api/v1/applications` — Application tracker dashboard stats & items
- `POST /api/v1/applications/{application_id}/submit` — Submit approved application (`403` if not explicitly approved; supports `submitted` / `uncertain -> unverified`)
- `PATCH /api/v1/applications/{application_id}` — Update tracker status & follow-up date (`403` if unapproved)
- `GET /api/v1/applications/{application_id}/events` — Application audit timeline
- `GET /api/v1/approvals` — Pending approval queue
- `POST /api/v1/approvals/{application_id}/decide` — Record explicit `approved` / `rejected` decision

## Agents, Dashboard & Automation
- `POST /api/v1/agents/run` — Non-blocking trigger (`202 Accepted` + `task_id`)
- `GET /api/v1/agents/tasks` — List agent pipeline tasks
- `GET /api/v1/agents/tasks/{task_id}` — Task status & step-by-step agent logs
- `GET /api/v1/agents/logs` — Recent execution logs
- `GET /api/v1/dashboard/summary` — Consolidated workspace stats & notifications
- `POST /api/v1/dashboard/notifications/{notification_id}/read` — Mark notification read
- `GET /api/v1/automation/status` — Current schedule & pause state
- `POST /api/v1/automation/pause` — Pause daily automation
- `POST /api/v1/automation/resume` — Resume daily automation
- `POST /api/v1/automation/daily-run` — Scheduled trigger (`X-Automation-Secret` protected)