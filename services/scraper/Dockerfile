FROM python:3.12-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:0.13.9 /uv /bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=0 \
    UV_NO_EDITABLE=1
WORKDIR /app

COPY pyproject.toml uv.lock ./
COPY packages/alerts-core/pyproject.toml packages/alerts-core/
COPY services/scraper/pyproject.toml services/scraper/
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-install-workspace --package scraper

COPY packages/alerts-core packages/alerts-core
COPY services/scraper services/scraper
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --package scraper

FROM python:3.12-slim

RUN useradd --system --uid 10001 --no-create-home app

COPY --from=builder /app/.venv /app/.venv

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1

USER 10001

EXPOSE 8000

CMD ["python", "-m", "scraper"]
