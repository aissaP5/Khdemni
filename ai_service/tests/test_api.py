import base64
import os
import unittest
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.services.groq_client import groq_client


class TestKhdemniAIAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._orig_internal_key = settings.AI_INTERNAL_API_KEY
        cls._orig_require_auth = settings.REQUIRE_INTERNAL_AUTH
        cls._orig_groq_key = settings.GROQ_API_KEY
        cls._orig_max_mb = settings.MAX_UPLOAD_SIZE_MB

        settings.AI_INTERNAL_API_KEY = "test-internal-api-key"
        settings.REQUIRE_INTERNAL_AUTH = True
        settings.GROQ_API_KEY = ""
        cls.client = TestClient(app)
        cls.auth_headers = {"X-API-Key": "test-internal-api-key"}

    @classmethod
    def tearDownClass(cls):
        settings.AI_INTERNAL_API_KEY = cls._orig_internal_key
        settings.REQUIRE_INTERNAL_AUTH = cls._orig_require_auth
        settings.GROQ_API_KEY = cls._orig_groq_key
        settings.MAX_UPLOAD_SIZE_MB = cls._orig_max_mb

    def setUp(self):
        settings.AI_INTERNAL_API_KEY = "test-internal-api-key"
        settings.REQUIRE_INTERNAL_AUTH = True
        settings.GROQ_API_KEY = ""
        settings.MAX_UPLOAD_SIZE_MB = 10

    def test_01_health_endpoint_no_auth_and_no_secrets(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "healthy")
        self.assertIn("version", data)
        self.assertIn("provider", data)
        self.assertNotIn("test-internal-api-key", response.text)

    def test_02_protected_endpoints_reject_missing_or_invalid_key(self):
        endpoints = [
            ("/api/v1/extract-skills", {"text": "Python"}),
            ("/api/v1/semantic-similarity", {"text_a": "Python", "text_b": "Java"}),
            ("/api/v1/batch-similarity", {"job_id": 1, "job_profile_text": "Python", "candidates": []}),
        ]
        for path, body in endpoints:
            res_missing = self.client.post(path, json=body)
            self.assertEqual(res_missing.status_code, 401, f"Expected 401 on {path} without key")

            res_wrong = self.client.post(path, json=body, headers={"X-API-Key": "wrong-key"})
            self.assertEqual(res_wrong.status_code, 401, f"Expected 401 on {path} with wrong key")

    def test_03_extract_cv_base64_plain_text(self):
        content = "Ingénieur Logiciel. Compétences: Python, Docker, PostgreSQL."
        b64_content = base64.b64encode(content.encode("utf-8")).decode("utf-8")
        payload = {"file_name": "profil_dev.txt", "file_base64": b64_content}
        response = self.client.post("/api/v1/extract-cv", json=payload, headers=self.auth_headers)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["success"])
        self.assertIn("Python", data["raw_text"])
        self.assertGreater(data["word_count"], 5)
        self.assertFalse(data["external_ai_used"])

    def test_04_extract_cv_oversized_returns_413(self):
        settings.MAX_UPLOAD_SIZE_MB = 1
        oversized = b"A" * (1024 * 1024 + 512)
        b64_content = base64.b64encode(oversized).decode("utf-8")
        payload = {"file_name": "big.txt", "file_base64": b64_content}
        res_json = self.client.post("/api/v1/extract-cv", json=payload, headers=self.auth_headers)
        self.assertEqual(res_json.status_code, 413)

        res_multipart = self.client.post(
            "/api/v1/extract-cv",
            files={"file": ("big.txt", oversized, "text/plain")},
            headers=self.auth_headers,
        )
        self.assertEqual(res_multipart.status_code, 413)

    def test_05_extract_cv_spoofed_extension_and_legacy_doc_rejected(self):
        fake_pdf = base64.b64encode(b"This is not a real PDF binary").decode("utf-8")
        res_fake_pdf = self.client.post(
            "/api/v1/extract-cv",
            json={"file_name": "fake.pdf", "file_base64": fake_pdf},
            headers=self.auth_headers,
        )
        self.assertEqual(res_fake_pdf.status_code, 415)

        res_doc = self.client.post(
            "/api/v1/extract-cv",
            json={"file_name": "legacy.doc", "file_base64": fake_pdf},
            headers=self.auth_headers,
        )
        self.assertEqual(res_doc.status_code, 415)

    def test_06_extract_cv_invalid_base64_returns_400(self):
        res = self.client.post(
            "/api/v1/extract-cv",
            json={"file_name": "cv.txt", "file_base64": "!!!not-valid-base64!!!"},
            headers=self.auth_headers,
        )
        self.assertEqual(res.status_code, 400)

    def test_07_extract_skills_includes_justification_excerpt(self):
        payload = {
            "text": "Développeur Full Stack maîtrisant Python, Vue.js, PostgreSQL et la communication d'équipe."
        }
        response = self.client.post("/api/v1/extract-skills", json=payload, headers=self.auth_headers)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        skills = {s["skill_name"]: s for s in data["detected_skills"]}
        for expected in ("Python", "Vue.js", "PostgreSQL", "Communication"):
            self.assertIn(expected, skills)
            self.assertTrue(skills[expected]["justification_excerpt"])

    def test_08_semantic_similarity_fallback_and_mocked_groq(self):
        payload = {
            "text_a": "Conception de microservices backend performants avec FastAPI.",
            "text_b": "Développement d'APIs et architectures de services distribués.",
        }
        # Fallback mode (Groq unconfigured)
        res_fb = self.client.post("/api/v1/semantic-similarity", json=payload, headers=self.auth_headers)
        self.assertEqual(res_fb.status_code, 200)
        data_fb = res_fb.json()
        self.assertEqual(data_fb["analysis_mode"], "lexical_fallback")
        self.assertFalse(data_fb["external_ai_used"])

        # Mocked Groq mode
        settings.GROQ_API_KEY = "gsk_mocked_for_unit_test_only"
        with patch.object(groq_client, "_chat_json", return_value={"similarity": 0.86}):
            res_groq = self.client.post("/api/v1/semantic-similarity", json=payload, headers=self.auth_headers)
            self.assertEqual(res_groq.status_code, 200)
            data_groq = res_groq.json()
            self.assertEqual(data_groq["analysis_mode"], "groq_llm")
            self.assertTrue(data_groq["external_ai_used"])
            self.assertEqual(data_groq["normalized_percentage"], 86.0)

        # Out-of-range Groq score must be rejected -> fallback
        with patch.object(groq_client, "_chat_json", return_value={"similarity": 1.75}):
            res_bad = self.client.post("/api/v1/semantic-similarity", json=payload, headers=self.auth_headers)
            self.assertEqual(res_bad.status_code, 200)
            self.assertEqual(res_bad.json()["analysis_mode"], "lexical_fallback")

    def test_09_match_explain_complete_and_groq_error_handling(self):
        payload = {
            "job_title": "Développeur Backend Python Senior",
            "job_description": "Conception d'APIs robustes avec FastAPI et PostgreSQL.",
            "required_experience_years": 3.0,
            "skills_requirements": [
                {"name": "Python", "is_required": True, "weight": 2.0, "expected_level": 4, "synonyms": ["py"]},
                {"name": "PostgreSQL", "is_required": True, "weight": 1.5, "expected_level": 3, "synonyms": ["postgres"]},
                {"name": "Docker", "is_required": True, "weight": 1.0, "expected_level": 3, "synonyms": ["containerization"]},
                {"name": "FastAPI", "is_required": False, "weight": 1.0, "expected_level": 3, "synonyms": []},
            ],
            "candidate_id": 101,
            "candidate_reference": "CAND/2026/00101",
            "candidate_summary": "Développeur Python avec 4 ans d'expérience sur architectures microservices et Postgres.",
            "candidate_experience_years": 4.0,
            "candidate_skills": [
                {"name": "Python", "level": 4, "experience_years": 4.0},
                {"name": "PostgreSQL", "level": 3, "experience_years": 3.0},
                {"name": "Git", "level": 4, "experience_years": 4.0},
            ],
            "weights": {"skill_weight": 0.70, "semantic_weight": 0.20, "experience_weight": 0.10},
        }
        # Fallback mode
        res = self.client.post("/api/v1/match/explain", json=payload, headers=self.auth_headers)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["candidate_id"], 101)
        self.assertEqual(data["analysis_mode"], "lexical_fallback")
        self.assertIn("Docker", data["missing_required_skills"])
        self.assertTrue(any("Python" in s for s in data["matching_skills"]))
        self.assertEqual(data["experience_score"], 100.0)
        self.assertTrue(0.0 <= data["overall_score"] <= 100.0)

        # Mocked Groq success
        settings.GROQ_API_KEY = "gsk_mocked_for_unit_test_only"
        mock_groq_resp = {
            "semantic_similarity": 0.82,
            "factual_summary": "Bonne adéquation Python et PostgreSQL ; Docker manquant.",
            "hr_verification_notes": ["Vérifier la maîtrise de Docker en entretien."],
        }
        with patch.object(groq_client, "_chat_json", return_value=mock_groq_resp):
            res_g = self.client.post("/api/v1/match/explain", json=payload, headers=self.auth_headers)
            self.assertEqual(res_g.status_code, 200)
            dg = res_g.json()
            self.assertEqual(dg["analysis_mode"], "groq_llm")
            self.assertTrue(dg["external_ai_used"])
            self.assertEqual(dg["semantic_score"], 82.0)

        # Groq network failure -> deterministic fallback without HTTP 500
        with patch("app.services.groq_client.httpx.Client") as mock_http_cls:
            mock_http_cls.return_value.__enter__.return_value.post.side_effect = httpx.ConnectError("Groq unreachable")
            res_err = self.client.post("/api/v1/match/explain", json=payload, headers=self.auth_headers)
            self.assertEqual(res_err.status_code, 200)
            self.assertEqual(res_err.json()["analysis_mode"], "lexical_fallback")
            self.assertFalse(res_err.json()["external_ai_used"])

    def test_10_invalid_weights_and_ranking_consistency(self):
        base_payload = {
            "job_title": "Ingénieur Python",
            "job_description": "Python PostgreSQL Docker",
            "required_experience_years": 3.0,
            "skills_requirements": [
                {"name": "Python", "is_required": True, "weight": 2.0, "expected_level": 4},
                {"name": "PostgreSQL", "is_required": True, "weight": 1.5, "expected_level": 3},
            ],
            "candidate_id": 1,
            "candidate_reference": "C1",
            "candidate_summary": "Développeur Python et PostgreSQL",
            "candidate_experience_years": 4.0,
            "candidate_skills": [
                {"name": "Python", "level": 5, "experience_years": 4.0},
                {"name": "PostgreSQL", "level": 4, "experience_years": 4.0},
            ],
            "weights": {"skill_weight": -0.2, "semantic_weight": 0.6, "experience_weight": 0.6},
        }
        res_neg = self.client.post("/api/v1/match/explain", json=base_payload, headers=self.auth_headers)
        self.assertEqual(res_neg.status_code, 422)

        base_payload["weights"] = {"skill_weight": 0.0, "semantic_weight": 0.0, "experience_weight": 0.0}
        res_zero = self.client.post("/api/v1/match/explain", json=base_payload, headers=self.auth_headers)
        self.assertEqual(res_zero.status_code, 422)

        # Ranking consistency: strong candidate > weak candidate
        base_payload["weights"] = {"skill_weight": 0.70, "semantic_weight": 0.20, "experience_weight": 0.10}
        strong = self.client.post("/api/v1/match/explain", json=base_payload, headers=self.auth_headers).json()

        weak_payload = dict(base_payload)
        weak_payload["candidate_id"] = 2
        weak_payload["candidate_summary"] = "Débutant informatique"
        weak_payload["candidate_experience_years"] = 0.5
        weak_payload["candidate_skills"] = [{"name": "Python", "level": 2, "experience_years": 0.5}]
        weak = self.client.post("/api/v1/match/explain", json=weak_payload, headers=self.auth_headers).json()

        self.assertGreater(strong["overall_score"], weak["overall_score"])
        self.assertGreater(strong["skill_score"], weak["skill_score"])
