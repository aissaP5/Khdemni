# KHDEMNI — Plateforme d'Intelligence des Talents & Recrutement Éthique

**Mini-Projet Académique IMSI-08 : « IA et ressources humaines dans l'ERP : recrutement et compétences »**  
**Stack :** Odoo 18.0 Community Edition · PostgreSQL 15 · FastAPI (Python 3.11) · Groq API · OWL / SCSS · Docker Compose  
**Auteurs :** Aissa Belhaoua & Équipe IMSI-08

---

## 1. Présentation et Objectifs

**KHDEMNI** (خدمْني) est une application de gestion des compétences et d'aide au recrutement intégrée nativement dans **Odoo 18.0 Community Edition**.  
Elle associe un module ERP métier (`khdemni_hr_ai`) à un microservice FastAPI dédié à l'analyse documentaire (PDF, DOCX, TXT) et au calcul d'adéquation via l'API **Groq** (LLM), complété par un mode lexical déterministe de secours.

### Principe cardinal
> **L'IA recommande, le recruteur décide.**  
> Aucun score n'est une probabilité d'embauche et aucune décision de sélection ou de rejet n'est automatisée.

---

## 2. Architecture Globale

```text
+-----------------------------------------------------------------------------+
|                        INTERFACE WEB ODOO 18 (OWL / SCSS)                   |
|  • Tableau de bord   • Comparateur de profils   • Fairness Lab synthétique  |
+-----------------------------------------------------------------------------+
                                      |
                                      | HTTP / JSON-RPC (Authentifié Odoo)
                                      v
+-----------------------------------------------------------------------------+
|                        SERVEUR APPLICATIF ODOO 18.0                         |
|  Addon : addons/khdemni_hr_ai                                               |
|  - RBAC : Évaluateur (group_khdemni_user) vs Responsable RH (manager)       |
|  - Validation humaine des compétences extraites avec extrait justificatif   |
|  - Matching pondéré : Compétences 70% · Sémantique 20% · Expérience 10%     |
|  - Repli local déterministe (Jaccard) si le microservice IA est injoignable |
+-----------------------------------------------------------------------------+
         |                                                   |
         | Driver PostgreSQL                                 | HTTP Interne Docker
         v                                                   | (Header X-API-Key,
+---------------------------------+                          |  port 8000 non exposé)
|        POSTGRESQL 15            |                          v
|  - Volume khdemni_pg_data       |   +---------------------------------------+
+---------------------------------+   |      MICROSERVICE IA FASTAPI          |
                                      |  - Parsing PDF/DOCX/TXT sécurisé      |
                                      |  - Extraction conservatrice + extraits|
                                      |  - Validation stricte JSON Groq [0,1] |
                                      |  - Secours lexical (TF-IDF n-grammes) |
                                      +---------------------------------------+
                                                             |
                                                             | HTTPS (si GROQ_API_KEY)
                                                             v
                                      +---------------------------------------+
                                      |          GROQ CLOUD API (LLM)         |
                                      |  Analyse sémantique & synthèse RH     |
                                      |  (données pro structurées uniquement) |
                                      +---------------------------------------+
```

---

## 3. Technologies Utilisées

- **ERP & UI :** Odoo 18.0 Community Edition, OWL (JavaScript ES Modules), XML, SCSS
- **Base de données :** PostgreSQL 15 Alpine (persistance Docker)
- **Microservice IA :** FastAPI, Uvicorn, Pydantic v2, httpx, `pypdf`, `python-docx`, `scikit-learn` (TF-IDF secours), `numpy`
- **Fournisseur IA :** Groq API (`GROQ_MODEL`, ex. `openai/gpt-oss-20b`) avec validation stricte des réponses JSON et repli lexical déterministe
- **Orchestration :** Docker Compose (compatible Docker Desktop Windows / Linux / macOS)

---

## 4. Fonctionnalités Principales

- **Fiches de poste & pondérations :** compétences obligatoires vs souhaitées, poids (`0.1` à `10.0`), niveaux attendus (`1` à `5`).
- **Vivier de candidats & extraction de CV :** import PDF, DOCX, TXT (validation d'extension, taille, nombre de pages et signature réelle), extraction conservatrice avec **passage justificatif du CV** et statut **En attente de vérification** (aucun niveau ni expérience n'est inventé automatiquement).
- **Moteur de matching explicable :** décomposition `70%` compétences validées / `20%` sémantique (Groq ou repli lexical TF-IDF) / `10%` expérience, avec traçabilité explicite du mode utilisé (`groq_llm`, `lexical_fallback`, `odoo_fallback`).
- **Comparateur côte à côte & catalogue de formations :** comparaison multi-candidats et suggestion de formations sur les compétences manquantes.
- **Fairness Lab (banc d'essai synthétique) :** exécution réelle du moteur de matching sur 4 protocoles contrôlés (invariance d'identité, neutralité des métadonnées privées, robustesse linguistique FR/EN, stabilité du classement avec $\tau$ de Kendall).
- **Gouvernance & RBAC :** séparation stricte entre *Évaluateur RH* et *Responsable RH* vérifiée côté serveur ORM et contrôleurs JSON.

---

## 5. Confidentialité & Utilisation de Groq

