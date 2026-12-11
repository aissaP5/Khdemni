# Méthodologie Mathématique & Algorithmique de l'IA — KHDEMNI

**Projet Académique IMSI-08 : IA et ressources humaines dans l'ERP : recrutement et compétences**  
**Auteur :** Aissa Belhaoua & Équipe IMSI-08

---

## 1. Principes Fondamentaux de la Modélisation

L'architecture algorithmique de **KHDEMNI** repose sur une approche **hybride, explicable et sous supervision humaine**. Le score calculé constitue un **indice technique consultatif d'adéquation** et ne doit jamais être présenté comme une probabilité d'embauche ni comme une vérité objective.

Le calcul découple trois composantes :
1. L'alignement des **compétences validées par le recruteur** (70 % par défaut).
2. La **similarité sémantique** entre le descriptif structuré du poste et le profil structuré du candidat (20 % par défaut), calculée via **Groq LLM** ou par une méthode lexicale déterministe de secours.
3. L'adéquation indicative des **années d'expérience** (10 % par défaut).

---

## 2. Formulation Mathématique du Score Global

Le score global d'adéquation $\mathcal{S}_{\text{global}} \in [0, 100]$ est une combinaison linéaire convexe :

$$\mathcal{S}_{\text{global}} = \text{clamp}_{[0, 100]}\left(w_{\text{comp}} \cdot \mathcal{S}_{\text{comp}} + w_{\text{sém}} \cdot \mathcal{S}_{\text{sém}} + w_{\text{exp}} \cdot \mathcal{S}_{\text{exp}}\right)$$

Avec contraintes strictes sur les pondérations :
- $w_k \ge 0$ pour tout $k \in \{\text{comp}, \text{sém}, \text{exp}\}$,
- $\sum_k w_k > 0$ (normalisation automatique pour que $\sum_k w_k = 1.0$).

Configuration par défaut : $w_{\text{comp}} = 0.70$, $w_{\text{sém}} = 0.20$, $w_{\text{exp}} = 0.10$.

---

## 3. Détail des Composantes

### 3.1. Score de Compétences ($\mathcal{S}_{\text{comp}}$)

Seules les compétences du candidat ayant le statut **`validated`** (et un niveau de maîtrise `1` à `5` confirmé par le recruteur) sont prises en compte. Les compétences au statut `pending` ou `rejected` sont ignorées.

Pour chaque compétence exigée $r_i$ du poste (poids $W_i \in [0.1, 10.0]$, criticité $I_i \in \{0, 1\}$, niveau attendu $L_i^{\text{attendu}} \in \{1..5\}$) :
- **Correspondance exacte :** $\sigma_i = 1.0$ (`matching`).
- **Correspondance par synonyme déclaré :** $\sigma_i = 0.95$ (`matching`).
- **Proximité lexicale (TF-IDF n-grammes de caractères) :** si $\max_j \text{sim}(r_i, c_j) \ge 0.70$, la compétence est classée `related` avec $\sigma_i$ égal à cette similarité.
- **Sinon :** $\sigma_i = 0.0$ (`missing`).

Lorsque la compétence est présente ou proche ($\sigma_i > 0$), le facteur unitaire combine présence/proximité (70 %) et adéquation de niveau (30 %) :

$$\alpha_i = 0.70 \cdot \sigma_i + 0.30 \cdot \min\left(1.0, \frac{L_i^{\text{cand}}}{L_i^{\text{attendu}}}\right)$$

Le score brut et la pénalité sur compétences obligatoires manquantes ($N_{\text{manquants\_requis}}$) donnent :

$$\mathcal{S}_{\text{comp}} = \max\left(0, \, \frac{\sum_{i=1}^m W_i \cdot \alpha_i}{\sum_{i=1}^m W_i} \times 100 - \min(25.0, \, 5.0 \times N_{\text{manquants\_requis}})\right)$$

---

### 3.2. Composante Sémantique ($\mathcal{S}_{\text{sém}}$) : Groq LLM vs Repli Lexical

#### Mode nominal : Analyse sémantique via Groq API (`groq_llm`)
Lorsque `GROQ_API_KEY` est configurée, le microservice interroge l'API Groq (à `temperature = 0.0`, format JSON) à partir des **données professionnelles structurées uniquement** (sans nom, prénom ni texte brut complet du CV).

Validation stricte appliquée à la réponse Groq :
- le champ `semantic_similarity` doit être un nombre fini (les booléens `True`/`False`, `NaN`, `Inf` et chaînes non numériques sont rejetés) ;
- la valeur doit appartenir strictement à l'intervalle $[0.0, 1.0]$ (toute valeur hors borne déclenche un rejet et un repli, sans écrêtage silencieux) ;
- `factual_summary` doit être une chaîne non vide.

En cas de succès : $\mathcal{S}_{\text{sém}} = \text{semantic\_similarity} \times 100$.

#### Mode de secours 1 : Repli lexical FastAPI (`lexical_fallback`)
Si Groq est absent, injoignable ou retourne une réponse invalide, FastAPI applique `LexicalFallbackManager` (`ai_service/app/services/embeddings.py`) :
- **Similarité par paires :** cosinus sur vecteurs **TF-IDF de n-grammes de caractères** (`analyzer="char_wb"`, `ngram_range=(3, 5)`).
- **Vectorisation batch (lots > 15) :** hachage déterministe de mots via **BLAKE2b** (reproductible d'un processus à l'autre, contrairement à `hash()` Python).

> **Limites du mode lexical de secours :** il ne s'agit **pas** d'embeddings sémantiques. Les méthodes TF-IDF/hachage mesurent des recoupements morphologiques de sous-chaînes et ne capturent ni les synonymes conceptuels éloignés ni les équivalences multilingues (Français $\leftrightarrow$ Anglais $\leftrightarrow$ Arabe) lorsque le vocabulaire diffère.

#### Mode de secours 2 : Repli local Odoo (`odoo_fallback`)
Si le microservice FastAPI lui-même est injoignable, Odoo exécute un calcul déterministe local basé sur la correspondance exacte/synonymique des compétences et l'indice de **Jaccard** sur les jetons lexicaux :

$$J(A, B) = \frac{|A \cap B|}{|A \cup B|}, \quad \mathcal{S}_{\text{sém}} = \min(100, J(A, B) \times 100)$$

---

### 3.3. Score d'Adéquation d'Expérience ($\mathcal{S}_{\text{exp}}$)

$$\mathcal{S}_{\text{exp}} = \begin{cases} 100.0 & \text{si } \mathcal{E}_{\text{requis}} \le 0 \\ \min\left(1.0, \, \frac{\mathcal{E}_{\text{candidat}}}{\mathcal{E}_{\text{requis}}}\right) \times 100 & \text{sinon} \end{cases}$$

---

## 4. Extraction Assistée des Compétences (Humain dans la Boucle)

La détection d'un mot-clé ou d'un synonyme dans un CV ne permet **jamais** d'attribuer automatiquement un niveau de maîtrise (`3/5`) ou une ancienneté (`1 an`).
1. L'extracteur propose les compétences détectées avec leur **passage justificatif** extrait du CV (`justification_excerpt`).
2. Ces compétences sont enregistrées dans Odoo au statut **`pending`** (niveau et ancienneté non définis).
3. Le recruteur vérifie le passage justificatif, saisit manuellement le niveau (`1` à `5`) et les années de pratique, puis valide (`validated`) ou écarte (`rejected`) chaque compétence.
