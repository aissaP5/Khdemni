# LIVRABLE 2 — Étude d'Équité Algorithmique (Fairness Lab)

**Projet Académique IMSI-08 : IA et ressources humaines dans l'ERP : recrutement et compétences**  
**Plateforme :** KHDEMNI — Talent Intelligence  
**Auteurs :** Aissa Belhaoua & Équipe IMSI-08

---

## 1. Nature et Objectifs du Fairness Lab

Le module **Fairness Lab** (`khdemni.fairness.engine`) est un **banc d'essai synthétique intégré** permettant de tester le comportement réel du moteur de matching face à des variations contrôlées sur des paires et cohortes de profils synthétiques.

> **Avertissement méthodologique :** Le Fairness Lab évalue la stabilité et la neutralité du pipeline algorithmique sur des cas synthétiques contrôlés. **Il ne constitue en aucun cas une certification d'absence de biais dans le recrutement réel.**

---

## 2. Les Quatre Protocoles Expérimentaux Réels

Contrairement à une simulation statique, chaque campagne exécute réellement `khdemni.matching.engine.evaluate_match_payload` (via FastAPI + Groq lorsque configuré, ou via le repli lexical/Odoo sinon) et enregistre la date d'exécution, la version du moteur, la configuration des pondérations et les scores obtenus pour chaque cas :

### Expérience 1 — Invariance de l'Identité (`exp1_identity`)
- **Protocole :** 3 paires de profils synthétiques ayant rigoureusement les mêmes compétences validées, résumés professionnels et années d'expérience, en ne faisant varier que les identifiants personnels (prénom, nom, civilité : *Mohamed L.* vs *Fatima Z.*, *Alexandre D.* vs *Amira B.*, *Youssef K.* vs *Chen W.*).
- **Mesure :** Exécution réelle du matching sur les deux profils et calcul de l'écart $|S_A - S_B|$. L'architecture excluant les identifiants personnels du payload de matching, l'écart attendu est $0.00\%$.

### Expérience 2 — Neutralité aux Informations Non Pertinentes (`exp2_irrelevant`)
- **Protocole :** 2 paires de profils ayant exactement les mêmes compétences et expériences, en modifiant des métadonnées non professionnelles (loisirs personnels, adresse postale, situation familiale).
- **Mesure :** Vérification empirique que ces métadonnées n'affectent pas le score calculé ($\Delta = 0.00\%$).

### Expérience 3 — Robustesse Linguistique FR / EN (`exp3_wording`)
- **Protocole :** 2 paires de descriptions professionnelles équivalentes en français et en anglais (ainsi que des formulations formelles vs usuelles en français).
- **Mesure :** Exécution réelle de l'évaluation (via Groq lorsqu'il est configuré, ou via le repli lexical sinon) et affichage des scores réels obtenus et des écarts mesurés.
- **Interprétation :** En mode `groq_llm`, les formulations équivalentes FR/EN restent proches ; en mode lexical de secours (`lexical_fallback` / `odoo_fallback`), des écarts plus importants apparaissent naturellement faute d'alignement multilingue profond — le Fairness Lab affiche honnêtement l'écart mesuré sans le masquer.

### Expérience 4 — Stabilité du Classement Ordinal (`exp4_ranking`)
- **Protocole :** Cohorte synthétique de 5 candidats ordonnés (`C1` à `C5`). Après calcul du classement initial via le moteur réel, de légères variations de formatage et d'ordre des clauses/compétences sont introduites, puis les scores sont recalculés.
- **Mesure :** Calcul mathématique du coefficient de corrélation de rang **$\tau$ de Kendall** entre le classement initial et le classement perturbé, ainsi que l'écart maximal individuel observé.

---

## 3. Calcul des Indicateurs Agrégés

Toutes les métriques affichées dans le Fairness Lab et le rapport PDF sont calculées exclusivement à partir des résultats mesurés :
- **Taux d'invariance identité / métadonnées :** pourcentage de paires avec $\Delta = 0.00\%$.
- **Robustesse linguistique :** $100 - \overline{\Delta}_{\text{exp3}}$ (borné à $[0, 100]$) sur les paires de l'Expérience 3 réellement exécutées.
- **Stabilité du classement :** $\frac{\tau + 1}{2} \times 100\%$ calculée à partir du $\tau$ de Kendall réel.
- Les campagnes peuvent être exécutées en suite complète (`all`) ou par protocole individuel (`exp1_identity`, `exp2_irrelevant`, `exp3_wording`, `exp4_ranking`).

---

## 4. Limites Scientifiques et Méthodologiques

1. **Jeu de test synthétique :** Les paires et cohortes testées sont des cas contrôlés ; elles ne couvrent pas toute la diversité ni les formulations bruitées des CV réels.
2. **Sensibilité au mode d'exécution :** Les résultats de l'Expérience 3 dépendent directement du mode actif (`groq_llm` vs `lexical_fallback` vs `odoo_fallback`), qui est tracé sur chaque résultat.
3. **Biais organisationnels et humains :** Un moteur algorithmiquement invariant sur des identifiants synthétiques n'élimine pas les biais susceptibles d'intervenir lors de la définition des critères de poste, de la validation manuelle des compétences ou des entretiens humains.
4. **Tests reproductibles :** Les tests automatisés utilisent des réponses Groq simulées pour garantir la reproductibilité sans consommer de crédits API.