- Lorsque `GROQ_API_KEY` est configurée, certaines opérations (analyse sémantique du matching, synthèse factuelle, pré-remplissage/extraction avancée de CV) transmettent des données au fournisseur externe **Groq**.
- Pour limiter l'exposition des données personnelles :
  - Le texte brut complet du CV (`cv_text`), les nom et prénom ne sont **jamais** transmis au moteur de matching (`matching_engine.py`), qui n'envoie que les champs professionnels structurés et les compétences validées par le recruteur.
  - Les e-mails, numéros de téléphone et URLs sont masqués avant envoi à Groq lors de l'extraction.
- **Démonstrations académiques :** utilisez exclusivement des profils fictifs et anonymisés.

---

## 6. Installation Rapide (Docker Desktop)

### 1. Préparer les variables d'environnement
Copiez [`.env.example`](.env.example) vers `.env` et remplacez toutes les valeurs fictives par vos propres secrets :

```powershell
Copy-Item .env.example .env
```

Variables obligatoires dans `.env` :
- `POSTGRES_PASSWORD` : mot de passe PostgreSQL (non vide)
- `ADMIN_PASSWORD` : mot de passe maître Odoo (non vide)
- `AI_INTERNAL_API_KEY` : clé secrète partagée entre Odoo et FastAPI (générer une chaîne aléatoire)
- `GROQ_API_KEY` : votre clé API Groq (ou laisser vide pour exécuter le mode lexical de secours)

### 2. Construire et démarrer les conteneurs
```powershell
docker compose up -d --build
```

### 3. Vérifier l'état des services
```powershell
docker compose ps
```
Les trois services (`khdemni_postgres`, `khdemni_ai_service`, `khdemni_odoo_web`) doivent être `healthy` (`ai_service` n'expose pas son port 8000 sur l'hôte ; il est joignable uniquement par `web` sur le réseau interne `khdemni_net`).

### 4. Accéder à Odoo 18
Ouvrez `http://localhost:8070` (ou le port configuré via `ODOO_PORT`), créez la base `khdemni_db` avec le mot de passe maître `ADMIN_PASSWORD`, puis installez le module **`khdemni_hr_ai`**.

Pour plus de détails, consultez [docs/installation.md](docs/installation.md).

---

## 7. Guide de Démonstration (Jury IMSI-08)

1. **Tableau de bord (`KHDEMNI > Tableau de bord`) :** KPIs temps réel, pipeline de recrutement, compétences clés.
2. **Postes (`Recrutement > Postes`) :** pondérations et niveaux attendus par compétence.
3. **Extraction & validation humaine (`Recrutement > Candidats`) :** importer un CV fictif, lancer *Extraire le CV (IA)*, inspecter le passage justificatif et renseigner manuellement le niveau et l'expérience avant de valider chaque compétence.
4. **Matching explicable (`Analyse IA > Résultats`) :** vérifier les sous-scores (70/20/10), le mode utilisé (`groq_llm` ou secours) et les points de vigilance pour l'entretien.
5. **Formations & Comparateur (`Recrutement > Comparateur`) :** comparer les profils côte à côte et ouvrir les formations liées aux écarts.
6. **Fairness Lab (`Équité IA > Fairness Lab`) :** exécuter les 4 protocoles sur le moteur réel (en tant que Responsable RH) et exporter le rapport PDF.

---

## 8. Tests Automatisés

### Tests du microservice FastAPI (dans Docker)
```powershell
docker compose exec ai_service pytest tests/ -v
```

### Tests Odoo (`khdemni_hr_ai`) dans Docker
```powershell
docker compose exec web odoo -u khdemni_hr_ai --test-enable --stop-after-init -d khdemni_db --test-tags /khdemni_hr_ai
```

Les détails des tests exécutés, les cas couverts et les périmètres d'exécution sont documentés dans [docs/test_report.md](docs/test_report.md).

---

## 9. Documentation Technique

- [Architecture technique et fonctionnelle](docs/architecture.md)
- [Guide d'installation et d'exploitation](docs/installation.md)
- [Méthodologie mathématique & IA](docs/ai_methodology.md)
- [Étude d'équité algorithmique (Fairness Lab)](docs/fairness_study.md)
- [Charte d'usage éthique et de gouvernance](docs/usage_charter.md)
- [Guide utilisateur RH](docs/user_guide.md)
- [Rapport de tests & assurance qualité](docs/test_report.md)
- [Présentation du système](docs/presentation_systeme.md)
- [Rapport académique IMSI-08](docs/rapport_academique.md)

---

## 10. Limites Connues

- **Dépendance externe Groq :** l'analyse sémantique multilingue (notamment FR/EN/AR) repose sur Groq ; sans clé valide ou hors ligne, le système bascule sur des méthodes lexicales (`TF-IDF` n-grammes de caractères et `Jaccard`) qui ne capturent pas les équivalences sémantiques inter-lingues.
- **Pas d'OCR natif :** les PDF scannés sous forme d'images sans couche texte sont rejetés proprement avec un message explicite.
- **Fairness Lab synthétique :** les 4 expériences constituent un banc d'essai contrôlé sur profils synthétiques et ne remplacent pas un audit statistique sur recrutements réels.
- **Périmètre mono-entreprise par défaut :** bien que les règles `company_id` soient présentes sur les modèles principaux, le module est conçu pour une démonstration académique mono-organisation.

---

## 11. Auteurs

Projet conçu et réalisé par **Aissa Belhaoua** et l'équipe **IMSI-08** dans le cadre du module *IA et ressources humaines dans l'ERP : recrutement et compétences*.
