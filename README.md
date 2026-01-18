# Hybrid RAG Conversational Q&A System

## Executive Summary

A hybrid **Retrieval-Augmented Generation (RAG)** system that answers questions from the provided document by combining:
- **Persistent Knowledge**: PDF documents (e.g., regulations) embedded in ChromaDB vector database
- **Ephemeral Data**: Session-specific JSON objects (drawing data) provided in real-time

---

### Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│ Frontend (React) - Port 3000                                    │
│ ├─ Client-side caching (localStorage with TTL)                  │
│ ├─ User Authentication (JWT)                                    │
│ ├─ Question Submission & Answer Display                         │
│ └─ Session Object Editor & Chat History                         │
└────────────────────────────────────────────────────────────────┘
                              ↓ HTTP/REST
┌─────────────────────────────────────────────────────────────────┐
│ Backend API (FastAPI) - Port 8000                               │
│ ├─ User Management (Registration, Login, JWT Validation)        │
│ ├─ Session Management (Per-user ephemeral objects)              │
│ ├─ Request Routing (Coordinates frontend → AI agent)            │
│ └─ Chat History                                                 │
└─────────────────────────────────────────────────────────────────┘
                              ↓ HTTP/REST
┌─────────────────────────────────────────────────────────────────┐
│ AI Agent Service (FastAPI + LangChain) - Port 8001             │
│ ├─ Redis Cache (24h TTL for query results)                     │
│ ├─ Vector Database (ChromaDB)                                  │
│ ├─ Hybrid RAG Pipeline                                         │
│ ├─ LLM Output Guardrails (validation & safety)                 │                             │
└────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│ Redis Cache (Port 6379)                                        │
│ └─ Query result caching with 24-hour TTL                       │
└────────────────────────────────────────────────────────────────┘
```

### Service Responsibilities

| Service | Technology | Purpose |
|---------|-----------|---------|
| **Frontend** | React 18 + | Optimized UI with code splitting & client-side caching |
| **Backend API** | FastAPI | User management, session coordination |
| **AI Agent** | FastAPI + LangChain + Redis | RAG pipeline with query caching & output validation |
| **Vector DB** | ChromaDB | Persistent embeddings from PDF documents |
| **Cache** | Redis | Query result caching (24h TTL) |

---

## Technical Stack

### Dependencies
- **Frontend**: React 18, Axios, css 3
- **Backend**: FastAPI, Pydantic, python-jose, passlib, httpx
- **AI Agent**: LangChain, OpenAI, ChromaDB, PyPDF, Redis
- **Infrastructure**: Docker, Docker Compose, Redis

### Environment Requirements
- **OpenAI API Key**: Required for LLM and embeddings
- **Python 3.11+**: For backend services
- **Node.js 18+**: For frontend
- **Docker & Docker Compose**: For containerized deployment

---

## Getting Started

### Prerequisites
Ensure you have the following installed:
- Docker (version 20.10+)
- Docker Compose (version 1.29+)
- ( optional) Python 3.11+, Node.js 18+ --> local development

### 1. Environment Configuration

This system uses **decentralized environment configuration** where each service manages its own `.env` file.

#### Frontend Environment (`frontend/.env`)

Create `frontend/.env` with Docker service URLs:

```bash
REACT_APP_API_URL=http://localhost:8000
REACT_APP_MAX_OBJECTS_PER_SESSION=100
```

For **local development** (running services on localhost), create `frontend/.env`:

```bash
REACT_APP_API_URL=http://localhost:8000
```


#### Backend Environment (`backend-api/.env`)

Create `backend-api/.env`:

```bash
# REQUIRED: OpenAI API Key for LLM and embeddings
OPENAI_API_KEY=sk-your-actual-api-key-here

# JWT secret for token signing (change this in production)
JWT_SECRET=your-jwt-secret-key

#ChromaDB location
CHROMA_DB_PATH=./chroma_db

# AI Agent Service URL
AI_AGENT_URL=http://ai-agent-service:8001

