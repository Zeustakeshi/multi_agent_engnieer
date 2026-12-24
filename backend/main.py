"""FastAPI application entry point."""

import logging
from pathlib import Path

from dotenv import load_dotenv

# Load .env file if present
load_dotenv()

# Configure root logger FIRST — must be before any other imports that might log
logging.basicConfig(
    level=logging.DEBUG,  # DEBUG to see all logs
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%H:%M:%S",
)

# Enable HTTP request/response logging for debugging
httpx_logger = logging.getLogger("httpx")
httpx_logger.setLevel(logging.DEBUG)
httpcore_logger = logging.getLogger("httpcore")
httpcore_logger.setLevel(logging.DEBUG)

# Silence noisy uvicorn access logs (keep warnings)
uvicorn_access = logging.getLogger("uvicorn.access")
uvicorn_access.setLevel(logging.WARNING)
uvicorn_asgi = logging.getLogger("uvicorn.asgi")
uvicorn_asgi.setLevel(logging.WARNING)

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    from backend.sandbox.e2b_client import shutdown_sandboxes
    await shutdown_sandboxes()


app = FastAPI(title="Multi-Agent Web Generator", version="0.1.0", lifespan=lifespan)

# CORS configuration for Web UI
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",  # Vite dev server
        "http://localhost:3000",  # Next.js dev server
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health_check():
    return {"status": "ok"}


@app.get("/")
async def root():
    return {"message": "Multi-Agent Web Generator API"}


# Import and include routes after app is created to avoid circular imports
from backend.api.routes import router as api_router

app.include_router(api_router, prefix="/api")
