# 🏥 Medical Facial Recognition API

A secure, production-ready REST API for patient identification using facial recognition technology. Designed for emergency medical applications where rapid patient identification is critical.

## 📋 Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Architecture](#architecture)
- [Quick Start](#quick-start)
- [API Documentation](#api-documentation)
- [Configuration](#configuration)
- [Testing](#testing)
- [Security](#security)
- [Performance](#performance)
- [Troubleshooting](#troubleshooting)

## 🎯 Overview

### Use Case

Emergency medical personnel photograph an unconscious or unresponsive patient. The API identifies them by comparing their face against all registered patients and returns their patient ID. The mobile app then retrieves their medical records.

### How It Works

1. **Registration**: A patient's face is photographed → A 128D facial embedding is extracted → Only the embedding is stored (never the image)
2. **Identification**: A face photo is uploaded → Embedding extracted → Compared against ALL stored embeddings (1:N) → Best match returned with confidence score

## ✨ Features

- **1:N Facial Identification**: Compare against entire patient database
- **Privacy-First**: Only facial embeddings stored, never images
- **High Performance**: Vectorized NumPy operations for fast matching
- **Secure**: API Key or JWT authentication
- **Production Ready**: Docker deployment, health checks, logging
- **Configurable**: Adjustable similarity threshold, model selection

## 🏗️ Architecture

```
app/
├── main.py                 # FastAPI application entry point
├── database.py             # Database connection management
├── core/
│   ├── config.py          # Configuration settings
│   ├── security.py        # Authentication utilities
│   └── dependencies.py    # FastAPI dependencies
├── models/
│   ├── db_models.py       # SQLAlchemy models
│   └── schemas.py         # Pydantic schemas
├── routers/
│   ├── patients.py        # Patient CRUD endpoints
│   ├── health.py          # Health check endpoints
│   └── auth.py            # Authentication endpoints
└── services/
    ├── face_recognition_service.py  # Facial embedding extraction
    └── patient_service.py           # Patient data management
```

## 🚀 Quick Start

### Prerequisites

- Docker & Docker Compose
- Git

### Installation

1. **Clone the repository**
```bash
git clone <repository-url>
cd reconnaissaceFaciale
```

2. **Configure environment**
```bash
cp .env.example .env
# Edit .env and set secure API_KEY and JWT_SECRET_KEY
```

3. **Start the services**
```bash
docker-compose up -d
```

4. **Verify installation**
```bash
curl http://localhost:8000/health
```

Expected response:
```json
{
  "status": "healthy",
  "version": "1.0.0",
  "database": "healthy",
  "face_recognition": "available",
  "timestamp": "2024-01-01T12:00:00.000Z"
}
```

### Access Points

- **API**: http://localhost:8000
- **Swagger Docs**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc
- **pgAdmin** (optional): http://localhost:5050

## 📚 API Documentation

### Authentication

All endpoints except `/health` require authentication. Use one of:

**Option 1: API Key**
```bash
curl -H "X-API-Key: your-api-key" http://localhost:8000/api/v1/patients
```

**Option 2: JWT Token**
```bash
# Get token
curl -X POST http://localhost:8000/auth/token \
  -H "Content-Type: application/json" \
  -d '{"api_key": "your-api-key"}'

# Use token
curl -H "Authorization: Bearer <token>" http://localhost:8000/api/v1/patients
```

### Endpoints

#### Register Patient
```bash
POST /api/v1/register/{patient_id}
```

Register a new patient's face.

**Request:**
```bash
curl -X POST "http://localhost:8000/api/v1/register/PATIENT001" \
  -H "X-API-Key: your-secure-api-key-change-in-production" \
  -F "image=@/path/to/patient_photo.jpg"
```

**Response:**
```json
{
  "success": true,
  "patient_id": "PATIENT001",
  "message": "Patient registered successfully",
  "embedding_dimension": 128
}
```

#### Identify Patient
```bash
POST /api/v1/identify
```

Identify a patient from their face photo (1:N comparison).

**Request:**
```bash
curl -X POST "http://localhost:8000/api/v1/identify" \
  -H "X-API-Key: your-secure-api-key-change-in-production" \
  -F "image=@/path/to/unknown_face.jpg"
```

**Response (Match Found):**
```json
{
  "found": true,
  "patient_id": "PATIENT001",
  "confidence": 0.8523,
  "distance": 0.1477,
  "message": "Patient identified with 85.2% confidence"
}
```

**Response (No Match):**
```json
{
  "found": false,
  "patient_id": null,
  "confidence": null,
  "distance": null,
  "message": "No matching patient found within similarity threshold"
}
```

#### Update Patient Face
```bash
PUT /api/v1/patient/{patient_id}
```

Update a patient's facial embedding with a new photo.

**Request:**
```bash
curl -X PUT "http://localhost:8000/api/v1/patient/PATIENT001" \
  -H "X-API-Key: your-secure-api-key-change-in-production" \
  -F "image=@/path/to/new_photo.jpg"
```

**Response:**
```json
{
  "success": true,
  "patient_id": "PATIENT001",
  "message": "Patient embedding updated successfully",
  "embedding_dimension": 128
}
```

#### Delete Patient
```bash
DELETE /api/v1/patient/{patient_id}
```

Remove a patient's facial data.

**Request:**
```bash
curl -X DELETE "http://localhost:8000/api/v1/patient/PATIENT001" \
  -H "X-API-Key: your-secure-api-key-change-in-production"
```

**Response:**
```json
{
  "success": true,
  "patient_id": "PATIENT001",
  "message": "Patient deleted successfully"
}
```

#### Get Patient Info
```bash
GET /api/v1/patient/{patient_id}
```

Get patient information (without embedding).

**Response:**
```json
{
  "id": 1,
  "patient_id": "PATIENT001",
  "created_at": "2024-01-01T12:00:00.000Z",
  "updated_at": "2024-01-01T12:00:00.000Z",
  "metadata": null
}
```

#### List Patients
```bash
GET /api/v1/patients?skip=0&limit=100
```

List all registered patients with pagination.

**Response:**
```json
{
  "total": 150,
  "skip": 0,
  "limit": 100,
  "patients": [
    {
      "id": 1,
      "patient_id": "PATIENT001",
      "created_at": "2024-01-01T12:00:00.000Z",
      "updated_at": "2024-01-01T12:00:00.000Z"
    }
  ]
}
```

#### Health Check
```bash
GET /health
```

Check system health (no authentication required).

**Response:**
```json
{
  "status": "healthy",
  "version": "1.0.0",
  "database": "healthy",
  "face_recognition": "available",
  "timestamp": "2024-01-01T12:00:00.000Z"
}
```

## ⚙️ Configuration

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `API_KEY` | (required) | API key for authentication |
| `JWT_SECRET_KEY` | (required) | Secret for JWT signing |
| `DATABASE_URL` | postgresql://... | Database connection URL |
| `SIMILARITY_THRESHOLD` | 0.6 | Face matching threshold (0.4-0.6 recommended) |
| `FACE_RECOGNITION_MODEL` | hog | Face detection model (hog/cnn) |
| `MAX_UPLOAD_SIZE_MB` | 10 | Maximum image upload size |

### Similarity Threshold

- **0.4**: Very strict - fewer false positives, may miss matches
- **0.5**: Strict - good balance for high-security environments
- **0.6**: Default - recommended for most use cases
- **0.7**: Lenient - more matches, higher false positive risk

### Face Recognition Model

- **hog**: Faster, CPU-based, good for production
- **cnn**: More accurate, requires GPU, slower

## 🧪 Testing

### Using Test Script

Create a test script:

```python
# test_api.py
import requests

BASE_URL = "http://localhost:8000"
API_KEY = "your-secure-api-key-change-in-production"
HEADERS = {"X-API-Key": API_KEY}

# Test health
response = requests.get(f"{BASE_URL}/health")
print("Health:", response.json())

# Register a patient
with open("test_face.jpg", "rb") as f:
    response = requests.post(
        f"{BASE_URL}/api/v1/register/TEST001",
        headers=HEADERS,
        files={"image": f}
    )
print("Register:", response.json())

# Identify
with open("test_face.jpg", "rb") as f:
    response = requests.post(
        f"{BASE_URL}/api/v1/identify",
        headers=HEADERS,
        files={"image": f}
    )
print("Identify:", response.json())
```

### Using cURL

```bash
# Health check
curl http://localhost:8000/health

# Register patient
curl -X POST "http://localhost:8000/api/v1/register/PATIENT001" \
  -H "X-API-Key: your-secure-api-key-change-in-production" \
  -F "image=@test_face.jpg"

# Identify patient
curl -X POST "http://localhost:8000/api/v1/identify" \
  -H "X-API-Key: your-secure-api-key-change-in-production" \
  -F "image=@test_face.jpg"

# Delete patient
curl -X DELETE "http://localhost:8000/api/v1/patient/PATIENT001" \
  -H "X-API-Key: your-secure-api-key-change-in-production"
```

### Using Postman

1. Import the OpenAPI spec from `http://localhost:8000/openapi.json`
2. Set `X-API-Key` header in collection settings
3. Test endpoints with sample images

## 🔒 Security

### Best Practices Implemented

- ✅ API Key & JWT authentication
- ✅ No image storage (embeddings only)
- ✅ File type validation (magic bytes check)
- ✅ Upload size limits
- ✅ SQL injection prevention (SQLAlchemy ORM)
- ✅ Rate limiting ready
- ✅ Audit logging
- ✅ Non-root Docker user

### Production Checklist

- [ ] Change `API_KEY` and `JWT_SECRET_KEY`
- [ ] Enable HTTPS (use reverse proxy like Nginx/Traefik)
- [ ] Restrict CORS origins
- [ ] Set up proper firewall rules
- [ ] Enable database SSL
- [ ] Set up log aggregation
- [ ] Configure backup strategy

## 📈 Performance

### Optimization Features

- **Vectorized NumPy**: Batch distance computation
- **Connection Pooling**: Efficient database connections
- **Async Endpoints**: Non-blocking I/O
- **Memory Cleanup**: Images discarded after processing

### Benchmarks (approximate)

| Metric | Value |
|--------|-------|
| Registration | ~200-500ms per face |
| Identification (100 patients) | ~50-100ms |
| Identification (1000 patients) | ~100-300ms |
| Identification (10000 patients) | ~500-1000ms |

### Scaling Recommendations

For large databases (>10,000 patients):
- Consider vector similarity search (pgvector, FAISS)
- Implement clustering/indexing
- Use GPU acceleration (CNN model)

## 🐛 Troubleshooting

### Common Issues

**No face detected**
- Ensure face is clearly visible
- Check image orientation
- Minimum face size: ~80x80 pixels

**Low confidence scores**
- Try better lighting
- Ensure frontal face view
- Check for obstructions (masks, glasses)

**Database connection errors**
```bash
# Check database status
docker-compose logs db

# Restart services
docker-compose restart
```

**Out of memory**
- Reduce `DATABASE_POOL_SIZE`
- Limit concurrent requests
- Check Docker memory limits

### Logs

```bash
# View API logs
docker-compose logs -f api

# View database logs
docker-compose logs -f db
```

## 📄 License

[Your License Here]

## 👥 Contributors

Medical Tech Team

---

**⚠️ Disclaimer**: This system is designed for medical emergency identification. Ensure compliance with local regulations regarding biometric data storage and patient privacy (HIPAA, GDPR, etc.).
