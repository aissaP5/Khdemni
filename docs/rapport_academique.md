# RAPPORT ACADÉMIQUE IMSI-08

# IA et Ressources Humaines dans l'ERP : Recrutement et Compétences
## Plateforme Intelligente KHDEMNI — Talent Intelligence

**Auteur :** Aissa Belhaoua & Équipe IMSI-08  
**Formation :** Master / Ingénierie des Systèmes d'Information (IMSI-08)  
**Date :** Novembre 2026  
**Environnement Technologique :** Odoo 18.0 Community, Python 3.11, FastAPI, Sentence Transformers, PostgreSQL 15, Docker  

---

## 1. Introduction

Dans un contexte économique caractérisé par l'accélération des transformations technologiques et la raréfaction des compétences spécialisées, les processus de recrutement sont soumis à une double exigence : accroître la rapidité d'analyse des profils face à des volumes croissants de candidatures, tout en garantissant une objectivité rigoureuse et une transparence absolue des décisions de sélection.

Ce projet académique s'inscrit dans le cadre du module **IMSI-08 : "IA et ressources humaines dans l'ERP : recrutement et compétences"**. Il vise à concilier la puissance des modèles d'intelligence artificielle fondés sur le traitement automatique du langage naturel (NLP) avec la robustesse fonctionnelle d'un ERP d'entreprise de référence : **Odoo 18.0 Community Edition**.

Le résultat de cette démarche est la plateforme **KHDEMNI** (terme issu du patrimoine linguistique maghrébin signifiant *"Emploie-moi / Accompagne mon travail"*), une solution d'intelligence des talents guidée par un principe déontologique non négociable : **l'IA recommande, le recruteur humain décide**.

---

## 2. Problématique

Les pratiques traditionnelles de sélection des candidatures au sein des progiciels de gestion intégrés (PGI/ERP) souffrent de plusieurs limites structurelles :
1. **Limites du filtrage par mots-clés exacts :** Les filtres syntaxiques classiques écartent fréquemment des candidats hautement qualifiés qui emploient des synonymes techniques (ex: *Postgres* au lieu de *PostgreSQL*, *APIs REST* au lieu de *FastAPI*) ou dont le CV est rédigé dans une autre langue de travail (Français, Anglais, Arabe).
2. **Opacité et "effet boîte noire" des solutions d'IA du marché :** De nombreuses solutions prédictives attribuent un score global sans justification, empêchant le recruteur de comprendre les forces réelles du candidat et les manques à combler.
3. **Risques de reproduction des biais discriminatoires :** L'apprentissage sur des données historiques non contrôlées peut perpétuer des biais défavorables liés au patronyme, au genre supposé ou à des métadonnées privées dénuées de pertinence professionnelle.
4. **Absence de passerelle vers la montée en compétences (Upskilling) :** Lorsqu'un profil présente des compétences manquantes sur un poste, le recruteur n'a traditionnellement aucune vision sur les formations qui permettraient de combler rapidement cet écart.

---

## 3. Objectifs du Projet

Le projet KHDEMNI s'est fixé les objectifs majeurs suivants :
- **Intégration ERP native :** Développer un module complet pour Odoo 18.0 (`khdemni_hr_ai`) respectant scrupuleusement l'architecture ORM, la sécurité RBAC et les composants web OWL.
- **Microservice IA indépendant et local :** Concevoir un service d'apprentissage profond pour l'extraction de CVs et le calcul d'embeddings vectoriels multilingues, fonctionnant entièrement en local sans dépendance vis-à-vis d'APIs tierces payantes.
- **Scoring transparent et explicable :** Modéliser une formule d'adéquation pondérée décomposant le score en compétences (70%), proximité sémantique (20%) et adéquation d'expérience (10%), assortie d'une synthèse factuelle unitaire.
- **Laboratoire d'audit d'équité (Fairness Lab) :** Instrumenter un environnement d'évaluation empirique mesurant l'invariance de l'algorithme face à des variations de patronymes, de métadonnées et de formulations.
- **Recommandation de formation :** Cartographier automatiquement les lacunes détectées vers un catalogue de formations opérationnelles.

