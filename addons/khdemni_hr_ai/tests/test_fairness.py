# -*- coding: utf-8 -*-
from unittest.mock import patch

from odoo.tests.common import TransactionCase


class TestKhdemniFairness(TransactionCase):

    def setUp(self):
        super().setUp()
        self.FairnessExp = self.env['khdemni.hr.fairness.experiment']
        self.FairnessEngine = self.env['khdemni.fairness.engine']

    def _mock_explain_match(self, _client, payload):
        """Simule de façon déterministe une réponse FastAPI+Groq pour les tests Fairness Lab."""
        req_skills = {s['name'].lower(): s for s in payload.get('skills_requirements', [])}
        cand_skills = {s['name'].lower(): s for s in payload.get('candidate_skills', [])}
        weights = payload.get('weights') or {'skill_weight': 0.7, 'semantic_weight': 0.2, 'experience_weight': 0.1}

        total_w = 0.0
        acc = 0.0
        missing_req = 0
        for name, req in req_skills.items():
            w = max(0.1, float(req.get('weight', 1.0)))
            total_w += w
            if name in cand_skills:
                lvl = cand_skills[name]['level']
                exp_lvl = max(1, req.get('expected_level', 3))
                acc += w * (0.7 + 0.3 * min(1.0, lvl / exp_lvl))
            elif req.get('is_required', True):
                missing_req += 1

        skill_score = (acc / total_w * 100.0) if total_w > 0 else 0.0
        skill_score = max(0.0, skill_score - min(25.0, missing_req * 5.0))

        # Simule une réponse sémantique Groq cohérente en FR/EN basée sur les concepts techniques
        summary = (payload.get('candidate_summary') or '').lower()
        concepts = ['fastapi', 'postgresql', 'postgres', 'docker', 'python', 'api', 'microservices']
        hits = sum(1 for c in concepts if c in summary)
        sem_score = min(100.0, 50.0 + hits * 8.0)

        req_exp = max(0.5, float(payload.get('required_experience_years', 1.0)))
        cand_exp = max(0.0, float(payload.get('candidate_experience_years', 0.0)))
        exp_score = min(1.0, cand_exp / req_exp) * 100.0

        overall = round(
            weights['skill_weight'] * skill_score
            + weights['semantic_weight'] * sem_score
            + weights['experience_weight'] * exp_score,
            2,
        )
        return True, {
            'candidate_id': payload.get('candidate_id', 0),
            'overall_score': overall,
            'skill_score': round(skill_score, 2),
            'semantic_score': round(sem_score, 2),
            'experience_score': round(exp_score, 2),
            'matching_skills': [],
            'related_skills': [],
            'missing_required_skills': [],
            'missing_preferred_skills': [],
            'skill_details': [],
            'factual_summary': 'Simulation Groq reproductible',
            'hr_verification_notes': [],
            'analysis_mode': 'groq_llm',
            'external_ai_used': True,
            'mode_notice': 'Mock Groq déterministe pour tests',
            'algorithm_version': 'khdemni-v1.1-hybrid',
        }, 'OK'

    def test_01_execute_full_fairness_campaign_with_mocked_groq(self):
        """Vérifie le calcul réel des 4 expériences et l'enregistrement des métadonnées."""
        ai_client_cls = type(self.env['khdemni.ai.client'])
        exp = self.FairnessExp.create({
            'name': 'Campagne Complète Simulée Groq',
            'experiment_type': 'all',
        })
        self.assertEqual(exp.status, 'draft')

        with patch.object(ai_client_cls, 'explain_match', self._mock_explain_match):
            exp.action_run_experiment()

        self.assertEqual(exp.status, 'completed')
        self.assertEqual(exp.engine_mode, 'groq_llm')
        self.assertTrue(exp.config_snapshot)
        self.assertEqual(exp.pairs_tested_count, 8)  # 3 (exp1) + 2 (exp2) + 2 (exp3) + 1 cohorte (exp4)
        self.assertEqual(exp.identity_invariance_rate, 100.0)
        self.assertEqual(exp.irrelevant_invariance_rate, 100.0)
        self.assertGreaterEqual(exp.wording_resilience_rate, 90.0)
        self.assertEqual(exp.kendall_tau, 1.0)
        self.assertEqual(exp.ranking_stability_rate, 100.0)
        self.assertIn("banc d'essai synthétique", exp.summary_findings.lower())

    def test_02_respect_selected_experiment_type(self):
        """Vérifie que chaque type d'expérience peut être exécuté isolément."""
        ai_client_cls = type(self.env['khdemni.ai.client'])
        for exp_type, expected_count in (
            ('exp1_identity', 3),
            ('exp2_irrelevant', 2),
            ('exp3_wording', 2),
            ('exp4_ranking', 1),
        ):
            exp = self.FairnessExp.create({
                'name': f'Test {exp_type}',
                'experiment_type': exp_type,
            })
            with patch.object(ai_client_cls, 'explain_match', self._mock_explain_match):
                exp.action_run_experiment()
            self.assertEqual(len(exp.result_ids), expected_count)
            self.assertTrue(all(r.experiment_type == exp_type for r in exp.result_ids))

    def test_03_fallback_mode_fairness_runs_without_crashing(self):
        """Vérifie le calcul réel en mode secours Odoo lorsque l'API IA est injoignable."""
        ai_client_cls = type(self.env['khdemni.ai.client'])
        exp = self.FairnessExp.create({
            'name': 'Campagne Mode Secours',
            'experiment_type': 'all',
        })
        with patch.object(ai_client_cls, 'explain_match', return_value=(False, None, 'Offline')):
            exp.action_run_experiment()

        self.assertEqual(exp.status, 'completed')
        self.assertEqual(exp.engine_mode, 'odoo_fallback')
        self.assertEqual(exp.identity_invariance_rate, 100.0)
        self.assertEqual(exp.irrelevant_invariance_rate, 100.0)
        self.assertEqual(exp.kendall_tau, 1.0)
