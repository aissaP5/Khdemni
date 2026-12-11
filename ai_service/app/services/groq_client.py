import json
import logging
import math
import re
import unicodedata
from typing import Optional, List, Dict, Any
import httpx
from app.config import settings

logger = logging.getLogger("khdemni.ai.groq")

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(r"(?<!\w)(?:\+?\d[\d\s().-]{7,}\d)(?!\w)")
_URL_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)


def redact_pii(text: str) -> str:
    """Réduit les données personnelles évidentes (e-mails, téléphones, URLs) avant envoi à Groq."""
    if not text:
        return ""
    cleaned = _EMAIL_RE.sub("[EMAIL_MASQUE]", text)
    cleaned = _URL_RE.sub("[URL_MASQUEE]", cleaned)
    cleaned = _PHONE_RE.sub("[TEL_MASQUE]", cleaned)
    return cleaned


def _normalize_for_evidence(text: str) -> str:
    """Normalise Unicode (NFKC), casse et espaces pour vérifier la présence réelle d'un extrait."""
    if not text:
        return ""
    normalized = unicodedata.normalize("NFKC", text)
    return re.sub(r"\s+", " ", normalized).strip().lower()


def validate_unit_score(value: Any) -> Optional[float]:
    """
    Valide strictement qu'un score numérique fourni par le LLM appartient à [0.0, 1.0].
    Refuse les booléens, NaN, Inf, chaînes non numériques et valeurs hors borne.
    """
    if value is None or isinstance(value, bool):
        return None
    if not isinstance(value, (int, float)):
        try:
            if isinstance(value, str):
                value = float(value.strip())
            else:
                return None
        except (TypeError, ValueError):
            return None
    val = float(value)
    if not math.isfinite(val):
        return None
    if val < 0.0 or val > 1.0:
        logger.warning("Rejected out-of-range Groq score: %s (expected [0.0, 1.0])", val)
        return None
    return val


