# -*- coding: utf-8 -*-
import logging
from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

_logger = logging.getLogger(__name__)


class KhdemniCandidate(models.Model):
    _name = 'khdemni.hr.candidate'
    _description = 'Profil Candidat Anonymisé & Compétences KHDEMNI'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'create_date desc, id desc'

    company_id = fields.Many2one(
        'res.company',
        string='Entreprise',
        default=lambda self: self.env.company,
        required=True,
    )
    first_name = fields.Char(string='Prénom', tracking=True)
    last_name = fields.Char(string='Nom', tracking=True)
    name = fields.Char(
        string='Nom complet / Identifiant',
        required=True,
        default=lambda self: _('Nouveau candidat'),
        tracking=True,
        index=True,
        help='Renseigné automatiquement depuis Prénom + Nom (ou extrait du CV). Peut être anonymisé pour les audits.',
    )
    reference = fields.Char(
        string='Matricule Candidat',
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _('Nouveau'),
        index=True,
    )
    current_role = fields.Char(string='Titre / Poste actuel', tracking=True)
    job_id = fields.Many2one(
        'khdemni.hr.job',
        string='Poste visé',
        tracking=True,
        index=True,
        domain="[('active', '=', True)]",
        help="Poste pour lequel le candidat dépose sa candidature.",
    )
    professional_summary = fields.Text(string='Synthèse du parcours professionnel', tracking=True)
    education = fields.Char(string='Dernier diplôme / Formation')
    experience_years = fields.Float(string='Années d\'expérience totale', default=0.0, tracking=True)
    languages = fields.Char(string='Langues de travail (ex: Français, Anglais, Arabe)', default='Français, Anglais')
    profile_info_status = fields.Selection([
        ('confirmed', 'Confirmé par RH'),
        ('pending', 'Suggestions IA à confirmer'),
    ], string='Statut profil professionnel', default='confirmed', tracking=True)

    stage = fields.Selection([
        ('new', 'Nouveau dossier'),
        ('verified', 'Profil validé par RH'),
        ('analysis_pending', 'Analyse en attente'),
        ('analyzed', 'Analysé par l\'IA'),
        ('hr_review', 'Revue collégiale RH'),
        ('interview', 'Entretien programmé'),
        ('selected', 'Candidature retenue'),
        ('rejected', 'Candidature non retenue'),
    ], string='Étape de recrutement', default='new', tracking=True, required=True)

    cv_file = fields.Binary(string='Document CV (PDF / DOCX / TXT)', attachment=True)
    cv_filename = fields.Char(string='Nom du fichier CV')
    cv_text = fields.Text(string='Texte brut extrait du CV', readonly=True)
    cv_extraction_message = fields.Char(string='Statut de l\'extraction', readonly=True)
    cv_external_ai_used = fields.Boolean(string='Extraction enrichie via Groq', readonly=True)
    cv_privacy_notice = fields.Char(string='Notice de confidentialité', readonly=True)

    extracted_skills_suggestion = fields.Text(
        string='Synthèse des suggestions extraites (En attente de validation RH)',
        readonly=True,
        help='Compétences identifiées automatiquement avec leur passage justificatif. Le recruteur doit confirmer niveau et expérience.',
    )

    skill_line_ids = fields.One2many(
        'khdemni.hr.candidate.skill',
        'candidate_id',
        string='Toutes les compétences',
    )
    pending_skill_line_ids = fields.One2many(
        'khdemni.hr.candidate.skill',
        'candidate_id',
        string='Compétences en attente de vérification',
        domain=[('validation_status', '=', 'pending')],
    )
    validated_skill_line_ids = fields.One2many(
        'khdemni.hr.candidate.skill',
        'candidate_id',
        string='Compétences validées par le recruteur',
        domain=[('validation_status', '=', 'validated')],
    )
    pending_skill_count = fields.Integer(
        string='Compétences à vérifier',
        compute='_compute_skill_counts',
    )

    match_ids = fields.One2many(
        'khdemni.hr.match',
        'candidate_id',
        string='Évaluations de compatibilité',
    )

    match_count = fields.Integer(string='Nb Évaluations', compute='_compute_match_count')
    highest_score = fields.Float(string='Score max (%)', compute='_compute_match_count', digits=(5, 1))

    @api.onchange('first_name', 'last_name')
    def _onchange_full_name(self):
        full = " ".join(p.strip() for p in (self.first_name, self.last_name) if p and p.strip())
        if full:
            self.name = full

    def _check_evaluator_access(self):
        if not self.env.su and not self.env.user.has_group('khdemni_hr_ai.group_khdemni_user'):
            raise AccessError(_("Accès réservé aux évaluateurs ou responsables RH KHDEMNI."))

    def _check_manager_access(self):
        if not self.env.su and not self.env.user.has_group('khdemni_hr_ai.group_khdemni_manager'):
            raise AccessError(_("Cette décision finale de recrutement est réservée au Responsable RH."))

    @api.model_create_multi
    def create(self, vals_list):
        self._check_evaluator_access()
        restricted_stages = ('interview', 'selected', 'rejected')
        for vals in vals_list:
            if vals.get('stage') in restricted_stages:
                self._check_manager_access()
            if vals.get('reference', _('Nouveau')) == _('Nouveau'):
                vals['reference'] = self.env['ir.sequence'].next_by_code('khdemni.hr.candidate') or _('Nouveau')
            if (not vals.get('name') or vals.get('name') == _('Nouveau candidat')) and (
                vals.get('first_name') or vals.get('last_name')
            ):
                vals['name'] = " ".join(p.strip() for p in (vals.get('first_name'), vals.get('last_name')) if p and p.strip())
        return super().create(vals_list)

    def write(self, vals):
        self._check_evaluator_access()
        if 'stage' in vals:
            target_stage = vals['stage']
            restricted_stages = ('interview', 'selected', 'rejected')
            if target_stage in restricted_stages or any(r.stage in ('selected', 'rejected') for r in self):
                self._check_manager_access()
        return super().write(vals)

    @api.constrains('experience_years')
    def _check_experience_positive(self):
        for rec in self:
            if rec.experience_years < 0:
                raise ValidationError(_("Le nombre d'années d'expérience ne peut pas être négatif."))

    @api.depends('skill_line_ids', 'skill_line_ids.validation_status')
    def _compute_skill_counts(self):
        for cand in self:
            cand.pending_skill_count = len(
                cand.skill_line_ids.filtered(lambda s: s.validation_status == 'pending')
            )

    @api.depends('match_ids', 'match_ids.overall_score')
    def _compute_match_count(self):
        for cand in self:
            cand.match_count = len(cand.match_ids)
            if cand.match_ids:
                cand.highest_score = max(cand.match_ids.mapped('overall_score'))
            else:
                cand.highest_score = 0.0

    def action_extract_cv(self):
        """
        Extrait le texte du CV et crée des compétences en attente de vérification humaine
        (sans inventer de niveau de maîtrise ni d'années de pratique).
        """
        self.ensure_one()
        self._check_evaluator_access()
        if not self.cv_file:
            raise UserError(_("Veuillez d'abord joindre un fichier CV (PDF, DOCX ou TXT)."))

        ai_client = self.env['khdemni.ai.client'].get_client()
        raw_b64 = self.cv_file.decode('utf-8') if isinstance(self.cv_file, bytes) else self.cv_file
        filename = self.cv_filename or "candidat_cv.pdf"

        extract_res = ai_client.extract_cv(filename, raw_b64)
        if not extract_res.get('success'):
            self.write({
                'cv_extraction_message': extract_res.get('message', _("Échec de l'extraction")),
            })
            raise UserError(_("Erreur lors de l'extraction : %s") % extract_res.get('message'))

        extracted_text = extract_res.get('raw_text', '')

        skills_records = self.env['khdemni.hr.skill'].search([('active', '=', True)])
        known_taxonomy = [
            {'name': s.name, 'category': s.category, 'synonyms': s.get_synonyms_list()}
            for s in skills_records
        ]

        skills_res = ai_client.extract_skills(extracted_text, known_taxonomy)
        detected = skills_res.get('detected_skills', [])

        existing_skill_ids = set(self.skill_line_ids.mapped('skill_id').ids)
        suggestions_summary = []
        created_pending = 0

        for item in detected:
            s_name = item.get('skill_name')
            excerpt = (item.get('justification_excerpt') or item.get('matched_text') or s_name or '').strip()
            conf_pct = int(float(item.get('confidence', 0.0)) * 100)
            suggestions_summary.append(
                f"• {s_name} ({item.get('category', 'technical')}) [confiance: {conf_pct}%] — Extrait: « {excerpt} »"
            )

            skill_rec = self.env['khdemni.hr.skill'].search([('name', '=', s_name)], limit=1)
            if skill_rec and skill_rec.id not in existing_skill_ids:
                self.env['khdemni.hr.candidate.skill'].create({
                    'candidate_id': self.id,
                    'skill_id': skill_rec.id,
                    'validation_status': 'pending',
                    'proficiency_level': False,
                    'years_of_experience': 0.0,
                    'evidence': _("Passage justificatif CV : « %s »") % excerpt[:220],
                })
                existing_skill_ids.add(skill_rec.id)
                created_pending += 1

        ext_used = bool(extract_res.get('external_ai_used') or skills_res.get('external_ai_used'))
        privacy_notice = extract_res.get('privacy_notice') or (
            _("Avertissement : des données professionnelles ont été transmises à l'API externe Groq.")
            if ext_used
            else _("Extraction locale uniquement.")
        )

        vals_to_write = {
            'cv_text': extracted_text,
            'cv_extraction_message': _("Extrait avec succès (%d mots, %d compétence(s) en attente de vérification)") % (
                extract_res.get('word_count', 0), len(detected)
            ),
            'cv_external_ai_used': ext_used,
            'cv_privacy_notice': privacy_notice,
            'extracted_skills_suggestion': (
                "\n".join(suggestions_summary)
                if suggestions_summary
                else _("Aucune compétence du référentiel détectée automatiquement.")
            ),
        }

        profile = extract_res.get('extracted_profile') or {}
        profile_prefilled = False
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
                profile_prefilled = True
            if profile.get('education') and not self.education:
                vals_to_write['education'] = profile['education']
                profile_prefilled = True
            if profile.get('languages') and self.languages in (False, '', 'Français, Anglais'):
                vals_to_write['languages'] = profile['languages']
                profile_prefilled = True
            if profile.get('professional_summary') and not self.professional_summary:
                vals_to_write['professional_summary'] = profile['professional_summary']
                profile_prefilled = True
            if profile.get('experience_years') is not None and not self.experience_years:
                try:
                    vals_to_write['experience_years'] = max(0.0, float(profile['experience_years']))
                    profile_prefilled = True
                except (TypeError, ValueError):
                    pass

        if profile_prefilled:
            vals_to_write['profile_info_status'] = 'pending'

        self.write(vals_to_write)

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _("Extraction du CV terminée"),
                'message': _(
                    "%d nouvelle(s) compétence(s) proposée(s) en attente de vérification. "
                    "Renseignez le niveau et l'expérience avant validation."
                ) % created_pending,
                'type': 'success',
                'sticky': False,
            },
        }

    def action_confirm_extracted_skills(self):
        """
        Valide les compétences en attente pour lesquelles le recruteur a explicitement
        confirmé le niveau de maîtrise (1 à 5). Ne génère jamais de niveau arbitraire.
        """
        self.ensure_one()
        self._check_evaluator_access()
        pending_lines = self.skill_line_ids.filtered(lambda l: l.validation_status == 'pending')
        if not pending_lines:
            if self.validated_skill_line_ids:
                self.write({'stage': 'verified'})
                return {
                    'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {
                        'title': _("Profil vérifié"),
                        'message': _("Toutes les compétences sont déjà vérifiées."),
                        'type': 'info',
                        'sticky': False,
                    },
                }
            raise UserError(_("Aucune compétence en attente de vérification. Extrayez un CV ou ajoutez une compétence manuellement."))

        ready_lines = pending_lines.filtered(lambda l: bool(l.proficiency_level))
        missing_level_lines = pending_lines.filtered(lambda l: not l.proficiency_level)

        if not ready_lines:
            names = ", ".join(missing_level_lines.mapped('skill_id.name'))
            raise UserError(
                _(
                   "Veuillez renseigner le niveau de maîtrise (1 à 5) "
                   "pour les compétences en attente : %s. "
                   "Les années de pratique peuvent rester à 0 "
                   "si elles ne sont pas connues."
                )
                % names
            )

        ready_lines.write({'validation_status': 'validated'})

        if not missing_level_lines:
            self.write({'stage': 'verified'})
            msg = _("%d compétence(s) validée(s) par le recruteur. Profil prêt pour le matching.") % len(ready_lines)
        else:
            remaining = ", ".join(missing_level_lines.mapped('skill_id.name'))
            msg = _("%d compétence(s) validée(s). En attente de niveau pour : %s") % (len(ready_lines), remaining)

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _("Validation des compétences"),
                'message': msg,
                'type': 'info',
                'sticky': False,
            },
        }

    def action_confirm_profile_info(self):
        self._check_evaluator_access()
        self.write({'profile_info_status': 'confirmed'})

    def action_validate_profile(self):
        self._check_evaluator_access()
        self.write({'stage': 'verified', 'profile_info_status': 'confirmed'})

    def action_view_matches(self):
        """Ouvre les évaluations de compatibilité du candidat."""

        self.ensure_one()
        self._check_evaluator_access()

        return {
            'name': _('Évaluations du candidat'),
            'type': 'ir.actions.act_window',
            'res_model': 'khdemni.hr.match',
            'view_mode': 'list,form',
            'domain': [
                ('candidate_id', '=', self.id)
            ],
            'context': {
                'default_candidate_id': self.id,
            },
            'target': 'current',
        }

    def action_view_highest_match(self):
        """Ouvre la meilleure évaluation du candidat."""

        self.ensure_one()
        self._check_evaluator_access()

        best_match = self.match_ids.sorted(
            key=lambda match: match.overall_score,
            reverse=True,
        )[:1]

        if not best_match:
            raise UserError(
                _("Aucune évaluation n'est disponible pour ce candidat.")
            )

        return {
            'name': _('Meilleure évaluation'),
            'type': 'ir.actions.act_window',
            'res_model': 'khdemni.hr.match',
            'res_id': best_match.id,
            'view_mode': 'form',
            'target': 'current',
        }
    def action_analyze_for_job(self):
        """Lance l'analyse d'adéquation IA pour le poste visé par ce candidat."""
        self.ensure_one()
        self._check_evaluator_access()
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
        self._check_evaluator_access()
        self.write({'stage': 'hr_review'})

    def action_schedule_interview(self):
        self._check_manager_access()
        self.write({'stage': 'interview'})

    def action_select(self):
        """Décision humaine souveraine de sélection (Responsable RH uniquement)."""
        self._check_manager_access()
        self.write({'stage': 'selected'})

    def action_reject(self):
        """Décision humaine souveraine de non-sélection (Responsable RH uniquement)."""
        self._check_manager_access()
        self.write({'stage': 'rejected'})


