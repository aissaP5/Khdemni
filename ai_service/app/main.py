import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import router
from app.config import settings
from app.services.groq_client import groq_client

logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("khdemni.ai.main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.validate_startup()
    logger.info(
        "Initializing KHDEMNI AI Service (groq_configured=%s, internal_auth=%s, model=%s)...",
        groq_client.is_configured(),
        settings.REQUIRE_INTERNAL_AUTH,
        settings.GROQ_MODEL,
    )
    yield
    logger.info("Shutting down KHDEMNI AI Service.")


app = FastAPI(
    title="KHDEMNI AI Microservice - Talent Intelligence",
    description="CV Parsing, Conservative Skill Extraction, and Explainable Candidate-Job Matching Engine",
    version="1.1.0",
    lifespan=lifespan,
)

if settings.CORS_ORIGINS:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "X-API-Key"],
    )


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={"detail": "Paramètres de requête invalides.", "errors": jsonable_encoder(exc.errors())},
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.error("Unhandled exception on %s: %s", request.url.path, type(exc).__name__)
    return JSONResponse(status_code=500, content={"detail": "Erreur interne du microservice IA."})


app.include_router(router)
