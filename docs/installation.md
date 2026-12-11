# Guide d'Installation et d'Exploitation — KHDEMNI

**Projet Académique IMSI-08**  
**Module :** `khdemni_hr_ai`  
**Environnement :** Docker Compose (Odoo 18.0 Community, PostgreSQL 15, FastAPI Python 3.11, Groq API)

---

## 1. Prérequis Système

- **Système d'exploitation :** Windows (Docker Desktop avec WSL2), Linux ou macOS.
- **Docker Engine :** Version 24.0 ou supérieure.
- **Docker Compose :** Version 2.20 ou supérieure (`docker compose` v2).
- **Mémoire RAM :** 2 Go minimum pour la pile légère Odoo + PostgreSQL + FastAPI (4 Go recommandés sur Docker Desktop).
- **Clé API Groq (optionnelle mais recommandée pour l'analyse sémantique LLM) :** compte Groq Cloud pour `GROQ_API_KEY`. Sans clé, le système fonctionne en mode lexical de secours.

---

## 2. Structure du Dépôt

```text
pr1/
├── docker-compose.yml
├── .env.example
├── .env                  (ignoré par Git, à créer localement)
├── config/
│   └── odoo.conf         (sans mots de passe codés en dur)
├── addons/
│   └── khdemni_hr_ai/
├── ai_service/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── app/
│   └── tests/
└── docs/
```

---

## 3. Configuration Initiale des Secrets (`.env`)

Créez votre fichier `.env` local à partir de [`.env.example`](../.env.example) :

```powershell
Copy-Item .env.example .env
```

Renseignez impérativement des valeurs non fictives dans `.env` :

```ini
POSTGRES_DB=khdemni_db
POSTGRES_USER=khdemni
POSTGRES_PASSWORD=<mot_de_passe_postgres_robuste>

ODOO_PORT=8070
ADMIN_PASSWORD=<mot_de_passe_maitre_odoo_robuste>

AI_INTERNAL_API_KEY=<cle_interne_aleatoire_longue>

GROQ_API_KEY=<votre_cle_groq_ou_vide_pour_mode_secours>
GROQ_MODEL=openai/gpt-oss-20b
AI_LOG_LEVEL=info
MAX_UPLOAD_SIZE_MB=10
MAX_PDF_PAGES=30
CORS_ORIGINS=
AI_INTERNAL_URL=http://ai_service:8000
```

> **Injection sécurisée des secrets Odoo :** `config/odoo.conf` ne contient aucun mot de passe. Au démarrage du conteneur `web`, `docker-compose.yml` valide la présence des variables obligatoires et génère `/tmp/odoo.conf` (`chmod 600`) avec `admin_passwd`, `db_user` et `db_password`, sans dépendre d'une expansion `${VAR}` non supportée par Odoo.

> **Sécurité réseau :** Le port `8000` du microservice `ai_service` n'est pas exposé sur l'hôte (`expose: ["8000"]` uniquement). Seul le conteneur `web` (Odoo) l'interroge sur le réseau interne `khdemni_net` avec l'en-tête `X-API-Key`.

---

## 4. Démarrage des Conteneurs

Depuis le dossier racine `pr1` :

```powershell
docker compose up -d --build
```

### Vérification de l'état de santé
```powershell
docker compose ps
```
Les trois conteneurs doivent afficher le statut `healthy` :
- `khdemni_postgres` (PostgreSQL 15)
- `khdemni_ai_service` (FastAPI Python 3.11)
- `khdemni_odoo_web` (Odoo 18.0 sur `http://localhost:8070`)

### Suivi des journaux
```powershell
docker compose logs -f
docker compose logs -f ai_service
docker compose logs -f web
```

---

## 5. Initialisation et Installation du Module dans Odoo 18

1. Ouvrez `http://localhost:8070`.
2. Si la base `khdemni_db` n'existe pas encore :
   - **Master Password :** la valeur de `ADMIN_PASSWORD` définie dans `.env`.
   - **Database Name :** `khdemni_db`.
   - **Email / Password :** vos identifiants administrateur Odoo.
   - **Language :** `French / Français`.
   - **Demo data :** cochez si vous souhaitez charger les 3 postes et 10 profils fictifs de démonstration.
3. Activez le mode développeur dans **Paramètres**, puis dans **Applications > Mettre à jour la liste des applications**, recherchez **`khdemni`** et installez **`khdemni_hr_ai`**.

---

## 6. Commandes d'Exploitation et Maintenance

```powershell
# Arrêter sans perdre les volumes (PostgreSQL & filestore Odoo)
docker compose down

# Redémarrer après modification du .env ou du code
docker compose up -d --build

# Mettre à jour le module Odoo
docker compose exec web odoo -u khdemni_hr_ai -d khdemni_db --stop-after-init

# Lancer les tests FastAPI dans Docker
docker compose exec ai_service pytest tests/ -v

# Lancer les tests Odoo dans Docker
docker compose exec web odoo -u khdemni_hr_ai --test-enable --stop-after-init -d khdemni_db --test-tags /khdemni_hr_ai

# Sauvegarder la base PostgreSQL
docker compose exec db pg_dump -U khdemni khdemni_db > sauvegarde_khdemni.sql
```

---

## 7. Résolution des Incidents

| Symptôme | Cause probable | Solution |
| :--- | :--- | :--- |
| Échec au démarrage `docker compose up` sur variable manquante | `.env` absent ou `AI_INTERNAL_API_KEY` / `ADMIN_PASSWORD` / `POSTGRES_PASSWORD` non définis | Complétez `.env` à partir de `.env.example`. |
| Erreur HTTP 401 entre Odoo et FastAPI | Clé `AI_INTERNAL_API_KEY` désynchronisée entre `web` et `ai_service` | Vérifiez `.env` puis relancez `docker compose up -d --force-recreate`. |
| Le matching s'exécute en mode `lexical_fallback` | `GROQ_API_KEY` absente/fictive, quota Groq atteint ou réponse JSON invalide | Comportement normal de secours ; vérifiez `GROQ_API_KEY` et les logs `ai_service`. |
| Le port `8070` est déjà occupé | Conflit sur la machine hôte | Changez `ODOO_PORT=8075` dans `.env` et relancez `docker compose up -d`. |
