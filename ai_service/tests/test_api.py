import base64
import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "version" in data
    assert "model_name" in data

def test_extract_cv_base64_plain_text():
    content = "Aissa Khiat - Ingénieur Logiciel. Compétences: Python, Docker, PostgreSQL."
    b64_content = base64.b64encode(content.encode("utf-8")).decode("utf-8")

    payload = {
        "file_name": "aissa_cv.txt",
        "file_base64": b64_content
    }
    response = client.post("/api/v1/extract-cv", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert "Python" in data["raw_text"]
    assert data["word_count"] > 5

def test_extract_skills_endpoint():
    payload = {
        "text": "Développeur Full Stack maîtrisant Python, Vue.js, PostgreSQL et la communication d'équipe."
    }
    response = client.post("/api/v1/extract-skills", json=payload)
    assert response.status_code == 200
    data = response.json()
    skills = [s["skill_name"] for s in data["detected_skills"]]
    assert "Python" in skills
    assert "Vue.js" in skills
    assert "PostgreSQL" in skills
    assert "Communication" in skills

def test_semantic_similarity_endpoint():
    payload = {
        "text_a": "Conception de microservices backend performants et résilients.",
        "text_b": "Développement d'APIs et architectures de services distribués."
    }
    response = client.post("/api/v1/semantic-similarity", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert "similarity" in data
    assert "normalized_percentage" in data
    assert data["normalized_percentage"] >= 0.0

def test_match_explain_endpoint_complete():
    payload = {
        "job_title": "Développeur Backend Python Senior",
        "job_description": "Nous recherchons un ingénieur backend pour concevoir des APIs robustes avec FastAPI et PostgreSQL.",
        "required_experience_years": 3.0,
        "skills_requirements": [
            {"name": "Python", "is_required": True, "weight": 2.0, "expected_level": 4, "synonyms": ["py"]},
            {"name": "PostgreSQL", "is_required": True, "weight": 1.5, "expected_level": 3, "synonyms": ["postgres"]},
            {"name": "Docker", "is_required": True, "weight": 1.0, "expected_level": 3, "synonyms": ["containerization"]},
            {"name": "FastAPI", "is_required": False, "weight": 1.0, "expected_level": 3, "synonyms": []}
        ],
        "candidate_id": 101,
        "candidate_reference": "CAND/2026/00101",
        "candidate_summary": "Développeur Python avec 4 ans d'expérience sur architectures microservices et bases Postgres. Connaissance de Git et Linux.",
        "candidate_experience_years": 4.0,
        "candidate_skills": [
            {"name": "Python", "level": 4, "experience_years": 4.0},
            {"name": "PostgreSQL", "level": 3, "experience_years": 3.0},
            {"name": "Git", "level": 4, "experience_years": 4.0}
        ],
        "weights": {
            "skill_weight": 0.70,
            "semantic_weight": 0.20,
            "experience_weight": 0.10
        }
    }
    response = client.post("/api/v1/match/explain", json=payload)
    assert response.status_code == 200
    data = response.json()

    assert data["candidate_id"] == 101
    assert "overall_score" in data
    assert "skill_score" in data
    assert "semantic_score" in data
    assert "experience_score" in data

    # Docker is required and missing
    assert "Docker" in data["missing_required_skills"]
    # Python is matching
    assert any("Python" in s for s in data["matching_skills"])
    # Experience meets the 3 years requirement (candidate has 4)
    assert data["experience_score"] == 100.0

    # Check factual summary and HR verification notes
    assert "Docker" in data["factual_summary"]
    assert len(data["hr_verification_notes"]) > 0
    assert "weights_applied" in data
