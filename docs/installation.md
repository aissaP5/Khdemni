# Guide d'Installation et d'Exploitation — KHDEMNI

**Projet Académique IMSI-08**  
**Module :** `khdemni_hr_ai`  
**Environnement :** Docker Compose (Odoo 18.0 Community, PostgreSQL 15, FastAPI Python 3.11)

---

## 1. Prérequis Système

- **Système d'exploitation :** Linux, Windows (avec WSL2 et Docker Desktop), ou macOS.
- **Docker Engine :** Version 24.0 ou supérieure.
- **Docker Compose :** Version 2.20 ou supérieure (`docker compose` v2).
- **Mémoire RAM :** 4 Go minimum (6 Go recommandés pour l'inférence des modèles d'embeddings).
- **Espace disque disponible :** 5 Go libres (pour les images Docker et le cache Hugging Face).

---

## 2. Structure des Fichiers

Assurez-vous que votre répertoire de travail contient les éléments suivants :
```
pr1/
├── docker-compose.yml
├── .env.example
├── .env
├── config/
│   └── odoo.conf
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

## 3. Configuration Initiale

Le fichier `.env` est déjà préconfiguré avec des valeurs par défaut sécurisées :
```ini
POSTGRES_DB=khdemni_db
POSTGRES_USER=khdemni
POSTGRES_PASSWORD=khdemni_secure_pwd_2026

ODOO_PORT=8070
ADMIN_PASSWORD=admin_khdemni_super_secret_2026

AI_SERVICE_PORT=8000
EMBEDDING_MODEL_NAME=sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
```

> **Remarque sur le port hôte :** Odoo est configuré pour écouter sur le port hôte **8070** (`http://localhost:8070`) afin de ne pas entrer en conflit avec une installation Odoo standard écoutant sur 8069.

---

## 4. Démarrage des Conteneurs

Depuis le dossier racine du projet (`pr1`), exécutez :

```bash
docker compose up -d --build
```

### Vérification de l'état des conteneurs
```bash
docker compose ps
```
Vous devez observer trois conteneurs en état d'exécution :
- `khdemni_postgres` (PostgreSQL 15, en état *healthy*)
- `khdemni_ai_service` (FastAPI, en état *healthy*)
- `khdemni_odoo_web` (Odoo 18.0)

### Suivi des journaux d'exécution
```bash
# Suivre tous les logs
docker compose logs -f

# Suivre spécifiquement le microservice IA
docker compose logs -f ai_service

# Suivre Odoo
docker compose logs -f web
```

---

## 5. Initialisation et Installation du Module dans Odoo 18

1. Ouvrez votre navigateur web à l'adresse suivante :
   ```
   http://localhost:8070
   ```
2. Si la base de données n'a pas encore été créée :
   - **Database Name :** `khdemni_db`
   - **Email :** `admin`
   - **Password :** `admin` (ou le mot de passe de votre choix)
   - **Language :** `French / Français`
   - **Country :** `Algeria`
   - Cliquez sur **Create database**.

3. Activez le mode développeur dans Odoo :
   - Rendez-vous dans **Paramètres** > descendez tout en bas > cliquez sur **Activer le mode développeur**.

4. Mettez à jour la liste des modules :
   - Rendez-vous dans le menu **Applications**.
   - Cliquez sur le sous-menu **Mettre à jour la liste des applications** (Update Apps List) dans la barre supérieure.
   - Cliquez sur **Mettre à jour**.

5. Installez le module **KHDEMNI** :
   - Dans la barre de recherche des Applications, retirez le filtre par défaut *Applications* si nécessaire et saisissez : `khdemni`.
   - Cliquez sur **Activer / Installer** sur la tuile du module *KHDEMNI — Intelligence des Talents & Recrutement IA*.
   - Après quelques secondes, l'application est opérationnelle et le menu principal **KHDEMNI** apparaît dans la barre supérieure d'Odoo.

---

## 6. Commandes d'Exploitation et Maintenance

### Arrêter les services sans perdre les données
```bash
docker compose down
```

### Redémarrer les services
```bash
docker compose start
```

### Forcer la mise à jour du module Odoo en ligne de commande
```bash
docker compose exec web odoo -u khdemni_hr_ai -d khdemni_db --stop-after-init
```

### Sauvegarde de la base de données PostgreSQL
```bash
docker compose exec db pg_dump -U khdemni khdemni_db > sauvegarde_khdemni.sql
```

### Restauration d'une base de données
```bash
docker compose exec -T db psql -U khdemni -d khdemni_db < sauvegarde_khdemni.sql
```

---

## 7. Résolution des Incidents (Troubleshooting)

| Symptôme | Cause probable | Solution |
| :--- | :--- | :--- |
| Erreur de connexion au microservice IA lors de l'extraction de CV | Le conteneur `ai_service` est en cours de téléchargement du modèle ou redémarre | Attendez 30 secondes pour le préchargement du modèle ou vérifiez les logs avec `docker compose logs ai_service`. |
| Le matching s'exécute en *Mode Secours* | Odoo ne parvient pas à joindre `http://ai_service:8000` | Vérifiez que les deux conteneurs partagent le réseau `khdemni_net` et que le paramètre système `khdemni.ai_service_url` est bien défini à `http://ai_service:8000`. |
| Le port 8070 est déjà utilisé sur la machine hôte | Un autre service local écoute sur le port 8070 | Modifiez `ODOO_PORT=8075` dans le fichier `.env` puis relancez `docker compose up -d`. |
