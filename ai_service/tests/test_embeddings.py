import math
import unittest
import numpy as np

from app.config import settings
from app.services.embeddings import compute_cosine_similarity, embedding_manager
from app.services.groq_client import validate_unit_score
from app.services.similarity import calculate_text_similarity


class TestLexicalFallbackAndGroqValidation(unittest.TestCase):
    def setUp(self):
        self._orig_groq = settings.GROQ_API_KEY
        settings.GROQ_API_KEY = ""

    def tearDown(self):
        settings.GROQ_API_KEY = self._orig_groq

    def test_01_cosine_similarity_identical(self):
        vec = np.array([1.0, 2.0, 3.0], dtype=np.float32)
        sim = compute_cosine_similarity(vec, vec)
        self.assertLess(abs(sim - 1.0), 1e-4)

    def test_02_cosine_similarity_orthogonal(self):
        vec_a = np.array([1.0, 0.0], dtype=np.float32)
        vec_b = np.array([0.0, 1.0], dtype=np.float32)
        sim = compute_cosine_similarity(vec_a, vec_b)
        self.assertLess(abs(sim - 0.0), 1e-4)

    def test_03_empty_string_handling(self):
        vec = embedding_manager.encode("")
        self.assertIsInstance(vec, np.ndarray)
        sim, pct = calculate_text_similarity("", "")
        self.assertEqual(sim, 0.0)
        self.assertEqual(pct, 0.0)

    def test_04_deterministic_lexical_vector_reproducibility(self):
        text = "Ingénieur Python FastAPI PostgreSQL Docker"
        v1 = embedding_manager.encode(text)
        v2 = embedding_manager.encode(text)
        self.assertTrue(np.allclose(v1, v2))

    def test_05_lexical_similarity_french(self):
        text_fr_1 = "Développeur Python expérimenté en architecture microservices et bases de données PostgreSQL."
        text_fr_2 = "Ingénieur logiciel backend spécialisé en Python, FastAPI et SQL."
        text_unrelated = "Chef cuisinier expert en pâtisserie et gestion de restaurant gastronomique."

        sim_related, pct_related = calculate_text_similarity(text_fr_1, text_fr_2)
        sim_unrelated, _ = calculate_text_similarity(text_fr_1, text_unrelated)

        self.assertGreater(sim_related, sim_unrelated)
        self.assertGreater(pct_related, 0.0)

    def test_06_lexical_similarity_english(self):
        text_en_1 = "Senior DevOps Engineer skilled in Docker, Kubernetes, CI/CD pipelines, and cloud deployment."
        text_en_2 = "Cloud Infrastructure engineer with Docker containerization and CI/CD delivery experience."
        text_unrelated = "Kindergarten teacher passionate about early childhood education and arts."

        sim_related, _ = calculate_text_similarity(text_en_1, text_en_2)
        sim_unrelated, _ = calculate_text_similarity(text_en_1, text_unrelated)

        self.assertGreater(sim_related, sim_unrelated)

    def test_07_arabic_compatibility(self):
        text_ar_1 = "مطور برمجيات بيثون متمرس في تصميم واجهات برمجة التطبيقات وقواعد البيانات."
        text_ar_2 = "مهندس حاسوب متخصص في بايثون وهندسة الأنظمة الخلفية."
        vec1 = embedding_manager.encode(text_ar_1)
        vec2 = embedding_manager.encode(text_ar_2)
        self.assertGreater(len(vec1), 0)
        self.assertGreater(len(vec2), 0)
        sim = compute_cosine_similarity(vec1, vec2)
        self.assertGreaterEqual(sim, 0.0)

    def test_08_groq_unit_score_validation(self):
        self.assertEqual(validate_unit_score(0.0), 0.0)
        self.assertEqual(validate_unit_score(0.75), 0.75)
        self.assertEqual(validate_unit_score(1.0), 1.0)
        self.assertEqual(validate_unit_score("0.42"), 0.42)

        for invalid in (None, True, False, -0.01, 1.01, 85, "abc", math.nan, math.inf, -math.inf):
            self.assertIsNone(validate_unit_score(invalid), f"Should reject {invalid!r}")
