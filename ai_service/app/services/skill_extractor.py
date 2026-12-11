import re
import logging
from typing import List, Dict, Optional, Tuple
from app.schemas import SkillTaxonomyItem, ExtractedSkillItem
from app.services.groq_client import groq_client
from app.config import settings

logger = logging.getLogger("khdemni.ai.skill_extractor")

DEFAULT_TAXONOMY: List[Dict] = [
    {"name": "Python", "category": "technical", "synonyms": ["python3", "python 3", "py"]},
    {"name": "Java", "category": "technical", "synonyms": ["java 17", "java 11", "java 8", "jee", "j2ee"]},
    {"name": "JavaScript", "category": "technical", "synonyms": ["js", "es6", "vanilla js"]},
    {"name": "TypeScript", "category": "technical", "synonyms": ["ts"]},
    {"name": "React", "category": "technical", "synonyms": ["react.js", "reactjs", "react native"]},
    {"name": "Vue.js", "category": "technical", "synonyms": ["vue", "vuejs", "vue 3"]},
    {"name": "Angular", "category": "technical", "synonyms": ["angularjs", "angular 2+"]},
    {"name": "SQL", "category": "technical", "synonyms": ["structured query language"]},
    {"name": "PostgreSQL", "category": "technical", "synonyms": ["postgres", "pgsql", "psql"]},
    {"name": "MySQL", "category": "technical", "synonyms": ["mariadb"]},
    {"name": "MongoDB", "category": "technical", "synonyms": ["mongo"]},
    {"name": "Docker", "category": "technical", "synonyms": ["docker compose", "containerization"]},
    {"name": "Kubernetes", "category": "technical", "synonyms": ["k8s"]},
    {"name": "Git", "category": "technical", "synonyms": ["github", "gitlab", "version control"]},
    {"name": "Linux", "category": "technical", "synonyms": ["gnu/linux", "ubuntu", "debian", "redhat", "centos"]},
    {"name": "Odoo", "category": "technical", "synonyms": ["odoo erp", "openerp", "odoo 16", "odoo 17", "odoo 18"]},
    {"name": "XML", "category": "technical", "synonyms": ["qweb", "xml views"]},
    {"name": "REST API", "category": "technical", "synonyms": ["rest", "restful", "api rest", "web services"]},
    {"name": "FastAPI", "category": "technical", "synonyms": ["fast api"]},
    {"name": "Django", "category": "technical", "synonyms": ["django framework"]},
    {"name": "Flask", "category": "technical", "synonyms": ["flask microframework"]},
    {"name": "Machine Learning", "category": "technical", "synonyms": ["ml", "apprentissage automatique", "deep learning"]},
    {"name": "Data Analysis", "category": "technical", "synonyms": ["analyse de données", "pandas", "numpy"]},
    {"name": "Communication", "category": "soft", "synonyms": ["communication interpersonnelle", "aisance relationnelle"]},
    {"name": "Project Management", "category": "soft", "synonyms": ["gestion de projet", "scrum", "agile", "kanban"]},
    {"name": "Teamwork", "category": "soft", "synonyms": ["travail en équipe", "esprit d'équipe", "collaboration"]},
    {"name": "Problem Solving", "category": "soft", "synonyms": ["résolution de problèmes", "esprit critique", "analytical thinking"]},
    {"name": "French", "category": "language", "synonyms": ["français", "francais", "french"]},
    {"name": "English", "category": "language", "synonyms": ["anglais", "english"]},
    {"name": "Arabic", "category": "language", "synonyms": ["arabe", "arabic", "العربية"]},
]


def _extract_justification_excerpt(text: str, start: int, end: int, max_len: int = 200) -> str:
    """Extrait la ligne ou le passage contextuel entourant la détection dans le CV."""
    line_start = text.rfind("\n", 0, start) + 1
    line_end = text.find("\n", end)
    if line_end == -1:
        line_end = len(text)
    line = text[line_start:line_end].strip()
    if len(line) <= max_len:
        return line
    ctx_start = max(line_start, start - 70)
    ctx_end = min(line_end, end + 90)
    snippet = text[ctx_start:ctx_end].strip()
    if ctx_start > line_start:
        snippet = "..." + snippet
    if ctx_end < line_end:
        snippet = snippet + "..."
    return snippet[:max_len]


