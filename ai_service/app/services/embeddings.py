import hashlib
import logging
from typing import List, Union
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

logger = logging.getLogger("khdemni.ai.lexical_fallback")


class LexicalFallbackManager:
    """
    Moteur lexical déterministe de secours (sans modèle de deep learning local).

    Méthodes utilisées :
    - TF-IDF sur n-grammes de caractères (3 à 5 caractères) pour la similarité par paires.
    - Vectorisation déterministe par hachage BLAKE2b de mots pour les représentations batch.

    Limites connues :
    - Il ne s'agit PAS d'embeddings sémantiques : ce mode ne capture pas les synonymes
      conceptuels ni les équivalences multilingues (ex. Français <-> Anglais <-> Arabe)
      lorsque les formes lexicales diffèrent.
    """

    def __init__(self) -> None:
        self.is_loaded = True

    def load_model(self) -> bool:
        self.is_loaded = True
        return True

    def encode(self, texts: Union[str, List[str]]) -> np.ndarray:
        """Produit une projection lexicale déterministe par hachage de tokens (secours uniquement)."""
        single = isinstance(texts, str)
        text_list = [texts] if single else texts
        sanitized = [t.strip() if t and isinstance(t, str) else "" for t in text_list]

        vectors = np.array([self._lexical_hash_vector(t) for t in sanitized], dtype=np.float32)
        return vectors[0] if single else vectors

    def pair_similarity(self, text_a: str, text_b: str) -> float:
        """Calcule la similarité cosinus lexicale TF-IDF par n-grammes de caractères (secours)."""
        a_clean = (text_a or "").strip()
        b_clean = (text_b or "").strip()
        if not a_clean or not b_clean:
            return 0.0
        if a_clean.lower() == b_clean.lower():
            return 1.0
        try:
            vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5))
            mat = vec.fit_transform([a_clean.lower(), b_clean.lower()]).toarray()
            a, b = mat[0], mat[1]
            na, nb = np.linalg.norm(a), np.linalg.norm(b)
            if na < 1e-6 or nb < 1e-6:
                return 0.0
            return float(max(0.0, min(1.0, np.dot(a, b) / (na * nb))))
        except Exception as e:
            logger.warning("Lexical TF-IDF fallback failed: %s", type(e).__name__)
            return 0.0

    def _lexical_hash_vector(self, text: str, dim: int = 384) -> np.ndarray:
        """Vectorisation lexicale déterministe via BLAKE2b (reproductible d'un processus à l'autre)."""
        if not text:
            return np.zeros(dim, dtype=np.float32)
        vec = np.zeros(dim, dtype=np.float32)
        tokens = text.lower().split()
        for i, token in enumerate(tokens):
            digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
            val = int.from_bytes(digest, byteorder="big", signed=False)
            idx = val % dim
            sign = 1.0 if ((val >> 63) == 0) else -1.0
            vec[idx] += sign * (1.0 / (1.0 + (i * 0.05)))
        norm = np.linalg.norm(vec)
        if norm > 1e-6:
            vec = vec / norm
        return vec


# Alias rétrocompatibles pour les imports existants
EmbeddingModelManager = LexicalFallbackManager


def compute_cosine_similarity(vec_a: np.ndarray, vec_b: np.ndarray) -> float:
    norm_a = np.linalg.norm(vec_a)
    norm_b = np.linalg.norm(vec_b)
    if norm_a < 1e-6 or norm_b < 1e-6:
        return 0.0
    sim = float(np.dot(vec_a, vec_b) / (norm_a * norm_b))
    return max(0.0, min(1.0, sim))


embedding_manager = LexicalFallbackManager()
lexical_fallback_manager = embedding_manager
