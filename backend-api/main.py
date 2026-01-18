"""
Backend API Service
Handles user authentication, session management, and coordinates with AI Agent service.
"""
import hashlib
import os
import logging
import uuid
import time
from datetime import datetime, timedelta, timezone
from typing import Dict, Optional, List
import json
from pathlib import Path
from fastapi import FastAPI, HTTPException, Depends, status, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import httpx
from pydantic import BaseModel, Field, EmailStr, field_validator, model_validator
from jose import jwt
from passlib.context import CryptContext
from contextlib import asynccontextmanager
import redis.asyncio as redis
from passlib.context import CryptContext
# Configure structured logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Constants from environment
JWT_SECRET = os.getenv("JWT_SECRET", "my-permits-secret-2026")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
JWT_EXPIRY_HOURS = int(os.getenv("JWT_EXPIRATION_HOURS", "24"))
AI_AGENT_URL = os.getenv("AI_AGENT_URL", "http://ai-agent-service:8001")
REQUEST_TIMEOUT = int(os.getenv("REQUEST_TIMEOUT", "30"))
MAX_OBJECTS_PER_SESSION = int(os.getenv("MAX_OBJECTS_PER_SESSION", "100"))
MAX_CHAT_HISTORY_SIZE = int(os.getenv("MAX_CHAT_HISTORY_SIZE", "100"))
DATABASE_PATH = os.getenv("DATABASE_PATH", "./data")
CHROMA_DB_PATH = os.getenv("CHROMA_DB_PATH", "./chroma_db")
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
REDIS_SESSION_TTL = int(os.getenv("REDIS_SESSION_TTL", "3600"))

# Redis client (will be initialized in lifespan)
redis_client: Optional[redis.Redis] = None

# Password hashing
pwd_context = CryptContext(
    schemes=["argon2"],
    deprecated="auto"
)


# In-memory storage (replace with database in production)
# These will be backed by simple JSON files in `backend-api/data/` for minimal persistence
users_db: Dict[str, Dict] = {}
sessions_db: Dict[str, Dict] = {}  # session_id -> {user_id, objects, created_at, updated_at, chat_history}

# Simple persistence configuration
DATA_DIR = Path(__file__).parent / "data"
USERS_FILE = DATA_DIR / "users.json"
SESSIONS_FILE = DATA_DIR / "sessions.json"


def _ensure_data_dir():
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def load_persistent_state():
    _ensure_data_dir()
    global users_db
    try:
        if USERS_FILE.exists():
            with open(USERS_FILE, "r") as f:
                users_db = json.load(f)
    except Exception as e:
        logger.warning(f"Failed to load users file: {e}")


def save_persistent_state():
    _ensure_data_dir()
    try:
        with open(USERS_FILE, "w") as f:
            json.dump(users_db, f)
    except Exception as e:
        logger.error(f"Failed to save users file: {e}")

