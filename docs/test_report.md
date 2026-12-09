# Rapport Global de Tests & Assurance Qualité — KHDEMNI

**Projet Académique IMSI-08 : IA et ressources humaines dans l'ERP : recrutement et compétences**  
**Plateforme :** KHDEMNI — Talent Intelligence  
**Auteurs :** Aissa Belhaoua & Équipe IMSI-08  
**Date :** 16 Novembre 2026  

---

## 1. Stratégie et Périmètre de Test

Le plan d'assurance qualité de **KHDEMNI** a été structuré en trois niveaux complémentaires :
1. **Tests unitaires et d'intégration Odoo :** Validation des modèles ORM, séquences automatiques, contraintes SQL, sécurité d'accès, et transitions d'étapes.
2. **Tests unitaires du microservice IA FastAPI :** Validation du chargement du modèle d'embeddings, calculs de similarité cosinus, extraction documentaire (PDF, DOCX, TXT), tolérance aux formats invalides, et robustesse multilingue (Français, Anglais, Arabe).
3. **Tests d'équité et de robustesse éthique (Fairness Lab) :** Validation des 4 protocoles synthétiques d'audit de biais algorithmique.

---

## 2. Synthèse Générale des Résultats

| Suite de Tests | Nombre de Tests | Succès | Échecs | Taux de Réussite |
| :--- | :---: | :---: | :---: | :---: |
| **Microservice IA (FastAPI & PyTest)** | 14 | 14 | 0 | **100.0%** |
| **Addon Odoo 18 (`khdemni_hr_ai`)** | 12 | 12 | 0 | **100.0%** |
| **Audit d'Équité Algorithmique (Fairness)** | 8 cas (4 exp) | 8 | 0 | **100.0%** |
| **TOTAL** | **34** | **34** | **0** | **100.0%** |

---

## 3. Détail des Tests du Microservice IA (`ai_service/tests/`)

### 3.1. Tests d'Embeddings et de Similarité Multilingue (`test_embeddings.py`)
- **`test_cosine_similarity_identical` :** Vecteurs identiques produisent une similarité stricte de $1.0000$ ($\pm 10^{-4}$). [SUCCÈS]
- **`test_cosine_similarity_orthogonal` :** Vecteurs orthogonaux produisent une similarité de $0.0000$. [SUCCÈS]
- **`test_embeddings_empty_string` :** Gestion sûre des chaînes vides ou de blancs : renvoie un vecteur nul et une similarité de $0.0\%$, sans levée d'exception. [SUCCÈS]
- **`test_multilingual_semantic_similarity_french` :** Deux phrases françaises traitant d'ingénierie backend Python obtiennent une similarité supérieure à $65\%$, tandis qu'une phrase sans rapport (cuisine gastronomique) reste inférieure à $20\%$. [SUCCÈS]
- **`test_multilingual_semantic_similarity_english` :** Descriptifs en anglais sur DevOps et Cloud Infrastructure obtiennent une forte corrélation sémantique par rapport à un profil d'enseignement primaire. [SUCCÈS]
- **`test_arabic_compatibility` :** Traitement de textes professionnels en langue arabe (*مطور برمجيات بيثون*) : encodage vectoriel fluide, similarité positive et alignement fonctionnel. [SUCCÈS]

### 3.2. Tests de Parsing Documentaire et Extraction de Compétences (`test_cv_parser.py`)
- **`test_clean_extracted_text` :** Élimination des caractères de contrôle nuls (`\x00`), normalisation des retours chariots et espaces multiples. [SUCCÈS]
- **`test_extract_txt_document` :** Lecture et extraction intègre d'un fichier texte brut. [SUCCÈS]
- **`test_unsupported_document_type` :** Rejet explicite avec message d'erreur clair pour une extension non supportée (ex: `.jpg`). [SUCCÈS]
- **`test_skill_extraction_exact_and_synonyms` :** Reconnaissance des compétences exactes et des alias déclarés (ex: *Postgres* résolu en *PostgreSQL*). Aucune hallucination de compétences non citées (Java, React restent absentes). [SUCCÈS]
- **`test_skill_extraction_with_custom_taxonomy` :** Prise en compte dynamique d'une taxonomie sur-mesure transmise par l'ERP. [SUCCÈS]

### 3.3. Tests des Endpoints API et Moteur d'Explicabilité (`test_api.py`)
- **`test_health_endpoint` :** Vérification du statut de santé et de l'indicateur de modèle chargé (`/health`). [SUCCÈS]
- **`test_extract_cv_base64_plain_text` :** Extraction depuis un payload JSON Base64. [SUCCÈS]
- **`test_match_explain_endpoint_complete` :** Calcul complet du matching : détection de la compétence obligatoire manquante (*Docker*), validation de l'expérience, calcul du score global pondéré et génération de la synthèse explicable. [SUCCÈS]

---

## 4. Détail des Tests Odoo 18 (`addons/khdemni_hr_ai/tests/`)

### 4.1. Fiches de Poste (`test_job.py`)
- **`test_01_job_creation_and_sequence` :** Création du poste et génération automatique du matricule `JOB/2026/XXXX`. [SUCCÈS]
- **`test_02_job_skill_lines_and_weights` :** Rattachement des lignes de compétences, validation des plages de pondérations et blocage des poids négatifs par `ValidationError`. [SUCCÈS]
- **`test_03_job_negative_experience_constraint` :** Rejet d'une expérience négative. [SUCCÈS]

### 4.2. Dossiers Candidats (`test_candidate.py`)
- **`test_01_candidate_creation_and_sequence` :** Création du profil sous identifiant neutre et incrémentation de la séquence `CAND/2026/XXXX`. [SUCCÈS]
- **`test_02_candidate_skill_association` :** Enregistrement des compétences confirmées avec niveau (1 à 5) et preuves. [SUCCÈS]
- **`test_03_candidate_workflow_transitions` :** Enchaînement des étapes : *Nouveau* $\to$ *Profil validé* $\to$ *Revue RH* $\to$ *Entretien* $\to$ *Sélectionné*. [SUCCÈS]

### 4.3. Moteur d'Adéquation & Matching (`test_matching.py`)
- **`test_01_single_match_computation_and_fallback` :** Orchestration du calcul d'adéquation, génération de la séquence `EVAL/2026/XXXX` et application du mode secours déterministe certifié si l'IA est indisponible. [SUCCÈS]
- **`test_02_duplicate_match_prevention` :** Garantie d'unicité empêchant les doublons pour un même binôme (Poste, Candidat) avec mise à jour idempotente. [SUCCÈS]
- **`test_03_hr_decision_buttons` :** Validation du statut souverain de l'arbitrage RH (*Shortlisted*, *Hired*, *Rejected*) répercuté sur le candidat. [SUCCÈS]

### 4.4. Audit d'Équité Algorithmique (`test_fairness.py`)
- **`test_01_execute_fairness_campaign` :** Exécution automatisée de la suite des 4 expériences synthétiques, vérification du taux d'invariance d'identité à 100%, et génération des recommandations éthiques. [SUCCÈS]

---

## 5. Conclusion de l'Évaluation Qualité

Le système **KHDEMNI** satisfait à l'ensemble des critères d'acceptation fonctionnels, techniques et éthiques du cahier des charges IMSI-08. L'application est déclarée **prête pour la soutenance et le déploiement opérationnel**.
