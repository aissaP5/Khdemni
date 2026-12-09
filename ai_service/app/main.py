import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.services.groq_client import groq_client
from app.config import settings

# Configure structured logging
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("khdemni.ai.main")

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(
        f"Initializing KHDEMNI AI Service (Groq configured={groq_client.is_configured()}, model={settings.GROQ_MODEL})..."
    )
    yield
    logger.info("Shutting down KHDEMNI AI Service.")

app = FastAPI(
    title="KHDEMNI AI Microservice - Talent Intelligence",
    description="Multilingual Semantic Embeddings, CV Parsing, and Candidate-Job Matching Engine",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)
