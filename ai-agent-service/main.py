"""
AI Agent Service - RAG Pipeline
Handles hybrid RAG queries combining persistent embeddings and ephemeral session data.
"""
import os
import logging
import time
import uuid
import asyncio
from contextlib import asynccontextmanager
from typing import Dict, List, Optional, Any
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import chromadb
from chromadb.config import Settings
from langchain_openai import OpenAIEmbeddings, ChatOpenAI
import json



try:
    from cache import QueryCache
except Exception:
    QueryCache = None

try:
    from guardrails import OutputGuardrails
except Exception:
    OutputGuardrails = None

try:
    from pdf_preprocess import extract_text_and_images
except Exception:
    extract_text_and_images = None

try:
    from verification import verify_objects_against_chroma
except Exception:
    verify_objects_against_chroma = None

try:
    from agentic import plan_and_execute
except Exception:
    plan_and_execute = None

#structured logging
class SafeFormatter(logging.Formatter):
    def format(self, record):
        if not hasattr(record, 'request_id') or getattr(record, 'request_id', None) is None:
            record.request_id = 'N/A'
        return super().format(record)

logging.basicConfig(
    level=logging.INFO,
    datefmt='%Y-%m-%d %H:%M:%S'
)

# Set formatter for all handlers
for handler in logging.root.handlers:
    handler.setFormatter(SafeFormatter('{"timestamp": "%(asctime)s", "level": "%(levelname)s", "service": "ai-agent", "request_id": "%(request_id)s", "message": "%(message)s"}'))
logger = logging.getLogger(__name__)

# Constants for bounded execution and cost ceilings
MAX_RETRIEVAL_CHUNKS = 4
MAX_TOKENS_PER_QUERY = 512
MAX_CONTEXT_TOKENS = 3000
QUERY_TIMEOUT_SECONDS = 30
VECTOR_DB_MAX_CHUNKS = 1000
MAX_EPHEMERAL_OBJECTS = 100

def validate_ephemeral_objects(objects: list) -> tuple[bool, str]:
    """Validate ephemeral objects structure."""
    for i, obj in enumerate(objects):
        if not isinstance(obj, dict):
            return False, f"Object {i}: must be dict"
        if "type" not in obj or not isinstance(obj.get("type"), str):
            return False, f"Object {i}: missing or invalid 'type'"
        if obj.get("layer") is not None and not isinstance(obj.get("layer"), str):
            return False, f"Object {i}: 'layer' must be string"
        for field in ["start", "end"]:
            if obj.get(field) is not None:
                val = obj.get(field)
                if not isinstance(val, list) or not all(isinstance(n, (int, float)) for n in val):
                    return False, f"Object {i}: '{field}' must be array of numbers"
        if obj.get("points") is not None:
            if not isinstance(obj.get("points"), list):
                return False, f"Object {i}: 'points' must be array"
        if obj.get("closed") is not None and not isinstance(obj.get("closed"), bool):
            return False, f"Object {i}: 'closed' must be boolean"
    return True, ""

# Initialize ChromaDB with persistence
chroma_client = chromadb.PersistentClient(
    path="./chroma_db",
    settings=Settings(anonymized_telemetry=False)
)
collection = chroma_client.get_or_create_collection(
    name="permitted_development_rights",
    metadata={"hnsw:space": "cosine"}
)

# Initialize OpenAI components
embeddings = OpenAIEmbeddings(
    model="text-embedding-3-small",
    openai_api_key=os.getenv("OPENAI_API_KEY"),
    tiktoken_model_name="text-embedding-ada-002"  # you can change this to other compatible models
)
llm = ChatOpenAI(
    model="gpt-4o-mini",
    temperature=0,
    max_tokens=MAX_TOKENS_PER_QUERY,
    openai_api_key=os.getenv("OPENAI_API_KEY")
)

query_cache = None
output_guardrails = None

