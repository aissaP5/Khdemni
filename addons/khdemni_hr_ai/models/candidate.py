# -*- coding: utf-8 -*-
import base64
import json
import logging
from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError

_logger = logging.getLogger(__name__)

class KhdemniCandidate(models.Model):
    _name = 'khdemni.hr.candidate'
    _description = 'Profil Candidat Anonymisé & Compétences KHDEMNI'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'create_date desc, id desc'

    first_name = fields.Char(string='Prénom', tracking=True)
    last_name = fields.Char(string='Nom', tracking=True)
    name = fields.Char(
        string='Nom complet / Identifiant',
        required=True,
        default=lambda self: _('Nouveau candidat'),
        tracking=True,
        index=True,
        help='Renseigné automatiquement depuis Prénom + Nom (ou extrait du CV). Peut être anonymisé pour les audits.'
    )
    reference = fields.Char(
        string='Matricule Candidat',
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _('Nouveau'),
        index=True
    )
    current_role = fields.Char(string='Titre / Poste actuel', tracking=True)
    job_id = fields.Many2one(
        'khdemni.hr.job',
        string='Poste visé',
        tracking=True,
        index=True,
        domain="[('active', '=', True)]",
        help="Poste pour lequel le candidat dépose sa candidature."
    )
    professional_summary = fields.Text(string='Synthèse du parcours professionnel', tracking=True)
    education = fields.Char(string='Dernier diplôme / Formation')
    experience_years = fields.Float(string='Années d\'expérience totale', default=1.0, tracking=True)
    languages = fields.Char(string='Langues de travail (ex: Français, Anglais, Arabe)', default='Français, Anglais')

    stage = fields.Selection([
        ('new', 'Nouveau dossier'),
        ('verified', 'Profil validé par RH'),
        ('analysis_pending', 'Analyse en attente'),
        ('analyzed', 'Analysé par l\'IA'),
        ('hr_review', 'Revue collégiale RH'),
        ('interview', 'Entretien programmé'),
        ('selected', 'Candidature retenue'),
        ('rejected', 'Candidature non retenue')
    ], string='Étape de recrutement', default='new', tracking=True, required=True)

    cv_file = fields.Binary(string='Document CV (PDF / DOCX)', attachment=True)
    cv_filename = fields.Char(string='Nom du fichier CV')
    cv_text = fields.Text(string='Texte brut extrait du CV', readonly=True)
    cv_extraction_message = fields.Char(string='Statut de l\'extraction', readonly=True)
    
    extracted_skills_suggestion = fields.Text(
        string='Suggestions de compétences extraites (En attente de validation RH)',
        readonly=True,
        help='Compétences identifiées automatiquement par l\'IA. Le recruteur doit les vérifier avant de les confirmer.'
    )

    skill_line_ids = fields.One2many(
        'khdemni.hr.candidate.skill',
        'candidate_id',
        string='Compétences confirmées par le recruteur'
    )
    match_ids = fields.One2many(
        'khdemni.hr.match',
        'candidate_id',
        string='Évaluations de compatibilité'
    )

    match_count = fields.Integer(string='Nb Évaluations', compute='_compute_match_count')
    highest_score = fields.Float(string='Score max (%)', compute='_compute_match_count', digits=(5, 1))

    @api.onchange('first_name', 'last_name')
    def _onchange_full_name(self):
        full = " ".join(p.strip() for p in (self.first_name, self.last_name) if p and p.strip())
        if full:
            self.name = full

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('reference', _('Nouveau')) == _('Nouveau'):
                vals['reference'] = self.env['ir.sequence'].next_by_code('khdemni.hr.candidate') or _('Nouveau')
            if (not vals.get('name') or vals.get('name') == _('Nouveau candidat')) and (vals.get('first_name') or vals.get('last_name')):
                vals['name'] = " ".join(p.strip() for p in (vals.get('first_name'), vals.get('last_name')) if p and p.strip())
        return super().create(vals_list)

    @api.constrains('experience_years')
    def _check_experience_positive(self):
        for rec in self:
            if rec.experience_years < 0:
                raise ValidationError(_("Le nombre d'années d'expérience ne peut pas être négatif."))

    @api.depends('match_ids', 'match_ids.overall_score')
    def _compute_match_count(self):
        for cand in self:
            cand.match_count = len(cand.match_ids)
            if cand.match_ids:
                cand.highest_score = max(cand.match_ids.mapped('overall_score'))
            else:
                cand.highest_score = 0.0

    def action_extract_cv(self):
        """Déclenche l'extraction du CV via le microservice IA ou fallback local."""
        self.ensure_one()
        if not self.cv_file:
            raise UserError(_("Veuillez d'abord joindre un fichier CV (PDF ou DOCX)."))

        ai_client = self.env['khdemni.ai.client'].get_client()
        raw_b64 = self.cv_file.decode('utf-8') if isinstance(self.cv_file, bytes) else self.cv_file
        filename = self.cv_filename or "candidat_cv.pdf"

        # 1. Extraction de texte
        extract_res = ai_client.extract_cv(filename, raw_b64)
        if not extract_res.get('success'):
            self.write({
                'cv_extraction_message': extract_res.get('message', 'Échec de l\'extraction'),
            })
            raise UserError(_("Erreur lors de l'extraction : %s") % extract_res.get('message'))

        extracted_text = extract_res.get('raw_text', '')

        # 2. Reconnaissance des compétences avec le référentiel Odoo
        skills_records = self.env['khdemni.hr.skill'].search([('active', '=', True)])
        known_taxonomy = []
        for s in skills_records:
            known_taxonomy.append({
                'name': s.name,
                'category': s.category,
                'synonyms': s.get_synonyms_list()
            })

        skills_res = ai_client.extract_skills(extracted_text, known_taxonomy)
        detected = skills_res.get('detected_skills', [])

        suggestions_summary = []
        for item in detected:
            suggestions_summary.append(f"• {item['skill_name']} ({item['category']}) [confiance: {int(item['confidence']*100)}%]")

        vals_to_write = {
            'cv_text': extracted_text,
            'cv_extraction_message': _("Extrait avec succès (%d mots, %d compétences suggérées)") % (
                extract_res.get('word_count', 0), len(detected)
            ),
            'extracted_skills_suggestion': "\n".join(suggestions_summary) if suggestions_summary else _("Aucune compétence du référentiel détectée automatiquement."),
        }

        profile = extract_res.get('extracted_profile') or {}
        if isinstance(profile, dict):
            if profile.get('first_name') and not self.first_name:
                vals_to_write['first_name'] = profile['first_name']
            if profile.get('last_name') and not self.last_name:
                vals_to_write['last_name'] = profile['last_name']
            fn = vals_to_write.get('first_name') or self.first_name
            ln = vals_to_write.get('last_name') or self.last_name
            if (fn or ln) and (not self.name or self.name == _('Nouveau candidat')):
                vals_to_write['name'] = " ".join(p.strip() for p in (fn, ln) if p and p.strip())
            if profile.get('current_role') and not self.current_role:
                vals_to_write['current_role'] = profile['current_role']
            if profile.get('education') and not self.education:
                vals_to_write['education'] = profile['education']
            if profile.get('languages') and self.languages in (False, '', 'Français, Anglais'):
                vals_to_write['languages'] = profile['languages']
            if profile.get('professional_summary') and not self.professional_summary:
                vals_to_write['professional_summary'] = profile['professional_summary']
            if profile.get('experience_years') is not None and self.experience_years == 1.0:
                try:
                    vals_to_write['experience_years'] = max(0.0, float(profile['experience_years']))
                except (TypeError, ValueError):
                    pass

        self.write(vals_to_write)

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _("Extraction du CV terminée"),
                'message': _("%d compétences suggérées détectées pour vérification.") % len(detected),
                'type': 'success',
                'sticky': False,
            }
        }

    def action_confirm_extracted_skills(self):
        """Convertit les suggestions extraites en lignes de compétences réelles confirmées."""
        self.ensure_one()
        if not self.cv_text:
            raise UserError(_("Aucun texte de CV extrait n'est disponible. Lancez d'abord l'extraction."))

        skills_records = self.env['khdemni.hr.skill'].search([('active', '=', True)])
        known_taxonomy = [{'name': s.name, 'category': s.category, 'synonyms': s.get_synonyms_list()} for s in skills_records]
        ai_client = self.env['khdemni.ai.client'].get_client()
        skills_res = ai_client.extract_skills(self.cv_text, known_taxonomy)
        detected = skills_res.get('detected_skills', [])

        existing_skills = self.skill_line_ids.mapped('skill_id.name')
        added_count = 0

        for item in detected:
            s_name = item['skill_name']
            if s_name not in existing_skills:
                skill_rec = self.env['khdemni.hr.skill'].search([('name', '=', s_name)], limit=1)
                if skill_rec:
                    self.env['khdemni.hr.candidate.skill'].create({
                        'candidate_id': self.id,
                        'skill_id': skill_rec.id,
                        'proficiency_level': '3',
                        'years_of_experience': 1.0,
                        'evidence': _("Détecté automatiquement dans le CV via '%s' et confirmé par RH.") % item.get('matched_text', s_name)
                    })
                    added_count += 1

        self.write({'stage': 'verified'})
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _("Compétences validées"),
                'message': _("%d nouvelle(s) compétence(s) intégrée(s) au profil confirmé.") % added_count,
                'type': 'info',
                'sticky': False,
            }
        }

    def action_validate_profile(self):
        self.write({'stage': 'verified'})

    def action_analyze_for_job(self):
        """Lance l'analyse d'adéquation IA pour le poste visé par ce candidat."""
        self.ensure_one()
        if not self.job_id:
            raise UserError(_("Veuillez d'abord sélectionner un poste visé pour ce candidat."))
        if not self.job_id.skill_line_ids:
            raise UserError(_("Le poste '%s' ne comporte aucune compétence requise configurée.") % self.job_id.name)
        engine = self.env['khdemni.matching.engine']
        match = engine.compute_single_match(self.job_id, self)
        return {
            'name': _('Analyse IA — %s') % self.job_id.name,
            'type': 'ir.actions.act_window',
            'res_model': 'khdemni.hr.match',
            'res_id': match.id,
            'view_mode': 'form',
            'target': 'current',
        }

    def action_hr_review(self):
        self.write({'stage': 'hr_review'})

    def action_schedule_interview(self):
        self.write({'stage': 'interview'})

    def action_select(self):
        """Décision humaine souveraine de sélection."""
        self.write({'stage': 'selected'})

    def action_reject(self):
        """Décision humaine souveraine de non-sélection."""
        self.write({'stage': 'rejected'})


class KhdemniCandidateSkill(models.Model):
    _name = 'khdemni.hr.candidate.skill'
    _description = 'Compétence attestée du candidat'
    _order = 'proficiency_level desc, years_of_experience desc'

    candidate_id = fields.Many2one('khdemni.hr.candidate', string='Candidat', required=True, ondelete='cascade', index=True)
    skill_id = fields.Many2one('khdemni.hr.skill', string='Compétence', required=True, index=True)
    proficiency_level = fields.Selection([
        ('1', '1 — Notions de base'),
        ('2', '2 — Intermédiaire / Pratique'),
        ('3', '3 — Confirmé / Autonome'),
        ('4', '4 — Avancé / Référent technique'),
        ('5', '5 — Expert / Maîtrise')
    ], string='Niveau de maîtrise', default='3', required=True)
    
    years_of_experience = fields.Float(string='Années de pratique', default=1.0)
    evidence = fields.Char(string='Preuve / Projet concret / Réalisation', help='Éléments attestant de la maîtrise')

    _sql_constraints = [
        ('cand_skill_unique', 'unique(candidate_id, skill_id)', 'Chaque compétence ne peut figurer qu\'une seule fois par profil candidat.')
    ]
