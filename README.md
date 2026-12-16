# DriftWatch

**Know when your ML models stop being reliable, before your users do.**

DriftWatch is a self-hosted platform for monitoring ML models in production. Freeze a baseline, run production batches through drift tests, track performance, get alerted, and retrain.

## Preiview

<img width="959" height="497" alt="image" src="https://github.com/user-attachments/assets/1e5800d6-ed4a-4449-8241-eefe5e6719e8" />

## Features

- **Drift detection:** PSI, KS test, and chi-square / Cramér's V per column. Batch health is the worst column.
- **Performance tracking:** accuracy, F1, ROC-AUC (classification) or RMSE, MAE, R² (regression), compared with the baseline.
- **Alerts:** rules run after every batch; optional Slack-compatible webhook.
- **Mitigation tab:** prioritised, explained actions with an urgency level.
- **Retraining:** a drift-aware weighted training set, a built-in trainer for a candidate model, or a signed webhook to your own pipeline.
- **Secure by default:** sign-in with viewer / editor / admin roles, audit log, CSRF protection, rate limiting.

**Stack:** React, Vite, TypeScript, Tailwind, Recharts · FastAPI, SQLAlchemy, Alembic · scikit-learn, pandas, SciPy, Evidently · PostgreSQL 16 · Docker Compose.

## Quick start

Requires Docker Desktop (or Docker Engine with Compose v2).

```bash
git clone https://github.com/Shreya-angelina/driftwatch.git
cd driftwatch
cp .env.example .env     # optional, defaults work
docker compose up --build
```

Open http://localhost:5173 (API docs at http://localhost:8000/docs in development). Use `localhost` for both so the session cookie is sent.

**Sign in** as `admin@driftwatch.local` with `ADMIN_PASSWORD` from `.env`. If it is empty, a random one is printed once:

```bash
docker compose logs backend | grep "generated password"
```

**Load demo models:**

```bash
docker compose exec backend python -m scripts.seed_demo --suite --email admin@driftwatch.local
```

**Add users:** profile menu → *Users & audit log*, or
`docker compose exec backend python -m scripts.create_user --email you@example.com --role editor`
(viewer reads, editor uploads and retrains, admin also deletes and manages users; passwords need 12+ characters).

## Development and tests

```bash
cd backend && pip install -r requirements-dev.txt && uvicorn app.main:app --reload
cd frontend && npm install && npm run dev

# tests (backend integration tests need a database)
cd backend && TEST_DATABASE_URL=postgresql+psycopg://driftwatch:driftwatch@localhost:5432/dw_test pytest
cd frontend && npx tsc --noEmit && npx vitest run
```

## Troubleshooting

- **Frontend won't start or a package is missing:** `docker compose up --build -V`
- **Sign-in says the database rejected the query:** use the latest version (migration `0003` repairs the auth tables), or `docker compose down -v` to wipe data.
- **Signed in but requests return 401:** open the app and API on the same hostname.
