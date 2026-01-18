
import uuid
import httpx
import os
from main import JWT_EXPIRY_HOURS, JWT_EXPIRY_HO, TokenResponse, TokenResponse, UserLogin, UserLoginURS, To, UserLoginkenResponse, UserRegister, app, create_access_token, create_access_token, get_password_hash, logger, save_persistent_state

AI_AGENT_URL = os.getenv("AI_AGENT_URL", "http://ai-agent-service:8001")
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