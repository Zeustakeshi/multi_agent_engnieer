"""FastAPI application entry point."""

from pathlib import Path
from dotenv import load_dotenv

# Load .env file if present
load_dotenv()

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Multi-Agent Web Generator", version="0.1.0")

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
