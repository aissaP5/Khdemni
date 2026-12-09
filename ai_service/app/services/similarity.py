import logging
from typing import List, Dict, Tuple
import numpy as np
from app.schemas import (
    MatchExplainRequest,
    MatchExplainResponse,
    SkillMatchDetail,
    MatchWeights,
    CandidateBatchItem,
    BatchSimilarityResultItem
)
from app.services.embeddings import embedding_manager, compute_cosine_similarity
from app.services.groq_client import groq_client

logger = logging.getLogger("khdemni.ai.similarity")

def compute_cosine_similarity(vec_a: np.ndarray, vec_b: np.ndarray) -> float:
    """Computes normalized cosine similarity between two 1D vectors."""
    norm_a = np.linalg.norm(vec_a)
    norm_b = np.linalg.norm(vec_b)
    if norm_a < 1e-6 or norm_b < 1e-6:
        return 0.0
    dot = np.dot(vec_a, vec_b)
    sim = float(dot / (norm_a * norm_b))
    # Bound to [0.0, 1.0]
    return max(0.0, min(1.0, sim))

def calculate_text_similarity(text_a: str, text_b: str) -> Tuple[float, float]:
    """Returns (similarity, percentage_score) using Groq API or TF-IDF fallback."""
    if not text_a.strip() or not text_b.strip():
        return 0.0, 0.0
    if groq_client.is_configured():
        groq_sim = groq_client.evaluate_semantic_similarity(text_a, text_b)
        if groq_sim is not None:
            return groq_sim, round(groq_sim * 100.0, 2)
    sim = embedding_manager.pair_similarity(text_a, text_b)
    return sim, round(sim * 100.0, 2)

def calculate_batch_similarity(job_text: str, candidates: List[CandidateBatchItem]) -> List[BatchSimilarityResultItem]:
    """Calculates semantic similarity for a batch of candidate summaries against a job description."""
    if not job_text.strip() or not candidates:
        return [BatchSimilarityResultItem(candidate_id=c.candidate_id, similarity=0.0, normalized_percentage=0.0) for c in candidates]

    job_emb = embedding_manager.encode(job_text)
    cand_texts = [f"{c.summary_text} {' '.join(c.skills)}" for c in candidates]
    cand_embs = embedding_manager.encode(cand_texts)

    results = []
    for i, c in enumerate(candidates):
        sim = compute_cosine_similarity(job_emb, cand_embs[i])
        pct = round(sim * 100.0, 2)
        results.append(BatchSimilarityResultItem(
            candidate_id=c.candidate_id,
            similarity=round(sim, 4),
            normalized_percentage=pct
        ))
    return results

