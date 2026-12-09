"""FastAPI application entry point."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import (
    alerts,
    audit,
    auth,
    containers,
    device,
    health,
    inventory,
    notifications,
    phcs,
    predictions,
    reports,
    sensors,
    users,
    vaccines,
)
from app.core.config import get_settings


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        docs_url="/docs" if settings.docs_enabled else None,
        redoc_url=None,
        openapi_url="/openapi.json" if settings.docs_enabled else None,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
        expose_headers=["Content-Disposition"],
    )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
        errors = exc.errors()
        first = errors[0] if errors else {}
        location = ".".join(str(part) for part in first.get("loc", [])[1:])
        message = first.get("msg", "Check the request data.")
        if location:
            message = f"{location}: {message}"
        return JSONResponse(
            status_code=422,
            content={"detail": {"code": "VALIDATION_ERROR", "message": message}},
        )

    for router in (
        health.router,
        auth.router,
        users.router,
        phcs.router,
        vaccines.router,
        containers.router,
        inventory.router,
        audit.router,
        sensors.router,
        device.router,
        predictions.router,
        alerts.router,
        reports.router,
        notifications.router,
    ):
        app.include_router(router, prefix=settings.api_prefix)

    @app.get("/")
    def root() -> dict:
        return {
            "service": settings.app_name,
            "api": settings.api_prefix,
            "docs": "/docs" if settings.docs_enabled else None,
        }

    return app


app = create_app()
