# Guide Utilisateur & Manuel Opérationnel RH — KHDEMNI

**Plateforme d'Intelligence des Talents & Recrutement Éthique**  
**Projet Académique IMSI-08 : IA et ressources humaines dans l'ERP**

---

## 1. Introduction et Philosophie d'Usage

Bienvenue dans **KHDEMNI**, l'application intégrée à **Odoo 18** pour assister les équipes RH dans l'analyse des compétences et le suivi du recrutement.

> **Principe Cardinal de KHDEMNI :**  
> **L'IA recommande, le recruteur décide.**  
> Le score d'adéquation est un indicateur consultatif (jamais une probabilité d'embauche). Toute validation de compétence et toute décision finale relèvent exclusivement de l'humain.

> **Confidentialité (Groq & données de démonstration) :**  
> Lorsque `GROQ_API_KEY` est active, l'analyse sémantique et certaines aides au parsing transmettent des données professionnelles structurées (sans nom ni CV brut complet) au fournisseur externe **Groq**. Utilisez exclusivement des profils fictifs pour les démonstrations académiques.

---

## 2. Rôles et Habilitations

- **Spécialiste Recrutement / Évaluateur RH (`group_khdemni_user`) :** consulte les postes ouverts, gère les dossiers candidats, lance l'extraction CV, valide les compétences extraites, exécute le matching et demande une revue technique.
- **Responsable RH / Auditeur d'Équité IA (`group_khdemni_manager`) :** administre les fiches de poste, le référentiel et les formations, prend les décisions finales (*Pré-sélectionner*, *Convoquer en entretien*, *Valider la sélection*, *Écarter*) et exécute les campagnes du *Fairness Lab*.

---

## 3. Visite Guidée des Menus

1. **Tableau de bord :** indicateurs temps réel, pipeline de recrutement et dernières analyses.
2. **Recrutement :** *Postes*, *Candidats*, *Comparer*.
3. **Analyse IA :** *Résultats* (rapports explicables) et *Analyser les candidats* (assistant par lot).
4. **Compétences :** *Formations* (upskilling) et *Référentiel* (taxonomie et synonymes).
5. **Équité IA :** *Fairness Lab* (banc d'essai synthétique) et *Historique des audits*.
6. **Paramètres (`group_khdemni_manager`) :** configuration de l'URL du microservice et des pondérations par défaut (70% / 20% / 10%).

---

## 4. Scénario Opérationnel Étape par Étape

### Étape 1 : Créer ou configurer une Fiche de Poste (`group_khdemni_manager`)
1. Rendez-vous dans **Recrutement > Postes**.
2. Renseignez l'intitulé, le département, les missions et l'expérience souhaitée.
3. Configurez les compétences cibles : *Obligatoire* vs *Souhaitée*, *Poids* (`0.1` à `10.0`), *Niveau attendu* (`1` à `5`).

### Étape 2 : Enregistrer un Candidat et Vérifier les Compétences Extraites
1. Rendez-vous dans **Recrutement > Candidats** et créez un dossier (anonymisé en démonstration).
2. Importez un CV au format **PDF**, **DOCX** ou **TXT** (le format binaire `.doc` n'est pas accepté), puis cliquez sur **Extraire le CV (IA)**.
3. Les compétences détectées apparaissent dans l'onglet **Compétences** sous **Compétences en attente de vérification RH**, accompagnées du **passage justificatif extrait du CV** et sans niveau ni ancienneté pré-remplis.
4. Pour chaque compétence pertinente, renseignez manuellement le **Niveau de maîtrise (1 à 5)** et les **Années de pratique**, puis cliquez sur **Valider** (ou **Écarter**).
5. Seules les compétences **validées par le recruteur** sont prises en compte par le moteur de matching.

### Étape 3 : Lancer le Matching et Consulter le Rapport
1. Cliquez sur **Analyser pour ce poste** (ou utilisez l'assistant **Analyser les candidats**).
2. Consultez :
   - Le **Score Global** et les sous-scores (**Compétences**, **Sémantique / Lexical**, **Expérience**).
   - Le **Mode de calcul utilisé** (`groq_llm`, `lexical_fallback` ou `odoo_fallback`) et la synthèse explicative.
   - Les compétences manquantes et le bouton **Recommander des formations**.

### Étape 4 : Arbitrage Humain Souverain (`group_khdemni_manager`)
Le Responsable RH tranche à l'aide des boutons **Pré-sélectionner pour entretien**, **Valider la sélection** ou **Écarter la candidature** (ou via le **Comparateur**).