def extract_skills_from_text(
    text: str, known_skills: Optional[List[SkillTaxonomyItem]] = None
) -> List[ExtractedSkillItem]:
    """Extrait de façon déterministe et conservatrice les compétences avec leur passage justificatif."""
    if not text:
        return []

    if known_skills and len(known_skills) > 0:
        taxonomy = [
            {
                "name": item.name,
                "category": item.category or "technical",
                "synonyms": item.synonyms or [],
            }
            for item in known_skills
        ]
    else:
        taxonomy = DEFAULT_TAXONOMY

    detected: Dict[str, ExtractedSkillItem] = {}
    pad = "  "
    normalized_text = f"{pad}{text}{pad}"

    for entry in taxonomy:
        canonical_name = entry["name"]
        category = entry.get("category", "technical")
        patterns = [canonical_name] + entry.get("synonyms", [])

        for pattern in patterns:
            if not pattern or not pattern.strip():
                continue
            escaped = re.escape(pattern.strip())
            regex = rf'(?<![a-zA-Z0-9_]){escaped}(?![a-zA-Z0-9_])'

            match = re.search(regex, normalized_text, re.IGNORECASE)
            if match:
                confidence = 1.0 if pattern.lower() == canonical_name.lower() else 0.90
                matched_span = match.group(0)
                orig_start = max(0, match.start() - len(pad))
                orig_end = max(orig_start, match.end() - len(pad))
                excerpt = _extract_justification_excerpt(text, orig_start, orig_end)
                if canonical_name not in detected or confidence > detected[canonical_name].confidence:
                    detected[canonical_name] = ExtractedSkillItem(
                        skill_name=canonical_name,
                        category=category,
                        confidence=confidence,
                        matched_text=matched_span,
                        justification_excerpt=excerpt,
                        detection_source="taxonomy",
                    )
                break

    return sorted(list(detected.values()), key=lambda x: (x.category, x.skill_name))


def extract_skills_hybrid_detailed(
    text: str, known_skills: Optional[List[SkillTaxonomyItem]] = None
) -> Tuple[List[ExtractedSkillItem], str, bool]:
    """
    Combine extraction déterministe par taxonomie et enrichissement Groq conservateur.
    Retourne (compétences_détectées, mode_analyse, external_ai_used).
    """
    base_detected = {item.skill_name: item for item in extract_skills_from_text(text, known_skills)}
    if (
    not text
    or not groq_client.is_configured()
    or not settings.GROQ_CV_EXTRACTION_ENABLED
    ):
        return (
            sorted(list(base_detected.values()), key=lambda x: (x.category, x.skill_name)),
            "taxonomy_only",
            False,
        )

    taxonomy = (
        [
            {"name": item.name, "category": item.category or "technical", "synonyms": item.synonyms or []}
            for item in known_skills
        ]
        if known_skills
        else DEFAULT_TAXONOMY
    )
    groq_items = groq_client.extract_skills_conservatively(text, taxonomy)
    if groq_items is None:
        return (
            sorted(list(base_detected.values()), key=lambda x: (x.category, x.skill_name)),
            "taxonomy_fallback_after_groq_error",
            True,
        )

    for item in groq_items:
        name = item["skill_name"]
        if name not in base_detected:
            base_detected[name] = ExtractedSkillItem(**item)
    return (
        sorted(list(base_detected.values()), key=lambda x: (x.category, x.skill_name)),
        "hybrid_taxonomy_and_groq",
        True,
    )


def extract_skills_hybrid(
    text: str, known_skills: Optional[List[SkillTaxonomyItem]] = None
) -> List[ExtractedSkillItem]:
    """Wrapper rétrocompatible retournant uniquement la liste des compétences détectées."""
    items, _, _ = extract_skills_hybrid_detailed(text, known_skills)
    return items
