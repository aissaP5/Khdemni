import logging
from typing import List, Tuple
from app.schemas import (
    MatchExplainRequest,
    MatchExplainResponse,
    SkillMatchDetail,
    MatchWeights,
    CandidateBatchItem,
    BatchSimilarityResultItem,
)
from app.services.embeddings import embedding_manager, compute_cosine_similarity
from app.services.groq_client import groq_client

logger = logging.getLogger("khdemni.ai.similarity")


def calculate_text_similarity_detailed(text_a: str, text_b: str) -> Tuple[float, float, str, bool]:
    """
    Calcule (similarité [0,1], pourcentage [0,100], mode_analyse, external_ai_used).
    Utilise Groq pour l'analyse sémantique ou la méthode lexicale TF-IDF de secours.
    """
    if not (text_a or "").strip() or not (text_b or "").strip():
        return 0.0, 0.0, "empty_input", False

    if groq_client.is_configured():
        groq_sim = groq_client.evaluate_semantic_similarity(text_a, text_b)
        if groq_sim is not None:
            return groq_sim, round(groq_sim * 100.0, 2), "groq_llm", True

    sim = embedding_manager.pair_similarity(text_a, text_b)
    return sim, round(sim * 100.0, 2), "lexical_fallback", False


def calculate_text_similarity(text_a: str, text_b: str) -> Tuple[float, float]:
    """Interface rétrocompatible retournant (similarity, percentage_score)."""
    sim, pct, _, _ = calculate_text_similarity_detailed(text_a, text_b)
    return sim, pct


def calculate_batch_similarity(
    job_text: str, candidates: List[CandidateBatchItem]
) -> Tuple[List[BatchSimilarityResultItem], str, bool]:
    """
    Calcule la similarité d'un lot de candidats face à une fiche de poste.
    Utilise Groq si configuré (pour les lots raisonnables <= 15 candidats), sinon le repli lexical déterministe.
    """
    if not (job_text or "").strip() or not candidates:
        return (
            [
                BatchSimilarityResultItem(
                    candidate_id=c.candidate_id,
                    similarity=0.0,
                    normalized_percentage=0.0,
                    analysis_mode="lexical_fallback",
                )
                for c in candidates
            ],
            "lexical_fallback",
            False,
        )

    if groq_client.is_configured() and len(candidates) <= 15:
        results: List[BatchSimilarityResultItem] = []
        used_groq_any = False
        all_groq = True
        for c in candidates:
            cand_text = f"{c.summary_text} {' '.join(c.skills)}".strip()
            sim, pct, mode, used_ext = calculate_text_similarity_detailed(job_text, cand_text)
            used_groq_any = used_groq_any or used_ext
            if not used_ext:
                all_groq = False
            results.append(
                BatchSimilarityResultItem(
                    candidate_id=c.candidate_id,
                    similarity=round(sim, 4),
                    normalized_percentage=pct,
                    analysis_mode=mode,
                )
            )
        batch_mode = "groq_llm" if all_groq else ("mixed_groq_and_lexical_fallback" if used_groq_any else "lexical_fallback")
        return results, batch_mode, used_groq_any

    job_vec = embedding_manager.encode(job_text)
    cand_texts = [f"{c.summary_text} {' '.join(c.skills)}".strip() for c in candidates]
    cand_vecs = embedding_manager.encode(cand_texts)

    results = []
    for i, c in enumerate(candidates):
        sim = compute_cosine_similarity(job_vec, cand_vecs[i])
        pct = round(sim * 100.0, 2)
        results.append(
            BatchSimilarityResultItem(
                candidate_id=c.candidate_id,
                similarity=round(sim, 4),
                normalized_percentage=pct,
                analysis_mode="lexical_fallback",
            )
        )
    return results, "lexical_fallback", False


