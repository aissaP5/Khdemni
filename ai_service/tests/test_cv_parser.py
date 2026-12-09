import pytest
from app.services.cv_parser import clean_extracted_text, extract_document_text
from app.services.skill_extractor import extract_skills_from_text, DEFAULT_TAXONOMY
from app.schemas import SkillTaxonomyItem

def test_clean_extracted_text():
    dirty = "John Doe\r\n\r\n\r\nDéveloppeur Python   \x00\x08   \n\nCompétences: Docker, Git"
    cleaned = clean_extracted_text(dirty)
    assert "\x00" not in cleaned
    assert "John Doe" in cleaned
    assert "Développeur Python" in cleaned
    assert "Compétences: Docker, Git" in cleaned

def test_extract_txt_document():
    raw_bytes = "Ingénieur DevOps avec compétences approfondies en Docker, Kubernetes et Linux.".encode("utf-8")
    success, text, msg = extract_document_text(raw_bytes, "cv_engineer.txt")
    assert success is True
    assert "DevOps" in text
    assert "Docker" in text

def test_unsupported_document_type():
    raw_bytes = b"random image content"
    success, text, msg = extract_document_text(raw_bytes, "photo.jpg")
    assert success is False
    assert "Unsupported file format" in msg

def test_skill_extraction_exact_and_synonyms():
    cv_content = """
    Profil Professionnel:
    Développeur backend expérimenté en langage Python et bases de données Postgres.
    Conception de microservices avec FastAPI et conteneurisation sous Docker.
    Utilisation quotidienne de Git pour le versioning et environnement Linux.
    Bonne maîtrise de l'Anglais technique et aisance en communication d'équipe.
    """
    extracted = extract_skills_from_text(cv_content)
    skill_names = [s.skill_name for s in extracted]

    assert "Python" in skill_names
    assert "PostgreSQL" in skill_names  # matched via synonym 'Postgres'
    assert "FastAPI" in skill_names
    assert "Docker" in skill_names
    assert "Git" in skill_names
    assert "Linux" in skill_names
    assert "English" in skill_names

    # Check non-hallucination
    assert "Java" not in skill_names
    assert "React" not in skill_names
    assert "Kubernetes" not in skill_names

def test_skill_extraction_with_custom_taxonomy():
    custom_taxonomy = [
        SkillTaxonomyItem(name="Rust", category="technical", synonyms=["cargo", "rustlang"]),
        SkillTaxonomyItem(name="Redis", category="technical", synonyms=["redis-cache"])
    ]
    text = "Solid experience with Rustlang systems programming and in-memory Redis storage."
    extracted = extract_skills_from_text(text, known_skills=custom_taxonomy)
    extracted_names = [s.skill_name for s in extracted]
    assert "Rust" in extracted_names
    assert "Redis" in extracted_names
    assert "Python" not in extracted_names
