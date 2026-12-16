# BreakWatch

BreakWatch watches public GitHub repositories and optional HTTP endpoints for changes that can break your code. It groups related failures, links back to the reports, and shows a migration diff when the evidence supports one.

## Why BreakWatch exists

A pinned dependency can break overnight. Imagine a scheduled job that turns articles into audio. The code hasn't changed, the lockfile is identical, and the next run fails with HTTP 403. The service on the other end of the connection can change independently of the Python package.

In October 2024, several [edge-tts users reported failed WebSocket handshakes](https://github.com/rany2/edge-tts/issues/286). A [maintainer later recommended version 6.1.16](https://github.com/rany2/edge-tts/issues/286#issuecomment-2465234328). That thread had information a developer needed while documentation and language models could still point to the older usage.

BreakWatch brings those reports into the dependency watchlist so you can check the evidence before changing a pipeline.

## Screenshots

These Playwright captures use a seeded watchlist. Statuses and timings are examples. The edge-tts advisory replays the historical incident above.

### Dependency watchlist

![Four tracked packages with health badges, recent check times, canary latency and signal counts](docs/screenshots/dashboard.png)

### Incident and migration

![An edge-tts advisory showing the move from 6.1.14 to 6.1.16, alternatives and source links](docs/screenshots/migration-diff.png)

### Manifest scan

![A requirements.txt scan showing five dependencies and their watchlist status](docs/screenshots/manifest-scan.png)

## Quickstart

Install Docker with Compose v2, then run the following commands.

```sh
git clone https://github.com/Anudeep-Reddy07/BreakWatch.git
cd BreakWatch
cp .env.example .env
docker compose up --build
```

Open the [dashboard](http://localhost:5173) or [API docs](http://localhost:8000/docs). The backend runs Alembic migrations before startup. PostgreSQL keeps its data in the `pgdata` volume.

1. Choose **Add package** and enter `rany2/edge-tts` or another public GitHub repository. Optionally supply a public HTTP or HTTPS canary URL.
2. Click the refresh icon to queue analysis immediately, or wait for the next 15-minute sync. The first analysis can take longer while the worker downloads MiniLM.
3. Open a row to inspect issues, releases, canary history and advisories.
4. Choose **Scan manifest** to match package names from `requirements.txt` against the watchlist. This checks tracked package health, not version compatibility. If a distribution name differs from the repository name, supply `name` through `POST /api/packages` when registering it.

The database starts empty. Adding edge-tts today fetches recent signals, so it won't recreate the historical screenshots automatically. Stop the stack with `docker compose down`.

## Architecture

```mermaid
flowchart LR
    UI[React via Nginx] --> API[FastAPI]
    API --> DB[(PostgreSQL + pgvector)]
    API --> R[(Redis cache and queue)]
    Beat[Celery Beat] --> R
    R --> Worker[Celery worker]
    API --> Sources[GitHub and HTTP canaries]
    Worker --> Sources
    Worker --> Analysis[MiniLM and DBSCAN]
    Analysis --> DB
    Analysis -. optional .-> LLM[OpenAI-compatible API]
    Worker --> DB
```

1. **Collect.** Registration fetches issues and releases, excludes pull requests, and records the optional canary's HTTP status and time to response headers. Syncs deduplicate GitHub IDs and retain individual canary readings.
2. **Schedule.** Beat queues a pass every 15 minutes. Manual refresh uses the same per-package worker task. The UI polls for completion. Redis caches watchlist summaries for 60 seconds and writes invalidate the cache.
3. **Detect.** The worker examines seven days of signals. It stores 384-dimensional MiniLM embeddings in pgvector and uses cosine distance and DBSCAN to group related errors. A cluster needs at least three reports in 24 hours and twice the previous six days' daily average. Explicit breaking changes in release notes can trigger an advisory independently.
4. **Explain.** BreakWatch gathers issue threads and maintainer comments. With an API key, it requests a strict Pydantic response and checks cited URLs against the evidence. Without a key, it extracts supported changes directly from the text. If MiniLM is unavailable, clustering uses error names and codes.

**Healthy** means no recorded break or failing canary. **Degraded** indicates a failed canary. **Breaking** persists after an advisory, even if a later ping succeeds. Review the linked sources and test a suggested migration before deploying it.

## Configuration

All settings are documented in [.env.example](.env.example). No API key is required. Set `GITHUB_TOKEN` for higher GitHub request limits. Setting `OPENAI_API_KEY` sends selected GitHub text to the configured `OPENAI_BASE_URL` for extraction. Set `OPENAI_MODEL` to a model that supports strict JSON Schema responses.

The Compose ports are bound to localhost. The default credentials and unauthenticated API are intended for local development.

## Local development

Use Python 3.12 and Node.js 22.12 or newer. Start only the database and Redis if you want to run the application processes on your host.

```sh
docker compose up -d --wait db redis
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt pytest
alembic upgrade head
uvicorn app.main:app --reload
```

In two more terminals, activate the same virtual environment from `backend/` and run one command in each.

```sh
celery -A app.worker.celery_app worker --loglevel=info --concurrency=1
celery -A app.worker.celery_app beat --loglevel=info
```

Start Vite from `frontend/`. It proxies `/api` to the local FastAPI server on port 8000.

```sh
npm ci
npm run dev
```

Run `python -m pytest -q` from `backend/` for the offline suite. It uses temporary SQLite databases, mocked external calls and local clustering. Run `npm run build` from `frontend/` to type-check and build the dashboard.
