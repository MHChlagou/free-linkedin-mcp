# syntax=docker/dockerfile:1

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_ENV=production \
    APP_HOST=0.0.0.0 \
    APP_PORT=8000 \
    TOKEN_STORE_PATH=/app/data/linkedin_tokens.enc \
    DATABASE_PATH=/app/data/linkedin_mcp.db

WORKDIR /app

# Install only the runtime package and its application files.
COPY pyproject.toml README.md LICENSE ./
COPY app ./app

RUN python -m pip install --no-cache-dir . \
    && groupadd --system --gid 10001 freein \
    && useradd --system --uid 10001 --gid freein --home-dir /app freein \
    && mkdir -p /app/data \
    && chown -R freein:freein /app

USER 10001:10001

EXPOSE 8000

ENTRYPOINT ["freein-mcp"]
CMD ["--host", "0.0.0.0", "--port", "8000", "--no-reload"]
