# Medical Facial Recognition API - Firebase/Firestore Edition

API REST cloud-native pour l'identification de patients par reconnaissance faciale, utilisant **Google Cloud Firestore** comme base de données unique et **Firestore Vector Search** pour la recherche de similarité.

## Architecture

```
┌─────────────────┐     ┌──────────────────┐     ┌─────────────────────┐
│   Client App    │────▶│   FastAPI        │────▶│  Google Firestore   │
│  (Mobile/Web)   │     │   + face_recog   │     │  + Vector Search    │
└─────────────────┘     └──────────────────┘     └─────────────────────┘
        │                       │                         │
        │                       ▼                         │
        │               Extract 128D                      │
        │               Embedding                         │
        │                       │                         │
        │                       ▼                         │
        └──────── JSON Response ◀─────── KNN Search ──────┘
```

**Important :** Toute la recherche de similarité vectorielle est effectuée par Firestore, PAS localement avec numpy.

## Fonctionnalités

- **Enregistrement** : Extraction et stockage d'embeddings faciaux dans Firestore
- **Identification 1:N** : Recherche KNN via Firestore Vector Search
- **Cloud-Native** : Aucune base de données locale, tout est dans Firestore
- **Sécurisé** : API Key ou JWT, pas de stockage d'images

## Prérequis

- Docker
- Compte Google Cloud avec Firestore activé
- Fichier `serviceAccount.json` de Firebase

## Installation

### 1. Cloner le projet

```bash
git clone <repository-url>
cd reconnaissaceFaciale
```

### 2. Configurer Firebase

#### a. Créer un projet Firebase

