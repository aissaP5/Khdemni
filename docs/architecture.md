# Architecture Technique et Fonctionnelle — KHDEMNI

**Projet Académique IMSI-08 : IA et ressources humaines dans l'ERP : recrutement et compétences**  
**Auteur :** Aissa Belhaoua & Équipe IMSI-08  
**Version :** 1.1.0 — Odoo 18.0 Community Edition

---

## 1. Vue d'Ensemble du Système

**KHDEMNI** est une plateforme d'intelligence des talents et de recrutement éthique conçue comme un module natif pour **Odoo 18.0 Community Edition**, couplée à un microservice indépendant **FastAPI** qui orchestre l'extraction documentaire et l'analyse sémantique via l'API **Groq**, avec un mode lexical déterministe de secours.

### Principes Architecturaux Directeurs
1. **Source unique de vérité métier :** Odoo 18 et PostgreSQL 15 détiennent l'intégralité des données transactionnelles, référentiels de postes et dossiers de candidatures. Le microservice FastAPI est stateless et n'accède pas directement à PostgreSQL.
2. **L'IA recommande, l'humain décide :** Aucune décision de sélection ou de rejet n'est automatisée. Toutes les compétences extraites doivent être vérifiées (niveau et expérience confirmés manuellement) et les décisions finales d'embauche ou de rejet sont réservées au groupe `group_khdemni_manager`.
3. **Résilience et transparence des modes :** Chaque évaluation enregistre explicitement le mode de calcul appliqué (`groq_llm`, `lexical_fallback` TF-IDF ou `odoo_fallback` Jaccard).
4. **Minimisation des données transmises :** Les nom, prénom, texte brut complet du CV (`cv_text`) et données privées ne sont jamais envoyés au moteur de matching. Lorsqu'un traitement Groq est effectué, seules les informations professionnelles structurées (et des extraits avec e-mails/téléphones/URLs masqués lors de l'extraction) sont transmises au fournisseur externe Groq.

---

## 2. Schéma d'Architecture Globale

```text
+---------------------------------------------------------------------------------+
|                                 CLIENT NAVIGATEUR                                |
|        Interface Utilisateur Odoo Web (Composants OWL, SCSS Warm Minimalism)     |
|   • Tableau de Bord KHDEMNI   • Comparateur Profils   • Fairness Lab Synthétique |
+---------------------------------------------------------------------------------+
                                      |
                                      | HTTP / JSON-RPC (Contrôleurs authentifiés)
                                      v
+---------------------------------------------------------------------------------+
|                        SERVEUR APPLICATIF ODOO 18.0 (WEB)                       |
|   Module Addon Natif : addons/khdemni_hr_ai                                     |
|                                                                                 |
|   [Couche Contrôleurs & Actions OWL]                                           |
|     - /khdemni/dashboard/stats                                                  |
|     - /khdemni/candidates/compare                                               |
|     - /khdemni/fairness/data                                                    |
|                                                                                 |
|   [Couche Modèles ORM & RBAC]                                                   |
|     - khdemni.hr.job & khdemni.hr.job.skill (Fiches de poste & pondérations)    |
|     - khdemni.hr.candidate & candidate.skill (Compétences pending/validated)    |
|     - khdemni.hr.match & match.skill.detail (Scores, mode & décision RH)        |
|     - khdemni.hr.training (Catalogue de formations)                             |
|     - khdemni.hr.fairness.experiment & result (Banc d'essai synthétique)        |
|                                                                                 |
|   [Couche Services Métier]                                                      |
|     - khdemni.ai.client (Client HTTP avec header X-API-Key & timeouts)          |
|     - khdemni.matching.engine (Orchestrateur pondéré et fallback local Jaccard) |
|     - khdemni.fairness.engine (Exécution réelle des 4 protocoles synthétiques)  |
+---------------------------------------------------------------------------------+
         |                                                       |
         | PostgreSQL Driver                                     | HTTP Interne Docker
         v                                                       | (Réseau khdemni_net,
+----------------------------------+                             |  X-API-Key requis)
|  POSTGRESQL 15 (BASE DE DONNÉES) |                             v
|  - Volume khdemni_pg_data        |   +------------------------------------------+
|  - Tables Odoo & Index B-Tree    |   |    MICROSERVICE IA FASTAPI (KHDEMNI AI)  |
+----------------------------------+   |    Port interne : 8000 (non exposé hôte) |
                                       |                                          |
                                       |  [Endpoints RESTful]                     |
                                       |    - GET  /health (public Docker check)  |
                                       |    - POST /api/v1/extract-cv             |
                                       |    - POST /api/v1/extract-skills         |
                                       |    - POST /api/v1/semantic-similarity    |
                                       |    - POST /api/v1/batch-similarity       |
                                       |    - POST /api/v1/match/explain          |
                                       |                                          |
                                       |  [Traitements & Validation]              |
                                       |    - pypdf / python-docx (magic bytes,   |
                                       |      limites taille/pages/zip-bomb)      |
                                       |    - Groq API Client (JSON strict [0,1]) |
                                       |    - Secours lexical TF-IDF / BLAKE2b    |
                                       +------------------------------------------+
                                                                 |
                                                                 | HTTPS (si GROQ_API_KEY)
                                                                 v
                                       +------------------------------------------+
                                       |           GROQ CLOUD API (LLM)           |
                                       +------------------------------------------+
```

