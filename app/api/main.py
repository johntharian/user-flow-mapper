from fastapi import FastAPI

from app.api.routers.crawl import router as crawl_router

def run() -> FastAPI:
    app = FastAPI(title="SmartFlow Extractor")

    app.include_router(crawl_router, prefix="/crawl", tags=["crawl"])

    return app

app = run()