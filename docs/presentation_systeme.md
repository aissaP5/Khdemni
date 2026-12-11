# KHDEMNI — Présentation Technique du Système

**Plateforme :** AI Talent Intelligence Platform  
**Stack :** Odoo 18.0 Community Edition + Microservice FastAPI (Python 3.11) + Groq API + PostgreSQL 15  
**Règle d'or :** *« L'IA recommande, le recruteur décide. »*

---

## 1. Architecture Générale

Le système **KHDEMNI** (`addons/khdemni_hr_ai`) repose sur trois couches :
- **Interface Web Odoo 18 (OWL & XML) :** vues métier natives, tableau de bord, comparateur côte à côte et Fairness Lab.
- **Serveur Applicatif Odoo 18.0 :** gestion des postes, vivier de candidats, validation humaine des compétences extraites, moteur d'adéquation (70% compétences, 20% sémantique, 10% expérience), repli local déterministe et contrôles d'accès RBAC.
- **Microservice IA FastAPI (`ai_service/`, réseau interne Docker, authentifié par `X-API-Key`) :** extraction sécurisée PDF/DOCX/TXT, extraction conservatrice de compétences avec passages justificatifs, analyse sémantique via **Groq API** (avec validation JSON stricte $[0, 1]$) et mode lexical de secours (`TF-IDF` n-grammes de caractères + hachage BLAKE2b).

---

## 2. Les Vues Odoo 18 (`addons/khdemni_hr_ai/views/`)

| Fichier XML | Rôle principal |
| :--- | :--- |
| `job_views.xml` | Fiches de poste, compétences obligatoires/souhaitées, poids et niveaux attendus. |
| `candidate_views.xml` | Vivier de candidats, import CV, compétences *en attente de vérification* (avec extrait justificatif) vs *compétences validées*. |
| `match_views.xml` | Rapports de matching explicables, mode de calcul tracé (`groq_llm` / secours) et décisions RH réservées au responsable. |
| `skill_views.xml` | Référentiel de compétences et synonymes. |
| `training_views.xml` | Catalogue de formations pour combler les compétences manquantes. |
| `fairness_views.xml` | Campagnes du banc d'essai synthétique Fairness Lab et export PDF. |
| `res_config_settings_views.xml` | URL du microservice FastAPI, pondérations et avertissement sur l'usage de Groq. |

---

## 3. Les Pages Interactives OWL (`addons/khdemni_hr_ai/static/src/`)

1. **Tableau de Bord (`khdemni_dashboard.js/.xml`) :** KPIs en temps réel, pipeline de recrutement, compétences les plus demandées et activités récentes.
2. **Comparateur de Profils (`khdemni_comparison.js/.xml`) :** comparaison multi-colonnes par poste, filtres, formations suggérées et actions RH conditionnées au rôle.
3. **Fairness Lab (`khdemni_fairness_lab.js/.xml`) :** exécution réelle des 4 protocoles synthétiques (ou d'un protocole ciblé), affichage du $\tau$ de Kendall, du mode moteur et des limites méthodologiques.

---

## 4. Flux de Recrutement en 6 Étapes

1. **Fiche de poste** (Responsable RH) : définition des exigences et pondérations.
2. **Réception candidat & extraction CV** : parsing sécurisé (PDF/DOCX/TXT), proposition de compétences au statut `pending` avec passage justificatif du CV.
3. **Vérification humaine obligatoire** : le recruteur renseigne le niveau et l'expérience réels puis valide chaque compétence.
4. **Matching pondéré (70/20/10)** : envoi des seules données professionnelles structurées (sans nom ni CV brut) au microservice FastAPI + Groq (ou repli lexical).
5. **Recommandation de formations** : ciblage des écarts identifiés.
6. **Arbitrage humain souverain** : décision finale prise exclusivement par un Responsable RH (`group_khdemni_manager`).