def compute_detailed_match(req: MatchExplainRequest) -> MatchExplainResponse:
    """
    Computes a comprehensive, explainable matching report:
    1. Skill compatibility (required vs preferred, level alignment, synonyms)
    2. Semantic similarity of profiles
    3. Experience compatibility
    4. Factual explanation and human verification items
    """
    weights = req.weights or MatchWeights()
    w_sum = weights.skill_weight + weights.semantic_weight + weights.experience_weight
    if abs(w_sum - 1.0) > 1e-4 and w_sum > 0:
        w_skill = weights.skill_weight / w_sum
        w_sem = weights.semantic_weight / w_sum
        w_exp = weights.experience_weight / w_sum
    else:
        w_skill = weights.skill_weight
        w_sem = weights.semantic_weight
        w_exp = weights.experience_weight

    # 1. Skill Compatibility Calculation
    candidate_skills_dict = {
        cs.name.lower().strip(): cs for cs in req.candidate_skills
    }

    matching_skills = []
    related_skills = []
    missing_required = []
    missing_preferred = []
    skill_details = []

    total_weight = 0.0
    accumulated_skill_score = 0.0

    for req_skill in req.skills_requirements:
        req_name_lower = req_skill.name.lower().strip()
        weight = max(0.5, float(req_skill.weight))
        total_weight += weight

        matched_cand_skill = None
        sim_score = 0.0
        status = "missing"
        notes = ""

        # Direct exact match
        if req_name_lower in candidate_skills_dict:
            matched_cand_skill = candidate_skills_dict[req_name_lower]
            sim_score = 1.0
            status = "matching"
            matching_skills.append(req_skill.name)
        else:
            # Check synonyms
            for syn in req_skill.synonyms:
                syn_lower = syn.lower().strip()
                if syn_lower in candidate_skills_dict:
                    matched_cand_skill = candidate_skills_dict[syn_lower]
                    sim_score = 0.95
                    status = "matching"
                    matching_skills.append(f"{req_skill.name} (via {syn})")
                    break

            # Semantic relatedness if not matched
            if not matched_cand_skill:
                # Compare semantic embeddings with all candidate skills
                req_emb = embedding_manager.encode(req_skill.name)
                best_related_name = None
                best_sim = 0.0
                for c_name, c_obj in candidate_skills_dict.items():
                    c_emb = embedding_manager.encode(c_name)
                    s = compute_cosine_similarity(req_emb, c_emb)
                    if s > best_sim:
                        best_sim = s
                        best_related_name = c_obj.name

                if best_sim >= 0.70 and best_related_name:
                    sim_score = best_sim
                    status = "related"
                    related_skills.append(f"{req_skill.name} (équivalent: {best_related_name})")
                    notes = f"Compétence proche détectée: {best_related_name} (similarité {round(best_sim*100)}%)"

        if status == "missing":
            if req_skill.is_required:
                missing_required.append(req_skill.name)
                notes = "Compétence requise absente du profil confirmé."
            else:
                missing_preferred.append(req_skill.name)
                notes = "Compétence souhaitée absente (non éliminatoire)."
            level_factor = 0.0
            c_level = None
        else:
            c_level = matched_cand_skill.level if matched_cand_skill else 3
            # Level adequacy factor
            exp_level = max(1, req_skill.expected_level)
            level_ratio = min(1.0, c_level / exp_level)
            # Level score accounts for 30% of skill score, presence/similarity 70%
            level_factor = (0.70 * sim_score) + (0.30 * level_ratio)
            if c_level < exp_level:
                notes += f"Niveau déclaré ({c_level}/5) inférieur au niveau attendu ({exp_level}/5)."
            else:
                notes += f"Niveau validé ({c_level}/5)."

        accumulated_skill_score += (weight * level_factor)

        skill_details.append(SkillMatchDetail(
            skill_name=req_skill.name,
            status=status,
            is_required=req_skill.is_required,
            importance_weight=weight,
            candidate_level=c_level,
            expected_level=req_skill.expected_level,
            similarity_score=round(sim_score, 4),
            notes=notes.strip()
        ))

    skill_score = (accumulated_skill_score / total_weight * 100.0) if total_weight > 0 else 0.0
    # Additional penalty for missing mandatory skills (5% per missing required skill)
    if missing_required:
        penalty = min(25.0, len(missing_required) * 5.0)
        skill_score = max(0.0, skill_score - penalty)
    skill_score = round(skill_score, 2)

    # 2. Semantic Similarity Score & Groq Enrichment
    job_profile_text = f"{req.job_title}. {req.job_description}. " + " ".join([s.name for s in req.skills_requirements])
    cand_profile_text = f"{req.candidate_summary}. Compétences: " + " ".join([cs.name for cs in req.candidate_skills])

    groq_analysis = None
    if groq_client.is_configured():
        groq_analysis = groq_client.analyze_match_with_groq(
            job_title=req.job_title,
            job_description=req.job_description,
            candidate_summary=req.candidate_summary,
            candidate_skills=[cs.name for cs in req.candidate_skills],
            required_skills=[s.name for s in req.skills_requirements],
        )

    if groq_analysis and "semantic_similarity" in groq_analysis:
        try:
            sim_val = max(0.0, min(1.0, float(groq_analysis["semantic_similarity"])))
            semantic_score = round(sim_val * 100.0, 2)
        except (TypeError, ValueError):
            _, semantic_score = calculate_text_similarity(job_profile_text, cand_profile_text)
    else:
        _, semantic_score = calculate_text_similarity(job_profile_text, cand_profile_text)

    # 3. Experience Compatibility Score
    req_exp = max(0.5, req.required_experience_years)
    cand_exp = max(0.0, req.candidate_experience_years)
    exp_ratio = min(1.0, cand_exp / req_exp)
    experience_score = round(exp_ratio * 100.0, 2)

    # 4. Overall Weighted Score
    overall_score = round(
        (w_skill * skill_score) + (w_sem * semantic_score) + (w_exp * experience_score),
        2
    )

    # 5. Factual Summary Generation (Groq or deterministic template)
    if groq_analysis and groq_analysis.get("factual_summary"):
        factual_summary = str(groq_analysis["factual_summary"]).strip()
    else:
        summary_parts = []
        total_req_count = len([s for s in req.skills_requirements if s.is_required])
        matched_req_count = len([s for s in skill_details if s.is_required and s.status in ("matching", "related")])
        summary_parts.append(
            f"Le candidat valide {matched_req_count} sur {total_req_count} compétences requises."
        )
        if missing_required:
            summary_parts.append(f"Compétences requises à vérifier ou manquantes : {', '.join(missing_required)}.")
        if related_skills:
            summary_parts.append(f"Compétences transférables / équivalentes : {', '.join(related_skills)}.")
        if cand_exp >= req.required_experience_years:
            summary_parts.append(
                f"L'expérience professionnelle attestée ({cand_exp:g} ans) couvre l'exigence du poste ({req.required_experience_years:g} ans)."
            )
        else:
            summary_parts.append(
                f"L'expérience ({cand_exp:g} ans) est inférieure à l'exigence indicative ({req.required_experience_years:g} ans)."
            )
        summary_parts.append(
            f"Score global d'adéquation : {overall_score:.1f}% (Compétences: {skill_score:.1f}%, Sémantique: {semantic_score:.1f}%, Expérience: {experience_score:.1f}%). Recommandation consultative réservée à la décision humaine RH."
        )
        factual_summary = " ".join(summary_parts)

    # 6. HR Verification Points
    hr_verification_notes = []
    if groq_analysis and isinstance(groq_analysis.get("hr_verification_notes"), list):
        hr_verification_notes = [str(n).strip() for n in groq_analysis["hr_verification_notes"] if str(n).strip()]
    if not hr_verification_notes:
        if missing_required:
            hr_verification_notes.append(f"Vérifier en entretien la maîtrise pratique de : {', '.join(missing_required)}")
        for detail in skill_details:
            if detail.status == "matching" and detail.candidate_level and detail.candidate_level < detail.expected_level:
                hr_verification_notes.append(f"Approfondir le niveau d'autonomie sur '{detail.skill_name}' (déclaré: {detail.candidate_level}/5, cible: {detail.expected_level}/5)")
        if related_skills:
            hr_verification_notes.append("Évaluer l'adaptabilité sur les technologies équivalentes identifiées.")
        if not hr_verification_notes:
            hr_verification_notes.append("Profil équilibré. Procéder à l'entretien de confirmation des réalisations.")

    return MatchExplainResponse(
        candidate_id=req.candidate_id,
        overall_score=overall_score,
        skill_score=skill_score,
        semantic_score=semantic_score,
        experience_score=experience_score,
        matching_skills=matching_skills,
        related_skills=related_skills,
        missing_required_skills=missing_required,
        missing_preferred_skills=missing_preferred,
        skill_details=skill_details,
        factual_summary=factual_summary,
        hr_verification_notes=hr_verification_notes,
        weights_applied={
            "skill_weight": round(w_skill, 2),
            "semantic_weight": round(w_sem, 2),
            "experience_weight": round(w_exp, 2)
        }
    )
