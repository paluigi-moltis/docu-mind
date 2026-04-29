FROM python:3.12-slim AS builder

WORKDIR /app

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

# Copy dependency files first for layer caching
COPY pyproject.toml uv.lock ./

# Install dependencies into a virtual environment
RUN uv sync --frozen --no-dev --no-install-project

# Copy source code
COPY src/ src/
COPY schemas/ schemas/

# Install the project itself (no deps, they're already there)
RUN uv sync --frozen --no-dev

# ── Production image ──
FROM python:3.12-slim

WORKDIR /app

# Copy the virtual environment from builder
COPY --from=builder /app/.venv /app/.venv

# Copy application code
COPY --from=builder /app/src/ src/
COPY --from=builder /app/schemas/ schemas/

# Ensure uv runs with the venv
ENV PATH="/app/.venv/bin:$PATH"

EXPOSE 8000

CMD ["uvicorn", "docu_mind.main:app", "--host", "0.0.0.0", "--port", "8000"]
