"""The LLMLingua-2 scorer as a tiny HTTP service, for hosting next to the website (see remote_ml.py).

    ML_TOKEN=... uvicorn app.ml_service:app --host 0.0.0.0 --port 8080     (or: docker build -f Dockerfile.ml)

POST /score {"text": "..."} with "Authorization: Bearer <ML_TOKEN>" returns
{"scores": [[start, end, keep_probability], ...]}. The text is scored in memory and not stored or
logged. GET /health answers once the model is loaded.
"""
import hmac
import os
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from . import prose

MAX_CHARACTERS = 50_000
_ready = threading.Event()
_score_lock = threading.Lock()  # one model, CPU-bound: score one request at a time


class ScoreRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=MAX_CHARACTERS)


def _check(authorization):
    token = os.getenv("ML_TOKEN", "")
    if len(token) < 16:
        raise HTTPException(status_code=503, detail="ML_TOKEN is not set (16+ characters).")
    if not authorization or not hmac.compare_digest(authorization.encode(), f"Bearer {token}".encode()):
        raise HTTPException(status_code=401, detail="Not allowed.")


@asynccontextmanager
async def _lifespan(_app):
    if os.getenv("ML_SKIP_PRELOAD") != "1":
        prose.ll2_scorer("warm up")  # load the model before taking traffic
    _ready.set()
    yield


app = FastAPI(title="Toksnip ML scorer", docs_url=None, redoc_url=None, openapi_url=None, lifespan=_lifespan)


@app.get("/health")
def health():
    if not _ready.is_set():
        raise HTTPException(status_code=503, detail="loading")
    return {"status": "ok", "model": prose.LL2_MODEL}


@app.post("/score")
def score(req: ScoreRequest, authorization: str | None = Header(default=None)):
    _check(authorization)
    with _score_lock:
        return {"scores": [[a, b, round(p, 5)] for a, b, p in prose.ll2_scorer(req.text)]}
