# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import UserError

class KhdemniMatchWizard(models.TransientModel):
    _name = 'khdemni.hr.match.wizard'
    _description = 'Assistant de Lancement du Matching IA par Lot'

    job_id = fields.Many2one('khdemni.hr.job', string='Poste à pourvoir', required=True)
    target_mode = fields.Selection([
        ('applied', 'Candidats ayant postulé à ce poste'),
        ('all', 'Tous les candidats validés'),
        ('selected', 'Sélection manuelle de candidats')
    ], string='Candidats cibles', default='all', required=True)
    
    candidate_ids = fields.Many2many(
        'khdemni.hr.candidate',
        string='Candidats à analyser',
        help='Laissez vide si vous analysez tous les profils validés.'
    )

    def action_execute_matching(self):
        self.ensure_one()
        job = self.job_id
        if not job.skill_line_ids:
            raise UserError(_("Le poste '%s' ne comporte aucune compétence requise configurée.") % job.name)

        if self.target_mode == 'applied':
            candidates = self.env['khdemni.hr.candidate'].search([('job_id', '=', job.id)])
        elif self.target_mode == 'all':
            candidates = self.env['khdemni.hr.candidate'].search([])
        else:
            candidates = self.candidate_ids

        if not candidates:
            raise UserError(_("Aucun candidat sélectionné pour l'analyse."))

        engine = self.env['khdemni.matching.engine']
        matches = []
        for cand in candidates:
            m = engine.compute_single_match(job, cand)
            matches.append(m.id)

        return {
            'name': _('Résultats d\'adéquation — %s') % job.name,
            'type': 'ir.actions.act_window',
            'res_model': 'khdemni.hr.match',
            'view_mode': 'list,form',
            'domain': [('id', 'in', matches)],
            'context': {'default_job_id': job.id}
        }
