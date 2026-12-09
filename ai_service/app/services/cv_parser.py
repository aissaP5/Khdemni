import io
import re
import logging
from typing import Tuple

logger = logging.getLogger("khdemni.ai.cv_parser")

def clean_extracted_text(raw_text: str) -> str:
    """Conservatively cleans extracted text without mutating semantic content."""
    if not raw_text:
        return ""
    # Normalize unicode spaces and control characters (except line feeds and tabs)
    text = re.sub(r'[\r\f\v]', '\n', raw_text)
    # Remove null bytes or non-printable characters
    text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', text)
    # Collapse multiple consecutive empty lines to maximum two
    text = re.sub(r'\n{3,}', '\n\n', text)
    # Clean trailing spaces per line
    lines = [re.sub(r'[ \t]+', ' ', line).strip() for line in text.split('\n')]
    return '\n'.join(lines).strip()

def parse_pdf(file_bytes: bytes) -> Tuple[bool, str, str]:
    """Extracts text from PDF bytes using pypdf."""
    try:
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(file_bytes))
        pages_text = []
        for i, page in enumerate(reader.pages):
            page_content = page.extract_text()
            if page_content:
                pages_text.append(page_content)
        
        full_text = "\n\n".join(pages_text)
        cleaned = clean_extracted_text(full_text)
        if not cleaned:
            return False, "", "PDF contains no selectable text (scanned or image-only)."
        return True, cleaned, f"Extracted {len(reader.pages)} pages successfully."
    except Exception as e:
        logger.error(f"PDF parsing error: {e}")
        return False, "", f"Failed to parse PDF document: {str(e)}"

def parse_docx(file_bytes: bytes) -> Tuple[bool, str, str]:
    """Extracts text from DOCX bytes using python-docx."""
    try:
        import docx
        doc = docx.Document(io.BytesIO(file_bytes))
        paragraphs = []
        for p in doc.paragraphs:
            if p.text.strip():
                paragraphs.append(p.text.strip())
        
        # Also extract table text
        for table in doc.tables:
            for row in table.rows:
                row_cells = [c.text.strip() for c in row.cells if c.text.strip()]
                if row_cells:
                    paragraphs.append(" | ".join(row_cells))

        full_text = "\n".join(paragraphs)
        cleaned = clean_extracted_text(full_text)
        if not cleaned:
            return False, "", "DOCX document appears to be empty."
        return True, cleaned, "Extracted DOCX text successfully."
    except Exception as e:
        logger.error(f"DOCX parsing error: {e}")
        return False, "", f"Failed to parse DOCX document: {str(e)}"

def extract_document_text(file_bytes: bytes, filename: str) -> Tuple[bool, str, str]:
    """Main router for parsing document files."""
    fn_lower = filename.lower()
    if fn_lower.endswith(".pdf"):
        return parse_pdf(file_bytes)
    elif fn_lower.endswith(".docx") or fn_lower.endswith(".doc"):
        return parse_docx(file_bytes)
    elif fn_lower.endswith(".txt"):
        try:
            text = file_bytes.decode("utf-8", errors="replace")
            return True, clean_extracted_text(text), "Read plain text successfully."
        except Exception as e:
            return False, "", str(e)
    else:
        return False, "", f"Unsupported file format for '{filename}'. Supported: PDF, DOCX, TXT."
