"""The models as a tiny HTTP service, for hosting next to the website (see remote_ml.py).

    ML_TOKEN=... uvicorn app.ml_service:app --host 0.0.0.0 --port 8080     (or: docker build -f Dockerfile.ml)

POST /score {"text": "..."} with "Authorization: Bearer <ML_TOKEN>" returns
{"scores": [[start, end, keep_probability], ...]} from LLMLingua-2, for typed prompts.
POST /relevance {"key": "ce12", "query": "...", "passages": ["...", ...]} returns {"scores": [0..1, ...]}
from the reranker, for documents with a question.
Text is scored in memory and not stored or logged. GET /health answers once both models are loaded.
"""
import hmac
import os
import threading
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field, model_validator

from . import prose, ranker, remote_ml

MAX_CHARACTERS = 50_000
_ready = threading.Event()
# One request at a time per model. Separate locks, so a long document does not hold up typed prompts.
_score_lock = threading.Lock()
_rank_lock = threading.Lock()
RANKER = ranker.PRESETS["rank_small"]["key"]  # the only ranker that passed its test (docs/evidence.md)


class ScoreRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=MAX_CHARACTERS)


class RelevanceRequest(BaseModel):
    key: Literal["ce12"]
    query: str = Field(..., min_length=1)
    passages: list[str] = Field(..., min_length=1, max_length=remote_ml.MAX_PASSAGES)

    @model_validator(mode="after")
    def _size(self):
        if len(self.query) + sum(map(len, self.passages)) > remote_ml.MAX_RANK_CHARACTERS:
            raise ValueError("too much text")
        return self


def _check(authorization):
    token = os.getenv("ML_TOKEN", "")
    if len(token) < 16:
        raise HTTPException(status_code=503, detail="ML_TOKEN is not set (16+ characters).")
    if not authorization or not hmac.compare_digest(authorization, f"Bearer {token}"):
        raise HTTPException(status_code=401, detail="Not allowed.")


@asynccontextmanager
async def _lifespan(_app):
    if os.getenv("ML_SKIP_PRELOAD") != "1":
        # load the models before taking traffic
        prose.ll2_scorer("warm up")
        ranker.relevance(RANKER, "warm up", ["warm up"])
    _ready.set()
    yield


app = FastAPI(title="Toksnip ML scorer", docs_url=None, redoc_url=None, openapi_url=None, lifespan=_lifespan)


@app.get("/health")
def health():
    if not _ready.is_set():
        raise HTTPException(status_code=503, detail="loading")
    return {"status": "ok", "model": prose.LL2_MODEL, "ranker": ranker.CROSS_MODELS[RANKER]}


@app.post("/score")
def score(req: ScoreRequest, authorization: str | None = Header(default=None)):
    _check(authorization)
    with _score_lock:
        return {"scores": [[a, b, round(p, 5)] for a, b, p in prose.ll2_scorer(req.text)]}


@app.post("/relevance")
def relevance(req: RelevanceRequest, authorization: str | None = Header(default=None)):
    _check(authorization)
    with _rank_lock:
        return {"scores": list(ranker.relevance(req.key, req.query, req.passages))}
