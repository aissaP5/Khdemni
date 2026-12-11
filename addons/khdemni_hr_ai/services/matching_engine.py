# -*- coding: utf-8 -*-
import logging
from odoo import _, api, models
from odoo.exceptions import AccessError, ValidationError

_logger = logging.getLogger(__name__)


class KhdemniMatchingEngine(models.AbstractModel):
    _name = 'khdemni.matching.engine'
    _description = 'Moteur d\'Orchestration de Matching & Explicabilité KHDEMNI'

    @api.model
    def _get_normalized_weights(self):
        params = self.env['ir.config_parameter'].sudo()
        raw_skill = float(params.get_param('khdemni.weight_skill', 70.0))
        raw_sem = float(params.get_param('khdemni.weight_semantic', 20.0))
        raw_exp = float(params.get_param('khdemni.weight_experience', 10.0))

        if raw_skill < 0 or raw_sem < 0 or raw_exp < 0:
            raise ValidationError(_("Les pondérations de matching ne peuvent pas être négatives."))
        total = raw_skill + raw_sem + raw_exp
        if total <= 0:
            raise ValidationError(_("La somme des pondérations de matching doit être strictement positive."))

        return raw_skill / total, raw_sem / total, raw_exp / total

    @api.model
    def build_structured_candidate_summary(self, candidate):
        """
        Construit une synthèse professionnelle structurée et anonymisée.
        Ne transmet JAMAIS le texte brut complet du CV ni les nom/prénom/coordonnées,
        ni les informations pré-remplies par l'IA non encore confirmées par un recruteur.
        """
        if getattr(candidate, 'profile_info_status', 'confirmed') == 'pending':
            return ""
        parts = []
        if candidate.current_role:
            parts.append(f"Poste actuel : {candidate.current_role}")
        if candidate.education:
            parts.append(f"Formation : {candidate.education}")
        if candidate.languages:
            parts.append(f"Langues : {candidate.languages}")
        if candidate.professional_summary:
            parts.append(f"Synthèse validée : {candidate.professional_summary}")
        return ". ".join(parts).strip()

    @api.model
    def compute_single_match(self, job, candidate, match_record=None):
        """
        Orchestre le matching entre un poste et un candidat.
        N'utilise que les compétences validées par le recruteur et les informations
        professionnelles structurées (jamais le CV brut complet ni le nom).
        """
        if not self.env.su and not self.env.user.has_group('khdemni_hr_ai.group_khdemni_user'):
            raise AccessError(_("Vous n'avez pas les droits nécessaires pour lancer un calcul de matching."))

        w_skill, w_sem, w_exp = self._get_normalized_weights()

        skills_req = [
            {
                'name': line.skill_id.name,
                'is_required': bool(line.is_required),
                'weight': max(0.1, float(line.importance_weight or 1.0)),
                'expected_level': int(line.expected_level or 3),
                'synonyms': line.skill_id.get_synonyms_list(),
            }
            for line in job.skill_line_ids
        ]

        # Ne prendre en compte QUE les compétences explicitement validées par le recruteur
        validated_lines = candidate.skill_line_ids.filtered(
            lambda cs: cs.validation_status == 'validated' and cs.proficiency_level
        )
        cand_skills = [
            {
                'name': cs.skill_id.name,
                'level': int(cs.proficiency_level),
                'experience_years': max(0.0, float(cs.years_of_experience or 0.0)),
            }
            for cs in validated_lines
        ]

        job_spec = {
            'job_title': job.name or "",
            'job_description': f"{job.description or ''} {job.responsibilities or ''}".strip(),
            'required_experience_years': max(0.0, float(job.required_experience_years or 0.0)),
            'skills_requirements': skills_req,
        }
        cand_exp = 0.0 if getattr(candidate, 'profile_info_status', 'confirmed') == 'pending' else max(0.0, float(candidate.experience_years or 0.0))
        cand_spec = {
            'candidate_id': candidate.id,
            'candidate_reference': candidate.reference or "",
            'candidate_summary': self.build_structured_candidate_summary(candidate),
            'candidate_experience_years': cand_exp,
            'candidate_skills': cand_skills,
        }

        ai_data, is_fallback, fallback_reason, analysis_mode, external_ai_used, mode_notice = (
            self.evaluate_match_payload(job_spec, cand_spec, (w_skill, w_sem, w_exp))
        )

        if not is_fallback:
            match_vals = self._prepare_match_vals_from_ai(ai_data, w_skill, w_sem, w_exp)
        else:
            match_vals = self._prepare_match_vals_from_local(ai_data, w_skill, w_sem, w_exp)

        match_vals.update({
            'is_fallback': is_fallback,
            'fallback_reason': fallback_reason,
            'analysis_mode': analysis_mode,
            'external_ai_used': external_ai_used,
            'mode_notice': mode_notice,
        })

        if match_record:
            match_record.skill_detail_ids.unlink()
            match_record.write(match_vals)
            res_match = match_record
        else:
            existing = self.env['khdemni.hr.match'].search([
                ('job_id', '=', job.id),
                ('candidate_id', '=', candidate.id),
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

        for d in ai_data.get('skill_details', []):
            self.env['khdemni.hr.match.skill.detail'].create({
                'match_id': res_match.id,
                'skill_name': d.get('skill_name', ''),
                'status': d.get('status', 'missing'),
                'is_required': bool(d.get('is_required', True)),
                'importance_weight': float(d.get('importance_weight', 1.0)),
                'candidate_level': d.get('candidate_level') or 0,
                'expected_level': int(d.get('expected_level', 3)),
                'similarity_score': float(d.get('similarity_score', 0.0)),
                'notes': d.get('notes', ''),
            })

        if candidate.stage in ('new', 'analysis_pending', 'verified'):
            candidate.write({'stage': 'analyzed'})

        return res_match

    @api.model
    def evaluate_match_payload(self, job_spec, cand_spec, weights=None):
        """
        Point d'entrée unifié utilisé par le matching réel et le Fairness Lab.
        Exécute le microservice IA (Groq ou repli lexical FastAPI) ou, si injoignable,
        le moteur de repli local déterministe Odoo.
        Retourne (result_dict, is_fallback, fallback_reason, analysis_mode, external_ai_used, mode_notice).
        """
        if weights is None:
            w_skill, w_sem, w_exp = self._get_normalized_weights()
        else:
            w_skill, w_sem, w_exp = weights

        payload = {
            'job_title': job_spec.get('job_title', ''),
            'job_description': job_spec.get('job_description', ''),
            'required_experience_years': max(0.0, float(job_spec.get('required_experience_years', 1.0))),
            'skills_requirements': job_spec.get('skills_requirements', []),
            'candidate_id': int(cand_spec.get('candidate_id', 0)),
            'candidate_reference': cand_spec.get('candidate_reference', ''),
            'candidate_summary': cand_spec.get('candidate_summary', ''),
            'candidate_experience_years': max(0.0, float(cand_spec.get('candidate_experience_years', 0.0))),
            'candidate_skills': cand_spec.get('candidate_skills', []),
            'weights': {
                'skill_weight': w_skill,
                'semantic_weight': w_sem,
                'experience_weight': w_exp,
            },
        }

        ai_client = self.env['khdemni.ai.client'].get_client()
        success, ai_data, err_msg = ai_client.explain_match(payload)
        if success and isinstance(ai_data, dict):
            mode = ai_data.get('analysis_mode', 'lexical_fallback')
            ext_used = bool(ai_data.get('external_ai_used', mode == 'groq_llm'))
            is_fb = (mode != 'groq_llm')
            fb_reason = ai_data.get('mode_notice', '') if is_fb else False
            return ai_data, is_fb, fb_reason, mode, ext_used, ai_data.get('mode_notice', '')

        _logger.info("AI service unavailable (%s). Executing deterministic Odoo fallback.", err_msg)
        local_data = self._compute_rule_based_fallback_from_specs(job_spec, cand_spec, w_skill, w_sem, w_exp)
        fb_reason = f"Microservice IA indisponible ({err_msg}). Calcul déterministe local Odoo (Jaccard lexical)."
        return local_data, True, fb_reason, 'odoo_fallback', False, fb_reason

    def _prepare_match_vals_from_ai(self, ai_data, w_skill, w_sem, w_exp):
        return {
            'overall_score': max(0.0, min(100.0, float(ai_data.get('overall_score', 0.0)))),
            'skill_score': max(0.0, min(100.0, float(ai_data.get('skill_score', 0.0)))),
            'semantic_score': max(0.0, min(100.0, float(ai_data.get('semantic_score', 0.0)))),
            'experience_score': max(0.0, min(100.0, float(ai_data.get('experience_score', 0.0)))),
            'matching_skills_text': "\n".join([f"✓ {s}" for s in ai_data.get('matching_skills', [])]),
            'related_skills_text': "\n".join([f"≈ {s}" for s in ai_data.get('related_skills', [])]),
            'missing_required_text': "\n".join([f"✗ {s}" for s in ai_data.get('missing_required_skills', [])]),
            'missing_preferred_text': "\n".join([f"○ {s}" for s in ai_data.get('missing_preferred_skills', [])]),
            'factual_summary': ai_data.get('factual_summary', ''),
            'hr_verification_notes': "\n".join([f"• {n}" for n in ai_data.get('hr_verification_notes', [])]),
            'weight_skill': round(w_skill, 4),
            'weight_semantic': round(w_sem, 4),
            'weight_experience': round(w_exp, 4),
            'algorithm_version': ai_data.get('algorithm_version', 'khdemni-v1.1-hybrid'),
        }

    def _prepare_match_vals_from_local(self, data, w_skill, w_sem, w_exp):
        return self._prepare_match_vals_from_ai(data, w_skill, w_sem, w_exp)

    def _compute_rule_based_fallback_from_specs(self, job_spec, cand_spec, w_skill, w_sem, w_exp):
        """Calcul déterministe local Odoo (règles métier + similarité lexicale Jaccard)."""
        cand_skills = {
            (cs.get('name') or '').lower().strip(): cs
            for cs in cand_spec.get('candidate_skills', [])
            if cs.get('name')
        }

        matching_skills = []
        related_skills = []
        missing_required = []
        missing_preferred = []
        skill_details = []

        total_weight = 0.0
        acc_skill_score = 0.0

        for req in job_spec.get('skills_requirements', []):
            weight = max(0.1, float(req.get('weight', 1.0)))
            total_weight += weight
            req_name = req.get('name', '')
            req_name_lower = req_name.lower().strip()
            synonyms = [s.lower().strip() for s in req.get('synonyms', []) if s]
            is_required = bool(req.get('is_required', True))
            exp_lvl = max(1, int(req.get('expected_level', 3)))

            matched = None
            sim_score = 0.0
            status = 'missing'
            notes = ""

            if req_name_lower in cand_skills:
                matched = cand_skills[req_name_lower]
                sim_score = 1.0
                status = 'matching'
                matching_skills.append(req_name)
            else:
                for syn in synonyms:
                    if syn in cand_skills:
                        matched = cand_skills[syn]
                        sim_score = 0.95
                        status = 'matching'
                        matching_skills.append(f"{req_name} (via {syn})")
                        break

            if status == 'missing':
                if is_required:
                    missing_required.append(req_name)
                    notes = "Compétence requise manquante du profil validé."
                else:
                    missing_preferred.append(req_name)
                    notes = "Compétence souhaitée manquante."
                level_factor = 0.0
                c_level = None
            else:
                c_level = int(matched.get('level') or 3)
                level_ratio = min(1.0, c_level / exp_lvl)
                level_factor = (0.70 * sim_score) + (0.30 * level_ratio)
                notes = f"Niveau validé ({c_level}/5)."

            acc_skill_score += (weight * level_factor)
            skill_details.append({
                'skill_name': req_name,
                'status': status,
                'is_required': is_required,
                'importance_weight': round(weight, 2),
                'candidate_level': c_level,
                'expected_level': exp_lvl,
                'similarity_score': round(sim_score, 4),
                'notes': notes,
            })

        skill_score = (acc_skill_score / total_weight * 100.0) if total_weight > 0 else 0.0
        if missing_required:
            skill_score = max(0.0, skill_score - min(25.0, len(missing_required) * 5.0))
        skill_score = round(max(0.0, min(100.0, skill_score)), 2)

        # Similarité lexicale Jaccard pure (bornée [0, 100], sans facteur multiplicatif artificiel)
        job_tokens = set(f"{job_spec.get('job_title', '')} {job_spec.get('job_description', '')}".lower().split())
        cand_tokens = set(
            f"{cand_spec.get('candidate_summary', '')} {' '.join(cand_skills.keys())}".lower().split()
        )
        intersection = job_tokens.intersection(cand_tokens)
        union = job_tokens.union(cand_tokens)
        jaccard = (len(intersection) / len(union)) if union else 0.0
        semantic_score = round(max(0.0, min(100.0, jaccard * 100.0)), 2)

        req_exp = max(0.0, float(job_spec.get('required_experience_years', 0.0)))
        cand_exp = max(0.0, float(cand_spec.get('candidate_experience_years', 0.0)))
        if req_exp <= 0.0:
            experience_score = 100.0
        else:
            experience_score = round(max(0.0, min(100.0, min(1.0, cand_exp / req_exp) * 100.0)), 2)

        overall_score = round(
            max(0.0, min(100.0, (w_skill * skill_score) + (w_sem * semantic_score) + (w_exp * experience_score))),
            2,
        )

        factual_summary = (
            f"[Mode secours local Odoo - Jaccard lexical] Le candidat valide {len(matching_skills)} compétence(s) "
            f"sur {len(job_spec.get('skills_requirements', []))}. "
            f"Manquants requis : {', '.join(missing_required) if missing_required else 'Aucun'}. "
            f"Expérience : {cand_exp:g} an(s) pour {req_exp:g} an(s) requis. "
            f"Indice consultatif d'adéquation : {overall_score:.1f}% (ne constitue pas une probabilité d'embauche). "
            "Décision finale réservée au recruteur humain."
        )

        return {
            'overall_score': overall_score,
            'skill_score': skill_score,
            'semantic_score': semantic_score,
            'experience_score': experience_score,
            'matching_skills': matching_skills,
            'related_skills': related_skills,
            'missing_required_skills': missing_required,
            'missing_preferred_skills': missing_preferred,
            'skill_details': skill_details,
            'factual_summary': factual_summary,
            'hr_verification_notes': [
                "Vérifier en entretien la maîtrise pratique des compétences manquantes ou non attestées."
            ],
            'algorithm_version': 'khdemni-v1.1-odoo-fallback',
        }

    def _compute_rule_based_fallback(self, job, candidate, w_skill, w_sem, w_exp):
        """Wrapper rétrocompatible pour les tests existants."""
        skills_req = [
            {
                'name': req.skill_id.name,
                'is_required': bool(req.is_required),
                'weight': max(0.1, float(req.importance_weight or 1.0)),
                'expected_level': int(req.expected_level or 3),
                'synonyms': req.skill_id.get_synonyms_list(),
            }
            for req in job.skill_line_ids
        ]
        validated_lines = candidate.skill_line_ids.filtered(
            lambda cs: cs.validation_status == 'validated' and cs.proficiency_level
        )
        cand_skills = [
            {
                'name': cs.skill_id.name,
                'level': int(cs.proficiency_level),
                'experience_years': max(0.0, float(cs.years_of_experience or 0.0)),
            }
            for cs in validated_lines
        ]
        job_spec = {
            'job_title': job.name or "",
            'job_description': f"{job.description or ''} {job.responsibilities or ''}".strip(),
            'required_experience_years': max(0.0, float(job.required_experience_years or 0.0)),
            'skills_requirements': skills_req,
        }
        cand_exp = 0.0 if getattr(candidate, 'profile_info_status', 'confirmed') == 'pending' else max(0.0, float(candidate.experience_years or 0.0))
        cand_spec = {
            'candidate_id': candidate.id,
            'candidate_reference': candidate.reference or "",
            'candidate_summary': self.build_structured_candidate_summary(candidate),
            'candidate_experience_years': cand_exp,
            'candidate_skills': cand_skills,
        }
        res = self._compute_rule_based_fallback_from_specs(job_spec, cand_spec, w_skill, w_sem, w_exp)
        vals = self._prepare_match_vals_from_local(res, w_skill, w_sem, w_exp)
        vals['_fallback_details'] = res['skill_details']
        return vals
