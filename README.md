# MarketAtlas

[**Open the public beta**](https://marketatlasx.vercel.app/) · [Feed health](https://marketatlasx.vercel.app/api/refresh/status) · [Deployment](docs/DEPLOYMENT.md) · [Build checks](https://github.com/MarketAtlasX/MarketAtlas/actions/workflows/verify.yml)

MarketAtlas helps you explore how world events might affect markets. Pick a story on the globe, check the original report, then explore possible effects on an industry or a portfolio.

[![MarketAtlas showing the 3D globe, recent headlines and a France 24 report with 83% evidence coverage](docs/screenshots/01-Live-dashboard.jpg)](https://marketatlasx.vercel.app/)

Built by [Divij Mazumdar](https://github.com/Divij-8), [@arnav-mishra28](https://github.com/arnav-mishra28) and [@jayanth0075](https://github.com/jayanth0075).

## Try it in five minutes

1. **Sign in and open Live Events.** Select a headline to see its publisher, publication time and countries mentioned. A report covering several countries can appear without a single map pin.
2. **Open Evidence.** Follow the source link and expand **How this score works** to see which checks passed. The feeds menu in the header shows when each feed was checked and how many items it returned.
3. **Ask ATLAS** to explain the selected evidence. Commands work without a model download. You can opt into a browser-based language model for generated responses.
4. **Try a scenario.** Explore how a hypothetical chip export restriction could affect a portfolio. Change the assumptions and compare the results with the original simulation.

## Reading the evidence

| Publisher checks | Evidence coverage | Reported and possible effects |
| :--- | :--- | :--- |
| ![Feed health for 13 publisher feeds](docs/screenshots/02-Providers.jpg) | ![France 24 report passing five of six checks](docs/screenshots/03-Evidence-score.jpg) | ![Al Jazeera headline and a separate hypothesis about trade insurance](docs/screenshots/04-Reported-link.jpg) |

These screenshots show different reports from the public beta. Feed counts and article ages change over time.

**Why 83%?** The France 24 story passed five checks out of six. It had a publisher, an HTTPS source link, a publication date, a country match and a recognized company or topic. The sixth check looks for a similar headline on another domain within 24 hours. Two publishers can share a source. The score measures how much supporting information is available, never the probability that a story is true.

**What does an arrow mean?** In the Al Jazeera example, the words “in response to” connect two events in the headline. MarketAtlas links that claim to the publisher. A separate rule suggests that regional conflict could affect insurance costs on trade routes. Establishing an actual change in prices would require additional data.

[Read the extraction rules](backend/app/services/headline_evidence.py) · [Inspect the evidence tests](backend/tests/test_news_evidence.py) · [Explore the simulation tests](backend/tests/test_embedded_report.py)

## How the public beta works

The React and TypeScript frontend runs on Vercel alongside a FastAPI backend. Supabase provides PostgreSQL storage and scheduled jobs.

- **Every 15 minutes**, Supabase Cron requests a refresh. The backend checks 13 RSS feeds from BBC, France 24, UN News, Al Jazeera, The Hindu, The Indian Express and the Federal Reserve. It validates links, deduplicates reports and records results per feed.
- **Every five minutes**, the globe checks for updates. An older article keeps its publication time even after a successful refresh. Country markers use geographic centers and may represent a country mentioned in a report.
- **On selection**, the evidence API brings together the report, sources, available market observations and labeled relationships. For example, [inspect the latest matching report for India](https://marketatlasx.vercel.app/api/live-events/observation?countryCode=IN).

### Coverage and limits

- **News** depends on publisher schedules. A healthy feed can return zero new items. Some countries have sparse coverage.
- **Markets** can show delayed charts or unavailable quotes. A personal Finnhub key enables supported quotes in the current tab. Browser-only price alerts require the relevant panel to stay open.
- **World risk and simulations** are model outputs. The risk indicator uses the latest 50 stored events. Simulation results depend on the assumptions you choose.

## Run or deploy MarketAtlas

| Environment | How to start |
| --- | --- |
| Vercel and Supabase | Follow the [hosted setup](docs/DEPLOYMENT.md#vercel-and-supabase) for the root build, database migrations, secrets and refresh schedule. |
| Persistent Docker host | Follow the [first launch guide](docs/DEPLOYMENT.md#first-launch) with the [environment template](.env.production.example) and [Compose stack](compose.production.yml). This setup adds Redis, Celery, WebSockets and a standalone worker that polls GDELT. |

For a deeper look at the persistent stack, see the [service architecture](docs/ARCHITECTURE.md), [evidence contract](frontend/src/features/evidence/README.md) and [watchlist guide](docs/watchlist.md).

## Testing & validation

Use Node 22 and Python 3.12. Run backend tests on an isolated PostgreSQL server
with Redis and a disposable `marketatlas_test` database. The suite drops its
test tables. The [verification workflow](.github/workflows/verify.yml) includes
the complete setup and a production stack smoke test.

```sh
(cd backend && python -m pip install -r runtime.txt pytest==9.0.3 pytest-asyncio==1.4.0 && python -m pytest -q)
(cd frontend && npm ci && npm test && npm run build && npm audit)
git diff --check
```

The suites cover the evidence contract and lifecycle, causal-chain rendering,
market observations, live-event timeline and validation, ATLAS evidence
grounding, the auth context and captcha-gated auth pages, the portfolio /
watchlist API and profile page, and the backend observation/agent-prompt
contracts.

---

## Repository layout

| Directory | Purpose |
|-----------|---------|
| `backend/` | FastAPI + Celery service, PostgreSQL/Redis, canonical evidence and ATLAS subsystems |
| `frontend/` | Vite + React/TypeScript SPA with the globe, evidence, markets, and ATLAS surfaces |
| `docs/` | Architecture, API contract, deployment, demo, watchlist, and intelligence-core documentation |
| `market_agents/`, `knowledge-graph-agent/`, `world_state/`, `graph_engine/`, `simulator/`, `memory/`, `pipelines/`, `chat-bot/` | Optional services and shared packages started by `dev.sh` when present |
| `dev.sh` | Development orchestrator — starts available services in parallel |

## Documentation

- [Earlier technical walkthrough](https://github.com/MarketAtlasX/MarketAtlas/blob/bd76f047a5fcc97c43b78020ea4a7f0abab4f7d4/README.md#architecture) — historical reference for the standalone authentication, WebSocket and evidence flows. See the deployment guide for current settings.

- [`docs/DEMO.md`](docs/DEMO.md) — demo runbook and checklist
- [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md) — production-style setup and degradation
- [`docs/intelligence-core.md`](docs/intelligence-core.md) — ATLAS brain → backend → globe pipeline
- [`docs/architecture-assessment.md`](docs/architecture-assessment.md) — architecture findings and target control model
- [`docs/watchlist.md`](docs/watchlist.md) — watchlist, quotes, per-asset evidence, and alerting
- [`docs/api-contract.md`](docs/api-contract.md) — API endpoint specifications
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — service-level architecture notes
- [`docs/API_REFERENCE.md`](docs/API_REFERENCE.md) — endpoint reference
- [`docs/SECURITY.md`](docs/SECURITY.md) — security posture
- [`docs/CONTRIBUTING.md`](docs/CONTRIBUTING.md) — contribution guide
- [`docs/phase4-intelligence-assessment.md`](docs/phase4-intelligence-assessment.md) — intelligence-phase assessment
- [`backend/README.md`](backend/README.md) — backend service guide
- [`frontend/README.md`](frontend/README.md) — frontend guide
- [`frontend/src/features/evidence/README.md`](frontend/src/features/evidence/README.md) — evidence contract and behaviors
