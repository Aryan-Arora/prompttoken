import json
import os
import re
import threading
import uuid
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator

from . import benchmark, saved_runs, security, services, tokenizers
from .auth import get_current_user
from .limits import RequestLimitsMiddleware
from .observability import request_observability

app = FastAPI(title="Toksnip API")

app.add_middleware(RequestLimitsMiddleware)
app.middleware("http")(request_observability)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    """Process liveness: the API process can receive and answer requests."""
    return {"status": "ok"}


@app.get("/ready")
def ready():
    """Core readiness: anonymous prompt analysis dependencies can initialize."""
    try:
        catalog = services.tokenizer_catalog()
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Core prompt services are unavailable.") from exc
    if not catalog["tokenizers"]:
        raise HTTPException(status_code=503, detail="No tokenizers are configured.")
    return {"status": "ready", "checks": {"api": "ok", "tokenizers": "ok"}}


class TokenizeRequest(BaseModel):
    text: str
    tokenizers: list[str]


class Span(BaseModel):
    start: int
    end: int


class CompressRequest(BaseModel):
    text: str
    protected_spans: list[Span] = []
    tokenizers: list[str] = ["gpt-4o", "llama"]
    method: Literal["rules", "lm", "query", "question_lm", "hybrid"] = "rules"
    level: Literal["light", "medium", "aggressive"] = "medium"
    keep_risky: bool = True
    query: str = ""


@app.post("/compress")
def compress(req: CompressRequest):
    try:
        return services.compress_prompt(
            text=req.text,
            protected_spans=[s.model_dump() for s in req.protected_spans],
            tokenizer_ids=req.tokenizers,
            method=req.method,
            level=req.level,
            keep_risky=req.keep_risky,
            query=req.query,
        )
    except services.ServiceInputError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except services.ServiceDependencyError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


class LintRequest(BaseModel):
    text: str


@app.post("/lint")
def lint_prompt(req: LintRequest):
    return services.lint_prompt(req.text)


@app.get("/tokenizers")
def list_tokenizers():
    return services.tokenizer_catalog()


@app.post("/tokenize")
def tokenize(req: TokenizeRequest):
    try:
        return services.tokenize_prompt(req.text, req.tokenizers)
    except services.ServiceInputError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


# ---------- benchmark results and runs ----------

ALLOWED_MODELS = {
    "distilbert-base-cased-distilled-squad",
    "deepset/roberta-base-squad2",
    "Qwen/Qwen2.5-0.5B-Instruct",
    "Qwen/Qwen2.5-1.5B-Instruct",
}
_RESULT_NAME = re.compile(r"^[A-Za-z0-9_.\-]+\.json$")
JOBS: dict[str, dict] = {}
_JOBS_LOCK = threading.Lock()


@app.get("/benchmark/results")
def list_results():
    items = []
    for path in sorted(benchmark.RESULTS_DIR.glob("*.json"), reverse=True):
        meta = json.loads(path.read_text()).get("meta", {})
        kind = "security" if path.name.startswith("security_") else "benchmark"
        items.append({"name": path.name, "kind": kind, "meta": meta})
    return {"results": items}


@app.get("/benchmark/results/{name}")
def get_result(name: str):
    path = benchmark.RESULTS_DIR / name
    if not _RESULT_NAME.match(name) or not path.is_file():
        raise HTTPException(status_code=404, detail="result not found")
    return json.loads(path.read_text())


class RunRequest(BaseModel):
    task: Literal["squad", "gsm8k", "hotpotqa", "boolq", "security"] = "squad"
    n: int = Field(50, ge=5, le=500)
    seed: int = 0
    model: str | None = None
    tokenizer: str = "gpt-4o"


class SavedRunRequest(BaseModel):
    kind: Literal["analysis", "compression"]
    title: str = Field(min_length=1, max_length=120)
    original_text: str = Field(min_length=1, max_length=200_000)
    result: dict

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("title must not be blank")
        return value


@app.get("/account")
def account(user: dict = Depends(get_current_user)):
    return {"id": user["sub"], "email": user.get("email")}


@app.get("/account/runs")
def account_runs(user: dict = Depends(get_current_user)):
    return {"runs": saved_runs.list_runs(user["sub"])}


@app.post("/account/runs", status_code=201)
def save_account_run(req: SavedRunRequest, user: dict = Depends(get_current_user)):
    return saved_runs.create_run(
        user["sub"], req.kind, req.title, req.original_text, req.result
    )


@app.delete("/account/runs/{run_id}", status_code=204)
def delete_account_run(run_id: uuid.UUID, user: dict = Depends(get_current_user)):
    if not saved_runs.delete_run(user["sub"], str(run_id)):
        raise HTTPException(status_code=404, detail="Saved item not found.")


def _run_job(job_id, req):
    def progress(done, total, stage):
        JOBS[job_id].update(done=done, total=total, stage=stage)

    try:
        suffix = f"n{req.n}_seed{req.seed}_{job_id}.json"
        if req.task == "security":
            _, path = security.run(
                req.n, req.seed, out_path=benchmark.RESULTS_DIR / f"security_{suffix}",
                progress=progress,
            )
        else:
            _, path = benchmark.run(
                req.task, req.n, req.seed, model=req.model,
                tokenizer_id=req.tokenizer, out=benchmark.RESULTS_DIR / f"{req.task}_{suffix}",
                progress=progress,
            )
        JOBS[job_id].update(status="done", result_name=path.name)
    except Exception as exc:  # surfaced to the UI instead of dying silently in the thread
        JOBS[job_id].update(status="error", error=f"{type(exc).__name__}: {exc}")


@app.post("/benchmark")
def start_run(req: RunRequest):
    if os.getenv("VERCEL"):
        raise HTTPException(
            status_code=503,
            detail="Benchmark runs are local-only; the hosted app provides recorded results.",
        )
    if req.model is not None and req.model not in ALLOWED_MODELS:
        raise HTTPException(status_code=400, detail=f"model must be one of {sorted(ALLOWED_MODELS)}")
    if req.tokenizer not in tokenizers.SUPPORTED:
        raise HTTPException(
            status_code=400, detail=f"tokenizer must be one of {list(tokenizers.SUPPORTED)}"
        )
    with _JOBS_LOCK:
        if any(j["status"] == "running" for j in JOBS.values()):
            raise HTTPException(status_code=409, detail="a run is already in progress")
        job_id = uuid.uuid4().hex[:8]
        JOBS[job_id] = {"status": "running", "stage": "starting", "done": 0, "total": req.n,
                        "task": req.task, "n": req.n, "result_name": None, "error": None}
    threading.Thread(target=_run_job, args=(job_id, req), daemon=True).start()
    return {"id": job_id}


@app.get("/benchmark/runs/{job_id}")
def get_run(job_id: str):
    if job_id not in JOBS:
        raise HTTPException(status_code=404, detail="run not found")
    return JOBS[job_id]
