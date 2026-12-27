# One image recipe for every Python service. Build from the repository root:
#   docker build -f infra/docker/python-service.Dockerfile --build-arg SERVICE=scan-service .
# Debian trixie: Tesseract 5.5 (bookworm has 5.3, which misses values on phone photos)
FROM python:3.12-slim-trixie AS base

ARG SERVICE
ARG APT_PACKAGES=""
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_HTTP_TIMEOUT=300 \
    UV_PROJECT_ENVIRONMENT=/app/.venv \
    PATH="/app/.venv/bin:$PATH"

RUN if [ -n "$APT_PACKAGES" ]; then \
      apt-get update && apt-get install -y --no-install-recommends $APT_PACKAGES && rm -rf /var/lib/apt/lists/*; \
    fi
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /usr/local/bin/uv

WORKDIR /app
COPY pyproject.toml uv.lock ./
COPY packages/ packages/
COPY services/ services/
# the cache mount keeps downloaded wheels between builds, so code-only changes rebuild fast
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-dev --package "$SERVICE"

# Tesseract starts four threads per page by default; on a small server they fight each other and reading takes 2-3x as
# long. One thread each, and the worker reads several sheets side by side instead.
ENV OMP_THREAD_LIMIT=1

RUN useradd --create-home --uid 10001 app
USER app
