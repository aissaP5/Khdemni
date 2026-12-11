# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import AccessError, ValidationError


class KhdemniMatch(models.Model):
    _name = 'khdemni.hr.match'
    _description = 'Évaluation d\'Adéquation Candidat-Poste (Matching KHDEMNI)'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'overall_score desc, id desc'

    name = fields.Char(
        string='Réf. Évaluation',
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _('Nouveau'),
        index=True,
    )
    company_id = fields.Many2one(
        'res.company',
        string='Entreprise',
        related='job_id.company_id',
        store=True,
        readonly=True,
    )
    job_id = fields.Many2one('khdemni.hr.job', string='Poste ciblé', required=True, ondelete='cascade', index=True, tracking=True)
    candidate_id = fields.Many2one('khdemni.hr.candidate', string='Candidat évalué', required=True, ondelete='cascade', index=True, tracking=True)

    # Scores normalisés sur échelle 0-100 (consultatifs uniquement)
    overall_score = fields.Float(string='Score Global d\'Adéquation (%)', digits=(5, 1), readonly=True, tracking=True)
    skill_score = fields.Float(string='Score Compétences (%)', digits=(5, 1), readonly=True)
    semantic_score = fields.Float(string='Similarité Sémantique (%)', digits=(5, 1), readonly=True)
    experience_score = fields.Float(string='Score Expérience (%)', digits=(5, 1), readonly=True)

    # Explicabilité et détails
    matching_skills_text = fields.Text(string='Compétences validées', readonly=True)
    related_skills_text = fields.Text(string='Compétences proches / transférables', readonly=True)
    missing_required_text = fields.Text(string='Compétences requises manquantes', readonly=True)
    missing_preferred_text = fields.Text(string='Compétences souhaitées manquantes', readonly=True)

    factual_summary = fields.Text(string='Synthèse factuelle d\'analyse IA', readonly=True)
    hr_verification_notes = fields.Text(string='Recommandations de vérification RH', readonly=True)

    # Configuration des pondérations
    weight_skill = fields.Float(string='Pondération Compétences', default=0.70)
    weight_semantic = fields.Float(string='Pondération Sémantique', default=0.20)
    weight_experience = fields.Float(string='Pondération Expérience', default=0.10)

    # Audit technique
    analysis_mode = fields.Selection([
        ('groq_llm', 'Groq LLM (Analyse sémantique externe)'),
        ('lexical_fallback', 'Mode lexical de secours (TF-IDF FastAPI)'),
        ('odoo_fallback', 'Mode secours local Odoo (Jaccard)'),
    ], string='Mode de calcul utilisé', default='odoo_fallback', readonly=True)
    external_ai_used = fields.Boolean(string='Fournisseur externe Groq sollicité', default=False, readonly=True)
    mode_notice = fields.Text(string='Avertissement méthodologique / confidentialité', readonly=True)

    is_fallback = fields.Boolean(
        string='Mode secours utilisé',
        readonly=True,
        help="Indique si l'analyse sémantique a reposé sur un mode lexical déterministe de secours.",
    )
    fallback_reason = fields.Char(string='Motif du repli technique', readonly=True)
    algorithm_version = fields.Char(string='Version algorithmique', default='khdemni-v1.1-hybrid', readonly=True)

    # Décision humaine (Obligatoire, réservée au Responsable RH)
    hr_decision = fields.Selection([
        ('pending', 'En attente d\'arbitrage RH'),
        ('shortlisted', 'Pré-sélectionné pour entretien'),
        ('review_needed', 'Vérifications techniques requises'),
        ('rejected', 'Non retenu suite à examen RH'),
        ('hired', 'Proposition d\'embauche validée'),
    ], string='Décision RH souveraine', default='pending', tracking=True, required=True)
    hr_decision_notes = fields.Text(string='Commentaire de la commission RH', tracking=True)
    decision_date = fields.Datetime(string='Date de l\'arbitrage RH')

    skill_detail_ids = fields.One2many('khdemni.hr.match.skill.detail', 'match_id', string='Détail par compétence')

    _sql_constraints = [
        ('job_candidate_unique', 'unique(job_id, candidate_id)', "Une évaluation d'adéquation existe déjà pour cette combinaison Candidat-Poste.")
    ]

    def _check_evaluator_access(self):
        if not self.env.su and not self.env.user.has_group('khdemni_hr_ai.group_khdemni_user'):
            raise AccessError(_("Accès réservé aux évaluateurs ou responsables RH KHDEMNI."))

    def _check_manager_access(self):
        if not self.env.su and not self.env.user.has_group('khdemni_hr_ai.group_khdemni_manager'):
            raise AccessError(_("Les décisions finales de recrutement (pré-sélection, embauche, rejet) sont réservées au Responsable RH."))

    @api.constrains('weight_skill', 'weight_semantic', 'weight_experience', 'overall_score', 'skill_score', 'semantic_score', 'experience_score')
    def _check_scores_and_weights(self):
        for rec in self:
            if rec.weight_skill < 0 or rec.weight_semantic < 0 or rec.weight_experience < 0:
                raise ValidationError(_("Les pondérations ne peuvent pas être négatives."))
            if (rec.weight_skill + rec.weight_semantic + rec.weight_experience) <= 0:
                raise ValidationError(_("La somme des pondérations doit être strictement positive."))
            for score_val in (rec.overall_score, rec.skill_score, rec.semantic_score, rec.experience_score):
                if score_val < 0.0 or score_val > 100.0:
                    raise ValidationError(_("Tous les scores d'adéquation doivent être compris entre 0 et 100."))

    @api.model_create_multi
    def create(self, vals_list):
        self._check_evaluator_access()
        for vals in vals_list:
            if vals.get('hr_decision') in ('shortlisted', 'hired', 'rejected'):
                self._check_manager_access()
            if vals.get('name', _('Nouveau')) == _('Nouveau'):
                vals['name'] = self.env['ir.sequence'].next_by_code('khdemni.hr.match') or _('Nouveau')
        return super().create(vals_list)

    def write(self, vals):
        self._check_evaluator_access()
        if 'hr_decision' in vals:
            new_dec = vals['hr_decision']
            if new_dec in ('shortlisted', 'hired', 'rejected') or any(
                r.hr_decision in ('shortlisted', 'hired', 'rejected') for r in self
            ):
                self._check_manager_access()
        return super().write(vals)

    def action_recompute_match(self):
        """Relance le calcul du matching pour cet enregistrement."""
        self.ensure_one()
        self._check_evaluator_access()
        engine = self.env['khdemni.matching.engine']
        engine.compute_single_match(self.job_id, self.candidate_id, match_record=self)
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _("Analyse mise à jour"),
                'message': _("Le score d'adéquation a été recalculé : %.1f%%") % self.overall_score,
                'type': 'success',
                'sticky': False,
            },
        }

    def action_recommend_training(self):
        """Ouvre les formations adaptées aux compétences manquantes de ce candidat pour ce poste."""
        self.ensure_one()
        self._check_evaluator_access()
        missing_skills = []
        for detail in self.skill_detail_ids:
            if detail.status == 'missing':
                skill_rec = self.env['khdemni.hr.skill'].search([('name', '=', detail.skill_name)], limit=1)
                if skill_rec:
                    missing_skills.append(skill_rec.id)

        domain = [('skill_ids', 'in', missing_skills)] if missing_skills else []
        return {
            'name': _('Formations recommandées pour combler les écarts'),
            'type': 'ir.actions.act_window',
            'res_model': 'khdemni.hr.training',
            'view_mode': 'list,form',
            'domain': domain,
            'context': {'default_skill_ids': [(6, 0, missing_skills)]},
        }

    def action_request_review(self):
        self._check_evaluator_access()
        self.write({
            'hr_decision': 'review_needed',
            'decision_date': fields.Datetime.now(),
        })
        self.candidate_id.write({'stage': 'hr_review'})

    def action_shortlist(self):
        self._check_manager_access()
        self.write({
            'hr_decision': 'shortlisted',
            'decision_date': fields.Datetime.now(),
        })
        self.candidate_id.write({'stage': 'interview'})

    def action_hire(self):
        self._check_manager_access()
        self.write({
            'hr_decision': 'hired',
            'decision_date': fields.Datetime.now(),
        })
        self.candidate_id.write({'stage': 'selected'})

    def action_reject(self):
        self._check_manager_access()
        self.write({
            'hr_decision': 'rejected',
            'decision_date': fields.Datetime.now(),
        })
        self.candidate_id.write({'stage': 'rejected'})


class KhdemniMatchSkillDetail(models.Model):
    _name = 'khdemni.hr.match.skill.detail'
    _description = 'Détail d\'adéquation par compétence unitaire'
    _order = 'is_required desc, similarity_score desc'

    match_id = fields.Many2one('khdemni.hr.match', string='Évaluation', required=True, ondelete='cascade', index=True)
    skill_name = fields.Char(string='Compétence cible', required=True)
    status = fields.Selection([
        ('matching', 'Maîtrisée / Validée'),
        ('related', 'Proche / Transférable'),
        ('missing', 'Non attestée / Manquante'),
    ], string='Statut d\'alignement', required=True)

    is_required = fields.Boolean(string='Obligatoire', default=True)
    importance_weight = fields.Float(string='Poids', default=1.0)
    candidate_level = fields.Integer(string='Niveau candidat (/5)')
    expected_level = fields.Integer(string='Niveau attendu (/5)', default=3)
    similarity_score = fields.Float(string='Score de proximité', digits=(4, 2))
    notes = fields.Char(string='Observation technique')
