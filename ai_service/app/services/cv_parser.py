import io
import os
import re
import zipfile
import logging
from typing import Tuple

from app.config import settings

logger = logging.getLogger("khdemni.ai.cv_parser")

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}


class DocumentValidationError(Exception):
    """Erreur structurée de validation ou d'extraction documentaire."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def clean_extracted_text(raw_text: str) -> str:
    """Nettoie de façon conservatrice le texte extrait sans altérer le sens."""
    if not raw_text:
        return ""
    text = re.sub(r'[\r\f\v]', '\n', raw_text)
    text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', text)
    text = re.sub(r'\n{3,}', '\n\n', text)
    lines = [re.sub(r'[ \t]+', ' ', line).strip() for line in text.split('\n')]
    cleaned = '\n'.join(lines).strip()
    if len(cleaned) > settings.MAX_EXTRACTED_CHARS:
        cleaned = cleaned[:settings.MAX_EXTRACTED_CHARS].rstrip()
    return cleaned


def _get_extension(filename: str) -> str:
    _, ext = os.path.splitext((filename or "").strip().lower())
    return ext


def _validate_pdf_bytes(file_bytes: bytes) -> None:
    if not file_bytes[:16].lstrip().startswith(b"%PDF-"):
        raise DocumentValidationError(
            "Le contenu réel du fichier ne correspond pas à un document PDF valide (%PDF- manquant).",
            status_code=415,
        )


def _validate_docx_bytes(file_bytes: bytes) -> None:
    if not file_bytes.startswith(b"PK\x03\x04"):
        raise DocumentValidationError(
            "Le contenu réel du fichier ne correspond pas à une archive DOCX valide (signature ZIP absente).",
            status_code=415,
        )
    max_uncompressed = settings.MAX_DOCX_UNCOMPRESSED_MB * 1024 * 1024
    try:
        with zipfile.ZipFile(io.BytesIO(file_bytes)) as zf:
            names = set(zf.namelist())
            if "[Content_Types].xml" not in names or "word/document.xml" not in names:
                raise DocumentValidationError(
                    "L'archive ZIP ne contient pas la structure OpenXML attendue d'un document DOCX.",
                    status_code=415,
                )
            total_size = sum(info.file_size for info in zf.infolist())
            if total_size > max_uncompressed:
                raise DocumentValidationError(
                    f"Contenu décompressé du DOCX supérieur à la limite autorisée ({settings.MAX_DOCX_UNCOMPRESSED_MB} Mo).",
                    status_code=413,
                )
    except DocumentValidationError:
        raise
    except zipfile.BadZipFile:
        raise DocumentValidationError(
            "Fichier DOCX corrompu ou archive ZIP invalide.",
            status_code=422,
        )


def _validate_txt_bytes(file_bytes: bytes) -> str:
    if b"\x00" in file_bytes:
        raise DocumentValidationError(
            "Le fichier texte contient des octets nuls incompatibles avec un document TXT.",
            status_code=415,
        )
    binary_signatures = (b"%PDF-", b"PK\x03\x04", b"\x89PNG", b"\xff\xd8\xff", b"MZ", b"\x7fELF")
    head = file_bytes[:16].lstrip()
    if any(head.startswith(sig) for sig in binary_signatures):
        raise DocumentValidationError(
            "Le contenu réel du fichier correspond à un format binaire et non à un texte brut.",
            status_code=415,
        )
    try:
        return file_bytes.decode("utf-8")
    except UnicodeDecodeError:
        try:
            return file_bytes.decode("cp1252")
        except UnicodeDecodeError:
            raise DocumentValidationError(
                "Encodage texte non reconnu (attendu UTF-8 ou texte standard).",
                status_code=415,
            )


def parse_pdf(file_bytes: bytes) -> Tuple[bool, str, str]:
    """Extrait le texte d'un PDF via pypdf avec limite de pages et de caractères."""
    _validate_pdf_bytes(file_bytes)
    try:
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(file_bytes))
        total_pages = len(reader.pages)
        if total_pages == 0:
            return False, "", "Le document PDF ne contient aucune page."
        if total_pages > settings.MAX_PDF_PAGES:
            raise DocumentValidationError(
                f"Le PDF contient {total_pages} pages, ce qui dépasse la limite de traitement ({settings.MAX_PDF_PAGES} pages).",
                status_code=413,
            )

        pages_text = []
        acc_chars = 0
        for page in reader.pages:
            page_content = page.extract_text() or ""
            if page_content:
                pages_text.append(page_content)
                acc_chars += len(page_content)
                if acc_chars >= settings.MAX_EXTRACTED_CHARS:
                    break

        full_text = "\n\n".join(pages_text)
        cleaned = clean_extracted_text(full_text)
        if not cleaned:
            return False, "", "Le PDF ne contient aucun texte sélectionnable (document scanné ou image uniquement)."
        return True, cleaned, f"Extraction réussie sur {total_pages} page(s)."
    except DocumentValidationError:
        raise
    except Exception as e:
        logger.error("PDF parsing error: %s", type(e).__name__)
        return False, "", f"Impossible de lire le document PDF ({type(e).__name__})."


