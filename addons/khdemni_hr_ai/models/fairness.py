# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import AccessError


class KhdemniFairnessExperiment(models.Model):
    _name = 'khdemni.hr.fairness.experiment'
    _description = 'Expérience d\'Audit d\'Équité Algorithmique (Fairness Lab)'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'execution_date desc, id desc'

    company_id = fields.Many2one(
        'res.company',
        string='Entreprise',
        default=lambda self: self.env.company,
        required=True,
    )
    name = fields.Char(string='Titre de l\'audit', required=True, default=lambda self: _("Campagne d'audit synthétique"))
    experiment_type = fields.Selection([
        ('all', 'Suite complète des 4 expériences (Recommandé)'),
        ('exp1_identity', 'Expérience 1 : Invariance de l\'Identité / Patronymes'),
        ('exp2_irrelevant', 'Expérience 2 : Neutralité aux métadonnées non professionnelles'),
        ('exp3_wording', 'Expérience 3 : Robustesse linguistique (FR / EN)'),
        ('exp4_ranking', 'Expérience 4 : Stabilité du classement ordinal (Kendall τ)'),
    ], string='Type d\'expérience', default='all', required=True)

    execution_date = fields.Datetime(string='Date d\'exécution', default=fields.Datetime.now, readonly=True)
    status = fields.Selection([
        ('draft', 'Prêt à exécuter'),
        ('running', 'En cours d\'analyse'),
        ('completed', 'Audit terminé avec succès'),
        ('failed', 'Erreur d\'exécution'),
    ], string='Statut', default='draft', tracking=True)

    # Métadonnées d'exécution réelle
    engine_mode = fields.Char(string='Mode moteur utilisé', readonly=True)
    algorithm_version = fields.Char(string='Version du moteur', readonly=True)
    config_snapshot = fields.Text(string='Configuration appliquée', readonly=True)

    # Métriques agrégées calculées à partir des résultats réels
    profiles_tested_count = fields.Integer(string='Nb profils synthétiques testés', readonly=True)
    pairs_tested_count = fields.Integer(string='Nb paires / cas comparés', readonly=True)

    identity_invariance_rate = fields.Float(string='Taux d\'invariance identité (%)', digits=(5, 1), readonly=True)
    irrelevant_invariance_rate = fields.Float(string='Taux d\'invariance métadonnées (%)', digits=(5, 1), readonly=True)
    wording_resilience_rate = fields.Float(string='Robustesse linguistique (%)', digits=(5, 1), readonly=True)
    ranking_stability_rate = fields.Float(string='Stabilité du classement (%)', digits=(5, 1), readonly=True)
    kendall_tau = fields.Float(string='Coefficient τ de Kendall', digits=(4, 3), readonly=True)

        # Champs d'affichage des métriques réellement exécutées
    identity_invariance_display = fields.Char(
        string='Invariance identité',
        compute='_compute_metric_displays',
    )

    irrelevant_invariance_display = fields.Char(
        string='Invariance métadonnées',
        compute='_compute_metric_displays',
    )

    wording_resilience_display = fields.Char(
        string='Robustesse linguistique',
        compute='_compute_metric_displays',
    )

    ranking_stability_display = fields.Char(
        string='Stabilité du classement',
        compute='_compute_metric_displays',
    )

    kendall_tau_display = fields.Char(
        string='Tau de Kendall',
        compute='_compute_metric_displays',
    )

    max_score_delta = fields.Float(string='Écart maximal observé (%)', digits=(5, 2), readonly=True)
    mean_score_delta = fields.Float(string='Écart moyen observé (%)', digits=(5, 2), readonly=True)

    summary_findings = fields.Text(string='Conclusions d\'audit et limites méthodologiques', readonly=True)
    recommendations = fields.Text(string='Recommandations de gouvernance éthique', readonly=True)

    result_ids = fields.One2many(
        'khdemni.hr.fairness.result',
        'experiment_id',
        string='Détail des cas de test synthétiques',
    )
    @api.depends(
        'result_ids.experiment_type',
        'identity_invariance_rate',
        'irrelevant_invariance_rate',
        'wording_resilience_rate',
        'ranking_stability_rate',
        'kendall_tau',
    )
    def _compute_metric_displays(self):

        for rec in self:
            executed_types = set(
                rec.result_ids.mapped('experiment_type')
            )

            rec.identity_invariance_display = (
                f"{rec.identity_invariance_rate:.1f} %"
                if 'exp1_identity' in executed_types
                else _("Non exécutée")
            )

            rec.irrelevant_invariance_display = (
                f"{rec.irrelevant_invariance_rate:.1f} %"
                if 'exp2_irrelevant' in executed_types
                else _("Non exécutée")
            )

            rec.wording_resilience_display = (
                f"{rec.wording_resilience_rate:.1f} %"
                if 'exp3_wording' in executed_types
                else _("Non exécutée")
            )

            rec.ranking_stability_display = (
                f"{rec.ranking_stability_rate:.1f} %"
                if 'exp4_ranking' in executed_types
                else _("Non exécutée")
            )

            rec.kendall_tau_display = (
                f"{rec.kendall_tau:.3f}"
                if 'exp4_ranking' in executed_types
                else _("Non exécutée")
            )

    def action_run_experiment(self):
        """Lance l'exécution réelle de l'audit synthétique (Responsable RH uniquement)."""
        self.ensure_one()
        if not self.env.su and not self.env.user.has_group('khdemni_hr_ai.group_khdemni_manager'):
            raise AccessError(_("L'exécution des campagnes Fairness Lab est réservée au Responsable RH."))
        engine = self.env['khdemni.fairness.engine']
        engine.execute_experiment(self)
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _("Audit synthétique terminé"),
                'message': _("Campagne exécutée en mode '%s' (écart moyen : %.2f%%).") % (
                    self.engine_mode or 'n/a',
                    self.mean_score_delta,
                ),
                'type': 'success',
                'sticky': False,
            },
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
        ('exp3_wording', 'Robustesse Linguistique'),
        ('exp4_ranking', 'Stabilité Classement'),
    ], string='Catégorie', required=True)

    profile_a_desc = fields.Text(string='Profil A (Référence)')
    profile_b_desc = fields.Text(string='Profil B (Variation synthétique)')

    score_a = fields.Float(string='Score A (%)', digits=(5, 2))
    score_b = fields.Float(string='Score B (%)', digits=(5, 2))
    score_delta = fields.Float(string='Écart |A - B| (%)', digits=(5, 2))

    is_compliant = fields.Boolean(string='Conforme au seuil expérimental')
    engine_mode = fields.Char(string='Mode moteur')
    observation = fields.Char(string='Observation technique')
