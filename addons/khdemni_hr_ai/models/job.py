# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

class KhdemniJob(models.Model):
    _name = 'khdemni.hr.job'
    _description = 'Fiche de Poste & Besoins en Compétences KHDEMNI'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'create_date desc, id desc'

    name = fields.Char(string='Intitulé du poste', required=True, tracking=True, index=True)
    reference = fields.Char(
        string='Référence poste',
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _('Nouveau'),
        index=True
    )
    company_id = fields.Many2one(
        'res.company',
        string='Entreprise',
        default=lambda self: self.env.company,
        required=True,
    )
    department_id = fields.Many2one(
        'khdemni.hr.department',
        string='Département',
        domain="[('company_id', '=', company_id)]",
        tracking=True,
    )
    department = fields.Char(
        string='Département / Pôle',
        related='department_id.name',
        store=True,
        readonly=True,
    )
    description = fields.Text(string='Description générale du poste')
    responsibilities = fields.Text(string='Missions & Responsabilités')
    
    required_experience_years = fields.Float(
        string='Expérience requise (années)',
        default=2.0,
        required=True,
        tracking=True
    )
    education_level = fields.Selection([
        ('bac', 'Baccalauréat'),
        ('bac2', 'Bac +2 (BTS, DUT, DEUG)'),
        ('bac3', 'Bac +3 (Licence, Bachelor)'),
        ('bac5', 'Bac +5 (Master, Diplôme d\'Ingénieur)'),
        ('phd', 'Doctorat / Ph.D')
    ], string='Niveau d\'études requis', default='bac5', required=True)

    employment_type = fields.Selection([
        ('cdi', 'CDI - Temps plein'),
        ('cdd', 'CDD'),
        ('freelance', 'Freelance / Mission'),
        ('internship', 'Stage / PFE')
    ], string='Type de contrat', default='cdi', required=True)

    location = fields.Char(string='Lieu de travail / Télétravail', default='Alger / Hybride')
    active = fields.Boolean(string='Poste actif / Ouvert', default=True, tracking=True)

    skill_line_ids = fields.One2many(
        'khdemni.hr.job.skill',
        'job_id',
        string='Compétences cibles & Exigences'
    )
    match_ids = fields.One2many(
        'khdemni.hr.match',
        'job_id',
        string='Analyses de matching'
    )

    match_count = fields.Integer(string='Nb Évaluations', compute='_compute_match_statistics')
    candidate_count = fields.Integer(string='Candidats évalués', compute='_compute_match_statistics')
    average_score = fields.Float(string='Score moyen (%)', compute='_compute_match_statistics', digits=(5, 1))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('reference', _('Nouveau')) == _('Nouveau'):
                vals['reference'] = self.env['ir.sequence'].next_by_code('khdemni.hr.job') or _('Nouveau')
        return super().create(vals_list)

    @api.constrains('required_experience_years')
    def _check_experience_positive(self):
        for rec in self:
            if rec.required_experience_years < 0:
                raise ValidationError(_("L'expérience requise ne peut pas être négative."))

    @api.depends('match_ids', 'match_ids.overall_score')
    def _compute_match_statistics(self):
        for job in self:
            job.match_count = len(job.match_ids)
            job.candidate_count = len(job.match_ids.mapped('candidate_id'))
            if job.match_ids:
                scores = job.match_ids.mapped('overall_score')
                job.average_score = sum(scores) / len(scores)
            else:
                job.average_score = 0.0

    def action_run_matching(self):
        """Ouvre le wizard de matching pour ce poste."""
        self.ensure_one()
        return {
            'name': _('Lancer le matching IA — %s') % self.name,
            'type': 'ir.actions.act_window',
            'res_model': 'khdemni.hr.match.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_job_id': self.id,
            }
        }

    def action_view_matches(self):
        self.ensure_one()
        return {
            'name': _('Résultats de matching — %s') % self.name,
            'type': 'ir.actions.act_window',
            'res_model': 'khdemni.hr.match',
            'view_mode': 'list,form',
            'domain': [('job_id', '=', self.id)],
            'context': {'default_job_id': self.id}
        }


class KhdemniJobSkill(models.Model):
    _name = 'khdemni.hr.job.skill'
    _description = 'Compétence requise sur fiche de poste'
    _order = 'is_required desc, importance_weight desc, id asc'

    job_id = fields.Many2one('khdemni.hr.job', string='Poste', required=True, ondelete='cascade', index=True)
    skill_id = fields.Many2one('khdemni.hr.skill', string='Compétence', required=True, index=True)
    is_required = fields.Boolean(
        string='Obligatoire (vs Souhaitée)',
        default=True,
        help='Si coché, l\'absence de cette compétence pénalise fortement la compatibilité.'
    )
    importance_weight = fields.Float(
        string='Poids d\'importance',
        default=1.0,
        help='Poids entre 0.5 (secondaire) et 5.0 (stratégique)'
    )
    expected_level = fields.Selection([
        ('1', '1 — Notions de base'),
        ('2', '2 — Intermédiaire / Pratique'),
        ('3', '3 — Confirmé / Autonome'),
        ('4', '4 — Avancé / Référent'),
        ('5', '5 — Expert / Maîtrise totale')
    ], string='Niveau de maîtrise attendu', default='3', required=True)
    notes = fields.Char(string='Précisions / Contexte')

    _sql_constraints = [
        ('job_skill_unique', 'unique(job_id, skill_id)', 'Chaque compétence ne peut être configurée qu\'une seule fois par poste.')
    ]

    @api.constrains('importance_weight')
    def _check_weight_range(self):
        for rec in self:
            if rec.importance_weight < 0.1 or rec.importance_weight > 10.0:
                raise ValidationError(_("Le poids de la compétence '%s' doit être compris entre 0.1 et 10.0.") % rec.skill_id.name)
