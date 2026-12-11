# -*- coding: utf-8 -*-
from unittest.mock import patch

from odoo.exceptions import ValidationError
from odoo.tests.common import TransactionCase


class TestKhdemniMatching(TransactionCase):

    def setUp(self):
        super().setUp()
        self.Skill = self.env['khdemni.hr.skill']
        self.Job = self.env['khdemni.hr.job']
        self.Candidate = self.env['khdemni.hr.candidate']
        self.Match = self.env['khdemni.hr.match']
        self.Engine = self.env['khdemni.matching.engine']

        self.sk_py = self.Skill.create({'name': 'PyTest', 'category': 'technical', 'synonyms': 'python, py'})
        self.sk_sql = self.Skill.create({'name': 'SQLTest', 'category': 'technical'})
        self.sk_docker = self.Skill.create({'name': 'DockerTest', 'category': 'technical'})

        self.job = self.Job.create({
            'name': 'Backend Test Engineer',
            'description': 'Recherche développeur Python et SQL avec Docker.',
            'required_experience_years': 2.0,
            'skill_line_ids': [
                (0, 0, {'skill_id': self.sk_py.id, 'is_required': True, 'importance_weight': 2.0, 'expected_level': '3'}),
                (0, 0, {'skill_id': self.sk_sql.id, 'is_required': True, 'importance_weight': 1.0, 'expected_level': '3'}),
                (0, 0, {'skill_id': self.sk_docker.id, 'is_required': False, 'importance_weight': 1.0, 'expected_level': '2'}),
            ],
        })

        self.cand = self.Candidate.create({
            'first_name': 'PrénomConfidentiel',
            'last_name': 'NomConfidentiel',
            'name': 'Profil C-TEST',
            'current_role': 'Développeur Python',
            'professional_summary': 'Expérience structurée sur Python et SQL.',
            'cv_text': 'TEXTE BRUT CONFIDENTIEL ADRESSE 12 RUE TEST TEL 0555000000',
            'experience_years': 2.5,
            'skill_line_ids': [
                (0, 0, {'skill_id': self.sk_py.id, 'validation_status': 'validated', 'proficiency_level': '4', 'years_of_experience': 2.5}),
                (0, 0, {'skill_id': self.sk_sql.id, 'validation_status': 'validated', 'proficiency_level': '3', 'years_of_experience': 2.0}),
                # Compétence en attente non validée : doit être ignorée par le matching
                (0, 0, {'skill_id': self.sk_docker.id, 'validation_status': 'pending', 'proficiency_level': False, 'years_of_experience': 0.0}),
            ],
        })

    def test_01_single_match_fallback_and_privacy_minimization(self):
        """Vérifie le repli local Odoo, l'exclusion du CV brut/nom et l'ignorance des compétences non validées."""
        ai_client_cls = type(self.env['khdemni.ai.client'])
        captured_payloads = []

        def fake_explain(self_client, payload):
            captured_payloads.append(payload)
            return False, None, "Service unreachable in unit test"

        with patch.object(ai_client_cls, 'explain_match', fake_explain):
            match = self.Engine.compute_single_match(self.job, self.cand)

        self.assertTrue(match)
        self.assertTrue(match.name.startswith('EVAL/'))
        self.assertTrue(match.is_fallback)
        self.assertEqual(match.analysis_mode, 'odoo_fallback')
        self.assertFalse(match.external_ai_used)
        self.assertTrue(0.0 <= match.overall_score <= 100.0)
        self.assertEqual(match.experience_score, 100.0)
        # DockerTest est en attente de validation -> doit apparaître comme manquant
        self.assertIn('DockerTest', match.missing_preferred_text)

        # Vérification stricte de minimisation des données envoyées
        self.assertEqual(len(captured_payloads), 1)
        sent = captured_payloads[0]
        self.assertNotIn('NomConfidentiel', sent['candidate_summary'])
        self.assertNotIn('PrénomConfidentiel', sent['candidate_summary'])
        self.assertNotIn('TEXTE BRUT CONFIDENTIEL', sent['candidate_summary'])
        sent_skill_names = [s['name'] for s in sent['candidate_skills']]
        self.assertEqual(set(sent_skill_names), {'PyTest', 'SQLTest'})

    def test_02_single_match_with_mocked_groq_fastapi_response(self):
        """Vérifie le matching complet avec réponse Groq simulée via FastAPI."""
        ai_client_cls = type(self.env['khdemni.ai.client'])
        mock_ai_response = {
            'candidate_id': self.cand.id,
            'overall_score': 88.4,
            'skill_score': 92.0,
            'semantic_score': 84.0,
            'experience_score': 100.0,
            'matching_skills': ['PyTest', 'SQLTest'],
            'related_skills': [],
            'missing_required_skills': [],
            'missing_preferred_skills': ['DockerTest'],
            'skill_details': [
                {'skill_name': 'PyTest', 'status': 'matching', 'is_required': True, 'importance_weight': 2.0, 'candidate_level': 4, 'expected_level': 3, 'similarity_score': 1.0, 'notes': 'Validé'},
                {'skill_name': 'SQLTest', 'status': 'matching', 'is_required': True, 'importance_weight': 1.0, 'candidate_level': 3, 'expected_level': 3, 'similarity_score': 1.0, 'notes': 'Validé'},
                {'skill_name': 'DockerTest', 'status': 'missing', 'is_required': False, 'importance_weight': 1.0, 'candidate_level': None, 'expected_level': 2, 'similarity_score': 0.0, 'notes': 'Manquant'},
            ],
            'factual_summary': '[Analyse sémantique Groq] Profil solide sur Python et SQL.',
            'hr_verification_notes': ['Vérifier DockerTest en entretien.'],
            'analysis_mode': 'groq_llm',
            'external_ai_used': True,
            'mode_notice': 'Analyse sémantique effectuée via le fournisseur externe Groq.',
            'algorithm_version': 'khdemni-v1.1-hybrid',
        }

        with patch.object(ai_client_cls, 'explain_match', return_value=(True, mock_ai_response, 'OK')):
            match = self.Engine.compute_single_match(self.job, self.cand)

        self.assertFalse(match.is_fallback)
        self.assertEqual(match.analysis_mode, 'groq_llm')
        self.assertTrue(match.external_ai_used)
        self.assertEqual(match.overall_score, 88.4)
        self.assertEqual(match.semantic_score, 84.0)

    def test_03_duplicate_match_prevention(self):
        """Vérifie l'unicité (poste, candidat) sans doublon."""
        ai_client_cls = type(self.env['khdemni.ai.client'])
        with patch.object(ai_client_cls, 'explain_match', return_value=(False, None, 'Offline')):
            m1 = self.Engine.compute_single_match(self.job, self.cand)
            m2 = self.Engine.compute_single_match(self.job, self.cand)
        self.assertEqual(m1.id, m2.id)

    def test_04_weights_validation_and_hr_decisions(self):
        """Vérifie les contraintes de pondération et les transitions de décision RH."""
        with self.assertRaises(ValidationError):
            self.env['res.config.settings'].create({
                'khdemni_weight_skill': -10.0,
                'khdemni_weight_semantic': 60.0,
                'khdemni_weight_experience': 50.0,
            })

        ai_client_cls = type(self.env['khdemni.ai.client'])
        with patch.object(ai_client_cls, 'explain_match', return_value=(False, None, 'Offline')):
            match = self.Engine.compute_single_match(self.job, self.cand)

        self.assertEqual(match.hr_decision, 'pending')
        match.action_shortlist()
        self.assertEqual(match.hr_decision, 'shortlisted')
        self.assertEqual(self.cand.stage, 'interview')

        match.action_hire()
        self.assertEqual(match.hr_decision, 'hired')
        self.assertEqual(self.cand.stage, 'selected')
