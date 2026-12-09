# -*- coding: utf-8 -*-
import json
import logging
import urllib.request
import urllib.error
from odoo import models, api

_logger = logging.getLogger(__name__)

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

    def extract_cv(self, file_name, file_base64):
        """Extracts text from PDF/DOCX via base64 JSON payload."""
        success, data, msg = self._post("/api/v1/extract-cv", {
            "file_name": file_name,
            "file_base64": file_base64
        }, timeout=25)
        if success and data:
            return data
        return {
            "success": False,
            "raw_text": "",
            "word_count": 0,
            "char_count": 0,
            "file_type": "UNKNOWN",
            "message": f"Service IA non joignable ({msg})."
        }

    def extract_skills(self, text, known_taxonomy=None):
        """Extracts skills matching taxonomy."""
        payload = {"text": text, "known_skills": known_taxonomy or []}
        success, data, msg = self._post("/api/v1/extract-skills", payload, timeout=15)
        if success and data:
            return data
        return {"detected_skills": [], "total_found": 0}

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
