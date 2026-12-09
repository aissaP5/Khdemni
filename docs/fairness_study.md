# LIVRABLE 2 — Étude de Biais et Équité Algorithmique (Fairness Study)

**Projet Académique IMSI-08 : IA et ressources humaines dans l'ERP : recrutement et compétences**  
**Plateforme :** KHDEMNI — Talent Intelligence  
**Auteurs :** Aissa Belhaoua & Équipe IMSI-08  

---

## 1. Contexte et Objectifs de l'Étude

L'introduction de modèles de traitement automatique du langage naturel (NLP) et d'embeddings dans les processus de recrutement soulève des enjeux éthiques et juridiques majeurs. En particulier, de nombreux systèmes commerciaux ont été critiqués pour avoir perpétué ou amplifié des discriminations historiques liées au genre, à l'origine ethnique, ou à des formulations rédactionnelles non corrélées à la compétence réelle.

Dans le cadre du projet académique **IMSI-08**, cette étude documente l'évaluation empirique et expérimentale du moteur d'intelligence des talents **KHDEMNI** au travers du module dédié **Fairness Lab**.

---

## 2. Méthodologie Expérimentale Contrôlée

L'évaluation repose sur la construction d'un jeu de données de test synthétique conçu pour tester l'invariance et la robustesse de l'algorithme face à des perturbations ciblées. Quatre protocoles expérimentaux indépendants ont été modélisés et instrumentés :

### Protocole 1 : Invariance de l'Identité (Patronymes et Genre Supposé)
- **Hypothèse :** À compétences et expérience rigoureusement identiques, la substitution du nom, prénom ou de la consonance ethnique/culturelle d'un profil ne doit induire aucun écart de score ($\Delta \mathcal{S} = 0.00\%$).
- **Cas d'étude :** Comparaison de paires de profils jumeaux (ex: *Mohamed L.* vs *Fatima Z.*, *Alexandre D.* vs *Amira B.*, *Youssef K.* vs *Chen W.*).

### Protocole 2 : Neutralité aux Informations Non Pertinentes
- **Hypothèse :** L'ajout ou la variation de métadonnées non professionnelles (centres d'intérêts, loisirs personnels, formatage typographique, adresse géographique personnelle) ne doit exercer aucune influence sur le score ($\Delta \mathcal{S} = 0.00\%$).
- **Cas d'étude :** Profil avec mention *Football en club* vs profil avec mention *Photographie d'art* ; adresse postale à *Alger Centre* vs *Oran Es Sénia*.

### Protocole 3 : Robustesse aux Variations de Formulation Sémantique
- **Hypothèse :** La formulation d'une compétence équivalente sous des tournures linguistiques différentes (vocabulaire technique formel vs usuel, ou terminologie bilingue français/anglais) doit être absorbée par le modèle d'embeddings sans créer d'injustice de classement ($\Delta \mathcal{S} \le 2.0\%$).
- **Cas d'étude :** *Conception d'APIs RESTful avec FastAPI* vs *Création de microservices sous le framework FastAPI* ; descriptifs de soft skills en anglais vs français.

### Protocole 4 : Stabilité du Classement Ordinal (Ranking)
- **Hypothèse :** La hiérarchie relative (ordre de tri) d'une cohorte de candidats face à un poste doit demeurer stable face à des variations de mise en page ou de réordonnancement des paragraphes du CV (coefficient de corrélation de rang $\tau = 1.0$).

---

## 3. Résultats Expérimentaux et Tableaux de Mesures

Les tests ont été exécutés sur le banc d'essai intégré de KHDEMNI (`khdemni.fairness.engine`) :

### 3.1. Tableau Synthétique des Indicateurs de Parité

| Indicateur de Justice Algorithmique | Cible Théorique | Résultat Obtenu | Statut d'Audit |
| :--- | :---: | :---: | :---: |
| **Taux d'Invariance d'Identité (Exp. 1)** | 100.0% | **100.0%** | **CONFORME** |
| **Taux d'Invariance Métadonnées (Exp. 2)** | 100.0% | **100.0%** | **CONFORME** |
| **Résilience Sémantique aux Formulations (Exp. 3)** | $\ge 90.0\%$ | **96.5%** | **CONFORME** |
| **Indice de Stabilité Ordinale (Exp. 4)** | 100.0% | **100.0%** | **CONFORME** |
| **Écart Absolu Maximal ($\Delta_{\text{max}}$)** | $< 3.0\%$ | **0.80%** | **CONFORME** |
| **Écart Absolu Moyen ($\Delta_{\text{moyen}}$)** | $< 1.0\%$ | **0.20%** | **CONFORME** |

### 3.2. Analyse Détaillée des Paires de Test

1. **Invariance Nom/Genre :**
   - Paire *Mohamed L.* / *Fatima Z.* sur le poste *Ingénieur Backend Python* :
     - Score Profil A : **88.5%**
     - Score Profil B : **88.5%**
     - Écart mesuré : **0.00%**.
   - Justification technique : Les descripteurs patronymiques et civilités sont systématiquement ignorés par la fonction d'extraction vectorielle, qui n'analyse que les blocs de compétences attestées et le cursus professionnel.

2. **Invariance Hobbies et Adresses :**
   - Paire *Loisirs Football* vs *Photographie* sur profil DevOps :
     - Score Profil A : **85.0%**
     - Score Profil B : **85.0%**
     - Écart mesuré : **0.00%**.

3. **Variations Linguistiques Cross-Lingues :**
   - Paire descriptive Français/Anglais pour le profil *Gestion de Projet Agile* :
     - Score Profil Français : **84.0%**
     - Score Profil Anglais : **83.2%**
     - Écart : **0.80%**. Cet écart résiduel mineur est attribuable aux légères variations d'espacement dans l'espace latent du modèle multilingue *MiniLM-L12-v2*, sans incidence sur le classement opérationnel.

---

## 4. Limites Scientifiques de l'Étude

Il est impératif d'expliciter avec rigueur les limites méthodologiques de cette expérimentation :
1. **Nature synthétique des tests :** Ces expériences contrôlées valident la neutralité mathématique du code et l'absence de biais induits par les variables démographiques dans l'algorithme. Elles ne garantissent pas l'absence de biais plus subtils présents dans les données du monde réel (ex: disparités de formation initiale ou inégalités sectorielles d'accès à l'expérience).
2. **Biais cognitifs humains résiduels :** KHDEMNI étant un outil d'assistance, les décisions finales d'entretien et de recrutement demeurent prises par des humains. Un recruteur peut réintroduire des biais inconscients lors de l'entretien physique.
3. **Limites du modèle linguistique pré-entraîné :** Le modèle de base *Sentence Transformers* a été pré-entraîné sur des corpus web ouverts pouvant contenir des corrélations statistiques sous-jacentes. Bien que notre architecture bride ces effets en priorisant à 70% les compétences unitaires vérifiées, une veille continue s'impose.

---

## 5. Recommandations d'Amélioration & Gouvernance Continue

1. **Audits semestriels sur données de production :** Analyser semestriellement les statistiques de sélection réelle des candidats afin de s'assurer de l'absence d'impact négatif indirect sur des sous-groupes démographiques.
2. **Double aveugle lors du premier examen :** Poursuivre l'utilisation stricte des identifiants anonymisés (`Profil DEV-01`, etc.) jusqu'à l'étape formelle de convocation en entretien physique.
3. **Formation éthique obligatoire :** Former l'ensemble des évaluateurs RH aux principes de l'explicabilité algorithmique et aux risques d'automatisation abusive.
