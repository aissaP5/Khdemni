# -*- coding: utf-8 -*-
{
    'name': 'KHDEMNI — Intelligence des Talents & Recrutement IA',
    'version': '18.0.1.0.0',
    'category': 'Human Resources/Recruitment',
    'summary': "Plateforme d'intelligence RH, matching sémantique de candidats et audit d'équité algorithmique (IMSI-08)",
    'description': """
KHDEMNI — Plateforme d'Intelligence des Talents & Recrutement Éthique
=====================================================================
Application d'intelligence artificielle dédiée aux ressources humaines, développée pour Odoo 18.0 Community Edition dans le cadre du projet académique IMSI-08 :
"IA et ressources humaines dans l'ERP : recrutement et compétences".

Fonctionnalités clés :
----------------------
* Gestion des référentiels de compétences et des fiches de poste avec pondérations.
* Gestion anonymisée et éthique des candidats et profils professionnels.
* Extraction assistée de compétences depuis les CVs (PDF, DOCX, TXT) avec passage justificatif et validation humaine du niveau.
* Moteur de matching hybride basé sur l'API Groq pour l'analyse sémantique et un repli lexical déterministe (TF-IDF / Jaccard) en mode hors ligne.
* Algorithme de scoring transparent et explicable (Compétences, Sémantique, Expérience).
* Recommandation de formations ciblées selon les écarts de compétences constatés.
* Laboratoire d'audit d'équité algorithmique (Fairness Lab) : 4 expériences synthétiques.
* Tableau de bord interactif OWL et comparateur de profils côte à côte.
* Principe fondamental : L'IA recommande, l'humain décide (aucune décision automatisée).
    """,
    'author': 'Aissa Belhaoua & Équipe IMSI-08',
    'license': 'LGPL-3',
    'depends': ['base', 'mail'],
    'data': [
        'security/security.xml',
        'security/ir.model.access.csv',
        'data/sequence_data.xml',
        'data/department_data.xml',
        'data/skill_data.xml',
        'data/training_catalogue_data.xml',
        'wizard/match_wizard_views.xml',
        'views/dashboard_views.xml',
        'views/job_views.xml',
        'views/candidate_views.xml',
        'views/skill_views.xml',
        'views/match_views.xml',
        'views/training_views.xml',
        'views/fairness_views.xml',
        'views/res_config_settings_views.xml',
        'views/menu_views.xml',
        'reports/report_match.xml',
        'reports/report_fairness.xml',
    ],
    'demo': [
        'demo/demo_skills.xml',
        'demo/demo_jobs.xml',
        'demo/demo_candidates.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'khdemni_hr_ai/static/src/scss/khdemni_variables.scss',
            'khdemni_hr_ai/static/src/scss/khdemni_theme.scss',
            'khdemni_hr_ai/static/src/scss/khdemni_dashboard.scss',
            'khdemni_hr_ai/static/src/scss/khdemni_comparison.scss',
            'khdemni_hr_ai/static/src/scss/khdemni_fairness.scss',
            'khdemni_hr_ai/static/src/js/khdemni_dashboard.js',
            'khdemni_hr_ai/static/src/js/khdemni_comparison.js',
            'khdemni_hr_ai/static/src/js/khdemni_fairness_lab.js',
            'khdemni_hr_ai/static/src/xml/khdemni_dashboard.xml',
            'khdemni_hr_ai/static/src/xml/khdemni_comparison.xml',
            'khdemni_hr_ai/static/src/xml/khdemni_fairness_lab.xml',
        ],
    },
    'images': ['static/description/icon.png'],
    'installable': True,
    'application': True,
    'auto_install': False,
}
