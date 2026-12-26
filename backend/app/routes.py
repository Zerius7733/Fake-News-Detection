"""Shared HTTP routes; application setup and lifecycle live in main.py."""

from fastapi import APIRouter, Request

from .schemas import AnalyzeRequest, AnalyzeResponse, ErrorResponse, HealthResponse, ModelsResponse
from .services.inference import MODEL_VERSION


router = APIRouter()
COMMON_ERRORS = {status: {"model": ErrorResponse} for status in [400, 413, 415, 422, 429, 500, 503, 504]}


@router.get("/health", response_model=HealthResponse, responses={503: {"model": ErrorResponse}}, tags=["Service"])
async def health(request: Request):
    request.app.state.service.require_ready()
    return HealthResponse(status="ready", model_version=MODEL_VERSION)


@router.get("/v1/models", response_model=ModelsResponse, responses={503: {"model": ErrorResponse}}, tags=["Models"])
async def models(request: Request):
    return request.app.state.service.catalogue()


@router.post("/v1/analyze", response_model=AnalyzeResponse, responses=COMMON_ERRORS, tags=["Analysis"],
             description="Analyze the exact supplied text with the single frozen model. Optional explanation omission affects the response only; integrity checks still run.")
async def analyze(payload: AnalyzeRequest, request: Request):
    return await request.app.state.service.analyze(payload)