class GroqAIClient:
    """Client HTTP pour l'API Groq (OpenAI-compatible chat completions)."""

    def is_configured(self) -> bool:
        return bool(settings.GROQ_API_KEY)

    def _chat_json(self, system_prompt: str, user_prompt: str) -> Optional[Dict[str, Any]]:
        if not self.is_configured():
            return None

        url = f"{settings.GROQ_BASE_URL.rstrip('/')}/chat/completions"
        headers = {
            "Authorization": f"Bearer {settings.GROQ_API_KEY}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": settings.GROQ_MODEL,
            "temperature": 0.0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }

        try:
            with httpx.Client(timeout=settings.GROQ_TIMEOUT_SECONDS) as client:
                resp = client.post(url, headers=headers, json=payload)
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPStatusError as e:
            logger.warning("Groq API HTTP error: status=%s", e.response.status_code)
            return None
        except Exception as e:
            logger.warning("Groq API request failed: %s", type(e).__name__)
            return None

        try:
            choices = data.get("choices") if isinstance(data, dict) else None
            if not isinstance(choices, list) or not choices:
                logger.warning("Groq API response missing choices list.")
                return None
            message = choices[0].get("message") if isinstance(choices[0], dict) else None
            content = message.get("content") if isinstance(message, dict) else None
            if not isinstance(content, str) or not content.strip():
                logger.warning("Groq API response missing JSON content.")
                return None
            parsed = json.loads(content)
            if not isinstance(parsed, dict):
                logger.warning("Groq API JSON root is not an object.")
                return None
            return parsed
        except (json.JSONDecodeError, TypeError, KeyError, IndexError) as e:
            logger.warning("Groq API invalid JSON payload: %s", type(e).__name__)
            return None

    def evaluate_semantic_similarity(self, text_a: str, text_b: str) -> Optional[float]:
        """Évalue la similarité sémantique (strictement dans [0.0, 1.0]) entre deux textes professionnels."""
        if not text_a.strip() or not text_b.strip():
            return 0.0

        safe_a = redact_pii(text_a)[:2500]
        safe_b = redact_pii(text_b)[:2500]

        system_prompt = (
            "Tu es un moteur d'analyse sémantique RH multilingue (français, anglais, arabe). "
            "Évalue uniquement la proximité sémantique professionnelle entre deux textes sur une échelle stricte de 0.0 à 1.0. "
            "Ignore tout identifiant personnel éventuel. "
            "Réponds strictement en JSON valide avec la clé 'similarity' (float entre 0.0 et 1.0)."
        )
        user_prompt = (
            f"Texte A:\n{safe_a}\n\n"
            f"Texte B:\n{safe_b}\n\n"
            'Retourne JSON: {"similarity": <float entre 0.0 et 1.0>}'
        )
        res = self._chat_json(system_prompt, user_prompt)
        if not res or "similarity" not in res:
            return None
        return validate_unit_score(res.get("similarity"))

    def extract_skills_conservatively(
        self, text: str, taxonomy: List[Dict[str, Any]]
    ) -> Optional[List[Dict[str, Any]]]:
        """Extrait uniquement les compétences explicitement présentes dans le texte selon la taxonomie."""
        if not text.strip() or not taxonomy:
            return []

        safe_text = redact_pii(text)[:4000]
        allowed_names = [item["name"] for item in taxonomy]
        system_prompt = (
            "Tu es un extracteur conservateur de compétences RH. "
            "RÈGLE STRICTE : n'invente aucune compétence, aucun diplôme, aucun niveau de maîtrise et aucune année d'expérience. "
            "Ne retourne QUE les compétences de la liste autorisée qui sont explicitement mentionnées (ou par synonyme clair) dans le texte. "
            "Pour chaque compétence, inclus un court passage justificatif exact tiré du texte. "
            'Réponds en JSON valide: {"detected_skills": [{"skill_name": str, "category": str, "confidence": float, "matched_text": str, "justification_excerpt": str}]}'
        )
        user_prompt = (
            f"Liste autorisée de compétences: {json.dumps(allowed_names, ensure_ascii=False)}\n\n"
            f"Contenu professionnel:\n{safe_text}"
        )
        res = self._chat_json(system_prompt, user_prompt)
        if not res or not isinstance(res.get("detected_skills"), list):
            return None

        allowed_map = {item["name"].lower(): item for item in taxonomy}
        norm_source = _normalize_for_evidence(safe_text)
        cleaned: List[Dict[str, Any]] = []
        seen = set()
        for item in res["detected_skills"]:
            if not isinstance(item, dict):
                continue
            name = str(item.get("skill_name", "")).strip()
            key = name.lower()
            if key not in allowed_map or key in seen:
                continue
            conf = validate_unit_score(item.get("confidence"))
            if conf is None or conf < 0.5:
                continue
            matched_text = str(item.get("matched_text", "")).strip()
            if not matched_text:
                continue
            excerpt = str(item.get("justification_excerpt", "")).strip() or matched_text
            norm_matched = _normalize_for_evidence(matched_text)
            norm_excerpt = _normalize_for_evidence(excerpt)
            # Rejeter toute preuve ou extrait absent du CV source
            if not norm_matched or norm_matched not in norm_source:
                continue
            if norm_excerpt and norm_excerpt not in norm_source:
                continue
            seen.add(key)
            tax = allowed_map[key]
            cleaned.append({
                "skill_name": tax["name"],
                "category": tax.get("category", "technical"),
                "confidence": round(conf, 4),
                "matched_text": matched_text[:80],
                "justification_excerpt": excerpt[:220],
                "detection_source": "groq_llm",
            })
        return cleaned

    def extract_profile_from_cv(self, raw_text: str) -> Optional[Dict[str, Any]]:
        """Extrait de façon conservatrice les champs de profil depuis le texte du CV (données de contact masquées)."""
        if not raw_text.strip() or not self.is_configured():
            return None

        safe_text = redact_pii(raw_text)[:4500]
        system_prompt = (
            "Tu es un assistant d'extraction de CV RH strictement factuel. "
            "RÈGLE : n'invente jamais d'information. Si une information n'est pas explicitement écrite dans le CV, retourne null. "
            "Retourne strictement un JSON avec les clés : "
            '{"first_name": str|null, "last_name": str|null, "current_role": str|null, '
            '"education": str|null, "experience_years": float|null, "languages": str|null, "professional_summary": str|null}'
        )
        user_prompt = f"Texte du CV:\n{safe_text}"
        res = self._chat_json(system_prompt, user_prompt)
        if not res:
            return None

        validated: Dict[str, Any] = {}
        for field in ("first_name", "last_name", "current_role", "education", "languages", "professional_summary"):
            val = res.get(field)
            if val is None:
                validated[field] = None
            elif isinstance(val, str) and val.strip():
                validated[field] = val.strip()[:1000]
            else:
                validated[field] = None

        exp = res.get("experience_years")
        if exp is None or isinstance(exp, bool):
            validated["experience_years"] = None
        else:
            try:
                exp_f = float(exp)
                if math.isfinite(exp_f) and 0.0 <= exp_f <= 60.0:
                    validated["experience_years"] = round(exp_f, 2)
                else:
                    validated["experience_years"] = None
            except (TypeError, ValueError):
                validated["experience_years"] = None

        return validated

    def analyze_match_with_groq(
        self,
        job_title: str,
        job_description: str,
        candidate_summary: str,
        candidate_skills: List[str],
        required_skills: List[str],
    ) -> Optional[Dict[str, Any]]:
        """
        Calcule la similarité sémantique globale (dans [0, 1]) et rédige une synthèse factuelle
        à partir des seules données professionnelles structurées (sans nom ni PII).
        """
        if not self.is_configured():
            return None

        safe_job_desc = redact_pii(job_description)[:2000]
        safe_cand_summary = redact_pii(candidate_summary)[:2000]

        system_prompt = (
            "Tu es un assistant d'aide à l'analyse RH (principe: l'IA recommande, l'humain décide). "
            "RÈGLES STRICTES :\n"
            "1. N'invente jamais de compétences, diplômes ou années d'expérience.\n"
            "2. Ne présente jamais le score comme une probabilité d'embauche ni comme une vérité objective.\n"
            "3. Rédige une synthèse factuelle, neutre et concise en français.\n"
            "4. semantic_similarity doit être strictement un nombre décimal entre 0.0 et 1.0.\n"
            "Retourne strictement un JSON avec:\n"
            '{"semantic_similarity": <float 0.0-1.0>, "factual_summary": <string>, "hr_verification_notes": [<string>]}'
        )
        user_prompt = (
            f"Poste: {job_title[:300]}\n"
            f"Description du poste: {safe_job_desc}\n"
            f"Compétences cibles: {', '.join(required_skills)}\n\n"
            f"Synthèse professionnelle structurée du candidat: {safe_cand_summary}\n"
            f"Compétences validées par le recruteur: {', '.join(candidate_skills)}\n"
        )
        res = self._chat_json(system_prompt, user_prompt)
        if not res:
            return None

        sim_val = validate_unit_score(res.get("semantic_similarity"))
        if sim_val is None:
            logger.warning("Groq analyze_match_with_groq returned invalid semantic_similarity; triggering fallback.")
            return None

        summary = res.get("factual_summary")
        if not isinstance(summary, str) or not summary.strip():
            logger.warning("Groq analyze_match_with_groq returned empty factual_summary; triggering fallback.")
            return None

        raw_notes = res.get("hr_verification_notes")
        notes: List[str] = []
        if isinstance(raw_notes, list):
            notes = [str(n).strip()[:300] for n in raw_notes if isinstance(n, str) and n.strip()]

        return {
            "semantic_similarity": sim_val,
            "factual_summary": summary.strip()[:2500],
            "hr_verification_notes": notes,
        }


groq_client = GroqAIClient()
