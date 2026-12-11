# -*- coding: utf-8 -*-
from collections import Counter
from odoo import _, http
from odoo.exceptions import AccessError
from odoo.http import request


class KhdemniDashboardController(http.Controller):

    def _ensure_khdemni_user(self):
        if not request.env.user.has_group('khdemni_hr_ai.group_khdemni_user'):
            raise AccessError(_("Accès refusé : vous devez appartenir à un groupe KHDEMNI autorisé."))

    def _is_khdemni_manager(self):
        return request.env.user.has_group('khdemni_hr_ai.group_khdemni_manager')

    @http.route('/khdemni/dashboard/stats', type='json', auth='user')
    def get_dashboard_stats(self):
        """Fournit les métriques réelles pour le tableau de bord KHDEMNI — Talent Overview."""
        self._ensure_khdemni_user()

        Candidate = request.env['khdemni.hr.candidate']
        Job = request.env['khdemni.hr.job']
        Match = request.env['khdemni.hr.match']
        JobSkill = request.env['khdemni.hr.job.skill']

        Candidate.check_access('read')
        Job.check_access('read')
        Match.check_access('read')

        total_candidates = Candidate.search_count([])
        active_jobs = Job.search_count([('active', '=', True)])
        completed_analyses = Match.search_count([])
        review_needed_count = Match.search_count([('hr_decision', 'in', ['pending', 'review_needed'])])

        all_matches = Match.search([])
        if all_matches:
            avg_score = round(sum(all_matches.mapped('overall_score')) / len(all_matches), 1)
        else:
            avg_score = 0.0

        stages = [
            ('new', 'Nouveau'),
            ('verified', 'Validé'),
            ('analyzed', 'Analysé IA'),
            ('hr_review', 'Revue RH'),
            ('interview', 'Entretien'),
            ('selected', 'Retenu'),
            ('rejected', 'Non retenu'),
        ]
        pipeline_stats = []
        for code, label in stages:
            count = Candidate.search_count([('stage', '=', code)])
            pipeline_stats.append({'stage': code, 'label': label, 'count': count})

        all_job_skills = JobSkill.search([])
        skill_counter = Counter(all_job_skills.mapped('skill_id.name'))
        top_skills = [{'skill': name, 'count': cnt} for name, cnt in skill_counter.most_common(6)]

        decision_labels = dict(Match._fields['hr_decision'].selection)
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
                'analysis_mode': m.analysis_mode,
                'date': m.write_date.strftime('%d/%m/%Y %H:%M') if m.write_date else '',
            })

        return {
            'total_candidates': total_candidates,
            'active_jobs': active_jobs,
            'completed_analyses': completed_analyses,
            'avg_score': avg_score,
            'review_needed_count': review_needed_count,
            'pipeline_stats': pipeline_stats,
            'top_skills': top_skills,
            'recent_activities': activities,
            'is_manager': self._is_khdemni_manager(),
        }

    @http.route('/khdemni/candidates/compare', type='json', auth='user')
    def get_candidates_comparison(self, job_id=None, candidate_ids=None):
        """Renvoie les données structurées pour le comparateur côte-à-côte."""
        self._ensure_khdemni_user()

        Job = request.env['khdemni.hr.job']
        Candidate = request.env['khdemni.hr.candidate']
        Match = request.env['khdemni.hr.match']

        Job.check_access('read')
        Candidate.check_access('read')
        Match.check_access('read')

        if job_id is not None:
            try:
                job_id = int(job_id)
            except (TypeError, ValueError):
                job_id = None

        if not job_id:
            first_job = Job.search([('active', '=', True)], limit=1)
            job_id = first_job.id if first_job else None

        job = Job.browse(job_id) if job_id else None
        if job and job.exists():
            job.check_access('read')
        job_data = None
        if job and job.exists():
            job_data = {
                'id': job.id,
                'name': job.name,
                'reference': job.reference,
                'required_experience': job.required_experience_years,
                'required_skills': [s.skill_id.name for s in job.skill_line_ids if s.is_required],
                'preferred_skills': [s.skill_id.name for s in job.skill_line_ids if not s.is_required],
            }

        if not candidate_ids:
            if job and job.exists():
                top_matches = Match.search([('job_id', '=', job.id)], order='overall_score desc', limit=4)
                candidates = top_matches.mapped('candidate_id')
            else:
                candidates = Candidate.search([], limit=4)
        else:
            if not isinstance(candidate_ids, list):
                candidate_ids = []
            safe_ids = [int(cid) for cid in candidate_ids if isinstance(cid, int) or str(cid).isdigit()][:10]
            candidates = Candidate.search([('id', 'in', safe_ids)])

        decision_labels = dict(Match._fields['hr_decision'].selection)
        candidates_data = []
        for cand in candidates:
            match = Match.search([('job_id', '=', job.id), ('candidate_id', '=', cand.id)], limit=1) if (job and job.exists()) else None

            c_skills = [
                cs.skill_id.name
                for cs in cand.skill_line_ids.filtered(lambda s: s.validation_status == 'validated')
            ]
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
                'analysis_mode': match.analysis_mode if match else 'odoo_fallback',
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
            'available_jobs': all_jobs,
            'is_manager': self._is_khdemni_manager(),
        }

    @http.route('/khdemni/fairness/data', type='json', auth='user')
    def get_fairness_data(self, experiment_type=None):
        """Renvoie les données réelles du banc d'essai synthétique Fairness Lab."""
        self._ensure_khdemni_user()
        is_manager = self._is_khdemni_manager()

        Exp = request.env['khdemni.hr.fairness.experiment']
        Exp.check_access('read')

        domain = [('status', '=', 'completed')]
        if experiment_type and experiment_type in (
            'all', 'exp1_identity', 'exp2_irrelevant', 'exp3_wording', 'exp4_ranking'
        ):
            domain.append(('experiment_type', '=', experiment_type))

        latest_exp = Exp.search(domain, order='execution_date desc, id desc', limit=1)

        if not latest_exp and is_manager:
            latest_exp = Exp.create({
                'name': "Audit synthétique initial",
                'experiment_type': experiment_type if experiment_type in (
                    'all', 'exp1_identity', 'exp2_irrelevant', 'exp3_wording', 'exp4_ranking'
                ) else 'all',
            })
            request.env['khdemni.fairness.engine'].execute_experiment(latest_exp)

        if not latest_exp:
            return {
                'experiment_id': None,
                'name': "Aucune campagne exécutée",
                'experiment_type': 'all',
                'execution_date': '',
                'engine_mode': '',
                'algorithm_version': '',
                'config_snapshot': '',
                'profiles_tested_count': 0,
                'pairs_tested_count': 0,
                'identity_invariance_rate': 0.0,
                'irrelevant_invariance_rate': 0.0,
                'wording_resilience_rate': 0.0,
                'ranking_stability_rate': 0.0,
                'kendall_tau': 0.0,
                'max_score_delta': 0.0,
                'mean_score_delta': 0.0,
                'summary_findings': "Aucune campagne n'a encore été exécutée par un Responsable RH.",
                'recommendations': "",
                'test_cases': [],
                'is_manager': is_manager,
            }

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
                'engine_mode': r.engine_mode or '',
                'observation': r.observation,
            })

        return {
            'experiment_id': latest_exp.id,
            'name': latest_exp.name,
            'experiment_type': latest_exp.experiment_type,
            'execution_date': latest_exp.execution_date.strftime('%d/%m/%Y %H:%M') if latest_exp.execution_date else '',
            'engine_mode': latest_exp.engine_mode or '',
            'algorithm_version': latest_exp.algorithm_version or '',
            'config_snapshot': latest_exp.config_snapshot or '',
            'profiles_tested_count': latest_exp.profiles_tested_count,
            'pairs_tested_count': latest_exp.pairs_tested_count,
            'identity_invariance_rate': latest_exp.identity_invariance_rate,
            'irrelevant_invariance_rate': latest_exp.irrelevant_invariance_rate,
            'wording_resilience_rate': latest_exp.wording_resilience_rate,
            'ranking_stability_rate': latest_exp.ranking_stability_rate,
            'kendall_tau': latest_exp.kendall_tau,
            'max_score_delta': latest_exp.max_score_delta,
            'mean_score_delta': latest_exp.mean_score_delta,
            'summary_findings': latest_exp.summary_findings,
            'recommendations': latest_exp.recommendations,
            'test_cases': test_cases,
            'is_manager': is_manager,
        }
