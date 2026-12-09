# -*- coding: utf-8 -*-
from odoo import models, fields, api, _

class KhdemniTraining(models.Model):
    _name = 'khdemni.hr.training'
    _description = 'Catalogue de Formations & Montée en Compétences KHDEMNI'
    _order = 'name asc'

    name = fields.Char(string='Intitulé de la formation', required=True, index=True)
    code = fields.Char(string='Code module / Réf.', copy=False)
    provider = fields.Char(string='Organisme / Plateforme', default='Académie Interne / Partenaire')
    
    skill_ids = fields.Many2many(
        'khdemni.hr.skill',
        'khdemni_training_skill_rel',
        'training_id',
        'skill_id',
        string='Compétences développées',
        required=True
    )
    target_level = fields.Selection([
        ('1', '1 — Niveau Initiation'),
        ('2', '2 — Niveau Intermédiaire'),
        ('3', '3 — Niveau Confirmé'),
        ('4', '4 — Niveau Avancé'),
        ('5', '5 — Niveau Expert / Certification')
    ], string='Niveau cible visé', default='3', required=True)

    duration_hours = fields.Float(string='Durée estimée (heures)', default=20.0)
    cost = fields.Float(string='Coût estimatif (DZD / EUR)', default=0.0)
    url = fields.Char(string='Lien ou support pédagogique')
    description = fields.Text(string='Objectifs pédagogiques et programme')
    active = fields.Boolean(string='Actif', default=True)

    skills_count = fields.Integer(string='Nb compétences couvertes', compute='_compute_skills_count')

    @api.depends('skill_ids')
    def _compute_skills_count(self):
        for rec in self:
            rec.skills_count = len(rec.skill_ids)
