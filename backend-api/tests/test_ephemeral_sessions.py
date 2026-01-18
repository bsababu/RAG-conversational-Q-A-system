import pytest
from fastapi.testclient import TestClient

# Import from the backend-api package (tests run with cwd at backend-api)
from main import app, users_db, sessions_db, load_persistent_state

client = TestClient(app)


def register_and_get_token(email="test@example.com"):
    resp = client.post("/register", json={"email": email, "password": "testpass123"})
    if resp.status_code == 200:
        return resp.json()["access_token"]
    # If already registered, try login
    resp2 = client.post("/login", json={"email": email, "password": "testpass123"})
    assert resp2.status_code == 200
    return resp2.json()["access_token"]


def _normalize_coord_list(lst):
    return [float(x) for x in lst]


def _obj_matches(actual, expected):
    # Compare key fields: type, layer, start, end (if present)
    if actual.get("type") != expected.get("type"):
        return False
    if actual.get("layer") != expected.get("layer"):
        return False
    if "start" in expected:
        if [float(v) for v in actual.get("start", [])] != _normalize_coord_list(expected.get("start", [])):
            return False
    if "end" in expected:
        if [float(v) for v in actual.get("end", [])] != _normalize_coord_list(expected.get("end", [])):
            return False
    return True


def test_session_objects_are_ephemeral():
    token = register_and_get_token("ephemeral@test.com")
    headers = {"Authorization": f"Bearer {token}"}

    # Create session and update objects
    r = client.get("/session", headers=headers)
    assert r.status_code == 200
    session_id = r.json()["session_id"]

    objects = [{"type": "LINE", "layer": "Test", "start": [0,0], "end": [1,1]}]
    r2 = client.put("/session", headers=headers, json={"objects": objects})
    assert r2.status_code == 200
    assert len(r2.json()["objects"]) == 1

    # Ensure in-memory sessions contain the objects (normalized by Pydantic)
    assert session_id in sessions_db
    stored = sessions_db[session_id]["objects"]
    assert len(stored) == len(objects)
    assert _obj_matches(stored[0], objects[0])

    # Simulate restart by clearing in-memory sessions and reloading persistent state
    sessions_db.clear()
    load_persistent_state()

    # After reload, sessions_db should not have the previous session (ephemeral)
    assert session_id not in sessions_db


def test_malformed_objects_rejected():
    token = register_and_get_token("malformed@test.com")
    headers = {"Authorization": f"Bearer {token}"}

    # Missing required 'type' field
    bad_objects = [{"layer": "Test"}]
    r = client.put("/session", headers=headers, json={"objects": bad_objects})

    # FastAPI/Pydantic should return 422 for validation error
    assert r.status_code == 422


def test_query_forwards_session_objects(monkeypatch):
    token = register_and_get_token("forward@test.com")
    headers = {"Authorization": f"Bearer {token}"}

    # Create session and update objects
    r = client.get("/session", headers=headers)
    session_id = r.json()["session_id"]
    objects = [{"type": "LINE", "layer": "Forward", "start": [0,0], "end": [2,2]}]
    r2 = client.put("/session", headers=headers, json={"objects": objects})
    assert r2.status_code == 200

    captured = {}

    async def fake_call_ai_agent(question, objs, request_id):
        captured['question'] = question
        captured['objects'] = objs
        return {"answer": "ok", "retrieved_chunks": 0, "request_id": request_id, "processing_time_ms": 1}

    # Patch the call_ai_agent function in main
    import main as backend_main
    monkeypatch.setattr(backend_main, 'call_ai_agent', fake_call_ai_agent)

    # Send query (objects=None to use session objects)
    qresp = client.post("/query", headers=headers, json={"question": "How many lines?", "objects": None})
    assert qresp.status_code == 200
    data = qresp.json()
    assert data["answer"] == "ok"

    # Verify the AI agent was called with the session objects (normalized)
    assert 'objects' in captured
    assert len(captured['objects']) == len(objects)
    assert _obj_matches(captured['objects'][0], objects[0])
