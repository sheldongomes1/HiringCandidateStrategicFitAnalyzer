# syntax=docker/dockerfile:1
FROM python:3.11-slim

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    # HOME must be writable on Cloud Run (only /tmp is); keeps any tooling caches happy
    HOME=/tmp \
    # Point Selenium at the system Chromium installed below (no runtime driver download)
    CHROME_BIN=/usr/bin/chromium \
    CHROMEDRIVER_PATH=/usr/bin/chromedriver \
    PORT=8080

# System Chromium + chromedriver for the LinkedIn scraper, plus its runtime libs
RUN apt-get update && apt-get install -y --no-install-recommends \
        chromium \
        chromium-driver \
        ca-certificates \
        fonts-liberation \
        libnss3 \
        libxss1 \
        libasound2 \
    && rm -rf /var/lib/apt/lists/*

# uv: fast, lockfile-faithful dependency installs
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

# Install dependencies first for better layer caching. Export the locked deps
# (excluding the unbuildable root "project") and install them into the system env.
COPY pyproject.toml uv.lock ./
RUN uv export --frozen --no-dev --no-emit-project --format requirements-txt -o /tmp/requirements.txt \
    && uv pip install --system --no-cache -r /tmp/requirements.txt

# Application source
COPY . .

EXPOSE 8080

# Production WSGI server. Cloud Run injects $PORT (defaults to 8080 locally).
# Single worker + threads: avoids a multi-worker race on db.create_all() (each
# worker imports the app and would otherwise run CREATE TABLE concurrently),
# while threads still handle the I/O-bound OpenAI/scrape requests.
# --timeout 120 gives the Selenium scrape path room to finish.
CMD ["sh", "-c", "exec gunicorn --bind 0.0.0.0:${PORT} --workers 1 --threads 8 --timeout 120 main:app"]