# you can adjust limits as needed
MAX_OBJECTS_PER_SESSION=100
JWT_EXPIRATION_HOURS=24
REQUEST_TIMEOUT=30
MAX_OBJECTS_PER_SESSION=100
MAX_CHAT_HISTORY_SIZE=100

```

#### AI Agent Environment (`ai-agent-service/.env`)

Create `ai-agent-service/.env`:

```bash
# REQUIRED: OpenAI API Key (same as backend)
OPENAI_API_KEY=sk-your-actual-api-key-here

# ChromaDB persistence path
CHROMA_DB_PATH=./chroma_db

# Redis cache URL (set automatically in Docker)
REDIS_URL=redis://redis:6379/0

# LLM output guardrails: 'warn' (logs issues) or 'block' (rejects response)
GUARDRAIL_LEVEL=warn
```

#### Environment Configuration Summary

| Variable | Service(s) | Purpose | Example |
|----------|-----------|---------|---------|
| `REACT_APP_API_URL` | Frontend | Backend API endpoint | `http://localhost:8000` |
| `OPENAI_API_KEY` | Backend, AI Agent | LLM and embeddings | `sk-...` (secret) |
| `JWT_SECRET` | Backend | JWT token signing | Any strong random string |
| `AI_AGENT_URL` | Backend | AI agent endpoint | `http://ai-agent-service:8001` |
| `REDIS_URL` | AI Agent | Redis cache connection | `redis://redis:6379/0` |
| `GUARDRAIL_LEVEL` | AI Agent | LLM output validation mode | `warn` or `block` |
| `MAX_OBJECTS_PER_SESSION` | Frontend, Backend | Max drawing objects | `100` |


### 2. Building and Starting Services

**Using Docker Compose**:

```bash
# Build all services
docker-compose build

# Start services in background
docker-compose up -d

# View logs
docker-compose logs -f

# Stop services
docker-compose down
```

**Verify Services Are Running**:

```bash
# Check all containers
docker-compose ps

# Expected output in terminal:
# NAME              STATUS        PORTS
# redis-cache       Up 2 minutes  0.0.0.0:6379->6379/tcp
# backend-api       Up 2 minutes  0.0.0.0:8000->8000/tcp
# ai-agent-service  Up 2 minutes  0.0.0.0:8001->8001/tcp
# frontend          Up 2 minutes  0.0.0.0:3000->3000/tcp
```

### 2.5 Redis Cache Verification

**Redis is automatically started** when you run `docker-compose up`. The Redis container (`redis-cache`) starts before the AI Agent service, which depends on it.

#### Verify Redis is Running

```bash
# Check Redis container status
docker-compose ps redis

# Expected output:
# NAME          STATUS        PORTS
# redis-cache   Up N minutes  0.0.0.0:6379->6379/tcp

# View Redis logs
docker-compose logs redis
```

#### Check Redis Health & Status

**Via AI Agent Health Endpoint** (recommended):

```bash
curl http://localhost:8001/health
```

Response includes Redis cache status:
```json
{
  "status": "healthy",
  "service": "ai-agent",
  "vector_db_chunks": 245,
  "max_chunks": 1000,
  "cache": {
    "status": "healthy",
    "connected_clients": 1,
    "used_memory": "2.5M"
  }
}
```

If Redis is unavailable, the response includes:
```json
{
  "status": "healthy",
  "service": "ai-agent",
  "vector_db_chunks": 245,
  "max_chunks": 1000,
  "cache": {
    "status": "unavailable",
    "reason": "Redis not connected"
  }
}
```

Note: if Redis is unavailable, queries will still work but won't benefit from caching.

### 3. Populate Vector Database

The system requires PDF documents to be ingested into ChromaDB. The "Permitted Development Rights" PDF is pre-configured, the RAG needs it.

```bash
docker-compose exec ai-agent-service python ingestion.py /app/data/document.pdf
```
or run in terminal
```bash
./ingest.sh
```


### 4. Access the System

