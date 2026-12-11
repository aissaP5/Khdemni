# -*- coding: utf-8 -*-
from unittest.mock import patch

from odoo.exceptions import AccessError
from odoo.tests.common import TransactionCase


class TestKhdemniSecurity(TransactionCase):

    def setUp(self):
        super().setUp()
        Users = self.env['res.users'].with_context(no_reset_password=True)
        group_user = self.env.ref('khdemni_hr_ai.group_khdemni_user')
        group_manager = self.env.ref('khdemni_hr_ai.group_khdemni_manager')
        group_internal = self.env.ref('base.group_user')

        self.plain_user = Users.create({
            'name': 'Employé Sans Accès KHDEMNI',
            'login': 'khdemni_plain_test',
            'groups_id': [(6, 0, [group_internal.id])],
        })
        self.evaluator_user = Users.create({
            'name': 'Évaluateur RH Test',
            'login': 'khdemni_eval_test',
            'groups_id': [(6, 0, [group_user.id])],
        })
        self.manager_user = Users.create({
            'name': 'Responsable RH Test',
            'login': 'khdemni_mgr_test',
            'groups_id': [(6, 0, [group_manager.id])],
        })

        self.skill = self.env['khdemni.hr.skill'].create({'name': 'SecTestPython', 'category': 'technical'})
        self.job = self.env['khdemni.hr.job'].create({
            'name': 'Poste Sécurité Test',
            'required_experience_years': 2.0,
            'skill_line_ids': [
                (0, 0, {'skill_id': self.skill.id, 'is_required': True, 'importance_weight': 2.0, 'expected_level': '3'})
            ],
        })
        self.cand = self.env['khdemni.hr.candidate'].create({
            'name': 'Profil SEC-01',
            'experience_years': 3.0,
            'skill_line_ids': [
                (0, 0, {'skill_id': self.skill.id, 'validation_status': 'validated', 'proficiency_level': '4', 'years_of_experience': 3.0})
            ],
        })

    def test_01_plain_user_blocked_everywhere(self):
        """Un utilisateur interne sans rôle KHDEMNI ne peut pas lire ni manipuler les dossiers."""
        with self.assertRaises(AccessError):
            self.env['khdemni.hr.candidate'].with_user(self.plain_user).search([])
        with self.assertRaises(AccessError):
            self.env['khdemni.hr.match'].with_user(self.plain_user).search([])

    def test_02_evaluator_cannot_make_final_hr_decisions_or_run_fairness(self):
        """Un évaluateur peut calculer un matching mais pas prendre les décisions finales RH ni exécuter Fairness Lab."""
        ai_client_cls = type(self.env['khdemni.ai.client'])
        with patch.object(ai_client_cls, 'explain_match', return_value=(False, None, 'Offline')):
            match = self.env['khdemni.matching.engine'].with_user(self.evaluator_user).compute_single_match(
                self.job, self.cand
            )

        # L'évaluateur peut demander une revue technique
        match.with_user(self.evaluator_user).action_request_review()
        self.assertEqual(match.hr_decision, 'review_needed')

        # L'évaluateur est bloqué sur les décisions finales (méthodes ET écriture ORM directe)
        with self.assertRaises(AccessError):
            match.with_user(self.evaluator_user).action_shortlist()
        with self.assertRaises(AccessError):
            match.with_user(self.evaluator_user).action_hire()
        with self.assertRaises(AccessError):
            match.with_user(self.evaluator_user).action_reject()
        with self.assertRaises(AccessError):
            match.with_user(self.evaluator_user).write({'hr_decision': 'hired'})

        with self.assertRaises(AccessError):
            self.cand.with_user(self.evaluator_user).action_select()
        with self.assertRaises(AccessError):
            self.cand.with_user(self.evaluator_user).action_reject()
        with self.assertRaises(AccessError):
            self.cand.with_user(self.evaluator_user).write({'stage': 'selected'})

        # L'évaluateur ne peut pas modifier une fiche de poste ni lancer Fairness Lab
        with self.assertRaises(AccessError):
            self.job.with_user(self.evaluator_user).write({'name': 'Modification illicite'})
        with self.assertRaises(AccessError):
            self.env['khdemni.hr.fairness.experiment'].with_user(self.evaluator_user).create({'name': 'Illégal'})

    def test_03_manager_can_execute_final_decisions_and_fairness(self):
        """Le Responsable RH dispose des droits d'arbitrage final et de pilotage Fairness Lab."""
        ai_client_cls = type(self.env['khdemni.ai.client'])
        with patch.object(ai_client_cls, 'explain_match', return_value=(False, None, 'Offline')):
            match = self.env['khdemni.matching.engine'].with_user(self.manager_user).compute_single_match(
                self.job, self.cand
            )

        match.with_user(self.manager_user).action_shortlist()
        self.assertEqual(match.hr_decision, 'shortlisted')

    def test_04_evaluator_cannot_create_candidate_in_restricted_stage(self):
        """Un évaluateur ne peut pas créer un candidat directement en stage interview, selected ou rejected."""
        for stage in ('interview', 'selected', 'rejected'):
            with self.assertRaises(AccessError):
                self.env['khdemni.hr.candidate'].with_user(self.evaluator_user).create({
                    'name': f'Bypass {stage}',
                    'stage': stage,
                })

        # Création normale autorisée pour l'évaluateur
        cand_ok = self.env['khdemni.hr.candidate'].with_user(self.evaluator_user).create({
            'name': 'Candidat Normal Évaluateur',
            'stage': 'new',
        })
        self.assertEqual(cand_ok.stage, 'new')

        # Le responsable RH peut créer directement en stage restreint
        cand_mgr = self.env['khdemni.hr.candidate'].with_user(self.manager_user).create({
            'name': 'Candidat Direct Manager',
            'stage': 'interview',
        })
        self.assertEqual(cand_mgr.stage, 'interview')

        def test_05_multi_company_child_record_isolation(self):
         """Les enregistrements enfants d'une autre société sont inaccessibles via ORM."""
        company_b = self.env['res.company'].create({
            'name': 'Société B Test'
        })

        job_b = self.env['khdemni.hr.job'].create({
            'name': 'Poste Société B',
            'company_id': company_b.id,
            'skill_line_ids': [
                (0, 0, {
                    'skill_id': self.skill.id,
                    'is_required': True,
                    'importance_weight': 1.0,
                    'expected_level': '3',
                })
            ],
        })

        cand_b = self.env['khdemni.hr.candidate'].create({
            'name': 'Candidat Société B',
            'company_id': company_b.id,
            'skill_line_ids': [
                (0, 0, {
                    'skill_id': self.skill.id,
                    'validation_status': 'validated',
                    'proficiency_level': '3',
                })
            ],
        })

        ai_client_cls = type(self.env['khdemni.ai.client'])

        with patch.object(
            ai_client_cls,
            'explain_match',
            return_value=(False, None, 'Offline')
        ):
            match_b = self.env['khdemni.matching.engine'].compute_single_match(
                job_b,
                cand_b
            )

        exp_b = self.env['khdemni.hr.fairness.experiment'].create({
            'name': 'Audit Société B',
            'company_id': company_b.id,
        })

        exp_b.action_run_experiment()

        # Les enregistrements parents de la société B sont invisibles
        # pour le responsable RH de la société A.
        self.assertFalse(
            self.env['khdemni.hr.job'].with_user(
                self.manager_user
            ).search([('id', '=', job_b.id)])
        )

        self.assertFalse(
            self.env['khdemni.hr.candidate'].with_user(
                self.manager_user
            ).search([('id', '=', cand_b.id)])
        )

        self.assertFalse(
            self.env['khdemni.hr.match'].with_user(
                self.manager_user
            ).search([('id', '=', match_b.id)])
        )

        self.assertFalse(
            self.env['khdemni.hr.fairness.experiment'].with_user(
                self.manager_user
            ).search([('id', '=', exp_b.id)])
        )

        # Les modèles enfants doivent également être isolés.
        self.assertFalse(
            self.env['khdemni.hr.job.skill'].with_user(
                self.manager_user
            ).search([
                ('id', 'in', job_b.skill_line_ids.ids)
            ])
        )

        self.assertFalse(
            self.env['khdemni.hr.candidate.skill'].with_user(
                self.manager_user
            ).search([
                ('id', 'in', cand_b.skill_line_ids.ids)
            ])
        )

        self.assertFalse(
            self.env['khdemni.hr.match.skill.detail'].with_user(
                self.manager_user
            ).search([
                ('id', 'in', match_b.skill_detail_ids.ids)
            ])
        )

        self.assertFalse(
            self.env['khdemni.hr.fairness.result'].with_user(
                self.manager_user
            ).search([
                ('id', 'in', exp_b.result_ids.ids)
            ])
        )

        # Vérification indépendante du fonctionnement du Fairness Lab
        # pour le responsable RH de la société A.
        exp = self.env[
            'khdemni.hr.fairness.experiment'
        ].with_user(self.manager_user).create({
            'name': 'Audit Manager Test',
            'experiment_type': 'exp1_identity',
        })

        with patch.object(
            ai_client_cls,
            'explain_match',
            return_value=(False, None, 'Offline')
        ):
            exp.with_user(self.manager_user).action_run_experiment()

        self.assertEqual(exp.status, 'completed')
