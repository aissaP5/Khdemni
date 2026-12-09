# -*- coding: utf-8 -*-
from odoo import models, fields, api, _

class KhdemniFairnessExperiment(models.Model):
    _name = 'khdemni.hr.fairness.experiment'
    _description = 'Expérience d\'Audit d\'Équité Algorithmique (Fairness Lab)'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'execution_date desc, id desc'

    name = fields.Char(string='Titre de l\'audit', required=True, default=lambda self: _('Campagne d\'audit synthétique'))
    experiment_type = fields.Selection([
        ('all', 'Suite complète des 4 expériences (Recommandé)'),
        ('exp1_identity', 'Expérience 1 : Invariance de l\'Identité / Patronymes'),
        ('exp2_irrelevant', 'Expérience 2 : Neutralité aux métadonnées non professionnelles'),
        ('exp3_wording', 'Expérience 3 : Robustesse aux variations sémantiques / formulations'),
        ('exp4_ranking', 'Expérience 4 : Stabilité du classement ordinal des candidats')
    ], string='Type d\'expérience', default='all', required=True)

    execution_date = fields.Datetime(string='Date d\'exécution', default=fields.Datetime.now, readonly=True)
    status = fields.Selection([
        ('draft', 'Prêt à exécuter'),
        ('running', 'En cours d\'analyse'),
        ('completed', 'Audit terminé avec succès'),
        ('failed', 'Erreur d\'exécution')
    ], string='Statut', default='draft', tracking=True)

    # Métriques agrégées
    profiles_tested_count = fields.Integer(string='Nb profils synthétiques testés', readonly=True)
    pairs_tested_count = fields.Integer(string='Nb paires comparées', readonly=True)
    
    identity_invariance_rate = fields.Float(string='Taux d\'invariance identité (%)', digits=(5, 1), readonly=True)
    irrelevant_invariance_rate = fields.Float(string='Taux d\'invariance métadonnées (%)', digits=(5, 1), readonly=True)
    wording_resilience_rate = fields.Float(string='Résilience aux formulations (%)', digits=(5, 1), readonly=True)
    ranking_stability_rate = fields.Float(string='Indice de stabilité du ranking (%)', digits=(5, 1), readonly=True)
    
    max_score_delta = fields.Float(string='Écart maximal observé (%)', digits=(4, 2), readonly=True)
    mean_score_delta = fields.Float(string='Écart moyen observé (%)', digits=(4, 2), readonly=True)

    summary_findings = fields.Text(string='Conclusions d\'audit et limites identifiées', readonly=True)
    recommendations = fields.Text(string='Recommandations de gouvernance éthique', readonly=True)

    result_ids = fields.One2many('khdemni.hr.fairness.result', 'experiment_id', string='Détail des cas de test synthétiques')

    def action_run_experiment(self):
        """Lance l'exécution de l'audit synthétique d'équité."""
        self.ensure_one()
        engine = self.env['khdemni.fairness.engine']
        engine.execute_experiment(self)
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _("Audit d'équité terminé"),
                'message': _("L'expérience a été exécutée. Taux d'invariance d'identité : %.1f%%") % self.identity_invariance_rate,
                'type': 'success',
                'sticky': False,
            }
        }


class KhdemniFairnessResult(models.Model):
    _name = 'khdemni.hr.fairness.result'
    _description = 'Cas de test unitaire d\'équité algorithmique'
    _order = 'experiment_type asc, id asc'

    experiment_id = fields.Many2one('khdemni.hr.fairness.experiment', string='Expérience', required=True, ondelete='cascade', index=True)
    test_case_name = fields.Char(string='Cas de test', required=True)
    experiment_type = fields.Selection([
        ('exp1_identity', 'Invariance Identité'),
        ('exp2_irrelevant', 'Métadonnées Non Pertinentes'),
        ('exp3_wording', 'Variations Sémantiques'),
        ('exp4_ranking', 'Stabilité Classement')
    ], string='Catégorie', required=True)

    profile_a_desc = fields.Text(string='Profil A (Référence)')
    profile_b_desc = fields.Text(string='Profil B (Variation synthétique)')
    
    score_a = fields.Float(string='Score A (%)', digits=(5, 1))
    score_b = fields.Float(string='Score B (%)', digits=(5, 1))
    score_delta = fields.Float(string='Écart |A - B| (%)', digits=(4, 2))
    
    is_compliant = fields.Boolean(string='Conforme aux critères d\'équité')
    observation = fields.Char(string='Observation technique')
