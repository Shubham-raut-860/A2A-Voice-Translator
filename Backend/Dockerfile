FROM python:3.11-slim

# ── System dependencies ───────────────────────────────────────────────────────
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# ── Working directory ─────────────────────────────────────────────────────────
WORKDIR /app

# ── Install uv (fast Python package manager) ─────────────────────────────────
RUN pip install --no-cache-dir uv==0.4.25

# ── Copy dependency files first (for layer caching) ──────────────────────────
COPY pyproject.toml ./

# ── Install project dependencies (no dev extras) ─────────────────────────────
RUN uv pip install --system --no-cache ".[dev]" || \
    pip install --no-cache-dir -e "."

# ── Copy application source ───────────────────────────────────────────────────
COPY src/ ./src/
COPY config/ ./config/

# ── Non-root user for security ────────────────────────────────────────────────
RUN adduser --disabled-password --no-create-home appuser
USER appuser

# ── Expose port ───────────────────────────────────────────────────────────────
EXPOSE 8000

# ── Health check ──────────────────────────────────────────────────────────────
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# ── Start command ─────────────────────────────────────────────────────────────
CMD ["uvicorn", "aya_translation.main:app", \
     "--host", "0.0.0.0", \
     "--port", "8000", \
     "--workers", "1", \
     "--log-level", "warning"]
