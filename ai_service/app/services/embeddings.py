import logging
from typing import List, Union
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

logger = logging.getLogger("khdemni.ai.embeddings")


class EmbeddingModelManager:
    """Gestionnaire léger de vectorisation locale (secours TF-IDF/caractères sans PyTorch)."""

    def __init__(self):
        self.is_loaded = True

    def load_model(self):
        self.is_loaded = True
        return True

    def encode(self, texts: Union[str, List[str]]) -> np.ndarray:
        single = isinstance(texts, str)
        text_list = [texts] if single else texts
        sanitized = [t.strip() if t and isinstance(t, str) else "" for t in text_list]

        vectors = np.array([self._fallback_vector(t) for t in sanitized], dtype=np.float32)
        return vectors[0] if single else vectors

    def pair_similarity(self, text_a: str, text_b: str) -> float:
        if not text_a.strip() or not text_b.strip():
            return 0.0
        try:
            vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5))
            mat = vec.fit_transform([text_a.lower(), text_b.lower()]).toarray()
            a, b = mat[0], mat[1]
            na, nb = np.linalg.norm(a), np.linalg.norm(b)
            if na < 1e-6 or nb < 1e-6:
                return 0.0
            return float(max(0.0, min(1.0, np.dot(a, b) / (na * nb))))
        except Exception:
            return 0.0

    def _fallback_vector(self, text: str, dim: int = 384) -> np.ndarray:
        if not text:
            return np.zeros(dim, dtype=np.float32)
        vec = np.zeros(dim, dtype=np.float32)
        tokens = text.lower().split()
        for i, token in enumerate(tokens):
            h = hash(token)
            idx = abs(h) % dim
            sign = 1.0 if h > 0 else -1.0
            vec[idx] += sign * (1.0 / (1.0 + (i * 0.05)))
        norm = np.linalg.norm(vec)
        if norm > 1e-6:
            vec = vec / norm
        return vec


def compute_cosine_similarity(vec_a: np.ndarray, vec_b: np.ndarray) -> float:
    norm_a = np.linalg.norm(vec_a)
    norm_b = np.linalg.norm(vec_b)
    if norm_a < 1e-6 or norm_b < 1e-6:
        return 0.0
    sim = float(np.dot(vec_a, vec_b) / (norm_a * norm_b))
    return max(0.0, min(1.0, sim))


embedding_manager = EmbeddingModelManager()
