# Méthodologie Mathématique & Algorithmique de l'IA — KHDEMNI

**Projet Académique IMSI-08 : IA et ressources humaines dans l'ERP : recrutement et compétences**  
**Auteur :** Aissa Belhaoua & Équipe IMSI-08  

---

## 1. Principes Fondamentaux de la Modélisation

L'architecture algorithmique de **KHDEMNI** repose sur une approche **hybride et explicable**. Contrairement aux approches "boîte noire" qui tentent de prédire directement une décision d'embauche, KHDEMNI découple rigoureusement :
1. L'alignement objectif des compétences vérifiées.
2. La proximité sémantique contextuelle des parcours.
3. L'adéquation de la maturité professionnelle (expérience).

Chaque composant est calculé de manière déterministe, traçable et auditable, assurant une conformité totale avec les impératifs du RGPD et du règlement européen sur l'IA (AI Act).

---

## 2. Formulation Mathématique du Score Global

Le score global d'adéquation $\mathcal{S}_{\text{global}} \in [0, 100]$ est une combinaison linéaire convexe de trois sous-scores normalisés :

$$\mathcal{S}_{\text{global}} = w_{\text{comp}} \cdot \mathcal{S}_{\text{comp}} + w_{\text{sém}} \cdot \mathcal{S}_{\text{sém}} + w_{\text{exp}} \cdot \mathcal{S}_{\text{exp}}$$

Sous la contrainte d'invariance d'échelle :
$$\sum_{k \in \{\text{comp}, \text{sém}, \text{exp}\}} w_k = 1.0 \quad \text{avec} \quad w_k \ge 0$$