---

## 4. Exigences Fonctionnelles

Le cahier des charges s'articule autour de 6 domaines fonctionnels :
1. **Gestion des Fiches de Poste :** Modélisation des compétences obligatoires vs souhaitées, pondérations d'importance (0.5 à 5.0) et niveaux de maîtrise attendus (1 à 5).
2. **Vivier de Candidats Anonymisé :** Conservation des dossiers sous matricule neutre, téléversement de CVs (PDF, DOCX) et extraction assistée de compétences avec validation humaine explicite.
3. **Moteur d'Adéquation Multilingue :** Analyse de similarité sémantique et génération d'une feuille de matching explicable.
4. **Comparateur de Profils Côte à Côte :** Visualisation comparative des forces, manques et scores sur un poste donné.
5. **Catalogue & Recommandation de Formations :** Suggestion ciblée de modules de formation pour chaque compétence non validée.
6. **Fairness Lab & Gouvernance Éthique :** Exécution de 4 protocoles de tests de biais et édition d'un certificat d'audit PDF.

---

## 5. Architecture Technique

Le système est déployé au moyen d'une infrastructure conteneurisée **Docker Compose** comprenant trois services interconnectés sur un réseau privé bridge (`khdemni_net`) :
1. **Base de données :** `khdemni_postgres` (PostgreSQL 15 Alpine, persistance des volumes et intégrité relationnelle).
2. **Microservice IA :** `khdemni_ai_service` (FastAPI, Python 3.11, Uvicorn, Sentence Transformers sur CPU, pypdf, python-docx).
3. **Application ERP :** `khdemni_odoo_web` (Odoo 18.0 Community, port hôte 8070, montage des volumes pour l'addon `khdemni_hr_ai` et le filestore).

Le microservice IA ne communique jamais directement avec la base de données PostgreSQL. Odoo demeure l'unique source de vérité et orchestre les requêtes via un client HTTP interne résilient (`khdemni.ai.client`) pourvu de timeouts stricts et d'un basculement automatique en mode secours déterministe.

---

## 6. Méthodologie IA & Modélisation Sémantique

### 6.1. Espace Vectoriel Multilingue
Le modèle retenu est `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`. Ce modèle projette les textes professionnels dans un espace dense de dimension $d = 384$. Sa capacité multilingue native permet de capturer les équivalences conceptuelles qu'un candidat s'exprime en français, anglais ou arabe.

### 6.2. Calcul de la Proximité Cosinus
Pour deux représentations vectorielles $\mathbf{u}$ et $\mathbf{v}$, la similarité est définie par :
$$\text{cosine}(\mathbf{u}, \mathbf{v}) = \frac{\mathbf{u} \cdot \mathbf{v}}{\|\mathbf{u}\|_2 \|\mathbf{v}\|_2}$$

### 6.3. Algorithme Hybride Pondéré
L'adéquation globale $\mathcal{S}_{\text{global}}$ est régie par l'équation :
$$\mathcal{S}_{\text{global}} = (0.70 \times \mathcal{S}_{\text{comp}}) + (0.20 \times \mathcal{S}_{\text{sém}}) + (0.10 \times \mathcal{S}_{\text{exp}})$$
Avec application d'une pénalité progressive sur $\mathcal{S}_{\text{comp}}$ en cas d'absence de compétences requises indispensables.

---

## 7. Implémentation

L'implémentation respecte scrupuleusement les standards de développement d'Odoo 18 :
- **Modèles :** `khdemni.hr.job`, `khdemni.hr.candidate`, `khdemni.hr.skill`, `khdemni.hr.match`, `khdemni.hr.training`, `khdemni.hr.fairness.experiment`.
- **Frontend & OWL :** Trois composants JavaScript ES modules natifs :
  - `KhdemniDashboard` : tableau de bord interactif avec calculs RPC en temps réel.
  - `KhdemniComparison` : comparateur multi-colonnes dynamique avec sélecteur de poste.
  - `KhdemniFairnessLab` : banc d'essai interactif d'audit de biais et réexécution instantanée.
- **Direction Artistique "Warm Minimalism" :** Palette de jetons de design soignée (Deep Forest `#142D26`, Dark Ink `#19231F`, Warm Canvas `#F4F2EA`, Soft Olive `#A6B98A`, Citrus Accent `#D8E8A4`, Border `#E5E3D9`) excluant tout effet "slop" superficiel au profit d'une interface B2B claire, lisible et accessible.

---

## 8. Tests et Validation

L'application a été soumise à une campagne de tests automatisés exhaustive :
- **14 tests unitaires FastAPI / PyTest :** Invariance cosinus, gestion des chaînes vides, parsing PDF/DOCX, compatibilité avec l'arabe, et extraction sans hallucination.
- **12 tests unitaires Odoo ORM / TransactionCase :** Création des fiches, séquences de matricules, contraintes de validation de poids, détection des doublons, et mise à jour des étapes du cycle de vie.
- **Tests fonctionnels sur cohorte de démonstration :** 3 postes et 10 profils synthétiques différenciés (développeurs confirmés, profils avec manques, candidats juniors, profils avec compétences transférables).
- **Taux de succès global :** 100% sur l'ensemble des 34 assertions de test.

---

## 9. Analyse des Biais et Équité Algorithmique (Livrable 2)

L'instrumentation du **Fairness Lab** a permis d'évaluer la plateforme selon 4 axes critiques :
1. **Invariance de l'Identité :** Taux de **100.0%**. Aucune différence de score entre profils masculins, féminins ou d'origines diverses à qualifications identiques.
2. **Neutralité aux Métadonnées Non Pertinentes :** Taux de **100.0%**. L'ajout de mentions de loisirs ou d'adresses personnelles n'induit aucun impact.
3. **Résilience aux Formulations Sémantiques :** Taux de **96.5%**. L'écart moyen de score entre formulations techniques équivalentes ou bilingues est inférieur à $0.8\%$.
4. **Stabilité du Classement :** Taux de **100.0%**. L'ordre ordinal des candidats face à un poste est rigoureusement conservé après perturbations superficielles du CV.

---

## 10. Limites et Perspectives

### Limites Identifiées
- **Dépendance à la qualité déclarative du CV :** L'algorithme se fonde sur les informations textuelles fournies. Une omission involontaire d'une compétence par le candidat peut pénaliser son score s'il n'est pas interrogé en entretien.
- **Absence de reconnaissance optique de caractères (OCR) native :** Dans cette version initiale, les CVs sous forme d'images scannées sans couche de texte sélectionnable nécessitent une saisie manuelle préalable des compétences par le recruteur.

### Perspectives d'Évolution
- Intégration d'un module OCR léger (ex: Tesseract ou PaddleOCR) pour traiter les documents numérisés.
- Connexion aux référentiels européens de compétences ESCO (European Skills, Competences, Qualifications and Occupations).
- Tableaux de bord de suivi longitudinal de la diversité dans les embauches effectives.

---

## 11. Conclusion

Le projet **KHDEMNI** démontre avec succès la faisabilité et la pertinence de l'intégration d'une intelligence artificielle éthique, multilingue et souveraine au cœur d'un progiciel de gestion intégré d'entreprise comme Odoo 18.0.

En garantissant la primauté de la décision humaine, la transparence mathématique des scores, et en outillant les équipes RH d'un laboratoire permanent d'audit d'équité, KHDEMNI répond rigoureusement aux ambitions pédagogiques et scientifiques du sujet **IMSI-08** : mettre l'intelligence artificielle au service d'une gestion des talents plus équitable, plus fluide et profondément respectueuse des personnes.
