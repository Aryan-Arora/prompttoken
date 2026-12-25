# The models for typed prompts and documents (app/ml_service.py), for a small CPU server.
#   docker build -f Dockerfile.ml -t toksnip-ml .
#   docker run --rm -p 8080:8080 -e ML_TOKEN=<16+ random characters> toksnip-ml
# Then on the website's API: TOKSNIP_ML_URL=https://<this server> and TOKSNIP_ML_TOKEN=<the same token>.
# Needs about 1.5 GB of memory; 2 vCPUs score a typed prompt in roughly 0.1 s. No GPU.
# The model (microsoft/llmlingua-2-bert-base-multilingual-cased-meetingbank) is Apache-2.0 since
# April 2024. The reranker (cross-encoder/ms-marco-MiniLM-L-12-v2) is Apache-2.0 too. Both are downloaded
# at build time, so the container needs no network at run time.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/opt/toksnip/hf-cache \
    HF_HUB_DISABLE_TELEMETRY=1 \
    OMP_NUM_THREADS=2

WORKDIR /opt/toksnip/backend
RUN pip install --index-url https://download.pytorch.org/whl/cpu torch \
 && pip install "transformers>=5.24.1" "fastapi>=0.115.0" "uvicorn>=0.55.0" "pydantic>=2.9.2" "tiktoken>=0.14.0"
COPY backend/app ./app
ARG MODEL_REVISION=main
RUN python -c "from huggingface_hub import snapshot_download; from app.prose import LL2_MODEL; snapshot_download(LL2_MODEL, revision='${MODEL_REVISION}')" \
 && python -c "from huggingface_hub import snapshot_download; from app.ranker import CROSS_MODELS, PRESETS; snapshot_download(CROSS_MODELS[PRESETS['rank_small']['key']], allow_patterns=['*.json', '*.txt', 'model.safetensors'])" \
 && useradd --system --uid 10001 toksnip && chown -R toksnip /opt/toksnip

USER toksnip
ENV HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health')"
CMD ["uvicorn", "app.ml_service:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "1"]
