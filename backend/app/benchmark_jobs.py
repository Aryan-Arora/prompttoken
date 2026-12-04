"""Local benchmark job validation, lifecycle, and background execution."""

import os
import threading
import uuid

from . import benchmark, security, tokenizers
from .api_models import RunRequest


ALLOWED_MODELS = {
    "distilbert-base-cased-distilled-squad",
    "deepset/roberta-base-squad2",
    "Qwen/Qwen2.5-0.5B-Instruct",
    "Qwen/Qwen2.5-1.5B-Instruct",
}


class JobRejected(Exception):
    def __init__(self, status_code: int, detail: str):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


_jobs: dict[str, dict] = {}
_jobs_lock = threading.Lock()


def start(req: RunRequest) -> str:
    if os.getenv("VERCEL"):
        raise JobRejected(
            503,
            "Benchmark runs are local-only; the hosted app provides recorded results.",
        )
    if req.model is not None and req.model not in ALLOWED_MODELS:
        raise JobRejected(400, f"model must be one of {sorted(ALLOWED_MODELS)}")
    if req.tokenizer not in tokenizers.SUPPORTED:
        raise JobRejected(
            400, f"tokenizer must be one of {list(tokenizers.SUPPORTED)}"
        )

    with _jobs_lock:
        if any(job["status"] == "running" for job in _jobs.values()):
            raise JobRejected(409, "a run is already in progress")
        job_id = uuid.uuid4().hex[:8]
        _jobs[job_id] = {
            "status": "running",
            "stage": "starting",
            "done": 0,
            "total": req.n,
            "task": req.task,
            "n": req.n,
            "result_name": None,
            "error": None,
        }

    threading.Thread(target=_run, args=(job_id, req), daemon=True).start()
    return job_id


def get(job_id: str) -> dict | None:
    return _jobs.get(job_id)


def _run(job_id: str, req: RunRequest) -> None:
    def progress(done, total, stage):
        _jobs[job_id].update(done=done, total=total, stage=stage)

    try:
        suffix = f"n{req.n}_seed{req.seed}_{job_id}.json"
        if req.task == "security":
            _, path = security.run(
                req.n,
                req.seed,
                out_path=benchmark.RESULTS_DIR / f"security_{suffix}",
                progress=progress,
            )
        else:
            _, path = benchmark.run(
                req.task,
                req.n,
                req.seed,
                model=req.model,
                tokenizer_id=req.tokenizer,
                out=benchmark.RESULTS_DIR / f"{req.task}_{suffix}",
                progress=progress,
            )
        _jobs[job_id].update(status="done", result_name=path.name)
    except Exception as exc:  # surfaced to the UI instead of dying silently in the thread
        _jobs[job_id].update(status="error", error=f"{type(exc).__name__}: {exc}")
