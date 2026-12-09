# -*- coding: utf-8 -*-
from odoo.tests.common import TransactionCase
from odoo.exceptions import ValidationError

class TestKhdemniJob(TransactionCase):

    def setUp(self):
        super().setUp()
        self.Skill = self.env['khdemni.hr.skill']
        self.Job = self.env['khdemni.hr.job']
        self.JobSkill = self.env['khdemni.hr.job.skill']

        self.skill_python = self.Skill.create({
            'name': 'Python Test',
            'category': 'technical',
            'skill_type': 'hard',
            'synonyms': 'py, python3'
        })
        self.skill_sql = self.Skill.create({
            'name': 'SQL Test',
            'category': 'technical',
            'skill_type': 'hard'
        })

    def test_01_job_creation_and_sequence(self):
        """Vérifie la création du poste et la génération automatique du code référence."""
        job = self.Job.create({
            'name': 'Développeur Backend Test',
            'department': 'R&D',
            'description': 'Description du poste test pour validation unitaire.',
            'required_experience_years': 2.5,
            'education_level': 'bac5',
            'employment_type': 'cdi'
        })
        self.assertTrue(job.reference)
        self.assertNotEqual(job.reference, 'Nouveau')
        self.assertTrue(job.reference.startswith('JOB/'))

    def test_02_job_skill_lines_and_weights(self):
        """Vérifie l'association des compétences au poste et le contrôle de validité des poids."""
        job = self.Job.create({
            'name': 'Poste avec Compétences',
            'description': 'Poste test.',
            'required_experience_years': 1.0
        })

        line1 = self.JobSkill.create({
            'job_id': job.id,
            'skill_id': self.skill_python.id,
            'is_required': True,
            'importance_weight': 2.5,
            'expected_level': '4'
        })
        self.assertEqual(len(job.skill_line_ids), 1)

        # Test contrainte de poids négatif ou nul
        with self.assertRaises(ValidationError):
            self.JobSkill.create({
                'job_id': job.id,
                'skill_id': self.skill_sql.id,
                'importance_weight': -1.0
            })

    def test_03_job_negative_experience_constraint(self):
        """Vérifie que l'expérience requise ne peut pas être négative."""
        with self.assertRaises(ValidationError):
            self.Job.create({
                'name': 'Poste Invalide',
                'description': 'Erreur test',
                'required_experience_years': -3.0
            })
