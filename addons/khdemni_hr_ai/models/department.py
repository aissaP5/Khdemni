# -*- coding: utf-8 -*-
from odoo import models, fields


class KhdemniDepartment(models.Model):
    _name = 'khdemni.hr.department'
    _description = 'Département Entreprise KHDEMNI'
    _order = 'sequence, name'

    name = fields.Char(string='Nom du département', required=True)
    code = fields.Char(string='Code')
    sequence = fields.Integer(string='Ordre', default=10)
    company_id = fields.Many2one(
        'res.company',
        string='Entreprise',
        default=lambda self: self.env.company,
        required=True,
    )
    active = fields.Boolean(string='Actif', default=True)