---

## 3. Composants Applicatifs Détaillés

### 3.1. Module Odoo 18 (`khdemni_hr_ai`)
- **Fiches de poste (`khdemni.hr.job`) :** compétences obligatoires ou souhaitées, poids d'importance (`0.1` à `10.0`) et niveaux visés (`1` à `5`).
- **Vivier de candidats (`khdemni.hr.candidate`) :** gestion des dossiers anonymisés, téléversement CV (PDF, DOCX, TXT). Les compétences détectées sont créées au statut `pending` avec le **passage justificatif du CV** et sans niveau ni ancienneté inventés ; seules les compétences passées au statut `validated` par un évaluateur entrent dans le matching.
- **Moteur de Matching (`khdemni.hr.match`) :** synthèse explicable détaillant les compétences validées, proches, manquantes, les points de vigilance pour l'entretien, le mode de calcul (`groq_llm`, `lexical_fallback`, `odoo_fallback`) et la décision RH réservée au responsable.
- **Périmètre multi-entreprise / mono-entreprise :** les modèles principaux intègrent `company_id` et des règles d'enregistrement (`ir.rule`) compatibles multi-entreprise, dans un contexte de démonstration académique initialement mono-organisation.

### 3.2. Microservice IA FastAPI (`ai_service/`)
- **Sécurité des accès :** tous les endpoints `/api/v1/*` exigent l'en-tête `X-API-Key` comparé en temps constant (`secrets.compare_digest`). Seul `/health` reste ouvert pour le healthcheck Docker sans exposer de secrets. Le port 8000 n'est plus publié sur l'hôte dans `docker-compose.yml` et le middleware CORS permissif `allow_origins=["*"]` a été supprimé.
- **Validation documentaire :** contrôle préalable de la taille (`MAX_UPLOAD_SIZE_MB`), de l'extension (`.pdf`, `.docx`, `.txt`, rejet explicite du format `.doc` binaire), de la signature réelle (magic bytes `%PDF-`, archive OpenXML valide avec protection anti zip-bomb `MAX_DOCX_UNCOMPRESSED_MB`, absence d'octets nuls dans `.txt`) et du nombre maximal de pages (`MAX_PDF_PAGES`).
- **Fournisseur Groq & repli lexical :** les réponses JSON Groq sont validées strictement (types finis, score dans `[0.0, 1.0]`, refus des booléens et valeurs hors bornes). En cas d'indisponibilité ou d'anomalie, le service bascule vers `LexicalFallbackManager` (TF-IDF n-grammes de caractères + hachage déterministe BLAKE2b).

---

## 4. Sécurité et Habilitations Odoo

- **`group_khdemni_user` (Spécialiste Recrutement / Évaluateur RH) :** lecture des postes actifs, des formations, du référentiel et des audits Fairness terminés ; création/édition de candidats, extraction CV, validation des compétences, lancement du matching et demande de revue technique.
- **`group_khdemni_manager` (Responsable RH / Auditeur d'Équité IA) :** hérite de `group_khdemni_user`, et détient seul les droits sur les fiches de poste, le référentiel, les formations, les décisions finales (`action_shortlist`, `action_hire`, `action_reject`, `action_select`, `action_schedule_interview`, protégés jusque dans `write()`) et l'exécution du Fairness Lab.
