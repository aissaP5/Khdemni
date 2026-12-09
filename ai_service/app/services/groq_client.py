import json
import logging
from typing import Optional, List, Dict, Any
import httpx
from app.config import settings

logger = logging.getLogger("khdemni.ai.groq")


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
                content = data["choices"][0]["message"]["content"]
                return json.loads(content)
        except httpx.HTTPStatusError as e:
            logger.warning(f"Groq API HTTP error: status={e.response.status_code}")
            return None
        except Exception as e:
            logger.warning(f"Groq API request failed: {type(e).__name__}")
            return None

    def evaluate_semantic_similarity(self, text_a: str, text_b: str) -> Optional[float]:
        """Évalue la similarité sémantique (0.0 à 1.0) entre deux textes professionnels."""
        if not text_a.strip() or not text_b.strip():
            return 0.0

        system_prompt = (
            "Tu es un moteur d'analyse sémantique RH multilingue (français, anglais, arabe). "
            "Évalue uniquement la proximité sémantique professionnelle entre deux textes sur une échelle de 0.0 à 1.0. "
            "Réponds strictement en JSON valide avec la clé 'similarity' (float entre 0.0 et 1.0)."
        )
        user_prompt = (
            f"Texte A:\n{text_a[:2500]}\n\n"
            f"Texte B:\n{text_b[:2500]}\n\n"
            'Retourne JSON: {"similarity": <float>}'
        )
        res = self._chat_json(system_prompt, user_prompt)
        if res and "similarity" in res:
            try:
                val = float(res["similarity"])
                return max(0.0, min(1.0, val))
            except (TypeError, ValueError):
                return None
        return None

    def extract_skills_conservatively(self, text: str, taxonomy: List[Dict[str, Any]]) -> Optional[List[Dict[str, Any]]]:
        """Extrait uniquement les compétences explicitement présentes dans le texte selon la taxonomie."""
        if not text.strip() or not taxonomy:
            return []

        allowed_names = [item["name"] for item in taxonomy]
        system_prompt = (
            "Tu es un extracteur conservateur de compétences RH. "
            "RÈGLE STRICTE : n'invente aucune compétence, aucun diplôme et aucune expérience. "
            "Ne retourne QUE les compétences de la liste autorisée qui sont explicitement mentionnées (ou par synonyme clair) dans le texte. "
            "Réponds en JSON valide: {\"detected_skills\": [{\"skill_name\": str, \"category\": str, \"confidence\": float, \"matched_text\": str}]}"
        )
        user_prompt = (
            f"Liste autorisée de compétences: {json.dumps(allowed_names, ensure_ascii=False)}\n\n"
            f"Texte du CV:\n{text[:4000]}"
        )
        res = self._chat_json(system_prompt, user_prompt)
        if not res or not isinstance(res.get("detected_skills"), list):
            return None

        allowed_map = {item["name"].lower(): item for item in taxonomy}
        cleaned = []
        seen = set()
        for item in res["detected_skills"]:
            if not isinstance(item, dict):
                continue
            name = str(item.get("skill_name", "")).strip()
            key = name.lower()
            if key in allowed_map and key not in seen:
                seen.add(key)
                tax = allowed_map[key]
                conf = float(item.get("confidence", 0.9))
                cleaned.append({
                    "skill_name": tax["name"],
                    "category": tax.get("category", "technical"),
                    "confidence": max(0.5, min(1.0, conf)),
                    "matched_text": str(item.get("matched_text", tax["name"]))[:80],
                })
        return cleaned

    def extract_profile_from_cv(self, raw_text: str) -> Optional[Dict[str, Any]]:
        """Extrait de façon conservatrice nom, prénom, poste, diplôme, expérience et langues depuis le texte du CV."""
        if not raw_text.strip() or not self.is_configured():
            return None

        system_prompt = (
            "Tu es un assistant d'extraction de CV RH strictement factuel. "
            "RÈGLE : n'invente jamais d'information. Si une information n'est pas explicitement écrite dans le CV, retourne null. "
            "Retourne strictement un JSON avec les clés : "
            '{"first_name": str|null, "last_name": str|null, "current_role": str|null, '
            '"education": str|null, "experience_years": float|null, "languages": str|null, "professional_summary": str|null}'
        )
        user_prompt = f"Texte du CV:\n{raw_text[:4500]}"
        return self._chat_json(system_prompt, user_prompt)

    def analyze_match_with_groq(
        self,
        job_title: str,
        job_description: str,
        candidate_summary: str,
        candidate_skills: List[str],
        required_skills: List[str],
    ) -> Optional[Dict[str, Any]]:
        """Calcule la similarité sémantique globale et rédige une synthèse factuelle en français."""
        system_prompt = (
            "Tu es un assistant d'aide à l'analyse RH (principe: l'IA recommande, l'humain décide). "
            "RÈGLES STRICTES :\n"
            "1. N'invente jamais de compétences, diplômes ou années d'expérience.\n"
            "2. Ne présente jamais le score comme une probabilité d'embauche.\n"
            "3. Rédige une synthèse factuelle, neutre et concise en français.\n"
            "Retourne strictement un JSON avec:\n"
            '{"semantic_similarity": <float 0.0-1.0>, "factual_summary": <string>, "hr_verification_notes": [<string>]}'
        )
        user_prompt = (
            f"Poste: {job_title}\n"
            f"Description du poste: {job_description[:2000]}\n"
            f"Compétences cibles: {', '.join(required_skills)}\n\n"
            f"Profil candidat (résumé): {candidate_summary[:2000]}\n"
            f"Compétences confirmées du candidat: {', '.join(candidate_skills)}\n"
        )
        return self._chat_json(system_prompt, user_prompt)


groq_client = GroqAIClient()
