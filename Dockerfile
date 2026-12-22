# Single-service production build for Katori & Co. (React Frontend + FastAPI Backend on ONE URL)
# Works seamlessly on Render, Railway, Fly.io, AWS App Runner, or any Docker host.

# Stage 1: Build React + Vite frontend
FROM node:22-alpine AS frontend-builder
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
# Same-origin API calls (empty base URL -> calls /api/* on the same host!)
ENV VITE_API_BASE_URL=""
RUN npm run build

# Stage 2: Python FastAPI runtime serving BOTH /api/* and frontend/dist
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    SERVE_SPA=true \
    PORT=8000

WORKDIR /app

COPY requirements-render.txt ./
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements-render.txt

COPY agents/ ./agents/
COPY backend/ ./backend/
COPY config/ ./config/
COPY models/ ./models/
COPY processing/ ./processing/
COPY services/ ./services/
COPY utils/ ./utils/
COPY --from=frontend-builder /app/frontend/dist ./frontend/dist

RUN mkdir -p data/frames data/uploads data/cache

EXPOSE 8000
CMD ["sh", "-c", "uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
