# Rapport de Tests & Assurance Qualité — KHDEMNI

**Projet Académique IMSI-08 : IA et ressources humaines dans l'ERP : recrutement et compétences**  
**Plateforme :** KHDEMNI — Talent Intelligence  
**Auteurs :** Aissa Belhaoua & Équipe IMSI-08  
**Dernière mise à jour :** 11 Décembre 2026

---

## 1. Inventaire Réel des Suites de Tests

Le dépôt contient **45 tests automatisés** répartis sur deux suites :

| Suite | Fichiers | Nb de tests | Périmètre |
| :--- | :--- | :---: | :--- |
| **Microservice FastAPI (`ai_service/tests/`)** | `test_api.py` (10), `test_cv_parser.py` (9), `test_embeddings.py` (8), `test_groq_integration.py` (1) | **28** | Authentification `X-API-Key`, limites upload/zip-bomb, validation magic bytes, extraction + extraits justificatifs, masquage PII, Groq simulé & erreurs, validation stricte $[0,1]$, fallback lexical déterministe, pondérations, classement, intégration Groq optionnelle. |
| **Addon Odoo 18 (`addons/khdemni_hr_ai/tests/`)** | `test_job.py` (3), `test_candidate.py` (4), `test_matching.py` (4), `test_fairness.py` (3), `test_security.py` (3) | **17** | Modèles ORM, séquences, extraction en attente de validation sans niveau inventé, minimisation des données envoyées, matching simulé Groq et fallback Odoo, contraintes de pondérations, 4 expériences Fairness Lab réelles (mockées), RBAC évaluateur vs responsable RH. |
| **TOTAL DÉPÔT** | **9 fichiers de test** | **45** | |

---

## 2. Résultats Réellement Observés lors de l'Audit

### 2.1. Exécution locale du microservice FastAPI (`ai_service/tests/`)
Commande exécutée sur l'environnement Python 3.13 local (sans conteneur Docker) :
```powershell
Set-Location ai_service
python -m unittest discover -s tests -v
```
Résultat observé :
- **Exécutés avec succès :** **25 / 28** (`OK`, durée `0.168s`).
- **Ignorés (`skipped=3`) :**
  1. `test_05_real_pdf_extraction` (`pypdf` absent sur l'hôte Windows, présent dans l'image Docker `ai_service`).
  2. `test_06_real_docx_extraction` (`python-docx` absent sur l'hôte Windows, présent dans l'image Docker `ai_service`).
  3. `test_live_cross_lingual_similarity` (test d'intégration Groq réel volontairement désactivé par défaut tant que `RUN_LIVE_GROQ_TESTS=true` n'est pas défini, afin d'éviter toute consommation de crédits API en tests automatisés).
- **Échecs / Erreurs :** **0**.

### 2.2. Vérifications statiques et syntaxe
- Compilation AST Python : **42 fichiers `.py` valides** (0 erreur).
- Parsing XML Odoo : **23 fichiers `.xml` valides** (0 erreur).
- Validation `docker compose config -q` : **code de retour 0**.

### 2.3. Suite Odoo 18 (`addons/khdemni_hr_ai/tests/`)
- **Statut d'exécution locale :** **Non exécutée localement** (le démon Docker Desktop n'était pas démarré sur la machine hôte, empêchant l'accès à Odoo 18 + PostgreSQL 15).
- Commande à exécuter une fois Docker Desktop démarré pour valider l'ensemble de la suite Odoo :
```powershell
docker compose exec web odoo -u khdemni_hr_ai --test-enable --stop-after-init -d khdemni_db --test-tags /khdemni_hr_ai
```
- Et pour exécuter l'intégralité des 27 tests unitaires FastAPI (y compris `pypdf` et `python-docx`) dans le conteneur :
```powershell
docker compose exec ai_service pytest tests/ -v
```

---

## 3. Détail des Cas Couverts

### 3.1. Microservice IA (`ai_service/tests/`)
- **`test_api.py` (10 tests) :**
  - `/health` accessible sans clé API et sans fuite de secret.
  - Endpoints `/api/v1/*` retournant `401 Unauthorized` si `X-API-Key` absente ou invalide.
  - Extraction TXT Base64 (`200`), rejet JSON/multipart trop volumineux (`413`), rejet PDF falsifié et `.doc` hérité (`415`), rejet base64 invalide (`400`).
  - Extraction de compétences avec `justification_excerpt`.
  - Similarité sémantique : mode `lexical_fallback`, mode `groq_llm` simulé, rejet d'un score Groq hors `[0, 1]` (`1.75`) avec repli automatique.
  - Matching complet `/api/v1/match/explain` en mode fallback et avec Groq simulé, gestion d'une panne réseau `httpx.ConnectError` sans erreur 500, rejet de pondérations négatives/nulles (`422`) et cohérence de classement.
- **`test_cv_parser.py` (9 tests) :** nettoyage de texte, extraction TXT, rejet `.jpg`/`.doc`/faux PDF/TXT binaire nul, rejet zip-bomb DOCX (`413`), tests réels PDF/DOCX (actifs sous Docker), extraction exacte/synonymes + extraits justificatifs, taxonomie personnalisée et masquage PII (`redact_pii`).
- **`test_embeddings.py` (8 tests) :** similarités identique/orthogonale, chaînes vides, reproductibilité déterministe BLAKE2b, cohérence lexicale FR/EN/AR et validation stricte `validate_unit_score` (refus de `bool`, `NaN`, `Inf`, `< 0`, `> 1`).
- **`test_groq_integration.py` (1 test) :** test d'intégration Groq réel opt-in.

### 3.2. Addon Odoo 18 (`addons/khdemni_hr_ai/tests/`)
- **`test_job.py` (3 tests) :** création et séquence `JOB/`, contraintes sur poids `[0.1, 10.0]`, rejet expérience négative.
- **`test_candidate.py` (4 tests) :** création et séquence `CAND/`, contrainte exigeant le niveau de maîtrise avant validation, extraction CV créant des compétences `pending` avec extrait justificatif et sans niveau `3/5` ni `1 an` inventés, transitions du workflow.
- **`test_matching.py` (4 tests) :** repli Odoo, exclusion stricte de `cv_text`, `first_name` et `last_name` du payload envoyé au moteur, ignorance des compétences `pending`, matching avec réponse Groq/FastAPI simulée, anti-doublon, validation pondérations négatives et décisions RH.
- **`test_fairness.py` (3 tests) :** exécution complète et par protocole individuel des 4 expériences sur le moteur réel avec Groq simulé et en mode fallback, calcul du $\tau$ de Kendall et enregistrement des métadonnées/limites.
- **`test_security.py` (3 tests) :** blocage des utilisateurs sans rôle KHDEMNI, séparation stricte entre `group_khdemni_user` (bloqué sur décisions finales et Fairness Lab même via `.write()`) et `group_khdemni_manager`.
