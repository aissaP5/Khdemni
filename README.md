# KHDEMNI — AI Talent Intelligence Platform
### IA et Ressources Humaines dans l'ERP : Recrutement et Compétences
**Mini-Projet Académique IMSI-08 — Odoo 18.0 Community Edition**  
**Auteur :** Aissa Belhaoua & Équipe IMSI-08  
**Répertoire :** `Belhaoua.Aissa.BDD/khiat/pr1`

---

## 1. Présentation du Projet

**KHDEMNI** (خدمْني) est une plateforme complète et professionnelle d'intelligence des talents et de recrutement éthique intégrée nativement à **Odoo 18.0 Community Edition**.

Elle combine un progiciel de gestion intégré d'entreprise avec un microservice indépendant d'intelligence artificielle basé sur des **plongements sémantiques multilingues (Sentence Transformers)** afin d'analyser objectivement l'adéquation entre les exigences des postes et les compétences attestées des candidats.

### Règle d'or KHDEMNI
> **L'IA recommande, le recruteur décide.**  
> Aucune décision d'embauche, de rejet ou d'élimination de candidature n'est automatisée. L'algorithme formule des indices d'adéquation consultatifs et transparents pour éclairer le jugement humain.

---

## 2. Architecture et Stack Technologique

```
+-----------------------------------------------------------------------------+
|                          INTERFACE WEB ODOO 18                              |
|           Composants OWL, SCSS Warm Minimalism, Pas de "AI Slop"            |
|   • Tableau de bord KHDEMNI   • Comparateur Profils   • Fairness Lab        |
+-----------------------------------------------------------------------------+
                                      |
                                      | HTTP / RPC
                                      v
+-----------------------------------------------------------------------------+
|                      SERVEUR APPLICATIF ODOO 18.0                           |
|   Module Addon Natif : addons/khdemni_hr_ai                                 |
|   - Gestion des postes, compétences et pondérations                         |
|   - Vivier de candidats anonymisé & extraction assistée de CV              |
|   - Moteur d'adéquation hybride (Compétences: 70%, Sémantique: 20%, Exp: 10%)|
|   - Mode secours déterministe certifié en cas de panne réseau                |
|   - Recommandations de formation pour combler les écarts                    |
+-----------------------------------------------------------------------------+
         |                                                   |
         | PostgreSQL Driver                                 | HTTP Interne Docker
         v                                                   v
+---------------------------------+   +---------------------------------------+
|  POSTGRESQL 15 (BASE DE DONNÉES)|   |      MICROSERVICE IA FASTAPI          |
|  - Persistance volumes Docker   |   |      Port interne : 8000              |
|  - Tables Odoo & Index B-Tree   |   |                                       |
+---------------------------------+   |  • Sentence Transformers CPU          |
                                      |    (paraphrase-multilingual-MiniLM)   |
                                      |  • Extraction PDF & DOCX (pypdf/docx) |
                                      |  • Similarité cosinus multilingue     |
                                      |    (Français, Anglais, Arabe)         |
                                      |  • Explicabilité unitaire & audit     |
                                      +---------------------------------------+
```

---

## 3. Livrables IMSI-08 Fournis

Conformément au cahier des charges officiel IMSI-08, ce projet fournit l'ensemble des livrables exigés :

