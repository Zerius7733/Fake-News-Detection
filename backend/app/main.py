"""FastAPI application factory. Run from repository root with one worker."""

import logging
from contextlib import asynccontextmanager
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException

from .config import Settings
from .errors import APIError, error_response
from .middleware import RequestGuardMiddleware
from .routes import router
from .services.inference import InferenceService


def create_app(settings=None, engine_factory=None):
    settings = settings or Settings.from_environment()
    service = InferenceService(settings, engine_factory)

    @asynccontextmanager
    async def lifespan(app):
        await service.start()
        try:
            yield
        finally:
            await service.close()

    api = FastAPI(title="NewsLens frozen text-classification API", version="0.1.0", lifespan=lifespan,
                  redirect_slashes=False, description="English article/claim classification. Predictions and feature influences do not independently verify facts.")
    api.state.service = service
    api.state.settings = settings
    api.add_middleware(RequestGuardMiddleware, settings=settings)
    api.add_middleware(CORSMiddleware, allow_origins=list(settings.cors_origins), allow_credentials=False,
                       allow_methods=["GET", "POST"], allow_headers=["Content-Type"], expose_headers=["Retry-After"])

    @api.exception_handler(APIError)
    async def operational_error(request: Request, exc: APIError):
        return error_response(exc.code, exc.message, exc.status, exc.field, exc.headers)

    @api.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, exc: RequestValidationError):
        error = exc.errors()[0]
        kind = error.get("type")
        if kind == "json_invalid":
            return error_response("invalid_json", "Request body must be valid JSON.", 422)
        location = error.get("loc", ())
        field = location[1] if len(location) > 1 and location[1] in {"text", "input_type", "model", "include_explanation"} else None
        messages = {"text": "Provide nonempty valid Unicode text.", "input_type": "input_type must be article or claim.",
                    "model": "model must be a nonempty string of at most 128 characters.",
                    "include_explanation": "include_explanation must be a JSON boolean."}
        message = "Unexpected request field." if kind == "extra_forbidden" else messages.get(field, "Request fields do not match the analysis schema.")
        # Never serialize Pydantic's input/ctx fields or the original request body.
        return error_response("invalid_input", message, 422, field)

    @api.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException):
        code = {404: "not_found", 405: "method_not_allowed", 400: "invalid_request"}.get(exc.status_code, "http_error")
        return error_response(code, HTTPStatus(exc.status_code).phrase, exc.status_code, headers=exc.headers)

    @api.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception):
        logging.getLogger("newslens.api").error("Unhandled API failure (%s)", type(exc).__name__)
        return error_response("internal_error", "The request could not be completed.", 500)

    api.include_router(router)

    default_openapi = api.openapi

    def configured_openapi():
        schema = default_openapi()
        schema["components"]["schemas"]["AnalyzeRequest"]["properties"]["text"]["maxLength"] = settings.max_text_characters
        return schema

    api.openapi = configured_openapi
    return api


app = create_app()
