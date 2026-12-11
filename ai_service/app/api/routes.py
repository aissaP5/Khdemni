import base64
import binascii
import logging
import secrets
from typing import Optional
from fastapi import APIRouter, Depends, File, Header, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field

from app.config import settings
from app.schemas import (
    BatchSimilarityRequest,
    BatchSimilarityResponse,
    ExtractCVResponse,
    ExtractedProfileInfo,
    ExtractSkillsRequest,
    ExtractSkillsResponse,
    HealthResponse,
    MatchExplainRequest,
    MatchExplainResponse,
    SemanticSimilarityRequest,
    SemanticSimilarityResponse,
)
from app.services.cv_parser import DocumentValidationError, validate_and_extract_document
from app.services.groq_client import groq_client
from app.services.similarity import (
    calculate_batch_similarity,
    calculate_text_similarity_detailed,
    compute_detailed_match,
)
from app.services.skill_extractor import extract_skills_hybrid_detailed

logger = logging.getLogger("khdemni.ai.routes")
router = APIRouter()


class Base64CVPayload(BaseModel):
    file_name: str = Field(..., min_length=1, max_length=255)
    file_base64: str = Field(..., min_length=1)


def verify_internal_api_key(
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key")
) -> None:
    """Vérifie la clé API interne partagée entre Odoo et le microservice FastAPI."""
    if not settings.REQUIRE_INTERNAL_AUTH:
        return
    expected = settings.AI_INTERNAL_API_KEY
    if not expected:
        raise HTTPException(
            status_code=503,
            detail="Authentification interne non configurée sur le microservice IA.",
        )
    if not x_api_key or not secrets.compare_digest(x_api_key.strip(), expected):
        raise HTTPException(
            status_code=401,
            detail="Clé API interne manquante ou invalide.",
        )


async def _read_upload_with_limit(upload: UploadFile, max_bytes: int) -> bytes:
    """Lit un UploadFile par blocs en interrompant immédiatement au-delà de max_bytes."""
    chunks = []
    total = 0
    chunk_size = 64 * 1024
    while True:
        chunk = await upload.read(chunk_size)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"Le fichier dépasse la taille maximale autorisée de {settings.MAX_UPLOAD_SIZE_MB} Mo.",
            )
        chunks.append(chunk)
    return b"".join(chunks)


@router.get("/health", response_model=HealthResponse)
def health_check():
    """Point de contrôle Docker sans exposition de secrets ou de données sensibles."""
    groq_ok = groq_client.is_configured()
    return HealthResponse(
        status="healthy",
        service="khdemni-ai",
        provider="groq" if groq_ok else "lexical-fallback",
        api_key_configured=groq_ok,
        model_name=settings.GROQ_MODEL if groq_ok else "lexical-tfidf-fallback",
        version="1.1.0",
    )


