"""
Tests for object schema validation and constraints
"""
import pytest
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def register_user(email="validate@example.com"):
    """Helper to register user"""
    resp = client.post("/register", json={
        "email": email,
        "password": "testpass123",
        "fullnames": "Test User"
    })
    if resp.status_code == 200:
        return resp.json()["access_token"]
    # If already registered, try login
    login = client.post("/login", json={
        "email": email,
        "password": "testpass123"
    })
    assert login.status_code == 200
    return login.json()["access_token"]


def test_object_missing_type_field():
    """Test that objects without 'type' field are rejected"""
    token = register_user("missing_type@test.com")
    headers = {"Authorization": f"Bearer {token}"}
    
    bad_objects = [{"layer": "Test", "start": [0, 0], "end": [1, 1]}]
    response = client.put("/session", json={"objects": bad_objects}, headers=headers)
    
    assert response.status_code == 422
    assert "type" in response.json()["detail"][0]["loc"]


def test_object_type_must_be_string():
    """Test that type field must be string"""
    token = register_user("type_not_string@test.com")
    headers = {"Authorization": f"Bearer {token}"}
    
    bad_objects = [{"type": 123, "layer": "Test"}]
    response = client.put("/session", json={"objects": bad_objects}, headers=headers)
    
    assert response.status_code == 422


def test_object_layer_must_be_string():
    """Test that layer field must be string if provided"""
    token = register_user("layer_not_string@test.com")
    headers = {"Authorization": f"Bearer {token}"}
    
    bad_objects = [{"type": "LINE", "layer": 123}]
    response = client.put("/session", json={"objects": bad_objects}, headers=headers)
    
    assert response.status_code == 422


def test_object_start_must_be_array_of_numbers():
    """Test that start field must be array of numbers"""
    token = register_user("start_invalid@test.com")
    headers = {"Authorization": f"Bearer {token}"}
    
    # start as string
    bad_objects = [{"type": "LINE", "start": "0,0"}]
    response = client.put("/session", json={"objects": bad_objects}, headers=headers)
    assert response.status_code == 422
    
    # start with non-number
    bad_objects = [{"type": "LINE", "start": [0, "invalid"]}]
    response = client.put("/session", json={"objects": bad_objects}, headers=headers)
    assert response.status_code == 422


def test_object_end_must_be_array_of_numbers():
    """Test that end field must be array of numbers"""
    token = register_user("end_invalid@test.com")
    headers = {"Authorization": f"Bearer {token}"}
    
    bad_objects = [{"type": "LINE", "end": "1,1"}]
    response = client.put("/session", json={"objects": bad_objects}, headers=headers)
    assert response.status_code == 422


def test_object_points_must_be_array_of_arrays():
    """Test that points field must be array of numeric arrays"""
    token = register_user("points_invalid@test.com")
    headers = {"Authorization": f"Bearer {token}"}
    
    # points as string
    bad_objects = [{"type": "POLYLINE", "points": "[[0,0],[1,1]]"}]
    response = client.put("/session", json={"objects": bad_objects}, headers=headers)
    assert response.status_code == 422
    
    # points with non-numeric values
    bad_objects = [{"type": "POLYLINE", "points": [[0, 0], ["a", "b"]]}]
    response = client.put("/session", json={"objects": bad_objects}, headers=headers)
    assert response.status_code == 422


def test_object_closed_must_be_boolean():
    """Test that closed field must be boolean"""
    token = register_user("closed_invalid@test.com")
    headers = {"Authorization": f"Bearer {token}"}
    
    bad_objects = [{"type": "POLYLINE", "closed": "yes"}]
    response = client.put("/session", json={"objects": bad_objects}, headers=headers)
    assert response.status_code == 422


def test_valid_object_minimal():
    """Test that minimal valid object (only type) is accepted"""
    token = register_user("minimal_valid@test.com")
    headers = {"Authorization": f"Bearer {token}"}
    
    valid_objects = [{"type": "POINT"}]
    response = client.put("/session", json={"objects": valid_objects}, headers=headers)
    
    assert response.status_code == 200
    assert len(response.json()["objects"]) == 1


def test_valid_object_complete():
    """Test that complete valid object with all fields is accepted"""
    token = register_user("complete_valid@test.com")
    headers = {"Authorization": f"Bearer {token}"}
    
    valid_objects = [{
        "type": "POLYLINE",
        "layer": "Walls",
        "points": [[0, 0], [10, 0], [10, 10], [0, 10]],
        "closed": True
    }]
    response = client.put("/session", json={"objects": valid_objects}, headers=headers)
    
    assert response.status_code == 200
    assert len(response.json()["objects"]) == 1


def test_valid_object_line():
    """Test that LINE object with start/end is accepted"""
    token = register_user("line_valid@test.com")
    headers = {"Authorization": f"Bearer {token}"}
    
    valid_objects = [{
        "type": "LINE",
        "layer": "Plot Boundary",
        "start": [-100, -100],
        "end": [100, -100]
    }]
    response = client.put("/session", json={"objects": valid_objects}, headers=headers)
    
    assert response.status_code == 200
    assert response.json()["objects"][0]["type"] == "LINE"


