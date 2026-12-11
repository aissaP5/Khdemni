# -*- coding: utf-8 -*-
import base64
import io
import json
import logging
import os
import re
import urllib.error
import urllib.request
from odoo import api, models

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
        url = self.env['ir.config_parameter'].sudo().get_param(
            'khdemni.ai_service_url',
            os.environ.get('AI_INTERNAL_URL', 'http://ai_service:8000'),
        )
        return (url or 'http://ai_service:8000').rstrip('/')

    def _get_internal_api_key(self):
        env_key = os.environ.get('AI_INTERNAL_API_KEY', '').strip()
        if env_key:
            return env_key
        return (self.env['ir.config_parameter'].sudo().get_param('khdemni.ai_internal_api_key', '') or '').strip()

    def _build_headers(self):
        headers = {'Content-Type': 'application/json', 'Accept': 'application/json'}
        api_key = self._get_internal_api_key()
        if api_key:
            headers['X-API-Key'] = api_key
        return headers

    def _post(self, endpoint, payload, timeout=15):
        base_url = self._get_base_url()
        url = f"{base_url}{endpoint}"
        data = json.dumps(payload).encode('utf-8')
        req = urllib.request.Request(
            url,
            data=data,
            headers=self._build_headers(),
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as response:
                res_body = response.read().decode('utf-8')
                return True, json.loads(res_body), "OK"
        except urllib.error.HTTPError as e:
            detail = f"HTTP {e.code}"
            try:
                err_body = e.read().decode('utf-8')
                err_json = json.loads(err_body)
                if isinstance(err_json, dict) and err_json.get('detail'):
                    detail = f"HTTP {e.code}: {err_json['detail']}"
            except Exception:
                pass
            _logger.warning("KHDEMNI AI Client HTTP error on %s: %s", endpoint, detail)
            return False, None, detail
        except urllib.error.URLError as e:
            _logger.warning("KHDEMNI AI Client connection error on %s: %s", endpoint, e.reason)
            return False, None, str(e.reason)
        except Exception as e:
            _logger.error("KHDEMNI AI Client unexpected error on %s: %s", endpoint, type(e).__name__)
            return False, None, type(e).__name__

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
        """Extrait le texte d'un PDF localement si une bibliothèque PDF est disponible."""
        for mod_name in ('pypdf', 'PyPDF2'):
            try:
                mod = __import__(mod_name)
                reader = mod.PdfReader(io.BytesIO(raw_bytes))
                return "\n".join((page.extract_text() or "") for page in reader.pages).strip()
            except ImportError:
                continue
            except Exception as e:
                _logger.warning("Local %s extraction failed: %s", mod_name, type(e).__name__)
        return ""

    def _extract_cv_local(self, file_name, file_base64):
        """Repli local pour l'extraction de CV lorsque le microservice IA est indisponible."""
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

        lower_name = (file_name or "").strip().lower()
        text = ""
        file_type = "UNKNOWN"

        if lower_name.endswith(".pdf"):
            if not raw_bytes[:16].lstrip().startswith(b"%PDF-"):
                return {
                    "success": False,
                    "raw_text": "",
                    "word_count": 0,
                    "char_count": 0,
                    "file_type": "PDF",
                    "message": "Contenu PDF invalide (%PDF- manquant).",
                }
            file_type = "PDF"
            text = self._extract_pdf_text_local(raw_bytes)
        elif lower_name.endswith(".txt"):
            if b"\x00" in raw_bytes:
                return {
                    "success": False,
                    "raw_text": "",
                    "word_count": 0,
                    "char_count": 0,
                    "file_type": "TXT",
                    "message": "Contenu binaire invalide pour un fichier TXT.",
                }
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
                "message": "Extraction locale réussie (microservice IA indisponible).",
                "extracted_profile": {},
                "external_ai_used": False,
            }
        return {
            "success": False,
            "raw_text": "",
            "word_count": 0,
            "char_count": 0,
            "file_type": file_type,
            "message": "Aucune bibliothèque locale disponible pour ce format ou document vide.",
            "external_ai_used": False,
        }

    def extract_cv(self, file_name, file_base64):
        """Extrait le texte d'un CV via FastAPI (PDF/DOCX/TXT) ou repli local."""
        success, data, msg = self._post("/api/v1/extract-cv", {
            "file_name": file_name,
            "file_base64": file_base64
        }, timeout=25)
        if success and data and data.get("success") and data.get("raw_text"):
            return data

        # Ne pas contourner un rejet HTTP explicite de format/taille (400/413/415/422) par un repli
        if not success and any(msg.startswith(f"HTTP {code}") for code in (400, 413, 415, 422)):
            return {
                "success": False,
                "raw_text": "",
                "word_count": 0,
                "char_count": 0,
                "file_type": "UNKNOWN",
                "message": msg,
                "external_ai_used": False,
            }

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
            "message": f"Service IA non joignable ({msg}) et fallback local impossible.",
            "external_ai_used": False,
        }

    def _extract_justification_excerpt(self, text, start, end, max_len=200):
        line_start = text.rfind("\n", 0, start) + 1
        line_end = text.find("\n", end)
        if line_end == -1:
            line_end = len(text)
        line = text[line_start:line_end].strip()
        if len(line) <= max_len:
            return line
        return line[:max_len].strip()

    def _extract_skills_local(self, text, known_taxonomy=None):
        """Repli local déterministe par expressions régulières avec passage justificatif."""
        if not text:
            return {"detected_skills": [], "total_found": 0, "analysis_mode": "local_regex", "external_ai_used": False}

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
        pad = "  "
        normalized_text = f"{pad}{text}{pad}"

        for entry in taxonomy:
            canonical_name = entry.get("name")
            if not canonical_name:
                continue
            category = entry.get("category") or "technical"
            patterns = [canonical_name] + (entry.get("synonyms") or [])

            for pattern in patterns:
                if not pattern or not pattern.strip():
                    continue
                escaped = re.escape(pattern.strip())
                regex = rf'(?<![a-zA-Z0-9_]){escaped}(?![a-zA-Z0-9_])'
                match = re.search(regex, normalized_text, re.IGNORECASE)
                if match:
                    confidence = 1.0 if pattern.lower() == canonical_name.lower() else 0.90
                    orig_start = max(0, match.start() - len(pad))
                    orig_end = max(orig_start, match.end() - len(pad))
                    excerpt = self._extract_justification_excerpt(text, orig_start, orig_end)
                    if canonical_name not in detected or confidence > detected[canonical_name]["confidence"]:
                        detected[canonical_name] = {
                            "skill_name": canonical_name,
                            "category": category,
                            "confidence": confidence,
                            "matched_text": match.group(0),
                            "justification_excerpt": excerpt,
                            "detection_source": "local_regex",
                        }
                    break

        items = sorted(detected.values(), key=lambda x: (x["category"], x["skill_name"]))
        return {
            "detected_skills": items,
            "total_found": len(items),
            "analysis_mode": "local_regex",
            "external_ai_used": False,
        }

    def extract_skills(self, text, known_taxonomy=None):
        """Extrait les compétences correspondantes au référentiel, avec repli regex local."""
        payload = {"text": text, "known_skills": known_taxonomy or []}
        success, data, msg = self._post("/api/v1/extract-skills", payload, timeout=25)
        if success and data and isinstance(data.get("detected_skills"), list):
            return data
        return self._extract_skills_local(text, known_taxonomy)

    def compute_similarity_detailed(self, text_a, text_b):
        """Calcule la similarité et retourne (similarity, pct, analysis_mode, external_ai_used)."""
        success, data, msg = self._post("/api/v1/semantic-similarity", {
            "text_a": text_a,
            "text_b": text_b
        }, timeout=20)
        if success and data:
            return (
                float(data.get("similarity", 0.0)),
                float(data.get("normalized_percentage", 0.0)),
                data.get("analysis_mode", "lexical_fallback"),
                bool(data.get("external_ai_used", False)),
            )
        return 0.0, 0.0, "unavailable", False

    def compute_similarity(self, text_a, text_b):
        """Calcule la similarité sémantique (rétrocompatible)."""
        sim, pct, _, _ = self.compute_similarity_detailed(text_a, text_b)
        return sim, pct

    def explain_match(self, payload):
        """Calcul complet et explicable du matching via le microservice FastAPI."""
        success, data, msg = self._post("/api/v1/match/explain", payload, timeout=25)
        if success and data:
            return True, data, "OK"
        return False, None, msg
