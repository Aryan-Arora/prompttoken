"""FastAPI application assembly for Toksnip."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .limits import RequestLimitsMiddleware
from .observability import request_observability
from .origins import TRUSTED_BROWSER_ORIGINS
from .routes import router


app = FastAPI(title="Toksnip API", version="1.0.0")

app.add_middleware(RequestLimitsMiddleware)
app.middleware("http")(request_observability)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(TRUSTED_BROWSER_ORIGINS),
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)
