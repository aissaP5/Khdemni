# -*- coding: utf-8 -*-
import psycopg2
from odoo.tests.common import TransactionCase
from odoo.tools import mute_logger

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
            ]
        })

        self.cand = self.Candidate.create({
            'name': 'Profil C-TEST',
            'current_role': 'Développeur Python',
            'professional_summary': 'Expérience sur Python et SQL.',
            'experience_years': 2.5,
            'skill_line_ids': [
                (0, 0, {'skill_id': self.sk_py.id, 'proficiency_level': '4', 'years_of_experience': 2.5}),
                (0, 0, {'skill_id': self.sk_sql.id, 'proficiency_level': '3', 'years_of_experience': 2.0}),
            ]
        })

    def test_01_single_match_computation_and_fallback(self):
        """Vérifie le calcul d'adéquation et le repli déterministe certifié."""
        match = self.Engine.compute_single_match(self.job, self.cand)
        self.assertTrue(match)
        self.assertTrue(match.name.startswith('EVAL/'))
        self.assertGreater(match.overall_score, 0.0)
        self.assertGreater(match.skill_score, 0.0)
        self.assertEqual(match.experience_score, 100.0)  # 2.5 ans pour 2.0 requis
        self.assertIn('DockerTest', match.missing_preferred_text)
        self.assertTrue(match.factual_summary)

    def test_02_duplicate_match_prevention(self):
        """Vérifie que la contrainte unique empêche les doublons pour le même couple (poste, candidat)."""
        m1 = self.Engine.compute_single_match(self.job, self.cand)
        self.assertTrue(m1)
        
        # Un second appel doit mettre à jour l'enregistrement existant sans lever d'erreur
        m2 = self.Engine.compute_single_match(self.job, self.cand)
        self.assertEqual(m1.id, m2.id)

    def test_03_hr_decision_buttons(self):
        """Vérifie que les décisions RH souveraines mettent à jour le statut du match et du candidat."""
        match = self.Engine.compute_single_match(self.job, self.cand)
        self.assertEqual(match.hr_decision, 'pending')

        match.action_shortlist()
        self.assertEqual(match.hr_decision, 'shortlisted')
        self.assertEqual(self.cand.stage, 'interview')

        match.action_hire()
        self.assertEqual(match.hr_decision, 'hired')
        self.assertEqual(self.cand.stage, 'selected')
