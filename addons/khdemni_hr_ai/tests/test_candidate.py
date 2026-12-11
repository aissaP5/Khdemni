# -*- coding: utf-8 -*-
import base64
from unittest.mock import patch

from odoo.exceptions import UserError, ValidationError
from odoo.tests.common import TransactionCase


class TestKhdemniCandidate(TransactionCase):

    def setUp(self):
        super().setUp()
        self.Candidate = self.env['khdemni.hr.candidate']
        self.Skill = self.env['khdemni.hr.skill']
        self.CandidateSkill = self.env['khdemni.hr.candidate.skill']

        self.skill_python = self.Skill.create({
            'name': 'Python Cand Test',
            'category': 'technical',
            'skill_type': 'hard',
            'synonyms': 'python3, py',
        })
        self.skill_docker = self.Skill.create({
            'name': 'Docker Cand Test',
            'category': 'technical',
            'skill_type': 'tool',
        })

    def test_01_candidate_creation_and_sequence(self):
        """Vérifie la création d'un candidat anonymisé et sa référence."""
        cand = self.Candidate.create({
            'name': 'Profil TEST-01',
            'current_role': 'Développeur Junior',
            'professional_summary': 'Programmation Python.',
            'experience_years': 2.0,
            'education': 'Master Informatique',
            'stage': 'new',
        })
        self.assertTrue(cand.reference)
        self.assertNotEqual(cand.reference, 'Nouveau')
        self.assertTrue(cand.reference.startswith('CAND/'))

    def test_02_candidate_skill_association_and_validation_constraint(self):
        """Vérifie qu'une compétence validée requiert un niveau de maîtrise explicite."""
        cand = self.Candidate.create({
            'name': 'Profil TEST-02',
            'experience_years': 3.0,
        })
        self.CandidateSkill.create({
            'candidate_id': cand.id,
            'skill_id': self.skill_python.id,
            'validation_status': 'validated',
            'proficiency_level': '4',
            'years_of_experience': 3.0,
            'evidence': 'Projets open source',
        })
        self.assertEqual(len(cand.validated_skill_line_ids), 1)

        with self.assertRaises(ValidationError):
            self.CandidateSkill.create({
                'candidate_id': cand.id,
                'skill_id': self.skill_docker.id,
                'validation_status': 'validated',
                'proficiency_level': False,
            })

    def test_03_cv_extraction_creates_pending_skills_without_inventing_level(self):
        """Vérifie que l'extraction crée des compétences en attente avec extrait justificatif et sans niveau inventé."""
        cv_text = "Expérience sur Python Cand Test et Docker Cand Test en environnement CI."
        b64_cv = base64.b64encode(cv_text.encode('utf-8')).decode('utf-8')
        cand = self.Candidate.create({
            'name': 'Profil TEST-EXTRACT',
            'cv_file': b64_cv,
            'cv_filename': 'cv_test.txt',
        })

        fake_extract = {
            'success': True,
            'raw_text': cv_text,
            'word_count': 12,
            'char_count': len(cv_text),
            'file_type': 'TXT',
            'message': 'OK',
            'extracted_profile': {},
            'external_ai_used': False,
            'privacy_notice': 'Extraction locale uniquement.',
        }
        fake_skills = {
            'detected_skills': [
                {
                    'skill_name': 'Python Cand Test',
                    'category': 'technical',
                    'confidence': 1.0,
                    'matched_text': 'Python Cand Test',
                    'justification_excerpt': cv_text,
                },
                {
                    'skill_name': 'Docker Cand Test',
                    'category': 'technical',
                    'confidence': 1.0,
                    'matched_text': 'Docker Cand Test',
                    'justification_excerpt': cv_text,
                },
            ],
            'total_found': 2,
            'external_ai_used': False,
        }

        ai_client_cls = type(self.env['khdemni.ai.client'])
        with patch.object(ai_client_cls, 'extract_cv', return_value=fake_extract), \
                patch.object(ai_client_cls, 'extract_skills', return_value=fake_skills):
            cand.action_extract_cv()

        self.assertEqual(cand.pending_skill_count, 2)
        self.assertEqual(len(cand.validated_skill_line_ids), 0)
        for pending in cand.pending_skill_line_ids:
            self.assertEqual(pending.validation_status, 'pending')
            self.assertFalse(pending.proficiency_level)
            self.assertEqual(pending.years_of_experience, 0.0)
            self.assertIn('Python Cand Test', pending.evidence)

        # La confirmation doit échouer tant que les niveaux ne sont pas renseignés
        with self.assertRaises(UserError):
            cand.action_confirm_extracted_skills()

        # Le recruteur renseigne explicitement niveau et expérience puis valide
        cand.pending_skill_line_ids[0].write({'proficiency_level': '4', 'years_of_experience': 2.5})
        cand.pending_skill_line_ids[0].action_validate_skill()
        self.assertEqual(len(cand.validated_skill_line_ids), 1)
        self.assertEqual(cand.pending_skill_count, 1)

    def test_04_candidate_workflow_transitions(self):
        """Vérifie le cycle de vie du candidat et les transitions manuelles RH."""
        cand = self.Candidate.create({
            'name': 'Profil TEST-03',
            'stage': 'new',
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
