# Deploy MarketAtlas

## Vercel and Supabase

The [hosted beta](https://marketatlasx.vercel.app) uses the repository root configuration, Python 3.12, and the hosted Vite build. The separate frontend-only configuration omits accounts. Deploy from the root and keep all secrets in production environment variables. The current deployment uses a source upload, so pushing to GitHub alone does not release it.

Set APP_ENV=production, API_DEBUG=false, DB_ECHO=false, ENABLE_YFINANCE=false, OLLAMA_ENABLED=false and a random JWT_SECRET of at least 32 bytes. Use the Supabase session pooler on port 5432 with DB_HOST, DB_USER, DB_PASSWORD and DB_NAME, DB_POOL_SIZE=2 and DB_MAX_OVERFLOW=1. Set SIMULATOR_URL, WORLD_STATE_URL and GRAPH_ENGINE_URL to embedded. Keep the database near the function region.

Provision the Alembic schema in a private marketatlas schema using a migration role. Add these hosted tables and give the runtime role schema usage, table DML and sequence usage. Keep the schema outside the public Data API.

```sql
CREATE TABLE marketatlas.challenges (
    id text PRIMARY KEY, answer text NOT NULL, expires_at timestamptz NOT NULL
);
CREATE TABLE marketatlas.refresh_state (
    name text PRIMARY KEY, last_run timestamptz NOT NULL, details jsonb
);
```

For existing hosted databases run `ALTER TABLE marketatlas.refresh_state ADD COLUMN IF NOT EXISTS details jsonb` before release. GET /api/refresh/status shows the last completed run, timestamps, counts and errors per feed. The 15-minute scheduler checks publisher RSS feeds in parallel. Only the standalone worker polls GDELT. Earlier stories retain their original publication times. A country tag can refer to a headline, summary or country-specific news section. Map points represent country centroids. The evidence score counts six signals in the report, including a similar headline on another domain when available. It does not estimate truth or forecast returns. Keyword rules suggest possible transmission channels. A causal effect requires separate evidence.

Run backend/seed_real.py against the new database. Verify /health, /api/live-events, /api/graph-engine/health and /api/world-state/summary after deployment. Test account creation and a portfolio simulation. Run automated database tests only against an isolated test database.

The globe polls every five minutes. Supabase Cron calls POST /api/refresh every 15 minutes via pg_net. Set REFRESH_SECRET in Vercel and store the matching bearer token in Supabase Vault as marketatlas_feed_refresh. Keep the token out of job text. Monitor net._http_response for HTTP failures and /health for the age of the latest attempt. Without REFRESH_SECRET, visits to the live feed trigger refresh at most once per ten minutes.

ATLAS can run SmolLM2 in a browser worker after opt-in. The initial download needs access to Hugging Face and the WebAssembly runtime. Commands remain available without downloading the model. Server LLM and quote checks in /health describe separate integrations. TradingView charts can be delayed. A user can connect a personal Finnhub key for supported quotes in the current tab. The selected alert panel checks personal prices every 30 seconds while visible. The server cannot evaluate price alerts from a browser-only key.

World risk uses the latest 50 stored events. Continuous workers, Redis, the standalone vector memory service and WebSocket progress require additional infrastructure. Free plan limits apply. Use the persistent setup below for continuous jobs.

## Persistent Docker deployment

Use the repository root Dockerfile and compose.production.yml on a persistent Linux host with Docker Compose v2. The public process runs the compiled React client, FastAPI and WebSockets on one origin. Only the web port is published, on loopback. PostgreSQL, Redis, the simulator, graph engine and world state stay on the Compose network. A Celery worker and one Beat scheduler handle background jobs.

## First launch

Run these commands in the repository root. Generate secrets once per environment. Keep the resulting file private and back it up separately from the database. Existing production settings take precedence over the example.

```sh
umask 077
if [ ! -e .env.production ]; then
  sed -e "s/^DB_PASSWORD=$/DB_PASSWORD=$(openssl rand -hex 24)/" \
      -e "s/^JWT_SECRET=$/JWT_SECRET=$(openssl rand -hex 32)/" \
      .env.production.example > .env.production
fi
```

Set PUBLIC_ORIGIN to the final HTTPS origin with no trailing slash. Set APP_PORT if 8000 is already taken. Set RELEASE to a unique tag for each build. Shell environment variables override the env file, so check for local overrides first.

```sh
atlas_compose() { docker compose --env-file .env.production -f compose.production.yml "$@"; }
atlas_compose config -q
atlas_compose build web
atlas_compose up -d --no-build --wait --wait-timeout 180
atlas_compose ps -a
curl -fsS http://127.0.0.1:8000/readyz
curl -fsS http://127.0.0.1:8000/health
atlas_compose exec -T worker celery -A app.workers.celery_app inspect ping
```

A successful migrate container exits with code 0. It runs Alembic and the repeatable reference seed for countries, ports, trade routes, relations, companies and exchanges. Application services wait for migration success. Check `atlas_compose logs --tail 100 migrate web` if startup fails. The server rejects debug mode, SQL echo and weak placeholder secrets in production. No sample accounts are installed.

## Public access

Put a TLS proxy on the host. An example Caddyfile follows. Replace the domain and adjust the upstream port if needed.

```caddyfile
atlas.example.com {
    encode zstd gzip
    request_body {
        max_size 1MB
    }
    reverse_proxy 127.0.0.1:8000
}
```

Keep the original path and support WebSocket upgrades and streaming. Set FORWARDED_ALLOW_IPS to the trusted proxy address as seen by the web container, often the bridge gateway for a host proxy. Verify that logs and per-client rate limits see the actual client IP. Configure edge rate limits for authentication, model requests and WebSocket connections. Keep credentials, headers, prompts and portfolio data out of proxy logs. Restrict database and Redis access to the private network.

The production entry point is `app.production:app`. Both /api and /api/v1 reach the API. Shared ingestion and maintenance writes are private. The public socket /ws accepts only public channels. Private sockets /ws/simulation and /ws/chat accept a bearer header or an initial JSON message `{"type":"authenticate","token":"<JWT>"}` within five seconds. Wait for the connected response before sending commands.

Run one web process and one Beat instance. The broadcaster, stream subscriptions and rate limits are process-local. Move those to shared infrastructure before scaling horizontally.

## Providers and product behavior

- The app ingests GDELT plus linked headlines from UN News and the Federal Reserve. Feeds may be delayed or unavailable. Review source attribution and distribution rights before a public release.
- Set ALPHA_VANTAGE_API_KEY for provider-backed quotes and history when your agreement covers the intended display. Review the [Alpha Vantage terms](https://www.alphavantage.co/terms_of_service/). The [yfinance project](https://github.com/ranaroussi/yfinance) describes the Yahoo Finance API as intended for personal use. ENABLE_YFINANCE defaults to false in production. Enabling it activates Yahoo fallback requests, tick streaming and scheduled candle storage. With no approved feed, quotes are unavailable. Historical prices already stored in PostgreSQL remain available.
- Typed ATLAS navigation and local evidence summaries work without model keys. OPENAI_API_KEY enables structured tool planning. General chat also accepts a supported GEMINI_API_KEY or CLAUDE_API_KEY. Model names can be overridden with OPENAI_MODEL, GEMINI_MODEL and CLAUDE_MODEL. Check account access, data processing terms, budgets and quotas before enabling a provider. Never use a VITE_ variable for a secret.
- Simulations and sample risk panels are illustrative. The optional episodic memory service requires separate storage and a private MEMORY_URL. External knowledge graph and market-agent integrations are optional. A healthy API does not guarantee these services or upstream feeds are available.

## Release checks and recovery

1. Check /readyz for the database, Redis and client build. Check /health for configuration and inspect worker ping and scheduled alert history separately.
2. Register a test user and refresh /dashboard. Select two reports and compare titles and source links. Ask ATLAS to explain one. Confirm missing evidence stays explicit.
3. Add a watchlist symbol, open its history, create a portfolio and run a simulation. Check for a connected private socket. Verify a second account cannot read the first account's records.
4. Before upgrading, quiesce writes and back up the database. Keep an encrypted copy off-host and practice restoring it to a separate database. Keep the previous image tag. Store dump files outside the repository.

```sh
atlas_compose exec -T postgres pg_dump -U atlas -Fc marketatlas > "marketatlas-$(date -u +%Y%m%dT%H%M%SZ).dump"
```

For an upgrade, stop web, worker and beat, change RELEASE, then repeat the build and launch commands. For rollback use the previous tag with --no-build if the schema is compatible. Otherwise restore the matching backup into a separate database and verify it before switching traffic. Preserve named volumes. Rotating JWT_SECRET invalidates existing sessions. Changing DB_PASSWORD in the env file alone does not rotate an initialized PostgreSQL role.

The verification workflow tests a clean build, runs the two suites and checks container startup on Linux. Use only a disposable marketatlas_test database for pytest, which creates and drops its tables.