def compute_detailed_match(req: MatchExplainRequest) -> MatchExplainResponse:
    """
    Moteur principal d'adéquation explicable et reproductible :
    1. Alignement des compétences validées (obligatoires vs souhaitées, niveaux, synonymes).
    2. Proximité sémantique (Groq LLM si disponible et valide, sinon méthode lexicale TF-IDF de secours).
    3. Adéquation de l'expérience professionnelle.
    4. Synthèse factuelle non décisionnelle et points de vérification RH.
    """
    weights = req.weights or MatchWeights()
    w_sum = weights.skill_weight + weights.semantic_weight + weights.experience_weight
    if w_sum <= 0.0:
        raise ValueError("La somme des pondérations doit être strictement positive.")

    w_skill = weights.skill_weight / w_sum
    w_sem = weights.semantic_weight / w_sum
    w_exp = weights.experience_weight / w_sum

    # 1. Calcul du score de compétences
    candidate_skills_dict = {
        cs.name.lower().strip(): cs for cs in req.candidate_skills
    }

    matching_skills: List[str] = []
    related_skills: List[str] = []
    missing_required: List[str] = []
    missing_preferred: List[str] = []
    skill_details: List[SkillMatchDetail] = []

    total_weight = 0.0
    accumulated_skill_score = 0.0

    for req_skill in req.skills_requirements:
        req_name_lower = req_skill.name.lower().strip()
        weight = max(0.1, float(req_skill.weight))
        total_weight += weight

        matched_cand_skill = None
        sim_score = 0.0
        status = "missing"
        notes = ""

        # Correspondance exacte
        if req_name_lower in candidate_skills_dict:
            matched_cand_skill = candidate_skills_dict[req_name_lower]
            sim_score = 1.0
            status = "matching"
            matching_skills.append(req_skill.name)
        else:
            # Correspondance par synonymes déclarés
            for syn in req_skill.synonyms:
                syn_lower = syn.lower().strip()
                if syn_lower and syn_lower in candidate_skills_dict:
                    matched_cand_skill = candidate_skills_dict[syn_lower]
                    sim_score = 0.95
                    status = "matching"
                    matching_skills.append(f"{req_skill.name} (via {syn})")
                    break

            # Proximité lexicale (n-grammes de caractères) si non trouvée
            if not matched_cand_skill and candidate_skills_dict:
                best_cand_obj = None
                best_sim = 0.0
                for c_name, c_obj in candidate_skills_dict.items():
                    s = embedding_manager.pair_similarity(req_skill.name, c_name)
                    if s > best_sim:
                        best_sim = s
                        best_cand_obj = c_obj

                if best_sim >= 0.70 and best_cand_obj is not None:
                    matched_cand_skill = best_cand_obj
                    sim_score = best_sim
                    status = "related"
                    related_skills.append(f"{req_skill.name} (proche de: {best_cand_obj.name})")
                    notes = f"Compétence proche détectée : {best_cand_obj.name} (proximité lexicale {round(best_sim * 100)}%). "

        if status == "missing":
            if req_skill.is_required:
                missing_required.append(req_skill.name)
                notes = "Compétence requise absente du profil validé."
            else:
                missing_preferred.append(req_skill.name)
                notes = "Compétence souhaitée absente (non éliminatoire)."
            level_factor = 0.0
            c_level = None
        else:
            c_level = int(matched_cand_skill.level)
            exp_level = max(1, int(req_skill.expected_level))
            level_ratio = min(1.0, c_level / exp_level)
            # 70% présence/proximité de la compétence + 30% adéquation du niveau validé
            level_factor = (0.70 * sim_score) + (0.30 * level_ratio)
            if c_level < exp_level:
                notes += f"Niveau validé ({c_level}/5) inférieur au niveau attendu ({exp_level}/5)."
            else:
                notes += f"Niveau validé ({c_level}/5) conforme au niveau attendu ({exp_level}/5)."

        accumulated_skill_score += weight * level_factor

        skill_details.append(
            SkillMatchDetail(
                skill_name=req_skill.name,
                status=status,
                is_required=req_skill.is_required,
                importance_weight=round(weight, 2),
                candidate_level=c_level,
                expected_level=int(req_skill.expected_level),
                similarity_score=round(sim_score, 4),
                notes=notes.strip(),
            )
        )

    skill_score = (accumulated_skill_score / total_weight * 100.0) if total_weight > 0 else 0.0
    # Pénalité progressive pour compétences obligatoires manquantes : 5 pts par manque, plafonnée à 25 pts
    if missing_required:
        penalty = min(25.0, len(missing_required) * 5.0)
        skill_score = max(0.0, skill_score - penalty)
    skill_score = round(max(0.0, min(100.0, skill_score)), 2)

    # 2. Score sémantique (Groq LLM avec validation stricte, sinon fallback lexical TF-IDF)
    job_profile_text = f"{req.job_title}. {req.job_description}. " + " ".join(
        [s.name for s in req.skills_requirements]
    )
    cand_profile_text = f"{req.candidate_summary}. Compétences validées: " + " ".join(
        [cs.name for cs in req.candidate_skills]
    )

    groq_analysis = None
    if groq_client.is_configured():
        groq_analysis = groq_client.analyze_match_with_groq(
            job_title=req.job_title,
            job_description=req.job_description,
            candidate_summary=req.candidate_summary,
            candidate_skills=[cs.name for cs in req.candidate_skills],
            required_skills=[s.name for s in req.skills_requirements],
        )

    if groq_analysis is not None:
        sim_val = groq_analysis["semantic_similarity"]
        semantic_score = round(max(0.0, min(100.0, sim_val * 100.0)), 2)
        analysis_mode = "groq_llm"
        external_ai_used = True
        mode_notice = (
            "Analyse sémantique effectuée via le fournisseur externe Groq (synthèse générative consultative, "
            "ne constitue pas une vérité objective ni une probabilité d'embauche)."
        )
    else:
        sim_val = embedding_manager.pair_similarity(job_profile_text, cand_profile_text)
        semantic_score = round(max(0.0, min(100.0, sim_val * 100.0)), 2)
        analysis_mode = "lexical_fallback"
        external_ai_used = False
        mode_notice = (
            "Mode lexical déterministe de secours (TF-IDF sur n-grammes de caractères) : "
            "Groq indisponible ou réponse non validée. Limité sur les équivalences multilingues."
        )

    # 3. Score d'expérience professionnelle
    cand_exp = max(0.0, float(req.candidate_experience_years))
    if req.required_experience_years <= 0:
        experience_score = 100.0
    else:
        exp_ratio = min(1.0, cand_exp / float(req.required_experience_years))
        experience_score = round(max(0.0, min(100.0, exp_ratio * 100.0)), 2)

    # 4. Score global pondéré strictement borné [0, 100]
    overall_score = round(
        max(0.0, min(100.0, (w_skill * skill_score) + (w_sem * semantic_score) + (w_exp * experience_score))),
        2,
    )

    # 5. Synthèse factuelle
    if groq_analysis and groq_analysis.get("factual_summary"):
        factual_summary = f"[Analyse sémantique Groq] {groq_analysis['factual_summary']}"
    else:
        summary_parts = []
        total_req_count = len([s for s in req.skills_requirements if s.is_required])
        matched_req_count = len(
            [s for s in skill_details if s.is_required and s.status in ("matching", "related")]
        )
        summary_parts.append(
            f"[Mode lexical de secours] Le candidat couvre {matched_req_count} sur {total_req_count} compétence(s) requise(s)."
        )
        if missing_required:
            summary_parts.append(f"Compétences requises manquantes : {', '.join(missing_required)}.")
        if related_skills:
            summary_parts.append(f"Compétences proches détectées : {', '.join(related_skills)}.")
        if cand_exp >= req.required_experience_years:
            summary_parts.append(
                f"Expérience déclarée ({cand_exp:g} ans) couvrant l'exigence indicative ({req.required_experience_years:g} ans)."
            )
        else:
            summary_parts.append(
                f"Expérience déclarée ({cand_exp:g} ans) inférieure à l'exigence indicative ({req.required_experience_years:g} ans)."
            )
        summary_parts.append(
            f"Indice consultatif d'adéquation : {overall_score:.1f}% "
            f"(Compétences: {skill_score:.1f}%, Similarité lexicale: {semantic_score:.1f}%, Expérience: {experience_score:.1f}%). "
            "Décision finale réservée au recruteur humain."
        )
        factual_summary = " ".join(summary_parts)

    # 6. Points de vérification RH
    hr_verification_notes: List[str] = []
    if groq_analysis and groq_analysis.get("hr_verification_notes"):
        hr_verification_notes = list(groq_analysis["hr_verification_notes"])
    if not hr_verification_notes:
        if missing_required:
            hr_verification_notes.append(
                f"Vérifier en entretien la maîtrise pratique de : {', '.join(missing_required)}."
            )
        for detail in skill_details:
            if detail.status == "matching" and detail.candidate_level and detail.candidate_level < detail.expected_level:
                hr_verification_notes.append(
                    f"Approfondir le niveau d'autonomie sur '{detail.skill_name}' "
                    f"(validé: {detail.candidate_level}/5, cible: {detail.expected_level}/5)."
                )
        if related_skills:
            hr_verification_notes.append("Évaluer la transférabilité sur les compétences proches identifiées.")
        if not hr_verification_notes:
            hr_verification_notes.append("Profil cohérent avec les critères. Confirmer les réalisations concrètes en entretien.")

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
            "skill_weight": round(w_skill, 4),
            "semantic_weight": round(w_sem, 4),
            "experience_weight": round(w_exp, 4),
        },
        analysis_mode=analysis_mode,
        external_ai_used=external_ai_used,
        mode_notice=mode_notice,
    )
