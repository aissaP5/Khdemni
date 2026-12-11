# LIVRABLE 3 — Charte d'Usage Éthique et de Gouvernance de l'IA RH

**Projet Académique IMSI-08 : IA et ressources humaines dans l'ERP : recrutement et compétences**  
**Système Concerné :** Plateforme KHDEMNI — Odoo 18.0 Community Edition  
**Auteurs :** Aissa Belhaoua & Équipe IMSI-08

---

## Préambule

La présente **Charte d'Usage Éthique et de Gouvernance** encadre l'utilisation de la plateforme **KHDEMNI** dans le cadre académique **IMSI-08**, en cohérence avec les principes du **RGPD** (minimisation, transparence, contrôle humain) et la logique de supervision humaine attendue pour les systèmes d'aide au recrutement.

---

## Article 1 : Primauté de la Décision Humaine

1. **Aucune décision automatisée :** KHDEMNI formule uniquement des scores consultatifs et des synthèses explicatives. Aucun candidat ne peut être accepté, convoqué ou écarté automatiquement par l'algorithme.
2. **Souveraineté du Responsable RH :** Les décisions finales (`action_shortlist`, `action_hire`, `action_reject`, `action_select`, `action_schedule_interview`) sont réservées au groupe `group_khdemni_manager` et vérifiées côté serveur ORM.
3. **Interprétation des scores :** Un score d'adéquation n'est **jamais** une probabilité d'embauche ni une vérité objective sur la valeur d'une personne.

---

## Article 2 : Minimisation des Données et Usage de Groq

1. **Données exclues du moteur de matching :** Les nom, prénom, texte brut complet du CV (`cv_text`), âge, genre, adresse personnelle et loisirs ne sont pas transmis au moteur de matching (`matching_engine.py`). Seules les informations professionnelles structurées et les compétences validées par le recruteur sont utilisées.
2. **Transparence sur le fournisseur externe Groq :** Lorsque `GROQ_API_KEY` est configurée, l'analyse sémantique et certaines aides à l'extraction transmettent des données professionnelles structurées (ou des extraits de CV dont les e-mails, téléphones et URLs sont masqués) vers le service externe **Groq**. Les données **ne restent donc pas intégralement dans Docker** lorsque Groq est actif.
3. **Démonstrations académiques :** Les essais et présentations devant jury doivent utiliser exclusivement des profils fictifs et anonymisés.

---

## Article 3 : Validation Humaine des Compétences

1. **Aucun niveau inventé automatiquement :** La détection d'une compétence dans un CV crée une ligne en attente de vérification accompagnée de son passage justificatif, sans attribuer de niveau de maîtrise (`3/5`) ni d'ancienneté (`1 an`) par défaut.
2. **Prise en compte sélective :** Seules les compétences explicitement vérifiées et validées par le recruteur entrent dans le calcul de matching.

---

## Article 4 : Transparence Technique et Repli

1. **Traçabilité du mode utilisé :** Chaque évaluation enregistre explicitement si elle a utilisé l'API externe **Groq** (`groq_llm`), le repli lexical FastAPI (`lexical_fallback`) ou le repli local Odoo (`odoo_fallback`).
2. **Cloisonnement applicatif :** Le microservice FastAPI n'est pas exposé publiquement sur l'hôte et exige une clé interne (`X-API-Key`) pour toute requête `/api/v1/*`.
3. **Fairness Lab :** Le banc d'essai synthétique permet de vérifier le comportement du moteur sur des cas contrôlés mais ne vaut pas certification réglementaire.
