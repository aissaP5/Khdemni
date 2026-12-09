# Guide Utilisateur & Manuel Opérationnel RH — KHDEMNI

**Plateforme d'Intelligence des Talents & Recrutement Éthique**  
**Projet Académique IMSI-08 : IA et ressources humaines dans l'ERP**  

---

## 1. Introduction et Philosophie d'Usage

Bienvenue dans **KHDEMNI**, la solution d'intelligence artificielle intégrée à votre ERP Odoo 18 pour assister les équipes RH dans l'analyse objective des compétences et la réduction des biais de recrutement.

> **Principe Cardinal de KHDEMNI :**  
> **L'IA recommande, le recruteur décide.**  
> Le système n'élimine jamais automatiquement une candidature et n'émet aucun arbitrage d'embauche unilatéral. Les scores calculés sont des indices d'adéquation indicatifs et explicables destinés à guider les entretiens professionnels.

---

## 2. Visite Guidée des Menus

Dès l'installation du module, l'application **KHDEMNI** propose une organisation claire et ergonomique :

1. **Vue d'ensemble :** Tableau de bord interactif OWL regroupant les indicateurs clés (volume de candidatures, postes actifs, score moyen d'adéquation, pipeline et alertes d'arbitrage RH).
2. **Recrutement :**
   - *Fiches de Poste :* Création et suivi des profils d'exigences et des compétences cibles.
   - *Vivier de Candidats :* Gestion anonymisée des dossiers et des pièces jointes CV.
   - *Comparateur de Profils :* Écran comparatif côte à côte de plusieurs candidats face à un poste.
3. **Intelligence & Matching :**
   - *Évaluations d'Adéquation :* Liste exhaustive des rapports de matching calculés avec explicabilité unitaire.
   - *Lancer une analyse par lot :* Assistant (wizard) pour évaluer simultanément plusieurs candidats.
4. **Compétences & Formations :**
   - *Catalogue de Formations :* Base de cours et ateliers pour la résorption des écarts de compétences.
   - *Référentiel de Compétences :* Gestion de la taxonomie métier (catégories, types, synonymes).
5. **Gouvernance & Équité :**
   - *Fairness Lab (Audit Interactif) :* Tableau de bord d'expérimentation des 4 tests synthétiques de biais.
   - *Campagnes d'Audit :* Historique des audits formels et génération des certificats PDF.
6. **Configuration :** Réglage des pondérations de l'algorithme (Compétences, Sémantique, Expérience) et adresse du microservice IA.

---

## 3. Scénario Opérationnel Étape par Étape

### Étape 1 : Créer ou configurer une Fiche de Poste
1. Rendez-vous dans **Recrutement > Fiches de Poste**.
2. Cliquez sur **Nouveau** et renseignez l'intitulé (ex: *Développeur Backend Python*), le département, le niveau d'études requis et l'expérience minimale indicative (ex: 3 ans).
3. Dans l'onglet **Compétences requises & Pondérations**, ajoutez les compétences cibles :
   - Indiquez si la compétence est **Obligatoire** (si oui, son absence réduira significativement le score).
   - Définissez son **Poids d'importance** (de 0.5 pour secondaire à 3.0 ou 5.0 pour stratégique).
   - Précisez le **Niveau de maîtrise attendu** (de 1 à 5).
4. Sauvegardez la fiche de poste.

### Étape 2 : Enregistrer un Candidat et Traiter son CV
1. Rendez-vous dans **Recrutement > Vivier de Candidats**.
2. Cliquez sur **Nouveau**. Attribuez un identifiant ou pseudonyme neutre (ex: *Profil DEV-04* ou *Candidat M.B.*).
3. Renseignez le résumé professionnel, le dernier diplôme et les années d'expérience totale.
4. Dans l'onglet **CV & Extraction assistée par IA** :
   - Téléversez le fichier CV (format PDF ou DOCX).
   - Cliquez sur le bouton supérieur **Extraire le CV (IA)**.
   - Le texte extrait s'affiche dans la zone dédiée, et la liste des compétences reconnues apparaît sous forme de suggestions.
5. Cliquez sur **Confirmer les compétences suggérées** pour inscrire automatiquement ces acquis dans l'onglet *Compétences confirmées par RH*.
6. Cliquez sur **Valider le profil** : le candidat passe à l'étape *Profil validé*.

### Étape 3 : Lancer l'Évaluation d'Adéquation (Matching)
- **Option A (Depuis la fiche de poste) :** Cliquez directement sur le bouton **Lancer le matching IA** présent dans l'en-tête de la fiche de poste.
- **Option B (Par lot) :** Rendez-vous dans **Intelligence & Matching > Lancer une analyse par lot**. Sélectionnez le poste, choisissez d'analyser *Tous les candidats validés* ou une sélection manuelle, puis cliquez sur **Lancer l'analyse**.

### Étape 4 : Analyser le Rapport d'Explicabilité
Ouvrez l'évaluation générée. L'écran présente :
- Le **Score Global d'Adéquation** (normalisé de 0 à 100%).
- La ventilation analytique : **Score Compétences**, **Similarité Sémantique**, **Adéquation Expérience**.
- L'onglet **Alignement par compétence unitaire** : tableau détaillant pour chaque compétence son statut (*Validée*, *Proche/Transférable*, *Manquante*), l'adéquation de niveau (/5) et des notes d'analyse.
- L'onglet **Explicabilité & Synthèse Factuelle** :
  - Synthèse neutre et factuelle rédigée automatiquement.
  - Points d'attention concrets recommandés pour l'entretien d'embauche.
  - Listes exhaustives des compétences validées, des équivalences détectées et des manques.

### Étape 5 : Recommander une Formation (Upskilling)
Si le candidat présente des compétences manquantes ou un niveau inférieur au profil cible :
1. Dans la fiche d'évaluation, cliquez sur **Recommander des formations**.
2. KHDEMNI filtre instantanément le catalogue interne pour afficher les modules d'apprentissage ciblant exactement les compétences non attestées.
3. Le recruteur peut planifier cette formation dans le cadre du plan d'intégration du futur collaborateur.

### Étape 6 : Arbitrage Humain Définitif
Dans l'en-tête du rapport de matching ou de la fiche candidat, le recruteur dispose des boutons d'arbitrage :
- **Pré-sélectionner pour entretien :** Positionne le dossier à l'étape *Entretien programmé*.
- **Demander revue technique :** Sollicite une vérification collégiale par un expert métier.
- **Valider la sélection :** Retient définitivement la candidature pour proposition d'embauche.
- **Écarter la candidature :** Clôture le dossier avec motivation humaine consignée.
