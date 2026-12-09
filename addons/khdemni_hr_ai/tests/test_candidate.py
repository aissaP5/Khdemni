# -*- coding: utf-8 -*-
from odoo.tests.common import TransactionCase
from odoo.exceptions import ValidationError

class TestKhdemniCandidate(TransactionCase):

    def setUp(self):
        super().setUp()
        self.Candidate = self.env['khdemni.hr.candidate']
        self.Skill = self.env['khdemni.hr.skill']
        self.CandidateSkill = self.env['khdemni.hr.candidate.skill']

        self.skill_python = self.Skill.create({
            'name': 'Python Cand Test',
            'category': 'technical',
            'skill_type': 'hard'
        })

    def test_01_candidate_creation_and_sequence(self):
        """Vérifie la création d'un candidat anonymisé et sa référence."""
        cand = self.Candidate.create({
            'name': 'Profil TEST-01',
            'current_role': 'Développeur Junior',
            'professional_summary': 'Passionné de programmation Python.',
            'experience_years': 2.0,
            'education': 'Master Informatique',
            'stage': 'new'
        })
        self.assertTrue(cand.reference)
        self.assertNotEqual(cand.reference, 'Nouveau')
        self.assertTrue(cand.reference.startswith('CAND/'))

    def test_02_candidate_skill_association(self):
        """Vérifie l'ajout de compétences confirmées au candidat."""
        cand = self.Candidate.create({
            'name': 'Profil TEST-02',
            'experience_years': 3.0
        })
        c_skill = self.CandidateSkill.create({
            'candidate_id': cand.id,
            'skill_id': self.skill_python.id,
            'proficiency_level': '4',
            'years_of_experience': 3.0,
            'evidence': 'Projets open source'
        })
        self.assertEqual(len(cand.skill_line_ids), 1)
        self.assertEqual(cand.skill_line_ids[0].proficiency_level, '4')

    def test_03_candidate_workflow_transitions(self):
        """Vérifie le cycle de vie du candidat et les transitions manuelles RH."""
        cand = self.Candidate.create({
            'name': 'Profil TEST-03',
            'stage': 'new'
        })
        self.assertEqual(cand.stage, 'new')

        cand.action_validate_profile()
        self.assertEqual(cand.stage, 'verified')

        cand.action_hr_review()
        self.assertEqual(cand.stage, 'hr_review')

        cand.action_schedule_interview()
        self.assertEqual(cand.stage, 'interview')

        cand.action_select()
        self.assertEqual(cand.stage, 'selected')
