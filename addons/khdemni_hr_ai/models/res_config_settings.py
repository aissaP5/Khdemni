# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    khdemni_ai_service_url = fields.Char(
        string='URL du Microservice IA KHDEMNI',
        config_parameter='khdemni.ai_service_url',
        default='http://ai_service:8000',
        help="URL interne Docker du service FastAPI d'analyse et d'extraction de CV.",
    )
    khdemni_weight_skill = fields.Float(
        string='Poids Compétences techniques (%)',
        config_parameter='khdemni.weight_skill',
        default=70.0,
        help='Poids accordé à la validation des compétences (ex: 70%)',
    )
    khdemni_weight_semantic = fields.Float(
        string='Poids Similarité sémantique (%)',
        config_parameter='khdemni.weight_semantic',
        default=20.0,
        help='Poids accordé à la proximité sémantique (ex: 20%)',
    )
    khdemni_weight_experience = fields.Float(
        string='Poids Expérience requise (%)',
        config_parameter='khdemni.weight_experience',
        default=10.0,
        help="Poids accordé à l'adéquation des années d'expérience (ex: 10%)",
    )

    @api.constrains('khdemni_weight_skill', 'khdemni_weight_semantic', 'khdemni_weight_experience')
    def _check_weights_sum(self):
        for rec in self:
            if rec.khdemni_weight_skill < 0 or rec.khdemni_weight_semantic < 0 or rec.khdemni_weight_experience < 0:
                raise ValidationError(_("Les pondérations KHDEMNI ne peuvent pas être négatives."))
            total = rec.khdemni_weight_skill + rec.khdemni_weight_semantic + rec.khdemni_weight_experience
            if abs(total - 100.0) > 0.5:
                raise ValidationError(
                    _("La somme des pondérations KHDEMNI doit être égale à 100%% (Total actuel : %.1f%%).") % total
                )
