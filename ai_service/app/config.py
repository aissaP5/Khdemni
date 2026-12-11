import logging
import os
from typing import List

logger = logging.getLogger("khdemni.ai.config")

_PLACEHOLDER_KEYS = {
    "",
    "gsk_your_groq_api_key_here",
    "gsk_replace_with_your_groq_api_key",
    "your_groq_api_key",
    "change_me_internal_api_key",
    "changeme",
}


def _parse_bool(value: str, default: bool = False) -> bool:
    if not value:
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


def _parse_origins(raw: str) -> List[str]:
    if not raw or not raw.strip():
        return []
    origins = [o.strip() for o in raw.split(",") if o.strip()]
    return [o for o in origins if o != "*"]


class Settings:
    def __init__(self) -> None:
        self.reload()

    def reload(self) -> None:
        raw_groq = os.getenv("GROQ_API_KEY", "").strip()
        self.GROQ_API_KEY: str = "" if raw_groq in _PLACEHOLDER_KEYS else raw_groq
        self.GROQ_MODEL: str = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b").strip() or "openai/gpt-oss-20b"
        self.GROQ_CV_EXTRACTION_ENABLED: bool = _parse_bool(
        os.getenv("GROQ_CV_EXTRACTION_ENABLED", "false"),
        default=False,
        )
        self.GROQ_BASE_URL: str = os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1").strip()
        try:
            self.GROQ_TIMEOUT_SECONDS: float = max(1.0, min(60.0, float(os.getenv("GROQ_TIMEOUT_SECONDS", "20.0"))))
        except ValueError:
            self.GROQ_TIMEOUT_SECONDS = 20.0

        raw_internal = os.getenv("AI_INTERNAL_API_KEY", "").strip()
        self.AI_INTERNAL_API_KEY: str = "" if raw_internal in _PLACEHOLDER_KEYS else raw_internal
        self.REQUIRE_INTERNAL_AUTH: bool = _parse_bool(os.getenv("REQUIRE_INTERNAL_AUTH", "true"), default=True)
        self.STRICT_CONFIG: bool = _parse_bool(os.getenv("STRICT_CONFIG", "false"), default=False)

        self.CORS_ORIGINS: List[str] = _parse_origins(os.getenv("CORS_ORIGINS", ""))
        self.LOG_LEVEL: str = os.getenv("LOG_LEVEL", "info").strip() or "info"

        try:
            self.MAX_UPLOAD_SIZE_MB: int = max(1, min(50, int(os.getenv("MAX_UPLOAD_SIZE_MB", "10"))))
        except ValueError:
            self.MAX_UPLOAD_SIZE_MB = 10

        try:
            self.MAX_PDF_PAGES: int = max(1, min(100, int(os.getenv("MAX_PDF_PAGES", "30"))))
        except ValueError:
            self.MAX_PDF_PAGES = 30

        try:
            self.MAX_EXTRACTED_CHARS: int = max(1000, min(500000, int(os.getenv("MAX_EXTRACTED_CHARS", "100000"))))
        except ValueError:
            self.MAX_EXTRACTED_CHARS = 100000

        try:
            self.MAX_DOCX_UNCOMPRESSED_MB: int = max(1, min(100, int(os.getenv("MAX_DOCX_UNCOMPRESSED_MB", "25"))))
        except ValueError:
            self.MAX_DOCX_UNCOMPRESSED_MB = 25

        try:
            self.MAX_TEXT_INPUT_CHARS: int = max(500, min(50000, int(os.getenv("MAX_TEXT_INPUT_CHARS", "15000"))))
        except ValueError:
            self.MAX_TEXT_INPUT_CHARS = 15000

    def validate_startup(self) -> None:
        if self.REQUIRE_INTERNAL_AUTH and not self.AI_INTERNAL_API_KEY:
            msg = (
                "AI_INTERNAL_API_KEY is missing or uses a placeholder value. "
                "Protected endpoints (/api/v1/*) will reject requests until configured."
            )
            if self.STRICT_CONFIG:
                raise RuntimeError(msg)
            logger.error(msg)
        if not self.GROQ_API_KEY:
            logger.warning(
                "GROQ_API_KEY is not configured. Semantic endpoints will use deterministic lexical fallback (TF-IDF char n-grams)."
            )


settings = Settings()
