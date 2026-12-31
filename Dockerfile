FROM node:22-bookworm-slim AS client
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim-bookworm
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/srv:/srv/backend \
    APP_ENV=production API_DEBUG=false DB_ECHO=false OLLAMA_ENABLED=false
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 ca-certificates \
    && rm -rf /var/lib/apt/lists/* && useradd --create-home --uid 10001 atlas
WORKDIR /srv/backend
COPY backend/runtime.txt ./
RUN python -m pip install --no-cache-dir -r runtime.txt && python -m pip check
COPY backend/app ./app
COPY backend/alembic ./alembic
COPY backend/scripts/seed_frontend_data.py ./scripts/
COPY backend/alembic.ini backend/seed_real.py ./
COPY pipelines /srv/pipelines
COPY market_agents /srv/market_agents
COPY simulator /srv/simulator
COPY graph_engine /srv/graph_engine
COPY world_state /srv/world_state
COPY --from=client /build/dist /srv/frontend/dist
RUN install -d -o atlas -g atlas /srv/backend/memory_store
USER atlas
EXPOSE 8000
CMD ["uvicorn", "app.production:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
