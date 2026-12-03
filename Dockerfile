FROM python:3.15-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install only FastAPI + LangGraph runtime dependencies (excludes offline ingestion/UI packages).
# gcc + libc6-dev are needed when a dependency (such as zstandard on Python 3.15) lacks a wheel, then purged.
RUN apt-get update && apt-get install -y --no-install-recommends gcc libc6-dev \
    && pip install --no-cache-dir \
        "asyncpg>=0.32.0" \
        "fastapi[standard]>=0.162.2" \
        "langchain>=1.4.9" \
        "langchain-openai>=1.7.4" \
        "langgraph>=0.2.0" \
        "openai>=3.48.0" \
        "pgvector>=0.5.1" \
        "psycopg2-binary>=2.9.10" \
        "python-dotenv>=1.2.4" \
        "sqlalchemy[asyncio]>=2.1.9" \
        "sse-starlette>=3.7.1" \
        "uvicorn>=0.54.0" \
    && apt-get purge -y --auto-remove gcc libc6-dev \
    && rm -rf /var/lib/apt/lists/*

COPY app ./app
COPY main.py ./main.py

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8001}"]
