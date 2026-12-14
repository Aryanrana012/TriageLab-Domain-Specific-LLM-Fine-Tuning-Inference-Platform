FROM node:22-bookworm-slim AS web
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build
FROM python:3.13-slim-bookworm
WORKDIR /lab
COPY backend/requirements.lock .
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 libcurl4 libssl3 && pip install --no-cache-dir -r requirements.lock
COPY backend/app backend/app
COPY --from=web /web/dist frontend/dist
ENV TRIAGE_EXECUTABLE=/lab/runtime/llama-server LD_LIBRARY_PATH=/lab/runtime PYTHONPATH=/lab/backend
RUN useradd --uid 10001 --create-home lab && mkdir logs && chown lab logs
USER lab
CMD ["python","-m","uvicorn","app.main:app","--host","0.0.0.0","--port","8000","--no-access-log"]
