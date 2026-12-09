# -*- coding: utf-8 -*-
import base64
import io
import json
import logging
import re
import urllib.request
import urllib.error
from odoo import models, api

_logger = logging.getLogger(__name__)

_DEFAULT_LOCAL_TAXONOMY = [
    {"name": "Python", "category": "technical", "synonyms": ["python3", "python 3", "py"]},
    {"name": "Java", "category": "technical", "synonyms": ["java 17", "java 11", "java 8", "jee", "j2ee"]},
    {"name": "JavaScript", "category": "technical", "synonyms": ["js", "es6", "vanilla js"]},
    {"name": "TypeScript", "category": "technical", "synonyms": ["ts"]},
    {"name": "React", "category": "technical", "synonyms": ["react.js", "reactjs", "react native"]},
    {"name": "Node.js", "category": "technical", "synonyms": ["nodejs", "node js"]},
    {"name": "HTML", "category": "technical", "synonyms": ["html5"]},
    {"name": "CSS", "category": "technical", "synonyms": ["css3", "scss", "sass"]},
    {"name": "SQL", "category": "technical", "synonyms": ["structured query language"]},
    {"name": "PostgreSQL", "category": "technical", "synonyms": ["postgres", "pgsql", "psql", "pgvector"]},
    {"name": "Oracle", "category": "technical", "synonyms": ["oracle db", "pl/sql"]},
    {"name": "Docker", "category": "technical", "synonyms": ["docker compose", "containerization"]},
    {"name": "Git", "category": "technical", "synonyms": ["github", "gitlab"]},
    {"name": "Machine Learning", "category": "technical", "synonyms": ["ml", "scikit-learn", "xgboost", "random forest"]},
    {"name": "LLM", "category": "technical", "synonyms": ["rag", "langchain", "langgraph"]},
    {"name": "Power BI", "category": "technical", "synonyms": ["powerbi"]},
    {"name": "UML", "category": "technical", "synonyms": []},
    {"name": "gRPC", "category": "technical", "synonyms": []},
    {"name": "Odoo", "category": "technical", "synonyms": ["odoo erp", "openerp"]},
    {"name": "French", "category": "language", "synonyms": ["français", "francais", "french"]},
    {"name": "English", "category": "language", "synonyms": ["anglais", "english"]},
    {"name": "Arabic", "category": "language", "synonyms": ["arabe", "arabic"]},
]

