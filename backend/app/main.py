"""FastAPI application. Run with: uvicorn app.main:app --reload"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from logging.handlers import RotatingFileHandler

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import Settings, get_settings
from app.routes.chat import router
from app.services.factory import Services, build_services
from app.services.llm_service import LLMError

logger = logging.getLogger("app")


def configure_logging(settings: Settings) -> None:
    if logger.handlers:
        return
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    settings.log_dir.mkdir(parents=True, exist_ok=True)
    for handler in (
        logging.StreamHandler(),
        RotatingFileHandler(settings.log_dir / "app.log", maxBytes=1_000_000, backupCount=3),
    ):
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    logger.setLevel(logging.INFO)


def create_app(settings: Settings | None = None, services: Services | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        configure_logging(settings)
        app.state.services = services or build_services(settings)
        logger.info("Ready with %d indexed chunks", app.state.services.store.count())
        yield

    app = FastAPI(title="FinBase Customer Support Assistant", version="1.0.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.frontend_urls),
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Content-Type"],
    )
    app.include_router(router)

    @app.get("/")
    def home() -> dict[str, str]:
        return {"message": "FinBase API is running"}

    @app.exception_handler(LLMError)
    def llm_error(_: Request, error: LLMError) -> JSONResponse:
        return JSONResponse({"detail": error.message}, status_code=error.status_code)

    @app.exception_handler(RequestValidationError)
    def invalid_request(_: Request, error: RequestValidationError) -> JSONResponse:
        message = error.errors()[0]["msg"].removeprefix("Value error, ")
        return JSONResponse({"detail": message}, status_code=422)

    @app.exception_handler(Exception)
    def unexpected_error(_: Request, error: Exception) -> JSONResponse:
        logger.error("Unhandled error", exc_info=error)
        return JSONResponse(
            {"detail": "Something went wrong on our side. Please try again."}, status_code=500
        )

    return app


app = create_app()