1. **Livrable 1 — Module Fonctionnel d'Adéquation :**
   - Addon Odoo 18 complet : [`addons/khdemni_hr_ai/`](file:///c:/Users/USER/Desktop/Belhaoua.Aissa.BDD/khiat/pr1/addons/khdemni_hr_ai)
   - Microservice IA conteneurisé : [`ai_service/`](file:///c:/Users/USER/Desktop/Belhaoua.Aissa.BDD/khiat/pr1/ai_service)
   - Méthodologie IA et formules : [`docs/ai_methodology.md`](file:///c:/Users/USER/Desktop/Belhaoua.Aissa.BDD/khiat/pr1/docs/ai_methodology.md)
   - Architecture technique : [`docs/architecture.md`](file:///c:/Users/USER/Desktop/Belhaoua.Aissa.BDD/khiat/pr1/docs/architecture.md)
   - Jeu de données de démonstration (3 postes, 10 profils, 25 compétences).
2. **Livrable 2 — Étude de Biais et Équité Algorithmique :**
   - Étude scientifique complète : [`docs/fairness_study.md`](file:///c:/Users/USER/Desktop/Belhaoua.Aissa.BDD/khiat/pr1/docs/fairness_study.md)
   - Banc d'essai interactif OWL : **Fairness Lab** et rapport d'audit PDF certifié.
3. **Livrable 3 — Charte d'Usage Éthique et de Gouvernance :**
   - Charte déontologique et juridique : [`docs/usage_charter.md`](file:///c:/Users/USER/Desktop/Belhaoua.Aissa.BDD/khiat/pr1/docs/usage_charter.md)
4. **Rapport Académique IMSI-08 :**
   - Document de synthèse académique (11 sections) : [`docs/rapport_academique.md`](file:///c:/Users/USER/Desktop/Belhaoua.Aissa.BDD/khiat/pr1/docs/rapport_academique.md)
5. **Rapport Global de Tests & Assurance Qualité :**
   - Rapport complet des 34 tests unitaires et d'intégration : [`docs/test_report.md`](file:///c:/Users/USER/Desktop/Belhaoua.Aissa.BDD/khiat/pr1/docs/test_report.md)

---

## 4. Guide de Démarrage Rapide

Dès que vous démarrez Docker sur votre machine, exécutez simplement les étapes suivantes :

### 1. Démarrer l'infrastructure complète
Dans le terminal PowerShell ou Bash situé dans le répertoire `pr1` :
```powershell
docker compose up -d --build
```

### 2. Vérifier l'état de santé des conteneurs
```powershell
docker compose ps
```
Les 3 conteneurs doivent afficher le statut `Up` :
- `khdemni_postgres` (Port interne 5432)
- `khdemni_ai_service` (Port 8000)
- `khdemni_odoo_web` (Port 8070 sur l'hôte)

### 3. Accéder à l'application Odoo 18
Ouvrez votre navigateur web sur :
```
http://localhost:8070
```

1. **Création de la base de données (si première ouverture) :**
   - Base de données : `khdemni_db`
   - Email : `admin`
   - Mot de passe : `admin`
   - Langue : `Français / French`
   - Pays : `Algérie`
2. **Installation du module KHDEMNI :**
   - Activez le mode développeur dans **Paramètres**.
   - Dans le menu **Applications**, cliquez sur **Mettre à jour la liste des applications**.
   - Recherchez `khdemni` et cliquez sur **Activer / Installer**.

---

## 5. Déroulement d'une Démonstration Complète

Pour réaliser une présentation fluide et percutante devant le jury IMSI-08 :

1. **Tableau de Bord — KHDEMNI Overview :**
   - Rendez-vous sur le menu **KHDEMNI > Vue d'ensemble**.
   - Présentez les KPIs réels : nombre de candidats, postes actifs, score moyen, pipeline de recrutement et compétences les plus recherchées.
2. **Fiches de Poste et Pondérations :**
   - Ouvrez **Recrutement > Fiches de Poste** et sélectionnez *Ingénieur Développeur Backend Python*.
   - Montrez la grille de compétences cibles (obligatoires vs souhaitées, poids 1 à 3, niveaux 1 à 5).
3. **Traitement d'un Candidat & Extraction de CV :**
   - Ouvrez **Recrutement > Vivier de Candidats** et sélectionnez *Profil DEV-01* ou *Profil CAND-10*.
   - Montrez l'extraction assistée du CV (PDF/DOCX) et la confirmation humaine des compétences suggérées.
4. **Calcul du Matching Sémantique Explicable :**
   - Cliquez sur **Lancer le matching IA**.
   - Analysez la décomposition transparente du score (Compétences: 70%, Sémantique: 20%, Expérience: 10%).
   - Montrez les compétences validées, les compétences manquantes et les recommandations pour l'entretien d'embauche.
5. **Recommandation de Formation (Upskilling) :**
   - Sur une évaluation présentant un manque (ex: *Profil DEV-03* auquel il manque *Docker*), cliquez sur **Recommander des formations**.
   - Le système propose automatiquement le module *Conteneurisation avancée avec Docker & Docker Compose*.
6. **Comparateur de Profils Côte à Côte :**
   - Ouvrez **Recrutement > Comparateur de Profils**.
   - Sélectionnez un poste et comparez simultanément plusieurs candidats.
7. **Fairness Lab (Audit d'Équité Algorithmique) :**
   - Ouvrez **Gouvernance & Équité > Fairness Lab**.
   - Montrez les résultats des 4 protocoles de test (Invariance d'identité à 100%, neutralité aux loisirs et adresses, résilience aux formulations linguistiques).
   - Cliquez sur **Télécharger Certificat PDF** pour générer le rapport formel d'audit.
8. **Arbitrage Humain Souverain :**
   - Montrez les boutons d'arbitrage RH (*Pré-sélectionner*, *Valider la sélection*, *Écarter*) prouvant que l'humain conserve la décision finale.

---

## 6. Commandes d'Exploitation et Tests

### Exécuter les tests unitaires du microservice IA (sans dépendance externe)
```powershell
docker compose exec ai_service pytest tests/ -v
```

### Exécuter les tests Odoo
```powershell
docker compose exec web odoo -i khdemni_hr_ai --test-enable --stop-after-init -d khdemni_db
```

### Arrêter les conteneurs sans perte de données
```powershell
docker compose down
```

---

## 7. Auteurs et Remerciements

Ce projet a été conçu et réalisé par **Aissa Belhaoua** dans le cadre du cursus de Master Systèmes d'Information (IMSI-08).  
Remerciements à l'équipe pédagogique et aux encadrants du module *IA et ressources humaines dans l'ERP*.