# Security
security = HTTPBearer()

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager"""
    global redis_client
    logger.info("Backend API Service starting up")
    
    # Initialize Redis client
    try:
        redis_client = await redis.from_url(REDIS_URL, decode_responses=True)
        await redis_client.ping()
        logger.info("Redis connection established")
    except Exception as e:
        logger.warning(f"Failed to connect to Redis: {e}. Cache disabled.")
        redis_client = None
    
    # Load persisted state if present
    try:
        load_persistent_state()
        logger.info("Loaded persistent state")
    except Exception:
        logger.warning("No persistent state loaded or failed")
    yield
    # Save state on shutdown
    try:
        save_persistent_state()
        logger.info("Saved persistent state on shutdown")
    except Exception:
        logger.error("Failed to save persistent state on shutdown")
    
    # Close Redis connection
    if redis_client:
        try:
            await redis_client.close()
            logger.info("Redis connection closed")
        except Exception as e:
            logger.error(f"Error closing Redis connection: {e}")

app = FastAPI(
    title="Backend API",
    description="Backend API for user management, sessions, and AI Agent coordination",
    lifespan=lifespan
)


# Request-ID middleware: attach `request_id` to `request.state` for consistent tracing
@app.middleware("http")
async def add_request_id(request: Request, call_next):
    req_id = request.headers.get("X-Request-Id") or str(uuid.uuid4())
    request.state.request_id = req_id
    # Log the start of the request
    logger.info(f"Incoming request: {request.method} {request.url}", extra={"request_id": req_id})
    try:
        response = await call_next(request)
    except Exception as e:
        logger.error(f"Error during request processing: {e}", extra={"request_id": req_id}, exc_info=True)
        raise
    # Attach request id to response headers for caller tracing
    response.headers.setdefault("X-Request-Id", req_id)
    return response


# Structured exception handlers for clearer, consistent error responses
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    request_id = str(uuid.uuid4())
    logger.warning(f"HTTPException: {exc.detail}", extra={"request_id": request_id})
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "service": "backend-api",
            "request_id": request_id,
            "error": str(exc.detail)
        }
    )


@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    request_id = str(uuid.uuid4())
    logger.error(f"Unhandled exception: {exc}", extra={"request_id": request_id}, exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "service": "backend-api",
            "request_id": request_id,
            "error": "Internal server error"
        }
    )

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Cache utilities
async def cache_get(key: str) -> Optional[str]:
    """Get value from Redis cache"""
    if not redis_client:
        return None
    try:
        return await redis_client.get(key)
    except Exception as e:
        logger.warning(f"Cache get error for key {key}: {e}")
        return None

async def cache_set(key: str, value: str, ttl: int = REDIS_SESSION_TTL) -> bool:
    """Set value in Redis cache with TTL"""
    if not redis_client:
        return False
    try:
        await redis_client.setex(key, ttl, value)
        return True
    except Exception as e:
        logger.warning(f"Cache set error for key {key}: {e}")
        return False

async def cache_delete(key: str) -> bool:
    """Delete value from Redis cache"""
    if not redis_client:
        return False
    try:
        await redis_client.delete(key)
        return True
    except Exception as e:
        logger.warning(f"Cache delete error for key {key}: {e}")
        return False

async def cache_delete_pattern(pattern: str) -> int:
    """Delete all keys matching pattern"""
    if not redis_client:
        return 0
    try:
        keys = await redis_client.keys(pattern)
        if keys:
            return await redis_client.delete(*keys)
        return 0
    except Exception as e:
        logger.warning(f"Cache delete pattern error for {pattern}: {e}")
        return 0

# Request/Response models
class UserRegister(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=72)
    fullnames: str = Field(default="", max_length=255, description="User's full name")

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int

class DrawingObject(BaseModel):
    type: str
    layer: Optional[str] = None
    start: Optional[List[float]] = None
    end: Optional[List[float]] = None
    points: Optional[List[List[float]]] = None
    closed: Optional[bool] = None
    
    class Config:
        str_strip_whitespace = False
        json_schema_extra = {
            "example": {
                "type": "LINE",
                "layer": "Boundary",
                "start": [0.0, 0.0],
                "end": [10.0, 10.0]
            }
        }


class QueryRequest(BaseModel):
    question: str = Field(..., description="User's question")
    objects: Optional[List[DrawingObject]] = Field(None, description="Object list (None means don't update)")

class QueryResponse(BaseModel):
    answer: str
    retrieved_chunks: int
    request_id: str
    processing_time_ms: float

class SessionUpdate(BaseModel):
    objects: List[DrawingObject] = Field(..., description="Updated object list")
    
    @model_validator(mode='before')
    @classmethod
    def validate_objects_before_coercion(cls, data):
        if isinstance(data, dict) and 'objects' in data:
            objects = data['objects']
            if isinstance(objects, list):
                for i, obj in enumerate(objects):
                    if isinstance(obj, dict):
                        if 'closed' in obj and not isinstance(obj['closed'], bool):
                            raise ValueError(f"Object {i}: 'closed' must be boolean, got {type(obj['closed']).__name__}")
        return data

class ChatMessage(BaseModel):
    id: str
    timestamp: str
    question: str
    answer: str
    retrieved_chunks: int
    processing_time_ms: float
    request_id: str

class SessionResponse(BaseModel):
    session_id: str
    objects: List[Dict]
    chat_history: List[ChatMessage]
    created_at: str
    updated_at: str

# Helper functions
def validate_drawing_objects(objects: List[Dict]) -> tuple[bool, str]:
    """Validate objects against DrawingObject schema.
    
    Returns: (is_valid, error_message)
    """
    for i, obj in enumerate(objects):
        if isinstance(obj, DrawingObject):
            obj = obj.model_dump()
        elif not isinstance(obj, dict):
            return False, f"Object {i}: must be a dict, got {type(obj).__name__}"
        
        if "type" not in obj or not isinstance(obj.get("type"), str):
            return False, f"Object {i}: missing or invalid 'type' field (must be string)"
        
        if obj.get("layer") is not None and not isinstance(obj.get("layer"), str):
            return False, f"Object {i}: 'layer' must be string"
        
        if obj.get("start") is not None:
            start = obj.get("start")
            if not isinstance(start, list) or not all(isinstance(n, (int, float)) for n in start):
                return False, f"Object {i}: 'start' must be array of numbers"
        
        if obj.get("end") is not None:
            end = obj.get("end")
            if not isinstance(end, list) or not all(isinstance(n, (int, float)) for n in end):
                return False, f"Object {i}: 'end' must be array of numbers"
        
        if obj.get("points") is not None:
            points = obj.get("points")
            if not isinstance(points, list):
                return False, f"Object {i}: 'points' must be array"
            for j, p in enumerate(points):
                if not isinstance(p, list) or not all(isinstance(n, (int, float)) for n in p):
                    return False, f"Object {i}: point {j} must be array of numbers"
        
        if obj.get("closed") is not None and not isinstance(obj.get("closed"), bool):
            return False, f"Object {i}: 'closed' must be boolean"
    
    return True, ""

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(hours=JWT_EXPIRY_HOURS)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, JWT_SECRET, algorithm=JWT_ALGORITHM)
    return encoded_jwt

async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)) -> Dict:
    """Verify JWT token and return user info"""
    try:
        token = credentials.credentials
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        user_id: str = payload.get("sub")
        if user_id is None or user_id not in users_db:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication credentials"
            )
        return users_db[user_id]
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token expired"
        )
    except jwt.JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials"
        )

async def get_or_create_session(user_id: str) -> str:
    """Get existing session or create new one"""
    # Find existing session for user
    for session_id, session_data in sessions_db.items():
        if session_data["user_id"] == user_id:
            return session_id
    
    # Create new session
    session_id = str(uuid.uuid4())
    sessions_db[session_id] = {
        "user_id": user_id,
        "objects": [],
        "chat_history": [],
        "created_at": datetime.now(timezone.utc).isoformat(),
        "updated_at": datetime.now(timezone.utc).isoformat()
    }
    logger.info(f"Created new session {session_id} for user {user_id}")
    return session_id

async def call_ai_agent(question: str, objects: List[Dict], request_id: str) -> Dict:
    """Call AI Agent service with timeout and error handling"""
    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
            response = await client.post(
                f"{AI_AGENT_URL}/query",
                json={
                    "question": question,
                    "ephemeral_objects": objects,
                    "request_id": request_id
                }
            )
            response.raise_for_status()
            return response.json()
    except httpx.TimeoutException:
        logger.error(f"AI Agent service timeout", extra={"request_id": request_id})
        raise HTTPException(
            status_code=504,
            detail="AI Agent service timeout"
        )
    except httpx.HTTPStatusError as e:
        logger.error(f"AI Agent service error: {e}", extra={"request_id": request_id})
        raise HTTPException(
            status_code=e.response.status_code,
            detail=f"AI Agent service error: {e.response.text}"
        )
    except Exception as e:
        logger.error(f"Failed to call AI Agent: {e}", extra={"request_id": request_id})
        raise HTTPException(
            status_code=503,
            detail="AI Agent service unavailable"
        )

# Routes 


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    # Check AI Agent service health
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            agent_health = await client.get(f"{AI_AGENT_URL}/health")
            agent_status = agent_health.json() if agent_health.status_code == 200 else None
    except Exception as e:
        agent_status = None
        logger.warning(f"AI Agent health check failed: {e}")
    
    return {
        "status": "healthy",
        "service": "backend-api",
        "ai_agent_status": "available" if agent_status else "unavailable"
    }

@app.post("/register", response_model=TokenResponse)
async def register(user_data: UserRegister):
    """Register new user"""
    request_id = str(uuid.uuid4())
    logger.info(f"Registration attempt for {user_data.email}", extra={"request_id": request_id})
    
    if user_data.email in users_db:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )
    
    user_id = str(uuid.uuid4())
    users_db[user_data.email] = {
        "user_id": user_id,
        "fullnames": user_data.fullnames,
        "email": user_data.email,
        "hashed_password": get_password_hash(user_data.password)
    }
    
    # Persist user
    try:
        save_persistent_state()
    except Exception:
        logger.warning("Failed to save persistent state after user registration")

    access_token = create_access_token(data={"sub": user_data.email})
    
    logger.info(f"User registered: {user_data.email} ({user_data.fullnames})", extra={"request_id": request_id})
    
    return TokenResponse(
        access_token=access_token,
        expires_in=JWT_EXPIRY_HOURS * 3600
    )

@app.post("/login", response_model=TokenResponse)
async def login(user_data: UserLogin):
    """Login user"""
    request_id = str(uuid.uuid4())
    logger.info(f"Login attempt for {user_data.email}", extra={"request_id": request_id})
    
    # Find user by email
    user = None
    for uid, user_data_db in users_db.items():
        if user_data_db["email"] == user_data.email:
            user = user_data_db
            break

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )
    
    if not verify_password(user_data.password, user["hashed_password"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )
    
    access_token = create_access_token(data={"sub": user_data.email})
    
    logger.info(f"User logged in: {user_data.email}", extra={"request_id": request_id})
    # Clear any existing ephemeral sessions for this user to ensure a fresh session
    try:
        user_id = user["user_id"]
        sessions_to_remove = [sid for sid, s in sessions_db.items() if s.get("user_id") == user_id]
        for sid in sessions_to_remove:
            sessions_db.pop(sid, None)
        if sessions_to_remove:
            logger.info(f"Cleared {len(sessions_to_remove)} existing session(s) for user on login", extra={"request_id": request_id})
    except Exception:
        # Non-fatal if sessions can't be cleared
        pass

    return TokenResponse(
        access_token=access_token,
        expires_in=JWT_EXPIRY_HOURS * 3600
    )

@app.post("/query", response_model=QueryResponse)
async def query(request: QueryRequest, current_user: Dict = Depends(get_current_user)):
    """Submit query to AI Agent service"""
    request_id = str(uuid.uuid4())
    user_id = current_user["user_id"]
    start_time = time.time()
    
    logger.info(
        f"Query received from user {user_id}",
        extra={"request_id": request_id, "question_length": len(request.question)}
    )
    
    if request.objects is not None:
        if len(request.objects) > MAX_OBJECTS_PER_SESSION:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"Too many objects: {len(request.objects)} > {MAX_OBJECTS_PER_SESSION}"
            )
        
        is_valid, error_msg = validate_drawing_objects(request.objects)
        if not is_valid:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Invalid object schema: {error_msg}"
            )
    
    # Get or create session
    session_id = await get_or_create_session(user_id)
    session = sessions_db[session_id]
    
    # Update objects if provided
    if request.objects is not None:
        
        try:
            session_objs = [obj.model_dump() for obj in request.objects]
        except Exception:
            # Fallback if objects are raw dicts
            session_objs = request.objects
        session["objects"] = session_objs
        session["updated_at"] = datetime.now(timezone.utc).isoformat()
    
    # Call AI Agent service
    session_objects = session["objects"]
    logger.info(
        f"Calling AI Agent with {len(session_objects)} session objects",
        extra={"request_id": request_id, "session_objects_count": len(session_objects)}
    )
    try:
        agent_response = await call_ai_agent(
            request.question,
            session_objects,
            request_id
        )
        
        processing_time = (time.time() - start_time) * 1000
        
        logger.info(
            f"Query completed",
            extra={
                "request_id": request_id,
                "processing_time_ms": processing_time
            }
        )
        
        # Store chat history
        chat_message = ChatMessage(
            id=str(uuid.uuid4()),
            timestamp=datetime.now(timezone.utc).isoformat(),
            question=request.question,
            answer=agent_response["answer"],
            retrieved_chunks=agent_response["retrieved_chunks"],
            processing_time_ms=agent_response.get("processing_time_ms", processing_time),
            request_id=agent_response.get("request_id", request_id)
        )

        # Ensure chat_history exists (for backward compatibility)
        if "chat_history" not in session:
            session["chat_history"] = []

        session["chat_history"].append(chat_message.model_dump())
        session["updated_at"] = datetime.now(timezone.utc).isoformat()
        
        # Invalidate session cache
        await cache_delete(f"session:{session_id}")

        logger.info(
            f"Chat history updated with new message",
            extra={
                "request_id": request_id,
                "session_id": session_id,
                "chat_history_length": len(session["chat_history"])
            }
        )

        return QueryResponse(
            answer=agent_response["answer"],
            retrieved_chunks=agent_response["retrieved_chunks"],
            request_id=agent_response.get("request_id", request_id),
            processing_time_ms=agent_response.get("processing_time_ms", processing_time)
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Query failed: {e}", extra={"request_id": request_id}, exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Internal error: {str(e)}"
        )

@app.get("/session", response_model=SessionResponse)
async def get_session(current_user: Dict = Depends(get_current_user)):
    """Get current session"""
    user_id = current_user["user_id"]
    session_id = await get_or_create_session(user_id)
    cache_key = f"session:{session_id}"
    
    # Try to get from cache
    cached = await cache_get(cache_key)
    if cached:
        return SessionResponse.model_validate_json(cached)
    
    session = sessions_db[session_id]
    response = SessionResponse(
        session_id=session_id,
        objects=session["objects"],
        chat_history=session.get("chat_history", []),
        created_at=session["created_at"],
        updated_at=session["updated_at"]
    )
    
    # Store in cache
    await cache_set(cache_key, response.model_dump_json())
    
    return response

@app.put("/session", response_model=SessionResponse)
async def update_session(
    update: SessionUpdate,
    current_user: Dict = Depends(get_current_user)
):
    """Update session objects"""
    request_id = str(uuid.uuid4())
    
    if len(update.objects) > MAX_OBJECTS_PER_SESSION:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Too many objects: {len(update.objects)} > {MAX_OBJECTS_PER_SESSION}"
        )
    
    is_valid, error_msg = validate_drawing_objects(update.objects)
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid object schema: {error_msg}"
        )
    
    user_id = current_user["user_id"]
    session_id = await get_or_create_session(user_id)
    session = sessions_db[session_id]
    
    session["objects"] = update.objects
    session["updated_at"] = datetime.now(timezone.utc).isoformat()
    
    logger.info(
        f"Session updated",
        extra={"request_id": request_id, "objects_count": len(update.objects)}
    )
    # Convert to plain dicts for storage
    try:
        session["objects"] = [obj.model_dump() for obj in update.objects]
    except Exception:
        session["objects"] = update.objects

    # Per-spec: do not persist ephemeral session objects to disk
    
    # Invalidate cache
    await cache_delete(f"session:{session_id}")

    return SessionResponse(
        session_id=session_id,
        objects=session["objects"],
        chat_history=session.get("chat_history", []),
        created_at=session["created_at"],
        updated_at=session["updated_at"]
    )

@app.delete("/session/chat-history", response_model=SessionResponse)
async def clear_chat_history(current_user: Dict = Depends(get_current_user)):
    """Clear chat history for current session"""
    request_id = str(uuid.uuid4())
    user_id = current_user["user_id"]
    session_id = await get_or_create_session(user_id)
    session = sessions_db[session_id]

    session["chat_history"] = []
    session["updated_at"] = datetime.now(timezone.utc).isoformat()

    logger.info(
        f"Chat history cleared",
        extra={"request_id": request_id, "session_id": session_id}
    )

    # Per-spec: do not persist ephemeral session chat history to disk
    
    # Invalidate cache
    await cache_delete(f"session:{session_id}")

    return SessionResponse(
        session_id=session_id,
        objects=session["objects"],
        chat_history=session["chat_history"],
        created_at=session["created_at"],
        updated_at=session["updated_at"]
    )

@app.get("/session-noauth", response_model=SessionResponse)
async def get_session_noauth(current_user: Dict = Depends(get_current_user)):
    """Get current session (with auth header)"""
    user_id = current_user["user_id"]
    session_id = await get_or_create_session(user_id)
    cache_key = f"session:{session_id}"
    
    # Try to get from cache
    cached = await cache_get(cache_key)
    if cached:
        return SessionResponse.model_validate_json(cached)
    
    session = sessions_db[session_id]
    response = SessionResponse(
        session_id=session_id,
        objects=session["objects"],
        chat_history=session.get("chat_history", []),
        created_at=session["created_at"],
        updated_at=session["updated_at"]
    )
    
    # Store in cache
    await cache_set(cache_key, response.model_dump_json())
    
    return response


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
