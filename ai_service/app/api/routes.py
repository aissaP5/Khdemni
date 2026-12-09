import base64
import logging
from typing import Optional
from fastapi import APIRouter, File, UploadFile, HTTPException, Request
from pydantic import BaseModel

from app.schemas import (
    HealthResponse,
    ExtractCVResponse,
    ExtractedProfileInfo,
    ExtractSkillsRequest,
    ExtractSkillsResponse,
    SemanticSimilarityRequest,
    SemanticSimilarityResponse,
    BatchSimilarityRequest,
    BatchSimilarityResponse,
    MatchExplainRequest,
    MatchExplainResponse
)
from app.services.embeddings import embedding_manager
from app.services.cv_parser import extract_document_text
from app.services.skill_extractor import extract_skills_hybrid
from app.services.groq_client import groq_client
from app.services.similarity import (
    calculate_text_similarity,
    calculate_batch_similarity,
    compute_detailed_match
)
from app.config import settings

logger = logging.getLogger("khdemni.ai.routes")
router = APIRouter()

class Base64CVPayload(BaseModel):
    file_name: str
    file_base64: str

@router.get("/health", response_model=HealthResponse)
def health_check():
    """Health status and Groq AI configuration readiness."""
    return HealthResponse(
        status="healthy",
        provider="groq" if groq_client.is_configured() else "local-tfidf-fallback",
        api_key_configured=groq_client.is_configured(),
        model_name=settings.GROQ_MODEL,
        version="1.0.0"
    )

@router.post("/api/v1/extract-cv", response_model=ExtractCVResponse)
async def extract_cv_upload(
    request: Request,
    file: Optional[UploadFile] = File(None),
):
    """
    Extracts raw text from CV files (PDF, DOCX, TXT).
    Supports either direct multipart file upload or base64 JSON payload.
    """
    file_bytes = b""
    filename = ""

    content_type = request.headers.get("content-type", "")
    if "application/json" in content_type:
        try:
            body = await request.json()
            payload = Base64CVPayload(**body)
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Invalid JSON payload: {str(e)}")
        filename = payload.file_name or "cv_document.pdf"
        try:
            file_bytes = base64.b64decode(payload.file_base64)
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Invalid base64 payload: {str(e)}")
    elif file is not None:
        filename = file.filename or "cv_document.pdf"
        file_bytes = await file.read()
    else:
        raise HTTPException(status_code=400, detail="No file or base64 data provided.")

    # Enforce upload size limit
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(file_bytes) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB}MB."
        )

    success, text, message = extract_document_text(file_bytes, filename)
    word_count = len(text.split()) if text else 0
    char_count = len(text)

    file_ext = filename.split(".")[-1].upper() if "." in filename else "UNKNOWN"
    extracted_profile = None
    if success and text and groq_client.is_configured():
        prof_data = groq_client.extract_profile_from_cv(text)
        if isinstance(prof_data, dict):
            try:
                extracted_profile = ExtractedProfileInfo(**{
                    k: prof_data.get(k)
                    for k in ("first_name", "last_name", "current_role", "education", "experience_years", "languages", "professional_summary")
                })
            except Exception:
                extracted_profile = None

    return ExtractCVResponse(
        success=success,
        raw_text=text,
        word_count=word_count,
        char_count=char_count,
        file_type=file_ext,
        message=message,
        extracted_profile=extracted_profile
    )

@router.post("/api/v1/extract-skills", response_model=ExtractSkillsResponse)
def extract_skills_endpoint(payload: ExtractSkillsRequest):
    """Identifies and extracts skills matching taxonomy terms conservatively."""
    detected = extract_skills_hybrid(payload.text, payload.known_skills)
    return ExtractSkillsResponse(
        detected_skills=detected,
        total_found=len(detected)
    )

@router.post("/api/v1/semantic-similarity", response_model=SemanticSimilarityResponse)
def semantic_similarity_endpoint(payload: SemanticSimilarityRequest):
    """Calculates cosine similarity and percentage match between two text descriptions."""
    sim, pct = calculate_text_similarity(payload.text_a, payload.text_b)
    return SemanticSimilarityResponse(
        similarity=round(sim, 4),
        normalized_percentage=pct
    )

@router.post("/api/v1/batch-similarity", response_model=BatchSimilarityResponse)
def batch_similarity_endpoint(payload: BatchSimilarityRequest):
    """Computes similarity scores for multiple candidates against a target job position."""
    results = calculate_batch_similarity(payload.job_profile_text, payload.candidates)
    return BatchSimilarityResponse(
        job_id=payload.job_id,
        results=results
    )

@router.post("/api/v1/match/explain", response_model=MatchExplainResponse)
def match_explain_endpoint(payload: MatchExplainRequest):
    """
    Main matching engine endpoint:
    Calculates weighted matching score and provides full explainability breakdown.
    """
    try:
        response = compute_detailed_match(payload)
        return response
    except Exception as e:
        logger.error(f"Error computing detailed match: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Matching calculation error: {str(e)}")