class KhdemniCandidateSkill(models.Model):
    _name = 'khdemni.hr.candidate.skill'
    _description = 'Compétence du candidat (avec statut de vérification humaine)'
    _order = 'validation_status asc, proficiency_level desc, years_of_experience desc'

    candidate_id = fields.Many2one('khdemni.hr.candidate', string='Candidat', required=True, ondelete='cascade', index=True)
    skill_id = fields.Many2one('khdemni.hr.skill', string='Compétence', required=True, index=True)
    validation_status = fields.Selection([
        ('pending', 'En attente de vérification'),
        ('validated', 'Validée par RH'),
        ('rejected', 'Écartée'),
    ], string='Statut de vérification', default='validated', required=True, index=True)

    proficiency_level = fields.Selection([
        ('1', '1 — Notions de base'),
        ('2', '2 — Intermédiaire / Pratique'),
        ('3', '3 — Confirmé / Autonome'),
        ('4', '4 — Avancé / Référent technique'),
        ('5', '5 — Expert / Maîtrise'),
    ], string='Niveau de maîtrise', required=False, default=False)

    years_of_experience = fields.Float(string='Années de pratique', default=0.0)
    evidence = fields.Char(
        string='Extrait justificatif CV / Preuve',
        help='Passage du CV ou réalisation attestant de la compétence',
    )

    _sql_constraints = [
        ('cand_skill_unique', 'unique(candidate_id, skill_id)', "Chaque compétence ne peut figurer qu'une seule fois par profil candidat.")
    ]

    @api.constrains('validation_status', 'proficiency_level', 'years_of_experience')
    def _check_skill_validation_integrity(self):
        for rec in self:
            if rec.years_of_experience < 0:
                raise ValidationError(_("Les années de pratique ne peuvent pas être négatives."))
            if rec.validation_status == 'validated' and not rec.proficiency_level:
                raise ValidationError(
                    _("La compétence '%s' ne peut pas être validée sans niveau de maîtrise confirmé par le recruteur.")
                    % rec.skill_id.name
                )

    def action_validate_skill(self):
        if not self.env.su and not self.env.user.has_group('khdemni_hr_ai.group_khdemni_user'):
            raise AccessError(_("Accès refusé pour valider une compétence."))
        for rec in self:
            if not rec.proficiency_level:
                raise UserError(
                    _("Veuillez définir le niveau de maîtrise (1 à 5) pour '%s' avant de la valider.")
                    % rec.skill_id.name
                )
        self.write({'validation_status': 'validated'})

    def action_reject_skill(self):
        if not self.env.su and not self.env.user.has_group('khdemni_hr_ai.group_khdemni_user'):
            raise AccessError(_("Accès refusé pour écarter une compétence."))
        self.write({'validation_status': 'rejected'})
