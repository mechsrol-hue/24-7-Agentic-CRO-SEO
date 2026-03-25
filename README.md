# 24/7 Agentic CRO + SEO

This repo is prepared to run in a local mock-first mode without external API keys.

## What works without keys

- FastAPI backend with mock researcher, writer, and auditor agents
- In-memory orchestration flow and token governor fallback
- Dashboard wired to live backend demo data
- Prometheus metrics endpoint
- Dockerfiles for backend and dashboard containers

## Local development

1. Copy `.env.example` to `.env` if you want to customize local settings.
2. Start the backend from `/backend`:

```bash
uvicorn app:app --reload
```

3. Start the dashboard from `/dashboard`:

```bash
npm install
npm run dev
```

The Vite dev server proxies `/api` to `http://localhost:8000`.

## Production handoff later

When API keys are available, the next step is to replace the mock agent handlers with real provider-backed clients and add Google analytics/search integrations.