| Service | URL | Purpose |
|---------|-----|---------|
| Frontend | http://localhost:3000 | Web UI for users |
| Backend Health | http://localhost:8000/health | API & session status |
| AI Agent Health | http://localhost:8001/health | RAG service + Redis cache status |
| API Docs | http://localhost:8001/docs | FastAPI Swagger UI |
| Redis CLI | `docker-compose exec redis redis-cli` | Direct cache access  |

---

## Usage Workflow

### User Journey

1. **Register/Login** (Frontend)
   - Navigate to http://localhost:3000
   - Create account or login with existing credentials
   - JWT token stored in browser localStorage

2. **Provide Drawing Objects** (Ephemeral Data)
   - Paste or load JSON array in "Session Objects" textarea
   - Example:
     ```json
     [
       {"type": "LINE", "layer": "Highway", "start": [0, 0], "end": [100, 100]},
       {"type": "POLYLINE", "layer": "Walls", "points": [[0,0], [10,10]], "closed": true}
     ]
     ```
   - Click "Update Objects" to save to session

3. **Submit Question**
   - Type question in input field
   - System retrieves relevant PDF chunks
   - LLM combines PDF knowledge + your objects
   - Answer displayed with metadata

4. **View Results**
   - Answer shown with:
     - Processed time
     - Option to expand truncated responses
   - Chat history count on sidebar

### Example Queries

```
# Persistent Knowledge Only
"What are the rules for single-storey extensions?"

# Ephemeral Only  
"How many POLYLINE objects are in my drawing?"

# Hybrid (Both Sources)
"Does this wall placement comply with permitted development rules?"
"What's the plot boundary and highway proximity in my drawing?"
"summarize what this permit development right document says"
```

---

## Frontend Architecture & Optimization

The frontend is optimized for performance through component-based architecture and caching:

### Components
- **`AuthSection.js`**: Login/registration
- **`QuerySection.js`**: Question input and answer display
- **`ObjectsEditor.js`**: JSON object editor for session data
- **`ChatHistory.js`**: Expandable chat history with clear functionality
- **`cacheUtils.js`**: Client-side caching utilities
---

## API Reference

### Backend API

#### Authentication Endpoints - you can run with postman or curl

**Register User**
```http
POST /register
Content-Type: application/json

{
  "fullnames": "John Doe",
  "email": "user@example.com",
  "password": "securepass123"
}

Response: {"access_token": "eyJ...", "expires_in": 86400}
```

**Login**
```http
POST /login
Content-Type: application/json

{
  "email": "user@example.com",
  "password": "securepass123"
}

Response: {"access_token": "eyJ...", "expires_in": 86400}
```

#### Session Endpoints for AI service

**Query with Objects**
```http
POST /query
Authorization: Bearer {token}
Content-Type: application/json

{
  "question": "Does this wall comply with regulations?",
  "objects": [{"type": "LINE", "layer": "Walls", "start": [0,0], "end": [10,10]}]
}

Response: {
  "answer": "Based on the retrieved regulations and your drawing...",
  "retrieved_chunks": 3,
  "processing_time_ms": 2150
}
```


### AI Agent Service

#### Health Check
```http
GET /health

Response (with Redis enabled): {
  "status": "healthy",
  "service": "ai-agent",
  "vector_db_chunks": 245,
  "max_chunks": 1000,
  "cache": {
    "status": "healthy",
    "connected_clients": 1,
    "used_memory": "2.5M"
  }
}
```