Par défaut, la configuration recommandée est :
- $w_{\text{comp}} = 0.70$ (Compétences professionnelles requises et souhaitées).
- $w_{\text{sém}} = 0.20$ (Similarité sémantique globale des descriptifs).
- $w_{\text{exp}} = 0.10$ (Adéquation des années d'expérience déclarées).

---

## 3. Détail des Composantes Algorithmiques

### 3.1. Score de Compétences ($\mathcal{S}_{\text{comp}}$)

Soit $\mathcal{R} = \{r_1, r_2, \dots, r_m\}$ l'ensemble des compétences associées au poste.  
Pour chaque exigence $r_i$, sont définis :
- Un poids d'importance $W_i \in [0.5, 5.0]$.
- Un indicateur de criticité $I_i \in \{0, 1\}$ ($1$ si obligatoire, $0$ si souhaitée).
- Un niveau de maîtrise attendu $L_i^{\text{attendu}} \in \{1, 2, 3, 4, 5\}$.

Soit $\mathcal{C}$ l'ensemble des compétences attestées du candidat.  
Pour chaque $r_i \in \mathcal{R}$, le degré d'alignement unitaire $\alpha_i \in [0, 1]$ est évalué :
- **Correspondance exacte ou synonymique :** Si $r_i \in \mathcal{C}$ ou si un alias déclaré de $r_i$ est présent, la proximité lexicale $\sigma_i = 1.0$ (ou $0.95$).
- **Correspondance sémantique vectorielle :** Si $r_i \notin \mathcal{C}$, on calcule la similarité cosinus avec l'ensemble des compétences du candidat :
  $$\sigma_i = \max_{c_j \in \mathcal{C}} \text{cosine}(\mathbf{e}(r_i), \mathbf{e}(c_j))$$
  Si $\sigma_i \ge 0.70$, la compétence est considérée comme *équivalente ou transférable* (ex: PostgreSQL $\approx$ SQL, Vue.js $\approx$ React). Sinon, $\sigma_i = 0.0$ (compétence manquante).

L'alignement unitaire $\alpha_i$ intègre la proximité $\sigma_i$ et l'adéquation du niveau de maîtrise déclaré $L_i^{\text{cand}}$ :
$$\alpha_i = \left( 0.70 \cdot \sigma_i \right) + \left( 0.30 \cdot \min\left(1.0, \frac{L_i^{\text{cand}}}{L_i^{\text{attendu}}}\right) \right) \quad \text{si } \sigma_i > 0$$
$$\alpha_i = 0 \quad \text{si la compétence est manquante.}$$

Le score brut est calculé par moyenne pondérée :
$$\mathcal{S}_{\text{comp}}^{\text{brut}} = \frac{\sum_{i=1}^m W_i \cdot \alpha_i}{\sum_{i=1}^m W_i} \times 100$$

**Pénalité pour manques critiques :**  
Si des compétences marquées comme obligatoires ($I_i = 1$) sont totalement absentes ($\sigma_i = 0$), une pénalité progressive est appliquée pour refléter la criticité du manque :
$$\mathcal{S}_{\text{comp}} = \max\left(0, \, \mathcal{S}_{\text{comp}}^{\text{brut}} - \min(25.0, \, 5.0 \times N_{\text{manquants\_requis}})\right)$$

---

### 3.2. Similarité Sémantique Multilingue ($\mathcal{S}_{\text{sém}}$)

La composante sémantique capture la cohérence contextuelle entre le profil global du candidat (résumé professionnel, intitulé de poste, réalisations) et la fiche de poste (description, missions, culture technique).

#### Architecture des Plongements Vectoriels
Le microservice utilise le modèle **paraphrase-multilingual-MiniLM-L12-v2** de la famille des *Sentence Transformers* :
- Architecture : Transformeur à 12 couches, tête d'attention multiple.
- Dimensionnalité vectorielle : $d = 384$.
- Espace vectoriel partagé : entraîné sur plus de 50 langues avec alignement sémantique cross-lingue (Français, Anglais, Arabe).

Soient $\mathbf{u} = \mathbf{e}(\mathcal{T}_{\text{poste}})$ et $\mathbf{v} = \mathbf{e}(\mathcal{T}_{\text{candidat}})$ les vecteurs d'embeddings normalisés :
$$\text{cosine}(\mathbf{u}, \mathbf{v}) = \frac{\mathbf{u} \cdot \mathbf{v}}{\|\mathbf{u}\|_2 \|\mathbf{v}\|_2}$$

Le score sémantique en pourcentage est borné :
$$\mathcal{S}_{\text{sém}} = \max(0.0, \, \min(1.0, \, \text{cosine}(\mathbf{u}, \mathbf{v}))) \times 100$$

---

### 3.3. Score d'Adéquation d'Expérience ($\mathcal{S}_{\text{exp}}$)

L'expérience professionnelle n'est pas traitée comme un critère éliminatoire binaire, mais selon une fonction de saturation progressive :
$$\mathcal{S}_{\text{exp}} = \min\left(1.0, \, \frac{\mathcal{E}_{\text{candidat}}}{\mathcal{E}_{\text{requis}}}\right) \times 100$$
Où $\mathcal{E}_{\text{requis}}$ est l'expérience indicative du poste et $\mathcal{E}_{\text{candidat}}$ l'expérience attestée. Si le candidat possède une ancienneté supérieure ou égale au prérequis, le score atteint son plafond de 100%.

---

## 4. Mode Dégradé / Fallback Déterministe

Dans l'éventualité où le microservice IA est inaccessible (panne réseau, surcharge, redémarrage), KHDEMNI garantit la continuité de service grâce à un moteur de secours local intégré à l'ORM Odoo :
- **Reconnaissance des compétences :** Exécutée par parcours lexical exact et résolution des dictionnaires de synonymes stockés dans `khdemni.hr.skill`.
- **Similarité sémantique de secours :** Calculée par l'indice de Jaccard sur les n-grammes de mots représentatifs :
  $$J(A, B) = \frac{|A \cap B|}{|A \cup B|}$$
- **Transparence d'audit :** L'évaluation enregistre formellement le booléen `is_fallback = True` et notifie le recruteur de l'application des règles de secours.