class KhdemniAIClient(models.AbstractModel):
    _name = 'khdemni.ai.client'
    _description = 'Client HTTP Microservice IA KHDEMNI'

    @api.model
    def get_client(self):
        return self

    def _get_base_url(self):
        url = self.env['ir.config_parameter'].sudo().get_param('khdemni.ai_service_url', 'http://ai_service:8000')
        return url.rstrip('/')

    def _post(self, endpoint, payload, timeout=12):
        base_url = self._get_base_url()
        url = f"{base_url}{endpoint}"
        data = json.dumps(payload).encode('utf-8')
        req = urllib.request.Request(
            url,
            data=data,
            headers={'Content-Type': 'application/json', 'Accept': 'application/json'}
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as response:
                res_body = response.read().decode('utf-8')
                return True, json.loads(res_body), "OK"
        except urllib.error.URLError as e:
            _logger.warning(f"KHDEMNI AI Client connection error to {url}: {e}")
            return False, None, str(e)
        except Exception as e:
            _logger.error(f"KHDEMNI AI Client unexpected error on {url}: {e}")
            return False, None, str(e)

    def is_alive(self):
        base_url = self._get_base_url()
        url = f"{base_url}/health"
        req = urllib.request.Request(url, headers={'Accept': 'application/json'})
        try:
            with urllib.request.urlopen(req, timeout=3) as resp:
                return resp.status == 200
        except Exception:
            return False

    def _extract_pdf_text_local(self, raw_bytes):
        """Extract text from PDF bytes using available Python PDF libraries."""
        try:
            import pypdf
            reader = pypdf.PdfReader(io.BytesIO(raw_bytes))
            return "\n".join((page.extract_text() or "") for page in reader.pages).strip()
        except ImportError:
            pass
        except Exception as e:
            _logger.warning("Local pypdf extraction failed: %s", e)

        try:
            import PyPDF2
            reader = PyPDF2.PdfReader(io.BytesIO(raw_bytes))
            return "\n".join((page.extract_text() or "") for page in reader.pages).strip()
        except ImportError:
            pass
        except Exception as e:
            _logger.warning("Local PyPDF2 extraction failed: %s", e)

        try:
            import fitz
            doc = fitz.open(stream=raw_bytes, filetype="pdf")
            return "\n".join(page.get_text() for page in doc).strip()
        except ImportError:
            pass
        except Exception as e:
            _logger.warning("Local PyMuPDF extraction failed: %s", e)

        try:
            from pdfminer.high_level import extract_text
            return (extract_text(io.BytesIO(raw_bytes)) or "").strip()
        except ImportError:
            pass
        except Exception as e:
            _logger.warning("Local pdfminer extraction failed: %s", e)

        return ""

    def _extract_cv_local(self, file_name, file_base64):
        """Local fallback for CV text extraction when AI service is unavailable."""
        try:
            raw_bytes = base64.b64decode(file_base64)
        except Exception as e:
            return {
                "success": False,
                "raw_text": "",
                "word_count": 0,
                "char_count": 0,
                "file_type": "UNKNOWN",
                "message": f"Décodage base64 impossible ({e}).",
            }

        lower_name = (file_name or "").lower()
        text = ""
        file_type = "UNKNOWN"

        if lower_name.endswith(".pdf") or raw_bytes.startswith(b"%PDF"):
            file_type = "PDF"
            text = self._extract_pdf_text_local(raw_bytes)
        elif lower_name.endswith(".txt"):
            file_type = "TXT"
            text = raw_bytes.decode("utf-8", errors="ignore").strip()

        if text:
            words = len(text.split())
            return {
                "success": True,
                "raw_text": text,
                "word_count": words,
                "char_count": len(text),
                "file_type": file_type,
                "message": "Extraction locale réussie.",
                "extracted_profile": {},
            }
        return {
            "success": False,
            "raw_text": "",
            "word_count": 0,
            "char_count": 0,
            "file_type": file_type,
            "message": "Aucune bibliothèque PDF locale disponible ou texte vide.",
        }

    def extract_cv(self, file_name, file_base64):
        """Extracts text from PDF/DOCX via base64 JSON payload, with local PDF fallback."""
        success, data, msg = self._post("/api/v1/extract-cv", {
            "file_name": file_name,
            "file_base64": file_base64
        }, timeout=25)
        if success and data and data.get("success") and data.get("raw_text"):
            return data

        local_res = self._extract_cv_local(file_name, file_base64)
        if local_res.get("success"):
            return local_res

        if success and data:
            return data
        return {
            "success": False,
            "raw_text": "",
            "word_count": 0,
            "char_count": 0,
            "file_type": "UNKNOWN",
            "message": f"Service IA non joignable ({msg}) et fallback local impossible."
        }

    def _extract_skills_local(self, text, known_taxonomy=None):
        """Local regex fallback for skill extraction."""
        if not text:
            return {"detected_skills": [], "total_found": 0}

        taxonomy = list(known_taxonomy or [])
        existing_names = {
            (entry.get("name") or "").strip().lower()
            for entry in taxonomy
            if entry.get("name")
        }
        for default_entry in _DEFAULT_LOCAL_TAXONOMY:
            if default_entry["name"].lower() not in existing_names:
                taxonomy.append(default_entry)
                existing_names.add(default_entry["name"].lower())

        detected = {}
        # Split CamelCase/concatenated PDF tokens (e.g. "LogicielPython" -> "Logiciel Python")
        split_text = re.sub(r'([a-zà-ÿ])([A-Z])', r'\1 \2', text)
        normalized_text = f"  {text}  \n  {split_text}  "

        for entry in taxonomy:
            canonical_name = entry.get("name")
            if not canonical_name:
                continue
            category = entry.get("category") or "technical"
            patterns = [canonical_name] + (entry.get("synonyms") or [])

            for pattern in patterns:
                if not pattern:
                    continue
                escaped = re.escape(pattern)
                regex = rf'(?<![a-zA-Z0-9_]){escaped}(?![a-zA-Z0-9_])'
                match = re.search(regex, normalized_text, re.IGNORECASE)
                if match:
                    confidence = 1.0 if pattern.lower() == canonical_name.lower() else 0.90
                    if canonical_name not in detected or confidence > detected[canonical_name]["confidence"]:
                        detected[canonical_name] = {
                            "skill_name": canonical_name,
                            "category": category,
                            "confidence": confidence,
                            "matched_text": match.group(0),
                        }
                    break

        items = sorted(detected.values(), key=lambda x: (x["category"], x["skill_name"]))
        return {"detected_skills": items, "total_found": len(items)}

    def extract_skills(self, text, known_taxonomy=None):
        """Extracts skills matching taxonomy, with local regex fallback."""
        payload = {"text": text, "known_skills": known_taxonomy or []}
        success, data, msg = self._post("/api/v1/extract-skills", payload, timeout=25)
        if success and data and data.get("detected_skills"):
            return data
        return self._extract_skills_local(text, known_taxonomy)

    def compute_similarity(self, text_a, text_b):
        """Calculates semantic similarity."""
        success, data, msg = self._post("/api/v1/semantic-similarity", {
            "text_a": text_a,
            "text_b": text_b
        })
        if success and data:
            return data.get("similarity", 0.0), data.get("normalized_percentage", 0.0)
        return 0.0, 0.0

    def explain_match(self, payload):
        """Full explainable match calculation."""
        success, data, msg = self._post("/api/v1/match/explain", payload, timeout=20)
        if success and data:
            return True, data, "OK"
        return False, None, msg
