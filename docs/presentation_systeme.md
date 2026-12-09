# KHDEMNI — Explication du Système (Vues, Pages & Flux de Recrutement)

**Plateforme :** AI Talent Intelligence Platform  
**Stack :** Odoo 18.0 Community Edition + Microservice IA FastAPI (PostgreSQL 15)  
**Règle d'or :** *« L'IA recommande, le recruteur décide. »*

---

## 1. Architecture Générale

Le système **KHDEMNI** (`addons/khdemni_hr_ai`) repose sur trois couches :
- **Interface Web Odoo 18 (OWL & XML)** : vues métier natives, tableaux de bord, comparateur de profils et Fairness Lab.
- **Serveur Applicatif Odoo 18.0** : gestion des postes, vivier de candidats anonymisé, moteur d'adéquation hybride (avec mode secours déterministe en cas de panne réseau) et recommandations de formation.
- **Microservice IA FastAPI (`ai_service/`, port interne 8000)** : plongements sémantiques multilingues (`paraphrase-multilingual-MiniLM` — Français, Anglais, Arabe), extraction PDF/DOCX (`pypdf`/`docx`), similarité cosinus et explicabilité unitaire.

---

## 2. Les Vues Odoo 18 (`addons/khdemni_hr_ai/views/`)

Les vues XML structurent les données et formulaires métier du module :

| Fichier XML | Rôle principal |
| :--- | :--- |
| `job_views.xml` | **Fiches de Poste & Pondérations** : définition des compétences cibles (obligatoires vs souhaitées, poids de 1 à 3, niveaux de 1 à 5). |
| `candidate_views.xml` | **Vivier de Candidats** : profils anonymisés (ex. *Profil DEV-01*, *Profil CAND-10*), dépôt et extraction assistée de CV (PDF/DOCX). |
| `match_views.xml` | **Résultats de Matching** : affichage du score hybride décomposé, compétences validées/manquantes, recommandations d'entretien et boutons d'arbitrage RH. |
| `skill_views.xml` | **Référentiel de Compétences** : catalogue des compétences techniques et transversales. |
| `training_views.xml` | **Formations (Upskilling)** : catalogue des modules de formation recommandés pour combler les écarts détectés. |
| `dashboard_views.xml` | **Action & conteneur du Tableau de Bord** KHDEMNI Overview. |
| `fairness_views.xml` | **Vues du Fairness Lab** : résultats d'audit d'équité algorithmique et export PDF. |
| `menu_views.xml` | **Navigation** : arborescence des menus (*KHDEMNI > Vue d'ensemble*, *Recrutement*, *Gouvernance & Équité*). |
| `res_config_settings_views.xml` | **Paramètres** : configuration du module et connexion au microservice IA. |

---

## 3. Les Pages Interactives OWL (`addons/khdemni_hr_ai/static/src/`)

Trois pages interactives développées en **OWL** (avec styles SCSS *Warm Minimalism*) offrent une expérience visuelle dédiée :

1. **Tableau de Bord — KHDEMNI Overview** (`khdemni_dashboard.js` / `khdemni_dashboard.xml`)
   - **Menu :** *KHDEMNI > Vue d'ensemble*
   - **Contenu :** KPIs en temps réel (nombre de candidats, postes actifs, score moyen), état du pipeline de recrutement et compétences les plus recherchées.

2. **Comparateur de Profils Côte à Côte** (`khdemni_comparison.js` / `khdemni_comparison.xml`)
   - **Menu :** *Recrutement > Comparateur de Profils*
   - **Contenu :** Sélection d'un poste et comparaison simultanée de plusieurs candidats sur leurs scores et compétences.

3. **Fairness Lab (Audit d'Équité Algorithmique)** (`khdemni_fairness_lab.js` / `khdemni_fairness_lab.xml`)
   - **Menu :** *Gouvernance & Équité > Fairness Lab*
   - **Contenu :** Banc d'essai présentant les 4 protocoles de test (invariance d'identité à 100%, neutralité aux loisirs et adresses, résilience aux formulations linguistiques) et bouton **Télécharger Certificat PDF**.

---

## 4. Le Flux de Recrutement (6 Étapes)

```
[1. Fiche de Poste] ──> [2. Candidat & CV] ──> [3. Matching IA]
                                                       │
[6. Arbitrage RH] <── [5. Upskilling] <── [4. Score Explicable]
```

1. **Définition du Poste & Pondérations** : Le recruteur crée une fiche de poste et configure la grille de compétences cibles (obligatoires vs souhaitées, poids 1 à 3, niveaux 1 à 5).
2. **Réception du Candidat & Extraction de CV** : Le CV (PDF/DOCX) est analysé par extraction assistée, puis le recruteur **confirme humainement** les compétences suggérées.
3. **Lancement du Matching Sémantique Multilingue** : Un clic sur **Lancer le matching IA** interroge le microservice FastAPI (FR/EN/AR).
4. **Décomposition Transparente du Score** :
   - **Compétences : 70%**
   - **Sémantique : 20%**
   - **Expérience : 10%**
   - *(Un mode secours déterministe certifié prend le relais en cas de panne réseau.)*
5. **Recommandation de Formation (Upskilling)** : En cas d'écart détecté (ex. compétence *Docker* manquante), le bouton **Recommander des formations** propose automatiquement les modules adaptés.
6. **Arbitrage Humain Souverain** : Aucune décision n'est automatisée. Le recruteur tranche via les boutons **Pré-sélectionner**, **Valider la sélection** ou **Écarter**.
