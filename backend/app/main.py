"""FastAPI application assembly for Toksnip."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .limits import RequestLimitsMiddleware
from .observability import request_observability
from .routes import router


app = FastAPI(title="Toksnip API", version="1.0.0")

app.add_middleware(RequestLimitsMiddleware)
app.middleware("http")(request_observability)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://toksnip.vercel.app",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)
