# Toksnip API and MCP server, without the optional ML models.
#   docker build -t toksnip .
#   docker run --rm -p 8000:8000 toksnip                 # HTTP API on :8000
#   docker run --rm -i toksnip toksnip-mcp               # MCP server over stdio
# Token counting for the bundled counters works offline: their vocabularies are fetched at build time.
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/opt/toksnip/hf-cache \
    TIKTOKEN_CACHE_DIR=/opt/toksnip/tiktoken-cache \
    HF_HUB_DISABLE_TELEMETRY=1

WORKDIR /opt/toksnip/backend
COPY backend/pyproject.toml backend/README-package.md ./
COPY backend/app ./app
RUN pip install ".[api]" \
 && python -m app.prefetch gpt-4o gpt-3.5-4 openai-harmony llama \
 && useradd --system --uid 10001 toksnip \
 && chown -R toksnip /opt/toksnip

USER toksnip
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
