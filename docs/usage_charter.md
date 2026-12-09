# LIVRABLE 3 — Charte d'Usage Éthique et de Gouvernance de l'IA RH

**Projet Académique IMSI-08 : IA et ressources humaines dans l'ERP : recrutement et compétences**  
**Système Concerné :** Plateforme KHDEMNI — Odoo 18.0 Community Edition  
**Auteurs :** Aissa Belhaoua & Équipe IMSI-08  

---

## Préambule

La présente **Charte d'Usage Éthique et de Gouvernance** définit le cadre d'application, les obligations déontologiques et les garanties techniques encadrant le déploiement et l'exploitation de la plateforme **KHDEMNI** au sein de la fonction Ressources Humaines.

Elle est rédigée en conformité avec :
- Le cadre académique du projet **IMSI-08** (*IA et ressources humaines dans l'ERP : recrutement et compétences*).
- Les principes du **Règlement Général sur la Protection des Données (RGPD)**.
- Les exigences du **Règlement Européen sur l'Intelligence Artificielle (AI Act)** classant les systèmes d'IA de recrutement parmi les technologies à haut risque nécessitant transparence, traçabilité et supervision humaine stricte.

---

## Article 1 : Principe Cardinal de la Décision Humaine Exclusive

1. **Interdiction de l'arbitrage automatisé :** Le système KHDEMNI a été expressément conçu pour formuler des recommandations consultatives. **Il est strictement interdit de laisser l'algorithme accepter, éliminer ou rejeter automatiquement un candidat.**
2. **Souveraineté du recruteur :** Toute décision de convocation à un entretien, de présélection, de proposition d'embauche ou de refus est exclusivement prise et signée par un professionnel des Ressources Humaines dûment habilité.
3. **Non-assimilation du score à une probabilité d'embauche :** Le score d'adéquation calculé par le système représente un indice technique de proximité de compétences et ne doit en aucun cas être interprété comme une évaluation globale de la valeur humaine ou du potentiel intrinsèque d'une personne.

---

## Article 2 : Minimisation des Données et Préservation de l'Anonymat

1. **Données strictement interdites à l'analyse :** Afin de prévenir toute discrimination directe ou indirecte, les données suivantes sont **bannies** de la fonction de scoring et des espaces vectoriels d'embeddings :
   - Âge et date de naissance.
   - Genre, civilité et photographie.
   - Origine ethnique, nationalité ou nationalité d'origine.
   - Convictions religieuses ou philosophiques.
   - Situation familiale ou matrimoniale.
   - Adresse personnelle détaillée.
2. **Anonymisation en première phase :** Les dossiers de candidatures doivent être traités sous identifiant pseudonymisé (ex: *Profil DEV-01*) durant toute la phase de qualification des compétences, de comparaison côte à côte et de calcul de matching initial.

---

## Article 3 : Transparence et Droit à l'Explicabilité

1. **Traçabilité des calculs :** Chaque évaluation générée par KHDEMNI doit obligatoirement présenter sa décomposition complète : score de compétences, similarité sémantique, adéquation d'expérience, et liste unitaire des compétences validées, équivalentes et manquantes.
2. **Droit d'information du candidat :** Tout candidat évalué a le droit, sur simple demande, de se voir communiquer les critères objectifs et la grille de compétences ayant servi à l'évaluation de son dossier, dans un langage clair et intelligible.
3. **Auditabilité des pondérations :** Les pondérations appliquées par l'algorithme (ex: 70% compétences, 20% sémantique, 10% expérience) sont publiques, consultables et modifiables uniquement par les administrateurs RH autorisés.

---

## Article 4 : Sécurité, Confidentialité et Cloisonnement Technique

1. **Isolation des composants :** Le microservice d'intelligence artificielle est un composant interne, hébergé en réseau Docker privé, sans exposition publique directe sur Internet.
2. **Absence d'entraînement sur données non consenties :** Les CVs importés et les profils candidats ne sont jamais utilisés pour ré-entraîner des modèles tiers distants ou des plateformes commerciales externes.
3. **Protection des journaux système (Logs) :** Aucun texte complet de CV ni aucune information nominative ne doit figurer dans les journaux applicatifs en texte clair.
4. **Contrôle d'accès basé sur les rôles (RBAC) :** Seuls les utilisateurs membres des groupes `group_khdemni_user` et `group_khdemni_manager` ont accès aux pièces jointes et dossiers candidats.

---

## Article 5 : Politique de Conservation des Données (Data Retention)

1. **Durée de conservation des candidatures :** Les CVs et dossiers candidats non retenus ne peuvent être conservés dans le système que pour une durée maximale de **deux (2) ans** à compter du dernier contact avec le candidat, sauf consentement exprès de ce dernier pour intégration prolongée au vivier de talents.
2. **Droit à l'effacement :** Tout candidat dispose d'un droit effectif à l'effacement de ses données personnelles et de ses documents sources, sans délai et sans justification.

---

## Article 6 : Audit Continu de Biais et Amélioration Permanente

1. **Utilisation obligatoire du Fairness Lab :** La direction des Ressources Humaines s'engage à exécuter le protocole d'audit synthétique de biais (`Fairness Lab`) au minimum une fois par semestre et lors de toute mise à jour majeure du modèle linguistique ou de l'ERP.
2. **Veille contre les biais d'inattention :** Les équipes de recrutement doivent être régulièrement sensibilisées aux biais cognitifs de confirmation (tendance à valider sans regard critique les candidats ayant un score élevé) et de rejet hâtif des candidats ayant des parcours atypiques mais riches en compétences transférables.

---

## Article 7 : Engagement et Responsabilité Professionnelle

L'utilisation de la plateforme KHDEMNI vaut acceptation intégrale et sans réserve des dispositions de la présente charte par chaque utilisateur habilité au sein de l'organisation.

*Fait à Alger, le 16 Novembre 2026*  
*Pour la Commission de Gouvernance Éthique & Académique IMSI-08 :*  
**Aissa Belhaoua & Équipe KHDEMNI**
