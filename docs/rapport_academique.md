# RAPPORT ACADÉMIQUE IMSI-08

# IA et Ressources Humaines dans l'ERP : Recrutement et Compétences
## Plateforme Intelligente KHDEMNI — Talent Intelligence

**Auteur :** Aissa Belhaoua & Équipe IMSI-08  
**Formation :** Master / Ingénierie des Systèmes d'Information (IMSI-08)  
**Environnement Technologique :** Odoo 18.0 Community, Python 3.11, FastAPI, Groq API, PostgreSQL 15, Docker Compose

---

## 1. Introduction

Le projet académique **KHDEMNI** s'inscrit dans le cadre du module **IMSI-08 : « IA et ressources humaines dans l'ERP : recrutement et compétences »**. Il vise à intégrer des capacités d'analyse assistée par IA au sein d'un ERP complet (**Odoo 18.0 Community Edition**) tout en respectant des garanties strictes de transparence, de sécurité et de supervision humaine : **l'IA recommande, le recruteur humain décide**.

---

## 2. Problématique et Choix d'Architecture

Les systèmes de filtrage classiques souffrent de trois écueils majeurs :
1. **Rigidité lexicale :** difficulté à rapprocher des formulations équivalentes ou multilingues (français, anglais, arabe).
2. **Opacité décisionnelle :** attribution de scores sans justification ni traçabilité sur les compétences réellement validées.
3. **Risques éthiques et confidentialité :** exposition excessive de données personnelles ou automatisation abusive de décisions RH.

Pour répondre à ces enjeux dans un périmètre académique léger compatible Docker Desktop :
- **Odoo 18 + PostgreSQL 15** centralisent les données métier, les contrôles d'accès RBAC et les interfaces OWL.
- **FastAPI** isole l'extraction documentaire et l'orchestration des appels vers l'API externe **Groq** (`GROQ_MODEL`), avec un repli lexical déterministe (`TF-IDF` n-grammes de caractères) si Groq est indisponible.

---

## 3. Mécanismes Implémentés

### 3.1. Extraction Documentaire & Validation Humaine
- Validation stricte des documents envoyés (taille, extension `.pdf`/`.docx`/`.txt`, nombre de pages, signature binaire réelle, protection anti zip-bomb).
- Extraction conservatrice de compétences accompagnées du **passage justificatif** du CV.
- Aucune invention de niveau de maîtrise (`3/5`) ou d'ancienneté (`1 an`) : chaque compétence extraite reste en attente de vérification jusqu'à confirmation manuelle par le recruteur.

### 3.2. Moteur de Matching Explicable (70 % / 20 % / 10 %)
$$\mathcal{S}_{\text{global}} = \text{clamp}_{[0, 100]}\left(0.70 \cdot \mathcal{S}_{\text{comp}} + 0.20 \cdot \mathcal{S}_{\text{sém}} + 0.10 \cdot \mathcal{S}_{\text{exp}}\right)$$
- Seules les compétences **validées** et les données professionnelles structurées (sans nom ni CV brut complet) sont transmises au calcul.
- Les réponses JSON de Groq sont contrôlées (types numériques finis, score strictement dans $[0, 1]$). En cas d'anomalie ou de coupure, le système bascule sur le repli lexical déterministe et l'indique explicitement (`analysis_mode`).

### 3.3. Sécurité Applicative & RBAC
- Authentification interne `X-API-Key` entre Odoo et FastAPI ; port 8000 non publié sur l'hôte ; CORS désactivé par défaut.
- Secrets injectés via `.env` sans mots de passe codés en dur dans `config/odoo.conf`.
- Séparation des droits Odoo entre *Évaluateur RH* (`group_khdemni_user`) et *Responsable RH* (`group_khdemni_manager`), protégée au niveau ORM et contrôleurs JSON.

### 3.4. Fairness Lab (Banc d'Essai Synthétique)
Le Fairness Lab exécute réellement le moteur de matching sur 4 protocoles synthétiques :
1. **Invariance de l'identité** (modification des seuls identifiants personnels).
2. **Neutralité aux métadonnées non pertinentes** (loisirs, adresse).
3. **Robustesse linguistique FR / EN** (mesure réelle de l'écart via Groq ou fallback).
4. **Stabilité du classement d'une cohorte** (calcul réel du coefficient $\tau$ de Kendall).

Le Fairness Lab est explicitement présenté comme un **banc d'essai synthétique** utile pour détecter d'éventuelles régressions de neutralité, et non comme une certification d'absence de biais en recrutement réel.

---

## 4. Limites et Perspectives

- **Dépendance externe Groq :** la qualité sémantique multilingue dépend de Groq ; le mode lexical de secours reste limité sur les synonymes conceptuels et inter-lingues.
- **Absence d'OCR :** les CV scannés en image nécessitent une saisie manuelle.
- **Perspectives :** intégration d'un OCR léger pour documents numérisés, support complet des référentiels ESCO et suivi longitudinal anonymisé des campagnes réelles.
