import pytest
import numpy as np
from app.services.embeddings import embedding_manager, compute_cosine_similarity
from app.services.similarity import calculate_text_similarity

def test_cosine_similarity_identical():
    vec = np.array([1.0, 2.0, 3.0], dtype=np.float32)
    sim = compute_cosine_similarity(vec, vec)
    assert abs(sim - 1.0) < 1e-4

def test_cosine_similarity_orthogonal():
    vec_a = np.array([1.0, 0.0], dtype=np.float32)
    vec_b = np.array([0.0, 1.0], dtype=np.float32)
    sim = compute_cosine_similarity(vec_a, vec_b)
    assert abs(sim - 0.0) < 1e-4

def test_embeddings_empty_string():
    vec = embedding_manager.encode("")
    assert isinstance(vec, np.ndarray)
    sim, pct = calculate_text_similarity("", "")
    assert sim == 0.0
    assert pct == 0.0

def test_multilingual_semantic_similarity_french():
    text_fr_1 = "Développeur Python expérimenté en architecture microservices et bases de données PostgreSQL."
    text_fr_2 = "Ingénieur logiciel backend spécialisé en Python, FastAPI et SQL."
    text_unrelated = "Chef cuisinier expert en pâtisserie et gestion de restaurant gastronomique."

    sim_related, pct_related = calculate_text_similarity(text_fr_1, text_fr_2)
    sim_unrelated, pct_unrelated = calculate_text_similarity(text_fr_1, text_unrelated)

    assert sim_related > sim_unrelated
    assert pct_related > 15.0

def test_multilingual_semantic_similarity_english():
    text_en_1 = "Senior DevOps Engineer skilled in Docker, Kubernetes, CI/CD pipelines, and cloud deployment."
    text_en_2 = "Cloud Infrastructure specialist with strong containerization and automated delivery experience."
    text_unrelated = "Kindergarten teacher passionate about early childhood education and arts."

    sim_related, pct_related = calculate_text_similarity(text_en_1, text_en_2)
    sim_unrelated, pct_unrelated = calculate_text_similarity(text_en_1, text_unrelated)

    assert sim_related > sim_unrelated

def test_arabic_compatibility():
    # Test Arabic professional sentences
    text_ar_1 = "مطور برمجيات بيثون متمرس في تصميم واجهات برمجة التطبيقات وقواعد البيانات."
    text_ar_2 = "مهندس حاسوب متخصص في بايثون وهندسة الأنظمة الخلفية."
    
    vec1 = embedding_manager.encode(text_ar_1)
    vec2 = embedding_manager.encode(text_ar_2)
    assert len(vec1) > 0
    assert len(vec2) > 0
    sim = compute_cosine_similarity(vec1, vec2)
    assert sim >= 0.0