**Note**: The `cache` field indicates Redis connection status. See [Redis Cache Verification](#25-redis-cache-verification) for troubleshooting if it shows `"status": "unavailable"`.

---

### Local Development (Without Docker)

#### Backend API

```bash
cd backend-api

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Set environment variables
export OPENAI_API_KEY=sk-your-key
export JWT_SECRET=your-secret

# Run server (with auto-reload)
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

#### AI Agent Service

```bash
cd ai-agent-service

# Create virtual environment
python -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Set environment variables
export OPENAI_API_KEY=sk-xxxxxxxxxxxxxxxxx
export REDIS_URL=redis://localhost:6379/0  # Optional: for local Redis
export GUARDRAIL_LEVEL=warn  # Optional: LLM output validation (warn/block)

# Option 1: Run Redis using Docker (recommended)
docker run -d -p 6379:6379 --name local-redis redis:7-alpine

# Option 2: Run Redis locally (if Redis is installed)
# Requires `brew install redis` on macOS or equivalent on your OS
redis-server  # in another terminal

# Run server
python main.py
```

**Note**: Redis cache is optional for local development. If Redis is unavailable, caching is automatically disabled with a warning and queries will still work. After testing, you can stop local Redis

#### Frontend

```bash
cd frontend

# Install dependencies
npm install

# Start development server (with hot-reload)
npm start
# Opens at http://localhost:3000
```

---

## Test cases

### Run Backend Tests

```bash
# Backend API tests
cd backend-api
pytest -v

# Test coverage
pytest --cov=. --cov-report=html
```

**Test Suites**:
- `test_auth.py` - Authentication flow
- `test_session.py` - Session management
- `test_schema_validation.py` - Input validation
- `test_chat_history_persistence.py` - Chat history tracking
- `test_ephemeral_sessions.py` - Ephemeral object handling
- `test_integration_e2e.py` - End-to-end workflow
- `test_negative_ai_failures.py` - Error handling

### Run AI Agent Tests

```bash
cd ai-agent-service
pytest -v
```

**Test Suites**:
- `test_rag.py` - RAG pipeline
- `test_agentic.py` - Agentic reasoning
- `test_verification.py` - Object verification
- `test_pdf_preprocess.py` - PDF extraction
- `test_ephemeral_not_persisted.py` - Ephemeral isolation

### Frontend Tests

```bash
cd frontend
npm test
```

### Validate Hybrid RAG System simulation

```bash
cd backend-api
python validate_hybrid_rag.py
```

It covers:
1. Registers a test user
2. Loads drawing objects into session
3. Executes 5 test queries (persistent, ephemeral, hybrid)
4. Validates retrieval and reasoning
5. Reports success rate

---

## Code Structure

### Frontend (`frontend/src/`)
```
App.js                - Main component (orchestrates all sections)
AuthSection.js        - Login/registration
QuerySection.js       - Question input & answer display
ObjectsEditor.js      - JSON object editor
ChatHistory.js        - Chat history with expandable messages
cacheUtils.js         - Client-side localStorage caching with TTL
App.test.js           - Test suite
index.css             - Responsive styling
drawing.json          - Sample drawing objects
index.js              - React entry point
```

### Backend API (`backend-api/`)
```
main.py         - FastAPI app (auth, sessions, coordination)
tests/          - Test cases
requirements.txt - Python dependencies
Dockerfile      - Container definition
```

### AI Agent (`ai-agent-service/`)
```
main.py           - FastAPI RAG service (query endpoint, cache integration, guardrails)
cache.py          - Redis query result caching (24h TTL)
guardrails.py     - LLM output validation (length, completeness, format, safety)
ingestion.py      - PDF ingestion pipeline
pdf_preprocess.py - Advanced PDF extraction
agentic.py        - Agentic reasoning
verification.py   - Object verification
tests/            - Test cases
requirements.txt  - Python dependencies
Dockerfile        - Container definition
```

### Database & Cache
```
chroma_db/      - ChromaDB storage
redis-data/     - Redis cache storage
data/           - PDF documents to ingest
```
---

## Support & Troubleshooting



### Common Issues

**Issue: Redis connection timeout**
```bash
# Solution: Ensure Redis container is running
docker-compose restart redis
docker-compose logs redis
```

**Issue: PDF not ingested**
```bash
# Solution: Ingest the PDF manually
docker-compose exec ai-agent-service python ingestion.py /app/data/document.pdf
```

**Issue: Services won't start**
```bash
# Solution: Clear volumes and rebuild
docker-compose down -v
docker-compose build --no-cache
docker-compose up -d
```

### Getting Help

For issues or clarifications:
1. Check logs: `docker-compose logs [service]`
2. Review test cases for usage examples
3. Consult API documentation: http://localhost:8001/docs
4. Check [Redis Cache Verification](#25-redis-cache-verification) for caching issues
