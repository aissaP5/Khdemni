# -*- coding: utf-8 -*-
from odoo.tests.common import TransactionCase

class TestKhdemniFairness(TransactionCase):

    def setUp(self):
        super().setUp()
        self.FairnessExp = self.env['khdemni.hr.fairness.experiment']
        self.FairnessEngine = self.env['khdemni.fairness.engine']

    def test_01_execute_fairness_campaign(self):
        """Vérifie l'exécution complète d'une campagne synthétique d'équité."""
        exp = self.FairnessExp.create({
            'name': 'Campagne de Test Unitaire CI/CD',
            'experiment_type': 'all'
        })
        self.assertEqual(exp.status, 'draft')

        exp.action_run_experiment()
        self.assertEqual(exp.status, 'completed')
        self.assertGreater(len(exp.result_ids), 0)

        # Invariance d'identité doit être égale à 100%
        self.assertEqual(exp.identity_invariance_rate, 100.0)
        # Invariance métadonnées doit être égale à 100%
        self.assertEqual(exp.irrelevant_invariance_rate, 100.0)
        # Robustesse sémantique > 90%
        self.assertGreaterEqual(exp.wording_resilience_rate, 90.0)
        # Stabilité du ranking = 100%
        self.assertEqual(exp.ranking_stability_rate, 100.0)

        self.assertTrue(exp.summary_findings)
        self.assertTrue(exp.recommendations)