@router.post(
    "/api/v1/extract-cv",
    response_model=ExtractCVResponse,
    dependencies=[Depends(verify_internal_api_key)],
)
async def extract_cv_upload(
    request: Request,
    file: Optional[UploadFile] = File(None),
):
    """
    Extrait le texte brut d'un CV (PDF, DOCX, TXT) après vérification stricte
    de la taille, de l'extension et de la signature réelle du document.
    """
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    file_bytes = b""
    filename = ""

    content_type = request.headers.get("content-type", "")
    if "application/json" in content_type:
        # Limite de taille avant décodage base64 (~1.37x overhead)
        content_len = request.headers.get("content-length")
        if content_len and content_len.isdigit() and int(content_len) > int(max_bytes * 1.45) + 4096:
            raise HTTPException(
                status_code=413,
                detail=f"La charge JSON dépasse la limite autorisée ({settings.MAX_UPLOAD_SIZE_MB} Mo).",
            )
        try:
            body = await request.json()
            payload = Base64CVPayload(**body)
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Payload JSON invalide : {type(e).__name__}")

        filename = payload.file_name.strip()
        if len(payload.file_base64) > int(max_bytes * 1.45):
            raise HTTPException(
                status_code=413,
                detail=f"Le document encodé dépasse la taille maximale de {settings.MAX_UPLOAD_SIZE_MB} Mo.",
            )
        try:
            file_bytes = base64.b64decode(payload.file_base64, validate=True)
        except (binascii.Error, ValueError):
            raise HTTPException(status_code=400, detail="Contenu base64 invalide.")
    elif file is not None:
        filename = (file.filename or "").strip()
        if not filename:
            raise HTTPException(status_code=400, detail="Nom de fichier manquant.")
        file_bytes = await _read_upload_with_limit(file, max_bytes)
    else:
        raise HTTPException(status_code=400, detail="Aucun fichier ou contenu base64 fourni.")

    try:
        success, text, message = validate_and_extract_document(file_bytes, filename)
    except DocumentValidationError as e:
        raise HTTPException(status_code=e.status_code, detail=e.message)

    word_count = len(text.split()) if text else 0
    char_count = len(text)
    file_ext = filename.rsplit(".", 1)[-1].upper() if "." in filename else "UNKNOWN"

    extracted_profile = None
    external_ai_used = False
    privacy_notice = "Extraction locale uniquement (aucune donnée transmise à un service externe)."

    if (
    success
    and text
    and groq_client.is_configured()
    and settings.GROQ_CV_EXTRACTION_ENABLED
    ):
        prof_data = groq_client.extract_profile_from_cv(text)
        if isinstance(prof_data, dict):
            external_ai_used = True
            privacy_notice = (
                "Avertissement : un extrait du CV (coordonnées directes masquées) a été transmis "
                "au fournisseur externe Groq pour pré-remplir le profil structuré."
            )
            try:
                extracted_profile = ExtractedProfileInfo(**prof_data)
            except Exception:
                extracted_profile = None

    return ExtractCVResponse(
        success=success,
        raw_text=text,
        word_count=word_count,
        char_count=char_count,
        file_type=file_ext,
        message=message,
        extracted_profile=extracted_profile,
        external_ai_used=external_ai_used,
        privacy_notice=privacy_notice,
    )


@router.post(
    "/api/v1/extract-skills",
    response_model=ExtractSkillsResponse,
    dependencies=[Depends(verify_internal_api_key)],
)
def extract_skills_endpoint(payload: ExtractSkillsRequest):
    """Identifie de façon conservatrice les compétences avec passage justificatif."""
    detected, mode, used_ext = extract_skills_hybrid_detailed(payload.text, payload.known_skills)
    return ExtractSkillsResponse(
        detected_skills=detected,
        total_found=len(detected),
        analysis_mode=mode,
        external_ai_used=used_ext,
    )


@router.post(
    "/api/v1/semantic-similarity",
    response_model=SemanticSimilarityResponse,
    dependencies=[Depends(verify_internal_api_key)],
)
def semantic_similarity_endpoint(payload: SemanticSimilarityRequest):
    """Calcule la similarité sémantique (Groq) ou lexicale de secours entre deux textes."""
    sim, pct, mode, used_ext = calculate_text_similarity_detailed(payload.text_a, payload.text_b)
    notice = (
        "Évaluation sémantique via le fournisseur externe Groq (score consultatif)."
        if used_ext
        else "Évaluation par méthode lexicale de secours (TF-IDF n-grammes de caractères) ; précision limitée en multilingue."
    )
    return SemanticSimilarityResponse(
        similarity=round(sim, 4),
        normalized_percentage=pct,
        analysis_mode=mode,
        external_ai_used=used_ext,
        mode_notice=notice,
    )


@router.post(
    "/api/v1/batch-similarity",
    response_model=BatchSimilarityResponse,
    dependencies=[Depends(verify_internal_api_key)],
)
def batch_similarity_endpoint(payload: BatchSimilarityRequest):
    """Calcule les scores de similarité pour un lot de candidats face à un poste."""
    results, mode, used_ext = calculate_batch_similarity(payload.job_profile_text, payload.candidates)
    return BatchSimilarityResponse(
        job_id=payload.job_id,
        results=results,
        analysis_mode=mode,
        external_ai_used=used_ext,
    )


@router.post(
    "/api/v1/match/explain",
    response_model=MatchExplainResponse,
    dependencies=[Depends(verify_internal_api_key)],
)
def match_explain_endpoint(payload: MatchExplainRequest):
    """Calcule le score pondéré explicable et reproductible sans décision automatisée."""
    try:
        return compute_detailed_match(payload)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception:
        logger.error("Error computing detailed match", exc_info=True)
        raise HTTPException(status_code=500, detail="Erreur interne lors du calcul d'adéquation.")
