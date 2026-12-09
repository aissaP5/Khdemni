# -*- coding: utf-8 -*-
import logging
from odoo import models, api, _

_logger = logging.getLogger(__name__)

class KhdemniMatchingEngine(models.AbstractModel):
    _name = 'khdemni.matching.engine'
    _description = 'Moteur d\'Orchestration de Matching & Explicabilité KHDEMNI'

    @api.model
    def compute_single_match(self, job, candidate, match_record=None):
        """
        Orchestre le matching entre un poste et un candidat.
        Appelle le microservice IA ou applique le repli déterministe certifié.
        """
        ai_client = self.env['khdemni.ai.client'].get_client()
        
        # Récupération des pondérations configurées
        params = self.env['ir.config_parameter'].sudo()
        w_skill = float(params.get_param('khdemni.weight_skill', 70.0)) / 100.0
        w_sem = float(params.get_param('khdemni.weight_semantic', 20.0)) / 100.0
        w_exp = float(params.get_param('khdemni.weight_experience', 10.0)) / 100.0

        # Construction du payload pour l'IA
        skills_req = []
        for line in job.skill_line_ids:
            skills_req.append({
                'name': line.skill_id.name,
                'is_required': line.is_required,
                'weight': line.importance_weight,
                'expected_level': int(line.expected_level or 3),
                'synonyms': line.skill_id.get_synonyms_list()
            })

        cand_skills = []
        for cs in candidate.skill_line_ids:
            cand_skills.append({
                'name': cs.skill_id.name,
                'level': int(cs.proficiency_level or 3),
                'experience_years': cs.years_of_experience
            })

        payload = {
            'job_title': job.name or "",
            'job_description': f"{job.description or ''} {job.responsibilities or ''}",
            'required_experience_years': job.required_experience_years or 1.0,
            'skills_requirements': skills_req,
            'candidate_id': candidate.id,
            'candidate_reference': candidate.reference or "",
            'candidate_summary': f"{candidate.current_role or ''}. {candidate.professional_summary or ''}. {candidate.cv_text or ''}",
            'candidate_experience_years': candidate.experience_years or 0.0,
            'candidate_skills': cand_skills,
            'weights': {
                'skill_weight': w_skill,
                'semantic_weight': w_sem,
                'experience_weight': w_exp
            }
        }

        # Tentative d'appel au microservice IA
        success, ai_data, err_msg = ai_client.explain_match(payload)
        
        if success and ai_data:
            match_vals = self._prepare_match_vals_from_ai(job, candidate, ai_data, w_skill, w_sem, w_exp)
            is_fallback = False
            fallback_reason = False
        else:
            _logger.info(f"AI service unavailable ({err_msg}). Executing rule-based fallback matching.")
            match_vals = self._compute_rule_based_fallback(job, candidate, w_skill, w_sem, w_exp)
            is_fallback = True
            fallback_reason = f"Microservice IA indisponible ({err_msg}). Calcul certifié par règles métier déterministes."

        match_vals.update({
            'is_fallback': is_fallback,
            'fallback_reason': fallback_reason,
        })

        # Enregistrement ou mise à jour du match
        if match_record:
            match_record.skill_detail_ids.unlink()
            match_record.write(match_vals)
            res_match = match_record
        else:
            existing = self.env['khdemni.hr.match'].search([
                ('job_id', '=', job.id),
                ('candidate_id', '=', candidate.id)
            ], limit=1)
            if existing:
                existing.skill_detail_ids.unlink()
                existing.write(match_vals)
                res_match = existing
            else:
                match_vals.update({
                    'job_id': job.id,
                    'candidate_id': candidate.id,
                })
                res_match = self.env['khdemni.hr.match'].create(match_vals)

        # Création des lignes de détails par compétence
        details = ai_data.get('skill_details', []) if (success and ai_data) else match_vals.get('_fallback_details', [])
        for d in details:
            self.env['khdemni.hr.match.skill.detail'].create({
                'match_id': res_match.id,
                'skill_name': d.get('skill_name', ''),
                'status': d.get('status', 'missing'),
                'is_required': d.get('is_required', True),
                'importance_weight': d.get('importance_weight', 1.0),
                'candidate_level': d.get('candidate_level') or 0,
                'expected_level': d.get('expected_level', 3),
                'similarity_score': d.get('similarity_score', 0.0),
                'notes': d.get('notes', '')
            })

        # Mise à jour du statut du candidat si nouveau
        if candidate.stage in ('new', 'analysis_pending'):
            candidate.write({'stage': 'analyzed'})

        return res_match

    def _prepare_match_vals_from_ai(self, job, candidate, ai_data, w_skill, w_sem, w_exp):
        return {
            'overall_score': ai_data.get('overall_score', 0.0),
            'skill_score': ai_data.get('skill_score', 0.0),
            'semantic_score': ai_data.get('semantic_score', 0.0),
            'experience_score': ai_data.get('experience_score', 0.0),
            'matching_skills_text': "\n".join([f"✓ {s}" for s in ai_data.get('matching_skills', [])]),
            'related_skills_text': "\n".join([f"≈ {s}" for s in ai_data.get('related_skills', [])]),
            'missing_required_text': "\n".join([f"✗ {s}" for s in ai_data.get('missing_required_skills', [])]),
            'missing_preferred_text': "\n".join([f"○ {s}" for s in ai_data.get('missing_preferred_skills', [])]),
            'factual_summary': ai_data.get('factual_summary', ''),
            'hr_verification_notes': "\n".join([f"• {n}" for n in ai_data.get('hr_verification_notes', [])]),
            'weight_skill': w_skill,
            'weight_semantic': w_sem,
            'weight_experience': w_exp,
            'algorithm_version': ai_data.get('algorithm_version', 'khdemni-v1-hybrid')
        }

    def _compute_rule_based_fallback(self, job, candidate, w_skill, w_sem, w_exp):
        """Calcul déterministe certifié en cas d'absence de microservice IA."""
        cand_skills = {cs.skill_id.name.lower(): cs for cs in candidate.skill_line_ids}
        
        matching_skills = []
        related_skills = []
        missing_required = []
        missing_preferred = []
        fallback_details = []

        total_weight = 0.0
        acc_skill_score = 0.0

        for req in job.skill_line_ids:
            weight = max(0.5, req.importance_weight)
            total_weight += weight
            req_name_lower = req.skill_id.name.lower()
            synonyms = req.skill_id.get_synonyms_list()

            matched = None
            sim_score = 0.0
            status = 'missing'
            notes = ""

            if req_name_lower in cand_skills:
                matched = cand_skills[req_name_lower]
                sim_score = 1.0
                status = 'matching'
                matching_skills.append(req.skill_id.name)
            else:
                for syn in synonyms:
                    if syn in cand_skills:
                        matched = cand_skills[syn]
                        sim_score = 0.95
                        status = 'matching'
                        matching_skills.append(f"{req.skill_id.name} (via {syn})")
                        break

            if status == 'missing':
                if req.is_required:
                    missing_required.append(req.skill_id.name)
                    notes = "Compétence requise manquante."
                else:
                    missing_preferred.append(req.skill_id.name)
                    notes = "Compétence souhaitée manquante."
                level_factor = 0.0
                c_level = None
            else:
                c_level = int(matched.proficiency_level or 3)
                exp_lvl = int(req.expected_level or 3)
                level_ratio = min(1.0, c_level / exp_lvl)
                level_factor = (0.70 * sim_score) + (0.30 * level_ratio)
                notes = f"Niveau validé ({c_level}/5)."

            acc_skill_score += (weight * level_factor)
            fallback_details.append({
                'skill_name': req.skill_id.name,
                'status': status,
                'is_required': req.is_required,
                'importance_weight': weight,
                'candidate_level': c_level,
                'expected_level': int(req.expected_level or 3),
                'similarity_score': sim_score,
                'notes': notes
            })

        skill_score = (acc_skill_score / total_weight * 100.0) if total_weight > 0 else 0.0
        if missing_required:
            skill_score = max(0.0, skill_score - min(25.0, len(missing_required) * 5.0))
        skill_score = round(skill_score, 1)

        # Similarité lexicale Jaccard / bag of words
        job_tokens = set(f"{job.name} {job.description}".lower().split())
        cand_tokens = set(f"{candidate.current_role} {candidate.professional_summary} {' '.join(cand_skills.keys())}".lower().split())
        intersection = job_tokens.intersection(cand_tokens)
        union = job_tokens.union(cand_tokens)
        jaccard = (len(intersection) / len(union)) if union else 0.0
        semantic_score = round(min(100.0, jaccard * 180.0), 1)

        # Expérience
        req_exp = max(0.5, job.required_experience_years)
        cand_exp = max(0.0, candidate.experience_years)
        experience_score = round(min(1.0, cand_exp / req_exp) * 100.0, 1)

        overall_score = round((w_skill * skill_score) + (w_sem * semantic_score) + (w_exp * experience_score), 1)

        factual_summary = (
            f"[Mode secours règles métier] Le candidat valide {len(matching_skills)} compétences sur {len(job.skill_line_ids)}. "
            f"Manquants requis : {', '.join(missing_required) if missing_required else 'Aucun'}. "
            f"Expérience : {cand_exp} an(s) pour {req_exp} an(s) requis. "
            f"Score global d'adéquation : {overall_score}%. Décision finale soumise à l'arbitrage humain RH."
        )

        return {
            'overall_score': overall_score,
            'skill_score': skill_score,
            'semantic_score': semantic_score,
            'experience_score': experience_score,
            'matching_skills_text': "\n".join([f"✓ {s}" for s in matching_skills]),
            'related_skills_text': "\n".join([f"≈ {s}" for s in related_skills]),
            'missing_required_text': "\n".join([f"✗ {s}" for s in missing_required]),
            'missing_preferred_text': "\n".join([f"○ {s}" for s in missing_preferred]),
            'factual_summary': factual_summary,
            'hr_verification_notes': "• Valider en entretien les compétences techniques non attestées.",
            'weight_skill': w_skill,
            'weight_semantic': w_sem,
            'weight_experience': w_exp,
            'algorithm_version': 'khdemni-v1-fallback-rules',
            '_fallback_details': fallback_details
        }
