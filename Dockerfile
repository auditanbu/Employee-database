# ── Base image ──────────────────────────────────────────────────
FROM python:3.11-slim

# ── Set working directory ────────────────────────────────────────
WORKDIR /app

# ── Install dependencies ─────────────────────────────────────────
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# ── Copy project files ───────────────────────────────────────────
COPY . .

# ── Create data directory for SQLite database ────────────────────
RUN mkdir -p /data

# ── Environment variables ────────────────────────────────────────
ENV DATA_DIR=/data
ENV PORT=8080

# ── Expose port ──────────────────────────────────────────────────
EXPOSE 8080

# ── Start the app with Gunicorn ──────────────────────────────────
CMD ["gunicorn", "app:app", "--bind", "0.0.0.0:8080", "--workers", "2", "--timeout", "120"]