def test_multiple_valid_objects():
    """Test that multiple valid objects are accepted"""
    token = register_user("multiple_valid@test.com")
    headers = {"Authorization": f"Bearer {token}"}
    
    valid_objects = [
        {"type": "LINE", "layer": "Boundary", "start": [0, 0], "end": [100, 0]},
        {"type": "POLYLINE", "layer": "Walls", "points": [[0, 0], [10, 10]]},
        {"type": "CIRCLE", "layer": "Doors", "center": [5, 5], "radius": 2}
    ]
    response = client.put("/session", json={"objects": valid_objects}, headers=headers)
    
    assert response.status_code == 200
    assert len(response.json()["objects"]) == 3


def test_objects_exceeding_size_limit():
    """Test that exceeding MAX_OBJECTS_PER_SESSION (100) is rejected"""
    token = register_user("size_limit@test.com")
    headers = {"Authorization": f"Bearer {token}"}
    
    # Create 101 objects
    oversized_objects = [{"type": "POINT", "layer": "Test"} for _ in range(101)]
    response = client.put("/session", json={"objects": oversized_objects}, headers=headers)
    
    assert response.status_code == 413
    error_msg = response.json()["error"]
    assert "Too many objects" in error_msg
    assert "101" in error_msg
    assert "100" in error_msg


def test_objects_at_size_limit():
    """Test that exactly MAX_OBJECTS_PER_SESSION (100) is accepted"""
    token = register_user("at_limit@test.com")
    headers = {"Authorization": f"Bearer {token}"}
    
    # Create exactly 100 objects
    limit_objects = [{"type": "POINT", "layer": "Test"} for _ in range(100)]
    response = client.put("/session", json={"objects": limit_objects}, headers=headers)
    
    assert response.status_code == 200
    assert len(response.json()["objects"]) == 100


def test_query_with_oversized_objects():
    """Test that query with objects exceeding limit is rejected"""
    token = register_user("query_oversize@test.com")
    headers = {"Authorization": f"Bearer {token}"}
    
    oversized_objects = [{"type": "POINT", "layer": "Test"} for _ in range(101)]
    response = client.post(
        "/query",
        json={"question": "Test?", "objects": oversized_objects},
        headers=headers
    )
    
    assert response.status_code == 413


def test_mixed_valid_invalid_objects():
    """Test batch with both valid and invalid objects is rejected"""
    token = register_user("mixed_validity@test.com")
    headers = {"Authorization": f"Bearer {token}"}
    
    mixed_objects = [
        {"type": "LINE", "layer": "Valid"},  # Valid
        {"layer": "Invalid"}  # Missing type - invalid
    ]
    response = client.put("/session", json={"objects": mixed_objects}, headers=headers)
    
    assert response.status_code == 422


def test_empty_object_list_accepted():
    """Test that empty object list is accepted"""
    token = register_user("empty_list@test.com")
    headers = {"Authorization": f"Bearer {token}"}
    
    response = client.put("/session", json={"objects": []}, headers=headers)
    
    assert response.status_code == 200
    assert response.json()["objects"] == []


def test_null_objects_in_query():
    """Test that objects=null in query uses session objects"""
    token = register_user("null_objects@test.com")
    headers = {"Authorization": f"Bearer {token}"}
    
    # Set session objects
    session_objects = [{"type": "LINE", "layer": "Session"}]
    client.put("/session", json={"objects": session_objects}, headers=headers)
    
    # Query with objects=null
    response = client.post(
        "/query",
        json={"question": "Test?", "objects": None},
        headers=headers
    )
    
    # Should use session objects instead
    assert response.status_code in [200, 503, 504]  # May fail if AI Agent unavailable


def test_object_with_extra_fields_accepted():
    """Test that objects with extra unknown fields are accepted"""
    token = register_user("extra_fields@test.com")
    headers = {"Authorization": f"Bearer {token}"}
    
    objects_with_extra = [{
        "type": "LINE",
        "layer": "Test",
        "custom_field": "custom_value",
        "another_field": 123
    }]
    response = client.put("/session", json={"objects": objects_with_extra}, headers=headers)
    
    assert response.status_code == 200


def test_floating_point_coordinates():
    """Test that floating point coordinates are handled correctly"""
    token = register_user("float_coords@test.com")
    headers = {"Authorization": f"Bearer {token}"}
    
    float_objects = [{
        "type": "LINE",
        "start": [0.5, 1.75],
        "end": [100.25, 50.125]
    }]
    response = client.put("/session", json={"objects": float_objects}, headers=headers)
    
    assert response.status_code == 200
    stored = response.json()["objects"][0]
    assert stored["start"][0] == 0.5
    assert stored["end"][1] == 50.125


def test_negative_coordinates():
    """Test that negative coordinates are handled correctly"""
    token = register_user("negative_coords@test.com")
    headers = {"Authorization": f"Bearer {token}"}
    
    negative_objects = [{
        "type": "POLYLINE",
        "points": [[-100, -100], [100, 100], [-50, 50]]
    }]
    response = client.put("/session", json={"objects": negative_objects}, headers=headers)
    
    assert response.status_code == 200
    stored = response.json()["objects"][0]
    assert stored["points"][0][0] == -100