def parse_docx(file_bytes: bytes) -> Tuple[bool, str, str]:
    """Extrait le texte d'un document DOCX via python-docx."""
    _validate_docx_bytes(file_bytes)
    try:
        import docx

        doc = docx.Document(io.BytesIO(file_bytes))
        paragraphs = []
        acc_chars = 0
        for p in doc.paragraphs:
            txt = p.text.strip()
            if txt:
                paragraphs.append(txt)
                acc_chars += len(txt)
                if acc_chars >= settings.MAX_EXTRACTED_CHARS:
                    break

        if acc_chars < settings.MAX_EXTRACTED_CHARS:
            for table in doc.tables:
                for row in table.rows:
                    row_cells = [c.text.strip() for c in row.cells if c.text.strip()]
                    if row_cells:
                        line = " | ".join(row_cells)
                        paragraphs.append(line)
                        acc_chars += len(line)
                        if acc_chars >= settings.MAX_EXTRACTED_CHARS:
                            break
                if acc_chars >= settings.MAX_EXTRACTED_CHARS:
                    break

        full_text = "\n".join(paragraphs)
        cleaned = clean_extracted_text(full_text)
        if not cleaned:
            return False, "", "Le document DOCX ne contient aucun texte exploitable."
        return True, cleaned, "Extraction du document DOCX réussie."
    except DocumentValidationError:
        raise
    except Exception as e:
        logger.error("DOCX parsing error: %s", type(e).__name__)
        return False, "", f"Impossible de lire le document DOCX ({type(e).__name__})."


def validate_and_extract_document(file_bytes: bytes, filename: str) -> Tuple[bool, str, str]:
    """
    Valide strictement la taille, l'extension et le contenu réel du document avant extraction.
    Lève DocumentValidationError pour les erreurs HTTP 400/413/415/422.
    """
    if not file_bytes:
        raise DocumentValidationError("Le fichier envoyé est vide.", status_code=400)

    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(file_bytes) > max_bytes:
        raise DocumentValidationError(
            f"Le fichier dépasse la taille maximale autorisée de {settings.MAX_UPLOAD_SIZE_MB} Mo.",
            status_code=413,
        )

    ext = _get_extension(filename)
    if ext == ".doc":
        raise DocumentValidationError(
            "Le format binaire hérité '.doc' n'est pas pris en charge pour des raisons de sécurité. Veuillez convertir en '.docx' ou '.pdf'.",
            status_code=415,
        )
    if ext not in ALLOWED_EXTENSIONS:
        raise DocumentValidationError(
            f"Extension non prise en charge pour '{filename}'. Formats autorisés : PDF, DOCX, TXT.",
            status_code=415,
        )

    if ext == ".pdf":
        return parse_pdf(file_bytes)
    if ext == ".docx":
        return parse_docx(file_bytes)

    raw_text = _validate_txt_bytes(file_bytes)
    cleaned = clean_extracted_text(raw_text)
    if not cleaned:
        return False, "", "Le fichier texte est vide."
    return True, cleaned, "Lecture du fichier texte réussie."


def extract_document_text(file_bytes: bytes, filename: str) -> Tuple[bool, str, str]:
    """Interface compatible retournant (success, text, message) sans lever d'exception."""
    try:
        return validate_and_extract_document(file_bytes, filename)
    except DocumentValidationError as e:
        return False, "", e.message
