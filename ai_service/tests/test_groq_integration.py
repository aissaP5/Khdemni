import os
import unittest

from app.config import settings
from app.services.groq_client import groq_client

RUN_LIVE = os.getenv("RUN_LIVE_GROQ_TESTS", "").lower() in ("1", "true", "yes")


@unittest.skipUnless(
    RUN_LIVE and bool(settings.GROQ_API_KEY),
    "Test d'intégration Groq réel désactivé par défaut (définir RUN_LIVE_GROQ_TESTS=true et GROQ_API_KEY).",
)
class TestLiveGroqIntegration(unittest.TestCase):
    def test_live_cross_lingual_similarity(self):
        sim = groq_client.evaluate_semantic_similarity(
            "Ingénieur backend Python spécialisé en APIs REST FastAPI et PostgreSQL.",
            "Backend Python software engineer specialized in RESTful APIs with FastAPI and PostgreSQL.",
        )
        self.assertIsNotNone(sim)
        self.assertGreaterEqual(sim, 0.7)
        self.assertLessEqual(sim, 1.0)