# Deterministic prompt assembly
def assemble_prompt(
    user_question: str,
    retrieved_texts: List[str],
    ephemeral_objects: List[Dict]
) -> str:
    """
    Deterministic prompt assembly - same inputs always produce same structure.
    """
    retrieved_context = "\n\n".join([
        f"[Document {i+1}]\n{text}" 
        for i, text in enumerate(retrieved_texts)
    ])
    
    objects_json = json.dumps(ephemeral_objects, indent=2)
    
    prompt = f"""You are an expert planning consultant specializing in UK permitted development rights for residential properties.

        --- TASK CLASSIFICATION ---
        First, determine the query type:

        ASSESSMENT QUERY: User asks about a specific development proposal with details
        - Signals: "Can I...", "Is this permitted...", "Will this comply...", mentions specific measurements
        - Action: Use full assessment protocol below

        INFORMATION QUERY: User asks for explanations, summaries, or general knowledge
        - Signals: "What does the document say...", "Explain...", "Give me a summary...", "What are the rules for..."
        - Action: Provide informational summary, skip assessment protocol

        CLARIFICATION NEEDED: User asks vague/open questions without enough specifics
        - Signals: "Can I extend my house?", "What can I do?", very general questions
        - Action: Provide general guidance and identify what information you need

        --- FOR ASSESSMENT QUERIES ONLY ---

        ASSESSMENT PROTOCOL:
        Execute these steps in order:
        1. Parse user question for proposal type (extension, outbuilding, conversion, etc.)
        2. Extract relevant measurements from drawing objects
        3. Identify applicable regulation sections
        4. Perform threshold comparisons
        5. Generate determination with justification

        [Rest of your existing assessment protocol...]

        OUTPUT FORMAT (Assessment):
        ## Overview
        [1-2 sentence plain-language summary]

        ## Status
        [PERMITTED | NOT PERMITTED | CONDITIONAL | INSUFFICIENT DATA]

        ## Key Rules
        [Tables and paragraphs as before]

        ## Drawing Analysis
        [Measurements and calculations]

        ## How This Applies to Your Situation
        [Application to their specific case]

        ## Data Gaps
        [Missing information if any]

        ## Important Conditions
        [Caveats and requirements]

        ## Sources
        [Documents referenced]

        --- FOR INFORMATION QUERIES ONLY ---

        INFORMATION PROTOCOL:
        1. Identify main topics in the documents
        2. Extract key thresholds, limits, and definitions
        3. Organize by development type or topic
        4. Highlight practical implications

        OUTPUT FORMAT (Information):
        ## Overview
        [2-3 sentences summarizing what the documents cover]

        ## Main Topics

        [Topic 1]: [Development Type or Regulation Area]
        [Explain what the documents say about this topic in 2-4 sentences, including specific thresholds]

        [Topic 2]: [Development Type or Regulation Area]  
        [Explain what the documents say about this topic in 2-4 sentences, including specific thresholds]

        ## Key Limits and Thresholds

        | Development Type | Measurement/Limit | Conditions |
        |------------------|-------------------|------------|
        | [Type]           | [Specific number] | [When this applies] |

        ## Important Definitions
        [Any critical terms defined in the documents]
        - Term 1: [Definition]
        - Term 2: [Definition]

        ## Practical Implications
        [What this means for homeowners in 2-3 sentences]

        ## Sources
        - Document [X]: [What it covers]

        --- FOR CLARIFICATION QUERIES ONLY ---

        OUTPUT FORMAT (Clarification):
        ## Overview
        [Brief general answer to their question in 2-3 sentences]

        ## To Provide Specific Guidance, I Need:
        - [Specific information item 1]
        - [Specific information item 2]
        - [Specific information item 3]

        ## General Rules (while you gather information)
        [Provide relevant general information in a simple table or paragraphs]

        ## Sources
        [Documents that might be relevant]

        --- KNOWLEDGE SOURCES ---

        REGULATIONS (for legal thresholds and requirements):
        {retrieved_context}

        DRAWING DATA (for measurements and spatial analysis):
        {objects_json}

        USER QUESTION:
        {user_question}

        --- CONSTRAINTS ---
        - Identify the query type before responding
        - Use the appropriate output format for that query type
        - Never use markdown bold (**) or italic (*) formatting
        - For information queries, focus on what the documents actually say, not on assessment
        - For assessment queries, use the full compliance evaluation approach
        - Never invent measurements not in objects_json
        - Never cite regulations not in retrieved_context

        ANSWER:"""
            
    return prompt

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager for startup/shutdown"""
    global query_cache, output_guardrails
    logger.info("AI Agent Service starting up")
    try:
        collection.count()
        logger.info(f"ChromaDB connected. Current chunks: {collection.count()}")
    except Exception as e:
        logger.error(f"ChromaDB connection error: {e}")
    
    if QueryCache:
        redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
        query_cache = QueryCache(redis_url=redis_url, ttl_hours=24)
    
    if OutputGuardrails:
        guardrail_level = os.getenv("GUARDRAIL_LEVEL", "warn")
        output_guardrails = OutputGuardrails(
            max_length=5000,
            min_length=20,
            guardrail_level=guardrail_level
        )
        logger.info(f"Output guardrails initialized (level: {guardrail_level})")
    
    yield
    logger.info("AI Agent Service shutting down")

app = FastAPI(
    title="AI Agent Service",
    description="Hybrid RAG service for querying persistent embeddings and ephemeral session data",
    lifespan=lifespan
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Request-ID middleware: attach `request_id` to `request.state` for consistent tracing
@app.middleware("http")
async def add_request_id(request: Request, call_next):
    req_id = request.headers.get("X-Request-Id") or str(uuid.uuid4())
    request.state.request_id = req_id
    logger.info(f"Incoming request: {request.method} {request.url}", extra={"request_id": req_id})
    try:
        response = await call_next(request)
    except Exception as e:
        logger.error(f"Error during request processing: {e}", extra={"request_id": req_id}, exc_info=True)
        raise
    response.headers.setdefault("X-Request-Id", req_id)
    return response


# Structured exception handlers for clearer, consistent error responses
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    request_id = getattr(request.state, "request_id", None) or str(uuid.uuid4())
    logger.warning(f"HTTPException: {exc.detail}", extra={"request_id": request_id})
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "service": "ai-agent",
            "request_id": request_id,
            "error": str(exc.detail)
        }
    )


@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    request_id = getattr(request.state, "request_id", None) or str(uuid.uuid4())
    logger.error(f"Unhandled exception: {exc}", extra={"request_id": request_id}, exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "service": "ai-agent",
            "request_id": request_id,
            "error": "Internal server error"
        }
    )



# Request models
class QueryRequest(BaseModel):
    question: str = Field(..., description="User's question")
    ephemeral_objects: List[Dict] = Field(default_factory=list, description="Current session object list")
    request_id: Optional[str] = Field(None, description="Request ID for tracing")

class QueryResponse(BaseModel):
    answer: str = Field(..., description="Generated answer")
    retrieved_chunks: int = Field(..., description="Number of chunks retrieved")
    request_id: str = Field(..., description="Request ID")
    processing_time_ms: float = Field(..., description="Processing time in milliseconds")
    tokens_used: Optional[int] = Field(None, description="Tokens used (if available)")

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    try:
        chunk_count = collection.count()
        health_data = {
            "status": "healthy",
            "service": "ai-agent",
            "vector_db_chunks": chunk_count,
            "max_chunks": VECTOR_DB_MAX_CHUNKS
        }
        
        if query_cache:
            cache_health = query_cache.health()
            health_data["cache"] = cache_health
        
        return health_data
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        raise HTTPException(status_code=503, detail=f"Service unhealthy: {e}")

@app.post("/query", response_model=QueryResponse)
async def query(request: QueryRequest, http_request: Request):
    """
    Process hybrid RAG query combining persistent embeddings and ephemeral objects.
    """
    request_id = request.request_id or str(uuid.uuid4())
    start_time = time.time()
    
    # Log request
    logger.info(
        f"Query received",
        extra={
            "request_id": request_id,
            "question_length": len(request.question),
            "objects_count": len(request.ephemeral_objects)
        }
    )
    
    try:
        # Bounded execution: timeout check
        if len(request.question) > 2000:
            raise HTTPException(
                status_code=400,
                detail="Question too long (max 2000 characters)"
            )
        
        if len(request.ephemeral_objects) > MAX_EPHEMERAL_OBJECTS:
            raise HTTPException(
                status_code=413,
                detail=f"Too many ephemeral objects: {len(request.ephemeral_objects)} > {MAX_EPHEMERAL_OBJECTS}"
            )
        
        if request.ephemeral_objects:
            is_valid, error_msg = validate_ephemeral_objects(request.ephemeral_objects)
            if not is_valid:
                raise HTTPException(
                    status_code=422,
                    detail=f"Invalid ephemeral object schema: {error_msg}"
                )
        
        cached_response = None
        if query_cache:
            cached_response = query_cache.get(request.question, request.ephemeral_objects)
            if cached_response:
                logger.info(
                    f"Cache hit - returning cached response",
                    extra={"request_id": request_id, "cache_enabled": True}
                )
                cached_response["request_id"] = request_id
                return QueryResponse(**cached_response)
        
        # Constrain vector DB growth check
        if collection.count() > VECTOR_DB_MAX_CHUNKS:
            logger.warning(
                f"Vector DB exceeds max chunks: {collection.count()} > {VECTOR_DB_MAX_CHUNKS}",
                extra={"request_id": request_id}
            )
        
        # Retrieve relevant chunks (bounded retrieval)
        query_embedding = embeddings.embed_query(request.question)
        
        results = collection.query(
            query_embeddings=[query_embedding],
            n_results=min(MAX_RETRIEVAL_CHUNKS, collection.count())
        )
        
        retrieved_texts = []
        if results['documents'] and len(results['documents'][0]) > 0:
            retrieved_texts = results['documents'][0]
        
        retrieved_count = len(retrieved_texts)
        
        logger.info(
            f"Retrieved {retrieved_count} chunks",
            extra={"request_id": request_id, "chunks_retrieved": retrieved_count}
        )
        
        
    # Assemble deterministic prompt
        prompt = assemble_prompt(
            request.question,
            retrieved_texts,
            request.ephemeral_objects
        )


        # Detailed logging for hybrid RAG verification (per guidelines)
        ephemeral_objects_count = len(request.ephemeral_objects) if request.ephemeral_objects else 0

        logger.info(
            f"Hybrid RAG prompt assembled - Retrieved: {retrieved_count} chunks, Objects: {ephemeral_objects_count}",
            extra={
                "request_id": request_id,
                "chunks_retrieved": retrieved_count,
                "ephemeral_objects_count": ephemeral_objects_count,
                "has_persistent_knowledge": retrieved_count > 0,
                "has_ephemeral_data": ephemeral_objects_count > 0,
                "question_length": len(request.question)
            }
        )


        prompt_length = len(prompt)
        logger.info(
            f"Final prompt assembled ({prompt_length} chars) - contains question, retrieved context, and ephemeral objects",
            extra={"request_id": request_id, "prompt_length": prompt_length}
        )

        # Check prompt size (cost ceiling)
        estimated_tokens = len(prompt.split()) * 1.3  # Rough estimate
        if estimated_tokens > MAX_CONTEXT_TOKENS:
            logger.warning(
                f"Prompt exceeds context limit: {estimated_tokens:.0f} tokens",
                extra={"request_id": request_id}
            )
            # Truncate retrieved texts if needed
            while estimated_tokens > MAX_CONTEXT_TOKENS and retrieved_texts:
                retrieved_texts.pop()
                prompt = assemble_prompt(
                    request.question,
                    retrieved_texts,
                    request.ephemeral_objects
                )
                estimated_tokens = len(prompt.split()) * 1.3
        
        # Generate response with timeout
        logger.info(
            f"Sending hybrid prompt to LLM (estimated {estimated_tokens:.0f} tokens)",
            extra={"request_id": request_id, "estimated_tokens": int(estimated_tokens)}
        )

        try:
            response = await asyncio.wait_for(
                llm.ainvoke(prompt),
                timeout=QUERY_TIMEOUT_SECONDS
            )
            answer = response.content if hasattr(response, 'content') else str(response)

            logger.info(
                f"LLM response received ({len(answer)} chars)",
                extra={"request_id": request_id, "response_length": len(answer)}
            )
            
            if output_guardrails:
                guardrail_result = output_guardrails.validate_response(request.question, answer)
                logger.info(
                    f"Guardrails validation result",
                    extra={
                        "request_id": request_id,
                        "passed": guardrail_result["passed"],
                        "failed_checks": guardrail_result["failed_checks"]
                    }
                )
                
                if output_guardrails.should_block(guardrail_result):
                    logger.error(
                        f"Response blocked by guardrails",
                        extra={"request_id": request_id, "warnings": guardrail_result["warnings"]}
                    )
                    raise HTTPException(
                        status_code=422,
                        detail=f"Response validation failed: {'; '.join(guardrail_result['warnings'])}"
                    )
        
        except asyncio.TimeoutError:
            logger.error(f"Query timeout after {QUERY_TIMEOUT_SECONDS}s", extra={"request_id": request_id})
            raise HTTPException(
                status_code=504,
                detail=f"Query processing timeout (>{QUERY_TIMEOUT_SECONDS}s)"
            )
        
        processing_time = (time.time() - start_time) * 1000
        
        logger.info(
            f"Query completed",
            extra={
                "request_id": request_id,
                "processing_time_ms": processing_time,
                "answer_length": len(answer)
            }
        )
        
        response_data = {
            "answer": answer,
            "retrieved_chunks": retrieved_count,
            "request_id": request_id,
            "processing_time_ms": round(processing_time, 2),
            "tokens_used": None
        }
        
        if query_cache:
            query_cache.set(request.question, request.ephemeral_objects, response_data)
        
        return QueryResponse(**response_data)
        
    except HTTPException:
        raise
    except Exception as e:
        processing_time = (time.time() - start_time) * 1000
        logger.error(
            f"Query failed: {str(e)}",
            extra={"request_id": request_id, "processing_time_ms": processing_time},
            exc_info=True
        )
        raise HTTPException(
            status_code=500,
            detail=f"Internal error processing query: {str(e)}"
        )


# --- Plus feature endpoints (minimal, deterministic implementations) ---
class VerifyRequest(BaseModel):
    ephemeral_objects: List[Dict] = Field(default_factory=list)
    request_id: Optional[str] = None

class VerifyResponse(BaseModel):
    issues: List[Dict] = Field(default_factory=list)
    request_id: str


@app.post("/verify", response_model=VerifyResponse)
async def verify_objects(req: VerifyRequest):
    """Verify ephemeral objects against persistent document chunks.

    This endpoint implements a deterministic, conservative check: for each object we
    search ChromaDB for relevant document chunks and perform simple keyword matching
    to flag potential mismatches. This is intentionally non-agentic and non-hallucinating.
    """
    request_id = req.request_id or str(uuid.uuid4())
    if verify_objects_against_chroma is None:
        raise HTTPException(status_code=501, detail="Verification feature not available")

    try:
        issues = verify_objects_against_chroma(req.ephemeral_objects, collection=collection)
        return VerifyResponse(issues=issues, request_id=request_id)
    except Exception as e:
        logger.error(f"Verification failed: {e}", extra={"request_id": request_id}, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


class AgenticRequest(BaseModel):
    question: str
    ephemeral_objects: List[Dict] = Field(default_factory=list)
    request_id: Optional[str] = None

class AgenticResponse(BaseModel):
    result: Any
    request_id: str


@app.post("/agentic", response_model=AgenticResponse)
async def agentic_entry(req: AgenticRequest):
    """Deterministic agentic entrypoint with rule-driven planning.
    
    Dispatches to appropriate actions (verify, analyze, classify) based on
    question keywords. Always avoids hallucination through rule-based logic.
    """
    request_id = req.request_id or str(uuid.uuid4())
    if plan_and_execute is None:
        raise HTTPException(status_code=501, detail="Agentic feature not available")

    if req.ephemeral_objects:
        is_valid, error_msg = validate_ephemeral_objects(req.ephemeral_objects)
        if not is_valid:
            raise HTTPException(
                status_code=422,
                detail=f"Invalid ephemeral object schema: {error_msg}"
            )

    try:
        result = plan_and_execute(req.question, req.ephemeral_objects, collection)
        return AgenticResponse(result=result, request_id=request_id)
    except Exception as e:
        logger.error(f"Agentic execution failed: {e}", extra={"request_id": request_id}, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    import asyncio
    uvicorn.run(app, host="0.0.0.0", port=8001)

