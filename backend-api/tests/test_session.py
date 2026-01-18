"""
Tests for session management
"""
import pytest
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

def get_auth_token():
    """Helper to get auth token"""
    response = client.post("/register", json={
        "email": "session@example.com",
        "password": "testpassword123"
    })
    if response.status_code == 200:
        return response.json()["access_token"]
    # If already registered, try login
    login = client.post("/login", json={
        "email": "session@example.com",
        "password": "testpassword123"
    })
    assert login.status_code == 200
    return login.json()["access_token"]


def _normalize_coord_list(lst):
    return [float(x) for x in lst]


def _obj_matches(actual, expected):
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

def test_get_session():
    """Test getting session"""
    token = get_auth_token()
    headers = {"Authorization": f"Bearer {token}"}
    response = client.get("/session", headers=headers)
    assert response.status_code == 200
    assert "session_id" in response.json()
    assert "objects" in response.json()

def test_update_session():
    """Test updating session objects"""
    token = get_auth_token()
    headers = {"Authorization": f"Bearer {token}"}
    test_objects = [
        {"type": "LINE", "layer": "Test", "start": [0, 0], "end": [1, 1]}
    ]
    response = client.put("/session", json={"objects": test_objects}, headers=headers)
    assert response.status_code == 200
    resp_objs = response.json()["objects"]
    assert len(resp_objs) == len(test_objects)
    assert _obj_matches(resp_objs[0], test_objects[0])

def test_query_with_objects():
    """Test query with session objects"""
    token = get_auth_token()
    headers = {"Authorization": f"Bearer {token}"}
    # Note: This test requires AI Agent service to be running
    # In a real scenario, you'd mock the AI Agent service
    test_objects = [{"type": "LINE", "layer": "Test"}]
    response = client.post(
        "/query",
        json={
            "question": "What is this?",
            "objects": test_objects
        },
        headers=headers
    )
    # This will fail if AI Agent is not available, which is expected
    # In production, mock the AI Agent service
    assert response.status_code in [200, 503, 504]

def test_hybrid_rag_drawing_analysis():
    """Test hybrid RAG with drawing compliance question"""
    token = get_auth_token()
    headers = {"Authorization": f"Bearer {token}"}

    # Set up session with drawing objects
    drawing_objects = [
        {"type": "LINE", "layer": "Plot Boundary", "start": [0, 0], "end": [100, 0]},
        {"type": "LINE", "layer": "Highway", "start": [-50, 50], "end": [150, 50]},
        {"type": "POLYLINE", "layer": "Walls", "points": [[20, 10], [20, 30], [40, 30], [40, 10]]}
    ]

    # Update session with drawing
    client.put("/session", json={"objects": drawing_objects}, headers=headers)

    # Query that should combine document knowledge + drawing analysis
    response = client.post(
        "/query",
        json={
            "question": "How many LINE objects are in my drawing?",
            "objects": drawing_objects  # Pass current objects
        },
        headers=headers
    )

    # Should succeed if AI Agent is running, or fail gracefully if not
    assert response.status_code in [200, 503, 504]

    if response.status_code == 200:
        answer = response.json().get("answer", "")
        # The answer should demonstrate hybrid reasoning
        # (This is a structural test - actual answer validation would need AI Agent)

def test_session_object_persistence():
    """Test that session objects persist between queries"""
    token = get_auth_token()
    headers = {"Authorization": f"Bearer {token}"}

    # Initial session should be empty
    response = client.get("/session", headers=headers)
    assert response.status_code == 200
    initial_objects = response.json()["objects"]
    assert initial_objects == []

    # Add objects
    test_objects = [{"type": "LINE", "layer": "Test"}]
    client.put("/session", json={"objects": test_objects}, headers=headers)

    # Objects should persist
    response = client.get("/session", headers=headers)
    assert response.status_code == 200
    resp_objs = response.json()["objects"]
    assert len(resp_objs) == len(test_objects)
    assert _obj_matches(resp_objs[0], test_objects[0])

def test_session_isolation():
    """Test that sessions are properly isolated between users"""
    # User 1
    token1 = get_auth_token()
    headers1 = {"Authorization": f"Bearer {token1}"}

    # User 2
    client.post("/register", json={
        "email": "user2@example.com",
        "password": "testpassword123"
    })
    response2 = client.post("/login", json={
        "email": "user2@example.com",
        "password": "testpassword123"
    })
    token2 = response2.json()["access_token"]
    headers2 = {"Authorization": f"Bearer {token2}"}

    # User 1 sets objects
    user1_objects = [{"type": "LINE", "layer": "User1"}]
    client.put("/session", json={"objects": user1_objects}, headers=headers1)

    # User 2 sets different objects
    user2_objects = [{"type": "POLYLINE", "layer": "User2"}]
    client.put("/session", json={"objects": user2_objects}, headers=headers2)

    # Verify isolation
    response1 = client.get("/session", headers=headers1)
    response2 = client.get("/session", headers=headers2)

    resp1_objs = response1.json()["objects"]
    resp2_objs = response2.json()["objects"]
    assert _obj_matches(resp1_objs[0], user1_objects[0])
    assert _obj_matches(resp2_objs[0], user2_objects[0])

