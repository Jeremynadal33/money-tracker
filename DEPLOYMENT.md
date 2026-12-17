# Déploiement

Une seule image : l'API FastAPI sert aussi le frontend. Elle écoute sur le port
8080 et garde toutes ses données dans le volume `/data` (base SQLite, couche
bronze, boîte de dépôt). L'application est faite pour le réseau local : pas de
https, pas de reverse proxy.

```bash
mise run build:image
```

```bash
docker run -d --name money-tracker -p 8080:8080 -v "$PWD/data:/data" --env-file .env.prod money-tracker:local
```

## Variables d'environnement

| Variable | Obligatoire | Rôle |
|---|---|---|
| `APP_PASSWORD` | oui | Mot de passe de connexion à l'application |
| `SECRET_KEY` | oui | Clé de signature du cookie de session (`openssl rand -hex 32`) |
| `INTER_GESTION_EMAIL`, `INTER_GESTION_PASSWORD` | pour le refresh | Identifiants Inter Gestion |
| `MON_PETIT_PLACEMENT_EMAIL`, `MON_PETIT_PLACEMENT_PASSWORD` | pour le refresh | Identifiants Mon Petit Placement (et les variantes `_OR` pour un second compte) |
| `ARKEA_REIM_EMAIL`, `ARKEA_REIM_PASSWORD` | pour le refresh | Identifiants Arkéa REIM (espace associé) |
| `SCHEDULER_ENABLED` | non (`false`) | Rafraîchit chaque jour Inter Gestion, Arkéa REIM et Mon Petit Placement |
| `SCHEDULER_HOUR` | non (`6`) | Heure locale du rafraîchissement quotidien |
| `COOKIE_SECURE` | non (`false`) | À passer à `true` seulement derrière du https |
| `ALLOWED_ORIGINS` | non | Origines autorisées en plus de l'hôte de la requête (liste JSON) |
| `SESSION_EXPIRE_MINUTES` | non (30 jours) | Durée de la session |

L'image fixe déjà `ENV=prod`, `DATA_DIR=/data`, `DATABASE_URL` et `STATIC_DIR`.
Hors `ENV=dev`, l'application refuse de démarrer sans `APP_PASSWORD` ni
`SECRET_KEY`.

## Au démarrage

L'application crée les tables qui manquent, remplit les référentiels vides
depuis `reference/*.csv` et reconstruit la couche gold.

## Sauvegarde

Tout l'état est dans `/data` : c'est le seul dossier à sauvegarder.
