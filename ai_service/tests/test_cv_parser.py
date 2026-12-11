import importlib.util
import io
import unittest
import zipfile

from app.config import settings
from app.schemas import SkillTaxonomyItem
from app.services.cv_parser import (
    DocumentValidationError,
    clean_extracted_text,
    extract_document_text,
    validate_and_extract_document,
)
from app.services.groq_client import redact_pii
from app.services.skill_extractor import extract_skills_from_text

HAS_PYPDF = importlib.util.find_spec("pypdf") is not None
HAS_DOCX = importlib.util.find_spec("docx") is not None


class TestCVParserAndSkills(unittest.TestCase):

    def test_01_clean_extracted_text(self):
        dirty = "Profil Test\r\n\r\n\r\nDéveloppeur Python   \x00\x08   \n\nCompétences: Docker, Git"
        cleaned = clean_extracted_text(dirty)
        self.assertNotIn("\x00", cleaned)
        self.assertIn("Développeur Python", cleaned)
        self.assertIn("Compétences: Docker, Git", cleaned)

    def test_02_extract_txt_document(self):
        raw_bytes = "Ingénieur DevOps avec compétences approfondies en Docker, Kubernetes et Linux.".encode("utf-8")
        success, text, msg = extract_document_text(raw_bytes, "cv_engineer.txt")
        self.assertTrue(success)
        self.assertIn("DevOps", text)
        self.assertIn("Docker", text)

    def test_03_unsupported_and_spoofed_formats(self):
        _, _, msg_jpg = extract_document_text(b"random image content", "photo.jpg")
        self.assertIn("Extension non prise en charge", msg_jpg)

        with self.assertRaises(DocumentValidationError) as ctx_doc:
            validate_and_extract_document(b"fake doc", "old_cv.doc")
        self.assertEqual(ctx_doc.exception.status_code, 415)

        with self.assertRaises(DocumentValidationError) as ctx_pdf:
            validate_and_extract_document(b"Not a PDF header", "spoof.pdf")
        self.assertEqual(ctx_pdf.exception.status_code, 415)

        with self.assertRaises(DocumentValidationError) as ctx_txt:
            validate_and_extract_document(b"hello\x00world", "binary_disguised.txt")
        self.assertEqual(ctx_txt.exception.status_code, 415)

    def test_04_docx_zip_bomb_rejected(self):
        buf = io.BytesIO()
        big_xml = "<w:document>" + ("A" * (1024 * 1024 * 2)) + "</w:document>"
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("[Content_Types].xml", "<Types/>")
            zf.writestr("word/document.xml", big_xml)
        orig_limit = settings.MAX_DOCX_UNCOMPRESSED_MB
        try:
            settings.MAX_DOCX_UNCOMPRESSED_MB = 1
            with self.assertRaises(DocumentValidationError) as ctx:
                validate_and_extract_document(buf.getvalue(), "huge.docx")
            self.assertEqual(ctx.exception.status_code, 413)
        finally:
            settings.MAX_DOCX_UNCOMPRESSED_MB = orig_limit

    @unittest.skipUnless(HAS_PYPDF, "pypdf n'est pas installé hors conteneur Docker")
    def test_05_real_pdf_extraction(self):
        minimal_pdf = (
            b"%PDF-1.4\n"
            b"1 0 obj<< /Type /Catalog /Pages 2 0 R >>endobj\n"
            b"2 0 obj<< /Type /Pages /Kids [3 0 R] /Count 1 >>endobj\n"
            b"3 0 obj<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>endobj\n"
            b"4 0 obj<< /Length 55 >>stream\n"
            b"BT /F1 12 Tf 72 720 Td (Python FastAPI Docker) Tj ET\n"
            b"endstream\nendobj\n"
            b"5 0 obj<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>endobj\n"
            b"xref\n0 6\n0000000000 65535 f \n0000000009 00000 n \n0000000058 00000 n \n"
            b"0000000115 00000 n \n0000000241 00000 n \n0000000345 00000 n \n"
            b"trailer<< /Size 6 /Root 1 0 R >>\nstartxref\n415\n%%EOF"
        )
        ok, text, _ = validate_and_extract_document(minimal_pdf, "cv.pdf")
        self.assertTrue(ok)
        self.assertIn("Python", text)

    @unittest.skipUnless(HAS_DOCX, "python-docx n'est pas installé hors conteneur Docker")
    def test_06_real_docx_extraction(self):
        import docx

        doc = docx.Document()
        doc.add_paragraph("Ingénieur Backend maîtrisant Python, PostgreSQL et Docker.")
        buf = io.BytesIO()
        doc.save(buf)
        ok, text, _ = validate_and_extract_document(buf.getvalue(), "cv.docx")
        self.assertTrue(ok)
        self.assertIn("PostgreSQL", text)

    def test_07_skill_extraction_exact_synonyms_and_excerpt(self):
        cv_content = (
            "Profil Professionnel:\n"
            "Développeur backend expérimenté en langage Python et bases de données Postgres.\n"
            "Conception de microservices avec FastAPI et conteneurisation sous Docker.\n"
            "Utilisation quotidienne de Git et environnement Linux.\n"
            "Bonne maîtrise de l'Anglais technique et aisance en communication d'équipe."
        )
        extracted = extract_skills_from_text(cv_content)
        by_name = {s.skill_name: s for s in extracted}

        for expected in ("Python", "PostgreSQL", "FastAPI", "Docker", "Git", "Linux", "English"):
            self.assertIn(expected, by_name)
            self.assertTrue(by_name[expected].justification_excerpt)

        self.assertIn("Postgres", by_name["PostgreSQL"].justification_excerpt)
        self.assertNotIn("Java", by_name)
        self.assertNotIn("React", by_name)
        self.assertNotIn("Kubernetes", by_name)

    def test_08_skill_extraction_with_custom_taxonomy(self):
        custom_taxonomy = [
            SkillTaxonomyItem(name="Rust", category="technical", synonyms=["cargo", "rustlang"]),
            SkillTaxonomyItem(name="Redis", category="technical", synonyms=["redis-cache"]),
        ]
        text = "Solid experience with Rustlang systems programming and in-memory Redis storage."
        extracted = extract_skills_from_text(text, known_skills=custom_taxonomy)
        extracted_names = [s.skill_name for s in extracted]
        self.assertIn("Rust", extracted_names)
        self.assertIn("Redis", extracted_names)
        self.assertNotIn("Python", extracted_names)

    def test_09_pii_redaction_before_groq(self):
        raw = "Contact: jean.dupont@example.com | Tél: +213 555 12 34 56 | https://linkedin.com/in/test"
        redacted = redact_pii(raw)
        self.assertNotIn("jean.dupont@example.com", redacted)
        self.assertNotIn("linkedin.com", redacted)
        self.assertIn("[EMAIL_MASQUE]", redacted)
        self.assertIn("[URL_MASQUEE]", redacted)

    def test_10_groq_rejects_fabricated_evidence(self):
        from unittest.mock import patch
        from app.services.groq_client import groq_client
        from app.services.skill_extractor import extract_skills_hybrid_detailed

        fake_resp = {
            "detected_skills": [
                {
                    "skill_name": "Python",
                    "category": "technical",
                    "confidence": 0.95,
                    "matched_text": "Python",
                    "justification_excerpt": "Développeur Python confirmé",
                },
                {
                    "skill_name": "Docker",
                    "category": "technical",
                    "confidence": 0.92,
                    "matched_text": "Docker",
                    "justification_excerpt": "5 ans sur Docker et Kubernetes",
                },
            ]
        }
        with patch.object(settings, "GROQ_CV_EXTRACTION_ENABLED", True), \
            patch.object(groq_client, "is_configured", return_value=True), \
            patch.object(groq_client, "_chat_json", return_value=fake_resp):
            items, mode, ext_used = extract_skills_hybrid_detailed(
                "Développeur Python confirmé avec 3 ans d'expérience."
        )
        names = [i.skill_name for i in items]
        self.assertIn("Python", names)
        self.assertNotIn("Docker", names)
        self.assertTrue(ext_used)
        self.assertEqual(mode, "hybrid_taxonomy_and_groq")

    def test_11_groq_error_still_marks_external_ai_attempted(self):
        from unittest.mock import patch
        from app.services.groq_client import groq_client
        from app.services.skill_extractor import extract_skills_hybrid_detailed

        with patch.object(settings, "GROQ_CV_EXTRACTION_ENABLED", True), \
            patch.object(groq_client, "is_configured", return_value=True), \
            patch.object(groq_client, "_chat_json", return_value=None):
                
            items, mode, ext_used = extract_skills_hybrid_detailed(
                "Développeur Python."
    )
        self.assertTrue(any(i.skill_name == "Python" for i in items))
        self.assertEqual(mode, "taxonomy_fallback_after_groq_error")
        self.assertTrue(ext_used)
