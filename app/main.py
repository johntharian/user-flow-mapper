"""
Application entry point.

Creates the FastAPI application instance and registers routers.
Environment variables are loaded from .env before any other imports
to ensure configuration is available immediately.
"""

from dotenv import load_dotenv
from fastapi import FastAPI

from app.api.routers.crawl import router as crawl_router

load_dotenv()

def run() -> FastAPI:
    """
    Creates a FastAPI instance and mounts the crawl router
    under the /crawl prefix. Called once at module load time.
    """
    app = FastAPI(title="SmartFlow Extractor")
    app.include_router(crawl_router, prefix="/crawl", tags=["crawl"])
    return app


app = run()
