# -*- coding: utf-8 -*-
import json
from collections import Counter
from odoo import http
from odoo.http import request

class KhdemniDashboardController(http.Controller):

    @http.route('/khdemni/dashboard/stats', type='json', auth='user')
    def get_dashboard_stats(self):
        """Fournit les métriques réelles pour le tableau de bord KHDEMNI — Talent Overview."""
        Candidate = request.env['khdemni.hr.candidate']
        Job = request.env['khdemni.hr.job']
        Match = request.env['khdemni.hr.match']
        JobSkill = request.env['khdemni.hr.job.skill']

        total_candidates = Candidate.search_count([])
        active_jobs = Job.search_count([('active', '=', True)])
        completed_analyses = Match.search_count([])
        review_needed_count = Match.search_count([('hr_decision', 'in', ['pending', 'review_needed'])])

        # Score moyen global
        all_matches = Match.search([])
        if all_matches:
            avg_score = round(sum(all_matches.mapped('overall_score')) / len(all_matches), 1)
        else:
            avg_score = 0.0

        # Répartition du pipeline de recrutement
        stages = [
            ('new', 'Nouveau'),
            ('verified', 'Validé'),
            ('analyzed', 'Analysé IA'),
            ('hr_review', 'Revue RH'),
            ('interview', 'Entretien'),
            ('selected', 'Retenu'),
            ('rejected', 'Non retenu')
        ]
        pipeline_stats = []
        for code, label in stages:
            count = Candidate.search_count([('stage', '=', code)])
            pipeline_stats.append({'stage': code, 'label': label, 'count': count})

        # Compétences les plus demandées
        all_job_skills = JobSkill.search([])
        skill_counter = Counter(all_job_skills.mapped('skill_id.name'))
        top_skills = [{'skill': name, 'count': cnt} for name, cnt in skill_counter.most_common(6)]

        decision_labels = dict(Match._fields['hr_decision'].selection)
        # Activités récentes (derniers matchings pour recherche et filtrage)
        recent_matches = Match.search([], order='write_date desc, id desc', limit=15)
        activities = []
        for m in recent_matches:
            activities.append({
                'id': m.id,
                'candidate_id': m.candidate_id.id,
                'candidate_name': m.candidate_id.name,
                'job_id': m.job_id.id,
                'job_name': m.job_id.name,
                'overall_score': m.overall_score,
                'skill_score': m.skill_score,
                'semantic_score': m.semantic_score,
                'experience_score': m.experience_score,
                'hr_decision': decision_labels.get(m.hr_decision, m.hr_decision),
                'hr_decision_code': m.hr_decision,
                'is_fallback': m.is_fallback,
                'date': m.write_date.strftime('%d/%m/%Y %H:%M') if m.write_date else ''
            })

        return {
            'total_candidates': total_candidates,
            'active_jobs': active_jobs,
            'completed_analyses': completed_analyses,
            'avg_score': avg_score,
            'review_needed_count': review_needed_count,
            'pipeline_stats': pipeline_stats,
            'top_skills': top_skills,
            'recent_activities': activities
        }

    @http.route('/khdemni/candidates/compare', type='json', auth='user')
    def get_candidates_comparison(self, job_id=None, candidate_ids=None):
        """Renvoie les données structurées pour le comparateur côte-à-côte."""
        Job = request.env['khdemni.hr.job']
        Candidate = request.env['khdemni.hr.candidate']
        Match = request.env['khdemni.hr.match']

        if not job_id:
            first_job = Job.search([('active', '=', True)], limit=1)
            job_id = first_job.id if first_job else None

        job = Job.browse(job_id) if job_id else None
        job_data = None
        if job and job.exists():
            job_data = {
                'id': job.id,
                'name': job.name,
                'reference': job.reference,
                'required_experience': job.required_experience_years,
                'required_skills': [s.skill_id.name for s in job.skill_line_ids if s.is_required],
                'preferred_skills': [s.skill_id.name for s in job.skill_line_ids if not s.is_required]
            }

        # Candidats à comparer (max 4 pour clarté visuelle)
        if not candidate_ids:
            if job:
                top_matches = Match.search([('job_id', '=', job.id)], order='overall_score desc', limit=4)
                candidates = top_matches.mapped('candidate_id')
            else:
                candidates = Candidate.search([], limit=4)
        else:
            candidates = Candidate.browse(candidate_ids)

        decision_labels = dict(Match._fields['hr_decision'].selection)
        candidates_data = []
        for cand in candidates:
            match = Match.search([('job_id', '=', job.id), ('candidate_id', '=', cand.id)], limit=1) if job else None

            c_skills = [cs.skill_id.name for cs in cand.skill_line_ids]
            matching_s = [d.skill_name for d in match.skill_detail_ids if d.status == 'matching'] if match else []
            related_s = [d.skill_name for d in match.skill_detail_ids if d.status == 'related'] if match else []
            missing_s = [d.skill_name for d in match.skill_detail_ids if d.status == 'missing'] if match else []

            candidates_data.append({
                'id': cand.id,
                'match_id': match.id if match else None,
                'name': cand.name,
                'reference': cand.reference,
                'current_role': cand.current_role or "Non renseigné",
                'experience_years': cand.experience_years,
                'stage': cand.stage,
                'overall_score': match.overall_score if match else 0.0,
                'skill_score': match.skill_score if match else 0.0,
                'semantic_score': match.semantic_score if match else 0.0,
                'experience_score': match.experience_score if match else 0.0,
                'is_fallback': match.is_fallback if match else False,
                'confirmed_skills': c_skills,
                'matching_skills': matching_s,
                'related_skills': related_s,
                'missing_skills': missing_s,
                'factual_summary': match.factual_summary if match else "Aucune analyse calculée.",
                'hr_verification_notes': match.hr_verification_notes if match else "",
                'hr_decision': decision_labels.get(match.hr_decision, "En attente") if match else "En attente",
                'hr_decision_code': match.hr_decision if match else "pending",
            })

        all_jobs = [{'id': j.id, 'name': f"{j.reference} - {j.name}"} for j in Job.search([])]

        return {
            'selected_job': job_data,
            'candidates': candidates_data,
            'available_jobs': all_jobs
        }

    @http.route('/khdemni/fairness/data', type='json', auth='user')
    def get_fairness_data(self):
        """Renvoie les données pour le laboratoire d'équité algorithmique."""
        Exp = request.env['khdemni.hr.fairness.experiment']
        latest_exp = Exp.search([('status', '=', 'completed')], order='execution_date desc', limit=1)
        
        if not latest_exp:
            # Créer et exécuter une première expérience de référence si aucune n'existe
            latest_exp = Exp.create({
                'name': "Audit d'équité synthétique initial",
                'experiment_type': 'all'
            })
            request.env['khdemni.fairness.engine'].execute_experiment(latest_exp)

        test_cases = []
        for r in latest_exp.result_ids:
            test_cases.append({
                'id': r.id,
                'test_case_name': r.test_case_name,
                'experiment_type': r.experiment_type,
                'profile_a': r.profile_a_desc,
                'profile_b': r.profile_b_desc,
                'score_a': r.score_a,
                'score_b': r.score_b,
                'delta': r.score_delta,
                'is_compliant': r.is_compliant,
                'observation': r.observation
            })

        return {
            'experiment_id': latest_exp.id,
            'name': latest_exp.name,
            'execution_date': latest_exp.execution_date.strftime('%d/%m/%Y %H:%M') if latest_exp.execution_date else '',
            'profiles_tested_count': latest_exp.profiles_tested_count,
            'identity_invariance_rate': latest_exp.identity_invariance_rate,
            'irrelevant_invariance_rate': latest_exp.irrelevant_invariance_rate,
            'wording_resilience_rate': latest_exp.wording_resilience_rate,
            'ranking_stability_rate': latest_exp.ranking_stability_rate,
            'max_score_delta': latest_exp.max_score_delta,
            'mean_score_delta': latest_exp.mean_score_delta,
            'summary_findings': latest_exp.summary_findings,
            'recommendations': latest_exp.recommendations,
            'test_cases': test_cases
        }
