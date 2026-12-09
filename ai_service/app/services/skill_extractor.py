import re
import logging
from typing import List, Dict, Optional
from app.schemas import SkillTaxonomyItem, ExtractedSkillItem
from app.services.groq_client import groq_client

logger = logging.getLogger("khdemni.ai.skill_extractor")

# Default comprehensive taxonomy used when no custom list is passed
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
    {"name": "Arabic", "category": "language", "synonyms": ["arabe", "arabic", "العربية"]}
]

def extract_skills_from_text(text: str, known_skills: Optional[List[SkillTaxonomyItem]] = None) -> List[ExtractedSkillItem]:
    """Conservatively extracts skills matching taxonomy terms or synonyms."""
    if not text:
        return []

    taxonomy = []
    if known_skills and len(known_skills) > 0:
        for item in known_skills:
            taxonomy.append({
                "name": item.name,
                "category": item.category or "technical",
                "synonyms": item.synonyms or []
            })
    else:
        taxonomy = DEFAULT_TAXONOMY

    detected: Dict[str, ExtractedSkillItem] = {}
    normalized_text = f"  {text}  "

    for entry in taxonomy:
        canonical_name = entry["name"]
        category = entry.get("category", "technical")
        patterns = [canonical_name] + entry.get("synonyms", [])

        for pattern in patterns:
            # Build regex with word boundaries handling special characters like C++, C#, .js
            escaped = re.escape(pattern)
            # Match with word boundary or non-alphanumeric delimiters
            regex = rf'(?<![a-zA-Z0-9_]){escaped}(?![a-zA-Z0-9_])'
            
            match = re.search(regex, normalized_text, re.IGNORECASE)
            if match:
                confidence = 1.0 if pattern.lower() == canonical_name.lower() else 0.90
                matched_span = match.group(0)
                if canonical_name not in detected or confidence > detected[canonical_name].confidence:
                    detected[canonical_name] = ExtractedSkillItem(
                        skill_name=canonical_name,
                        category=category,
                        confidence=confidence,
                        matched_text=matched_span
                    )
                break

    return sorted(list(detected.values()), key=lambda x: (x.category, x.skill_name))


def extract_skills_hybrid(text: str, known_skills: Optional[List[SkillTaxonomyItem]] = None) -> List[ExtractedSkillItem]:
    """Combine extraction déterministe par taxonomie et enrichissement Groq conservateur."""
    base_detected = {item.skill_name: item for item in extract_skills_from_text(text, known_skills)}
    if not text or not groq_client.is_configured():
        return sorted(list(base_detected.values()), key=lambda x: (x.category, x.skill_name))

    taxonomy = (
        [{"name": item.name, "category": item.category or "technical", "synonyms": item.synonyms or []} for item in known_skills]
        if known_skills
        else DEFAULT_TAXONOMY
    )
    groq_items = groq_client.extract_skills_conservatively(text, taxonomy)
    if groq_items:
        for item in groq_items:
            name = item["skill_name"]
            if name not in base_detected:
                base_detected[name] = ExtractedSkillItem(**item)
    return sorted(list(base_detected.values()), key=lambda x: (x.category, x.skill_name))
