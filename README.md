# DriftWatch

### AI Model Reliability Monitoring

**Detect drift. Track performance. Monitor model reliability.**

DriftWatch is an AI model monitoring platform that helps identify when machine learning models become less reliable over time. It compares incoming production data against reference datasets, detects statistical drift, tracks model performance, and generates alerts when monitoring thresholds are exceeded.

---

## Preview

<img width="959" height="496" alt="image" src="https://github.com/user-attachments/assets/d7598eca-2958-4b06-9d85-26c5b4a631e2" />

---

## Features

- **Model Registry** — Register and manage machine learning models.
- **Baseline Management** — Establish reference profiles using uploaded datasets.
- **Drift Detection** — Identify data distribution changes using PSI, KS, and Chi-square tests.
- **Performance Monitoring** — Track model metrics using ground-truth data.
- **Drift Analysis** — Investigate feature-level and prediction drift.
- **Monitoring History** — Compare batches and track changes over time.
- **Alert Management** — Configure thresholds and monitor critical changes.
- **Interactive Dashboard** — Explore model health and monitoring insights through visual analytics.

---

## Tech Stack

| Category | Technologies |
|---|---|
| Frontend | React, TypeScript, Vite |
| UI & Animation | Tailwind CSS, Framer Motion |
| Data Visualization | Recharts |
| Backend | Python, FastAPI |
| Data Science | Pandas, NumPy, SciPy, Scikit-learn |
| Drift Analysis | PSI, KS Test, Chi-square |
| Database | PostgreSQL |
| ORM & Migrations | SQLAlchemy, Alembic |
| Deployment | Docker, Docker Compose |

---

## How It Works

1. **Register a model** and define its feature configuration.
2. **Upload reference data** to establish a baseline.
3. **Submit production batches** for monitoring.
4. **Analyse drift** by comparing incoming data against the baseline.
5. **Monitor performance** using available ground-truth labels.
6. **Generate alerts** when configured thresholds are exceeded.

### Drift Detection Methods

| Method | What it detects |
|---|---|
| PSI | Changes in feature distributions |
| KS Test | Differences between numerical distributions |
| Chi-square | Changes in categorical distributions |

---

## Architecture

```text
       React + TypeScript
              │
              ▼
          FastAPI
              │
       ┌──────┴──────┐
       ▼             ▼
  PostgreSQL    Drift Engine
                PSI / KS /
                Chi-square
       │             │
       └──────┬──────┘
              ▼
       Monitoring & Alerts
```

---

## Getting Started

**Prerequisites:** Docker Desktop and Git.

Clone the repository:

```bash
git clone https://github.com/Shreya-angelina/DriftWatch.git
cd DriftWatch
```

Configure environment variables:

```bash
cp .env.example .env
```

Start the application:

```bash
docker compose up --build
```

Access the application:

| Service | URL |
|---|---|
| Dashboard | http://localhost:5173 |
| API Documentation | http://localhost:8000/docs |

---

## Project Status

DriftWatch includes its core backend, database integration, statistical drift detection engine, monitoring workflows, alert management, and interactive dashboard.

**Currently under active development.**

---

**DriftWatch — Monitor the drift. Protect the performance.**