1. Aller sur [Firebase Console](https://console.firebase.google.com/)
2. Créer un nouveau projet ou utiliser un existant
3. Activer **Firestore Database** (mode production)

#### b. Obtenir les credentials

1. Firebase Console → Paramètres du projet → Comptes de service
2. Cliquer sur "Générer une nouvelle clé privée"
3. Télécharger le fichier JSON
4. Renommer en `serviceAccount.json`
5. Placer à la racine du projet

#### c. Créer l'index vectoriel (OBLIGATOIRE)

Pour que Firestore Vector Search fonctionne, vous devez créer un index composé.

**Option 1 : Via Firebase Console**
1. Firestore → Index → Index composés
2. Créer un nouvel index :
   - Collection : `patients`
   - Champ : `embedding` - Type : `Vector`
   - Champ : `created_at` - Ordre : `Ascending`

**Option 2 : Via gcloud CLI**

```bash
gcloud firestore indexes composite create \
  --collection-group=patients \
  --field-config field-path=embedding,vector-config='{"dimension":"128","flat": "{}"}' \
  --project=YOUR_PROJECT_ID
```

**Option 3 : Via fichier firestore.indexes.json**

Créer `firestore.indexes.json` :

```json
{
  "indexes": [
    {
      "collectionGroup": "patients",
      "queryScope": "COLLECTION",
      "fields": [
        {
          "fieldPath": "embedding",
          "vectorConfig": {
            "dimension": 128,
            "flat": {}
          }
        }
      ]
    }
  ]
}
```

Puis déployer :
```bash
firebase deploy --only firestore:indexes
```

### 3. Configurer l'environnement

```bash
cp .env.example .env
```

Modifier `.env` :

```env
# Firebase
FIREBASE_PROJECT_ID=votre-projet-firebase
FIREBASE_CREDENTIALS_PATH=/app/serviceAccount.json

# Sécurité
API_KEY=votre-cle-api-securisee
JWT_SECRET_KEY=votre-secret-jwt

# Vector Search
SIMILARITY_THRESHOLD=0.4
DISTANCE_MEASURE=COSINE
```

### 4. Construire et lancer

```bash
# Build l'image Docker
docker build -t facial-recognition-api .

# Lancer le conteneur
docker run -d \
  --name facial-api \
  -p 8000:8000 \
  -v $(pwd)/serviceAccount.json:/app/serviceAccount.json:ro \
  --env-file .env \
  facial-recognition-api
```

### 5. Vérifier

```bash
curl http://localhost:8000/health
```

Réponse attendue :
```json
{
  "status": "healthy",
  "version": "2.0.0",
  "firestore": "connected",
  "face_recognition": "available"
}
```

## API Endpoints

### Authentification

Toutes les routes (sauf `/health`) requièrent une authentification.

**Header API Key :**
```bash
curl -H "X-API-Key: votre-cle-api" http://localhost:8000/api/v1/patients
```

**ou JWT Bearer :**
```bash
curl -H "Authorization: Bearer <token>" http://localhost:8000/api/v1/patients
```

### POST /api/v1/register/{patient_id}

Enregistrer le visage d'un patient.

```bash
curl -X POST "http://localhost:8000/api/v1/register/PATIENT001" \
  -H "X-API-Key: votre-cle-api" \
  -F "image=@photo_patient.jpg"
```

**Réponse :**
```json
{
  "success": true,
  "patient_id": "PATIENT001",
  "message": "Patient registered successfully in Firestore",
  "embedding_dimension": 128
}
```

### POST /api/v1/identify

Identifier un patient (recherche 1:N via Firestore Vector Search).

```bash
curl -X POST "http://localhost:8000/api/v1/identify" \
  -H "X-API-Key: votre-cle-api" \
  -F "image=@photo_inconnu.jpg"
```

**Réponse (trouvé) :**
```json
{
  "found": true,
  "patient_id": "PATIENT001",
  "confidence": 0.8523,
  "distance": 0.1477,
  "message": "Patient identified with 85.2% confidence"
}
```

**Réponse (non trouvé) :**
```json
{
  "found": false,
  "patient_id": null,
  "confidence": null,
  "distance": null,
  "message": "No matching patient found within similarity threshold"
}
```

### PUT /api/v1/patient/{patient_id}

Mettre à jour l'embedding d'un patient.

```bash
curl -X PUT "http://localhost:8000/api/v1/patient/PATIENT001" \
  -H "X-API-Key: votre-cle-api" \
  -F "image=@nouvelle_photo.jpg"
```

### DELETE /api/v1/patient/{patient_id}

Supprimer un patient.

```bash
curl -X DELETE "http://localhost:8000/api/v1/patient/PATIENT001" \
  -H "X-API-Key: votre-cle-api"
```

**Réponse :**
```json
{
  "success": true,
  "patient_id": "PATIENT001",
  "message": "Patient deleted successfully from Firestore"
}
```

### GET /api/v1/patient/{patient_id}

Récupérer les infos d'un patient.

```bash
curl "http://localhost:8000/api/v1/patient/PATIENT001" \
  -H "X-API-Key: votre-cle-api"
```

### GET /api/v1/patients

Lister tous les patients.

```bash
curl "http://localhost:8000/api/v1/patients?limit=100&offset=0" \
  -H "X-API-Key: votre-cle-api"
```

### GET /api/v1/stats

Statistiques du système.

```bash
curl "http://localhost:8000/api/v1/stats" \
  -H "X-API-Key: votre-cle-api"
```

**Réponse :**
```json
{
  "total_patients": 150,
  "embedding_dimension": 128,
  "similarity_threshold": 0.4,
  "distance_measure": "COSINE",
  "storage": "Google Cloud Firestore",
  "search_engine": "Firestore Vector Search (KNN)"
}
```

### GET /health

Vérification de santé (sans authentification).

```bash
curl http://localhost:8000/health
```

## Configuration

| Variable | Description | Défaut |
|----------|-------------|--------|
| `FIREBASE_PROJECT_ID` | ID du projet Firebase | (requis) |
| `FIREBASE_CREDENTIALS_PATH` | Chemin vers serviceAccount.json | `/app/serviceAccount.json` |
| `FIRESTORE_COLLECTION` | Nom de la collection | `patients` |
| `API_KEY` | Clé API pour l'authentification | (requis) |
| `SIMILARITY_THRESHOLD` | Seuil de distance max | `0.4` |
| `DISTANCE_MEASURE` | `COSINE` ou `EUCLIDEAN` | `COSINE` |
| `VECTOR_SEARCH_TOP_K` | Nombre de résultats KNN | `3` |
| `FACE_RECOGNITION_MODEL` | `hog` (CPU) ou `cnn` (GPU) | `hog` |

## Sécurité

- Authentification API Key / JWT
- Aucune image stockée (embeddings uniquement)
- Validation des fichiers (type, taille, magic bytes)
- Utilisateur non-root dans Docker
- Firestore Security Rules recommandées

### Firestore Security Rules

```javascript
rules_version = '2';
service cloud.firestore {
  match /databases/{database}/documents {
    match /patients/{patientId} {
      // Seules les requêtes authentifiées via backend
      allow read, write: if false;
    }
  }
}
```

## Architecture du Système : Reconnaissance Faciale

### POINT D'ENTRÉE & CONFIGURATION
> Cœur de l'application et gestion de l'environnement.
+-----------------------------------------------------------------------+
|  [ main.py ] ---------> Point d'entrée FastAPI (Démarrage API)        |
|  [ .env ] ------------> Variables secrètes & Clés API                 |
|  [ Dockerfile ] ------> Conteneurisation du projet                    |
|  [ requirements.txt ] -> Dépendances logicielles                      |
+-----------------------------------------------------------------------+

          |
          v

### NOYAU & SÉCURITÉ (Core)
> Gestion des accès, de la configuration globale et de l'injection.
+-----------------------------------------------------------------------+
|  [ config.py ] -------> Chargement des paramètres système             |
|  [ security.py ] -----> Logique d'authentification (JWT/OAuth)        |
|  [ dependencies.py ] -> Injection des dépendances de l'application     |
+-----------------------------------------------------------------------+

          |
          v

### MOTEUR DE SERVICES (Logic)
> Traitement des données et intelligence artificielle.
+-----------------------------------------------------------------------+
|  [ face_recognition_service.py ] -> Inférence & Extraction de vecteurs|
|  [ firestore_service.py ] --------> Vector Search & Cloud Firestore   |
|  [ serviceAccount.json ] ---------> Accès certifié Firebase           |
+-----------------------------------------------------------------------+

          |
          v

### INTERFACE API (Routers & Schemas)
> Exposition des services et validation des échanges.
+-----------------------------------------------------------------------+
|  [ auth.py / patients.py ] -> Endpoints métiers et accès sécurisés    |
|  [ schemas.py ] ------------> Validation Pydantic des flux entrants   |
|  [ health.py ] -------------> Monitoring de l'état du serveur         |
+-----------------------------------------------------------------------+

## Tests

### Script de test

```bash
python test_api.py path/to/face_image.jpg
```

### Tests manuels avec curl

```bash
# 1. Health check
curl http://localhost:8000/health

# 2. Enregistrer un patient
curl -X POST "http://localhost:8000/api/v1/register/TEST001" \
  -H "X-API-Key: votre-cle-api" \
  -F "image=@face.jpg"

# 3. Identifier
curl -X POST "http://localhost:8000/api/v1/identify" \
  -H "X-API-Key: votre-cle-api" \
  -F "image=@face.jpg"

# 4. Lister
curl "http://localhost:8000/api/v1/patients" \
  -H "X-API-Key: votre-cle-api"

# 5. Supprimer
curl -X DELETE "http://localhost:8000/api/v1/patient/TEST001" \
  -H "X-API-Key: votre-cle-api"
```

## Troubleshooting

### "Firestore index required"

Créez l'index vectoriel comme décrit dans la section Installation.

### "No face detected"

- Vérifiez que le visage est visible et bien éclairé
- Taille minimum du visage : ~80x80 pixels
- Un seul visage par image

### "Firebase credentials not found"

Vérifiez que `serviceAccount.json` est bien monté :
```bash
docker run -v $(pwd)/serviceAccount.json:/app/serviceAccount.json:ro ...
```

## Performance

| Opération | Temps moyen |
|-----------|-------------|
| Extraction embedding | 200-500ms |
| Firestore Vector Search (1000 patients) | 50-150ms |
| Enregistrement complet | 300-600ms |
| Identification complète | 300-600ms |

## Licence

MIT

---

** Avertissement** : Ce système manipule des données biométriques sensibles. Assurez-vous de respecter les réglementations locales (RGPD, HIPAA, etc.).
