# Architecture Technique et Fonctionnelle — KHDEMNI

**Projet Académique IMSI-08 : IA et ressources humaines dans l'ERP : recrutement et compétences**  
**Auteur :** Aissa Belhaoua & Équipe IMSI-08  
**Version :** 1.0.0 — Odoo 18.0 Community Edition

---

## 1. Vue d'Ensemble du Système

**KHDEMNI** est une plateforme d'intelligence des talents et de recrutement éthique conçue comme une extension native pour **Odoo 18.0 Community Edition**, couplée à un microservice indépendant d'intelligence artificielle fondé sur l'apprentissage profond multilingue.

### Principes Architecturaux Directeurs
1. **Source unique de vérité métier :** Odoo 18 et sa base de données relationnelle PostgreSQL détiennent l'intégralité des données transactionnelles, référentiels de postes et dossiers de candidatures. Le microservice IA est stateless et n'accède pas directement à PostgreSQL.
2. **L'IA recommande, l'humain décide :** Aucune décision de sélection ou de rejet n'est automatisée. Toutes les étapes clés nécessitent l'arbitrage d'un recruteur ou d'un responsable RH.
3. **Résilience et haute disponibilité :** En cas d'indisponibilité du microservice IA, le moteur d'adéquation bascule instantanément et de façon transparente sur un mode de secours déterministe certifié basé sur des règles métier.
4. **Confidentialité et minimisation des données :** Les données hautement sensibles (genre, âge, origine, photographie, situation matrimoniale) sont strictement exclues de l'espace vectoriel et des critères algorithmiques.

---

## 2. Schéma d'Architecture Globale

```
+---------------------------------------------------------------------------------+
|                                 CLIENT NAVIGATEUR                                |
|        Interface Utilisateur Odoo Web (Composants OWL, SCSS Warm Minimalism)     |
|   • Tableau de Bord KHDEMNI   • Comparateur Profils   • Fairness Lab Interactif |
+---------------------------------------------------------------------------------+
                                      |
                                      | HTTP / JSON-RPC (Web Assets Backend)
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
|   [Couche Modèles ORM]                                                          |
|     - khdemni.hr.job & khdemni.hr.job.skill (Fiches de poste & pondérations)    |
|     - khdemni.hr.candidate & candidate.skill (Dossiers anonymisés & CVs)        |
|     - khdemni.hr.match & match.skill.detail (Scores & explicabilité)            |
|     - khdemni.hr.training (Catalogue de formation pour montée en compétences)   |
|     - khdemni.hr.fairness.experiment & result (Audit de biais algorithmique)    |
|                                                                                 |
|   [Couche Services Métier]                                                      |
|     - khdemni.ai.client (Client HTTP sécurisé avec timeouts et gestion d'erreurs)
|     - khdemni.matching.engine (Orchestrateur pondéré et fallback de secours)     |
|     - khdemni.fairness.engine (Simulateur des 4 protocoles synthétiques)       |
+---------------------------------------------------------------------------------+
         |                                                       |
         | PostgreSQL Native Driver                              | HTTP Interne Docker
         v                                                       v
+----------------------------------+   +------------------------------------------+
|  POSTGRESQL 15 (BASE DE DONNÉES) |   |    MICROSERVICE IA FASTAPI (KHDEMNI AI)  |
|  - Persistance volumes Docker    |   |    Port interne : 8000                   |
|  - Intégrité relationnelle       |   |                                          |
|  - Tables Odoo & Index B-Tree    |   |  [Endpoints RESTful]                     |
+----------------------------------+   |    - GET  /health                        |
                                       |    - POST /api/v1/extract-cv             |
                                       |    - POST /api/v1/extract-skills         |
                                       |    - POST /api/v1/semantic-similarity    |
                                       |    - POST /api/v1/batch-similarity       |
                                       |    - POST /api/v1/match/explain          |
                                       |                                          |
                                       |  [Moteurs & Traitements IA]              |
                                       |    - Sentence Transformers (CPU PyTorch) |
                                       |      paraphrase-multilingual-MiniLM-L12  |
                                       |    - pypdf (Extraction PDF conservatrice)|
                                       |    - python-docx (Extraction DOCX)       |
                                       |    - Cosine Similarity & Normalisation   |
                                       +------------------------------------------+
```

---

## 3. Composants Applicatifs Détaillés

### 3.1. Module Odoo 18 (`khdemni_hr_ai`)
- **Fiches de poste (`khdemni.hr.job`) :** Définition des exigences en termes d'années d'expérience, niveau d'études, et grille de compétences obligatoires ou souhaitées avec pondérations (0.5 à 5.0) et niveaux visés (1 à 5).
- **Vivier de candidats (`khdemni.hr.candidate`) :** Gestion des dossiers sous pseudonyme ou identifiant neutre (ex: `Profil DEV-01`). Prise en charge des pièces jointes CV (PDF, DOCX).
- **Extraction assistée :** Déclenchement de l'extraction par l'utilisateur RH, affichage des suggestions de compétences extraites dans un espace tampon pour confirmation humaine explicite.
- **Moteur de Matching (`khdemni.hr.match`) :** Synthèse explicable détaillant les compétences validées, les compétences proches (équivalences technologiques), les manques critiques et les points de vigilance pour l'entretien d'embauche.
- **Recommandation de Formations (`khdemni.hr.training`) :** Détection automatique des compétences cibles manquantes et mise en relation directe avec les modules de formation configurés.

### 3.2. Microservice IA FastAPI
- **Modèle d'Embeddings :** `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`. Ce modèle produit des vecteurs de dimension 384 supportant nativement plus de 50 langues, notamment le français, l'anglais et l'arabe.
- **Inférence CPU optimisée :** Préchargement du modèle au démarrage (`lifespan`) pour garantir des temps de réponse inférieurs à 80 ms par inférence unitaire sans saturer les ressources de l'hôte.
- **Parsing conservateur :** L'extraction de documents (`cv_parser.py`) et l'identification de compétences (`skill_extractor.py`) ne procèdent à aucune extrapolation ou hallucination générative : seules les compétences attestées ou liées à des synonymes déclarés sont reconnues.

---

## 4. Sécurité et Gestion des Flux
- Réseau Docker privé (`khdemni_net`) isolant le microservice IA et la base de données PostgreSQL de l'extérieur. Seul le port Odoo (8070 sur l'hôte) et éventuellement le port IA (8000) sont exposés.
- Droits d'accès stricts gérés par les groupes de sécurité Odoo :
  - `group_khdemni_user` : Consultation et gestion opérationnelle des candidats et des évaluations.
  - `group_khdemni_manager` : Accès aux configurations des pondérations algorithmiques, aux paramètres du serveur IA et à l'exécution des campagnes d'audit d'équité.
