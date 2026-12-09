# -*- coding: utf-8 -*-
from odoo import models, fields, api, _

class KhdemniSkill(models.Model):
    _name = 'khdemni.hr.skill'
    _description = 'Référentiel de Compétence KHDEMNI'
    _order = 'category, name'

    name = fields.Char(string='Nom de la compétence', required=True, index=True)
    category = fields.Selection([
        ('technical', 'Technique / Développement'),
        ('domain', 'Métier / ERP / Gestion'),
        ('soft', 'Comportementale / Soft Skills'),
        ('language', 'Langue vivante')
    ], string='Catégorie', default='technical', required=True)
    
    skill_type = fields.Selection([
        ('hard', 'Savoir-faire technique'),
        ('soft', 'Savoir-être relationnel'),
        ('method', 'Méthodologie & Process'),
        ('tool', 'Outil / Framework')
    ], string='Type de compétence', default='hard', required=True)

    synonyms = fields.Char(
        string='Synonymes et alias',
        help='Mots-clés équivalents séparés par des virgules (ex: Python 3, Py, CPython)'
    )
    description = fields.Text(string='Description et périmètre')
    active = fields.Boolean(string='Actif', default=True)

    job_line_ids = fields.One2many('khdemni.hr.job.skill', 'skill_id', string='Postes associés')
    candidate_line_ids = fields.One2many('khdemni.hr.candidate.skill', 'skill_id', string='Candidats associés')
    
    job_count = fields.Integer(string='Nb Postes', compute='_compute_usage_counts', store=False)
    candidate_count = fields.Integer(string='Nb Candidats', compute='_compute_usage_counts', store=False)

    _sql_constraints = [
        ('name_unique', 'unique(name)', 'Le nom de la compétence doit être unique.')
    ]

    @api.depends('job_line_ids', 'candidate_line_ids')
    def _compute_usage_counts(self):
        for rec in self:
            rec.job_count = len(rec.job_line_ids)
            rec.candidate_count = len(rec.candidate_line_ids)

    def get_synonyms_list(self):
        self.ensure_one()
        if not self.synonyms:
            return []
        return [s.strip().lower() for s in self.synonyms.split(',') if s.strip()]
