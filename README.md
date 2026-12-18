# PlaceMate

AI-powered mock technical interview simulator built with **LangGraph**, **FastAPI**, **SQLAlchemy**, and **Next.js**.

## Architecture

- **Backend (`backend/`)**: Stateful LangGraph workflow orchestrating intro/technical Q&A, sandboxed coding problems (via `SandboxInterface` -> `FakeSandbox` / `Judge0Sandbox`), deterministic routing & complexity follow-ups, SQLite persistence + checkpointing, and REST/SSE `/api/v1` endpoints.
- **Frontend (`frontend/`)**: Next.js 14 App Router UI with setup screen, live SSE chat, code workspace, execution terminal summary, and structured hiring scorecard.
  - Note: Any frontend countdown timer derived from `interview_mode` (`quick_fire`: 30m, `standard`: 45m, `deep_dive`: 60m) is **client-side and advisory only**; the backend enforces turn budgets and does not impose wall-clock cutoffs.
- **Security & Observability**: Secret-redacting JSON logs (`X-Request-ID` correlation), HTTP hardening headers, sliding-window rate limiting, and strict prompt/payload boundaries that never expose hidden tests, rubric weights, or system prompts.

## Local Development

### Backend

```bash
cd backend
pip install -r requirements.txt -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000
```

Run offline tests and evaluation:

```bash
cd backend
python -m pytest -q
python -m scripts.eval_offline
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Run TypeScript check, tests, and production build:

```bash
cd frontend
npx tsc --noEmit
npm test
npm run build
```

## Docker Compose Deployment

Copy `.env.example` to `.env` (defaults run completely offline with `FakeLLM` and `FakeSandbox`):

```bash
docker compose up --build
```

- Frontend: `http://localhost:3000`
- Backend API & health check: `http://localhost:8000/api/v1/health`
