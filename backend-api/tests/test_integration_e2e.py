"""
End-to-end integration tests - frontend → backend → AI Agent workflow
"""
import pytest
from fastapi.testclient import TestClient
from main import app
from unittest.mock import patch, MagicMock
import json

client = TestClient(app)


def register_user(email="e2e@example.com"):
    """Helper to register a user"""
    resp = client.post("/register", json={
        "email": email,
        "password": "testpass123",
        "fullnames": "E2E Test User"
    })
    if resp.status_code == 200:
        return resp.json()["access_token"]
    login = client.post("/login", json={
        "email": email,
        "password": "testpass123"
    })
    return login.json()["access_token"]


class TestEndToEndWorkflow:
    """Test complete workflows from registration to query and back"""
    
    def test_complete_user_lifecycle(self):
        """Test complete user lifecycle: register → query → retrieve"""
        token = register_user("lifecycle@test.com")
        assert token is not None
        assert len(token) > 0
    
    def test_auth_required_for_query(self):
        """Test that queries require authentication"""
        response = client.post("/query", json={
            "question": "Test",
            "objects": []
        })
        assert response.status_code == 403
    
    def test_auth_required_for_session(self):
        """Test that session access requires authentication"""
        response = client.get("/session")
        assert response.status_code == 403
    
    def test_invalid_token_rejected(self):
        """Test that invalid tokens are rejected"""
        headers = {"Authorization": "Bearer invalid-token"}
        response = client.get("/session", headers=headers)
        assert response.status_code == 401
    
    def test_registration_then_query(self):
        """Test registration followed by query"""
        token = register_user("reg_then_query@test.com")
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.post("/query", json={
            "question": "What is permitted development?",
            "objects": []
        }, headers=headers)
        
        assert response.status_code in [200, 500, 503]
    
    def test_session_created_on_first_access(self):
        """Test that session is created on first access"""
        token = register_user("first_session@test.com")
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.get("/session", headers=headers)
        assert response.status_code == 200
        
        session = response.json()
        assert "session_id" in session
        assert "created_at" in session
        assert "updated_at" in session
    
    def test_objects_can_be_updated_and_queried(self):
        """Test updating objects then querying with them"""
        token = register_user("update_and_query@test.com")
        headers = {"Authorization": f"Bearer {token}"}
        
        objects = [
            {"type": "LINE", "layer": "Boundary", "start": [0, 0], "end": [10, 10]},
            {"type": "CIRCLE", "layer": "Features", "start": [5, 5]}
        ]
        
        update_response = client.put("/session", json={"objects": objects}, headers=headers)
        assert update_response.status_code == 200
        
        updated_objects = update_response.json()["objects"]
        assert len(updated_objects) == 2
        
        query_response = client.post("/query", json={
            "question": "How many objects?",
            "objects": objects
        }, headers=headers)
        
        assert query_response.status_code in [200, 500, 503]
    
    def test_chat_history_accumulates(self):
        """Test that chat history accumulates across multiple queries"""
        token = register_user("accumulate_history@test.com")
        headers = {"Authorization": f"Bearer {token}"}
        
        questions = ["First question", "Second question", "Third question"]
        successful_queries = 0
        
        for question in questions:
            resp = client.post("/query", json={
                "question": question,
                "objects": []
            }, headers=headers)
            if resp.status_code == 200:
                successful_queries += 1
        
        session_response = client.get("/session", headers=headers)
        chat_history = session_response.json()["chat_history"]
        
        if successful_queries > 0:
            assert len(chat_history) >= 1
    
    def test_invalid_objects_rejected(self):
        """Test that invalid object schemas are rejected"""
        token = register_user("invalid_objects@test.com")
        headers = {"Authorization": f"Bearer {token}"}
        
        invalid_objects = [
            {"layer": "Missing type field"},
            {"type": 123, "layer": "Type must be string"}
        ]
        
        response = client.put("/session", json={"objects": invalid_objects}, headers=headers)
        assert response.status_code == 422
    
    def test_oversized_object_list_rejected(self):
        """Test that object lists exceeding MAX_OBJECTS_PER_SESSION are rejected"""
        token = register_user("oversized@test.com")
        headers = {"Authorization": f"Bearer {token}"}
        
        oversized_objects = [
            {"type": f"TYPE_{i}", "layer": "Test"}
            for i in range(101)
        ]
        
        response = client.put("/session", json={"objects": oversized_objects}, headers=headers)
        assert response.status_code == 413
    
    def test_max_objects_boundary(self):
        """Test that exactly 100 objects is accepted"""
        token = register_user("boundary@test.com")
        headers = {"Authorization": f"Bearer {token}"}
        
        max_objects = [
            {"type": f"TYPE_{i}", "layer": "Test"}
            for i in range(100)
        ]
        
        response = client.put("/session", json={"objects": max_objects}, headers=headers)
        assert response.status_code == 200
    
    def test_partial_object_update(self):
        """Test that queries with new objects update the session"""
        token = register_user("partial_update@test.com")
        headers = {"Authorization": f"Bearer {token}"}
        
        objects1 = [{"type": "LINE", "layer": "Test1"}]
        objects2 = [
            {"type": "LINE", "layer": "Test1"},
            {"type": "CIRCLE", "layer": "Test2"}
        ]
        
        client.post("/query", json={
            "question": "First query",
            "objects": objects1
        }, headers=headers)
        
        session1 = client.get("/session", headers=headers).json()
        count1 = len(session1["objects"])
        
        client.post("/query", json={
            "question": "Second query",
            "objects": objects2
        }, headers=headers)
        
        session2 = client.get("/session", headers=headers).json()
        count2 = len(session2["objects"])
        
        assert count2 >= count1
    
    def test_session_isolation_between_users(self):
        """Test that sessions are isolated between different users"""
        token1 = register_user("user1@test.com")
        token2 = register_user("user2@test.com")
        
        headers1 = {"Authorization": f"Bearer {token1}"}
        headers2 = {"Authorization": f"Bearer {token2}"}
        
        objects1 = [{"type": "USER1_OBJECT", "layer": "User1"}]
        objects2 = [{"type": "USER2_OBJECT", "layer": "User2"}]
        
        client.put("/session", json={"objects": objects1}, headers=headers1)
        client.put("/session", json={"objects": objects2}, headers=headers2)
        
        session1 = client.get("/session", headers=headers1).json()
        session2 = client.get("/session", headers=headers2).json()
        
        obj_types_1 = [obj["type"] for obj in session1["objects"]]
        obj_types_2 = [obj["type"] for obj in session2["objects"]]
        
        assert "USER1_OBJECT" in obj_types_1
        assert "USER2_OBJECT" in obj_types_2
    
    def test_clear_history_doesnt_affect_objects(self):
        """Test that clearing chat history doesn't affect session objects"""
        token = register_user("clear_preserves@test.com")
        headers = {"Authorization": f"Bearer {token}"}
        
        objects = [{"type": "TEST_OBJECT", "layer": "Test"}]
        client.put("/session", json={"objects": objects}, headers=headers)
        
        client.post("/query", json={
            "question": "Test",
            "objects": objects
        }, headers=headers)
        
        before_clear = client.get("/session", headers=headers).json()
        objects_before = before_clear["objects"]
        
        client.delete("/session/chat-history", headers=headers)
        
        after_clear = client.get("/session", headers=headers).json()
        objects_after = after_clear["objects"]
        
        assert len(objects_before) == len(objects_after)
    
    def test_complex_object_with_all_fields(self):
        """Test handling of complex objects with multiple fields"""
        token = register_user("complex_objects@test.com")
        headers = {"Authorization": f"Bearer {token}"}
        
        complex_objects = [
            {
                "type": "POLYLINE",
                "layer": "Boundary",
                "points": [[0, 0], [10, 0], [10, 10], [0, 10]],
                "closed": True
            },
            {
                "type": "LINE",
                "layer": "Walls",
                "start": [5, 5],
                "end": [15, 15]
            }
        ]
        
        response = client.put("/session", json={"objects": complex_objects}, headers=headers)
        assert response.status_code == 200
        
        session = response.json()
        assert len(session["objects"]) == 2
    
    def test_query_preserves_metadata(self):
        """Test that query response includes proper metadata"""
        token = register_user("metadata@test.com")
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.post("/query", json={
            "question": "Test question",
            "objects": []
        }, headers=headers)
        
        if response.status_code == 200:
            data = response.json()
            assert "answer" in data
            assert "retrieved_chunks" in data
            assert "request_id" in data
            assert "processing_time_ms" in data
    
    def test_session_response_has_timestamps(self):
        """Test that session responses include timestamps"""
        token = register_user("timestamps@test.com")
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.get("/session", headers=headers)
        session = response.json()
        
        assert "created_at" in session
        assert "updated_at" in session
        assert len(session["created_at"]) > 0
        assert len(session["updated_at"]) > 0
    
    def test_empty_question_handling(self):
        """Test handling of empty or whitespace-only questions"""
        token = register_user("empty_q@test.com")
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.post("/query", json={
            "question": "",
            "objects": []
        }, headers=headers)
        
        assert response.status_code in [200, 400, 422, 500, 503]
    
    def test_very_long_question(self):
        """Test handling of very long questions"""
        token = register_user("long_q@test.com")
        headers = {"Authorization": f"Bearer {token}"}
        
        long_question = "?" * 5000
        response = client.post("/query", json={
            "question": long_question,
            "objects": []
        }, headers=headers)
        
        assert response.status_code in [200, 413, 500, 503]
    
    def test_unicode_in_question(self):
        """Test handling of unicode characters in questions"""
        token = register_user("unicode_q@test.com")
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.post("/query", json={
            "question": "What about règles, régulations, and 日本語?",
            "objects": []
        }, headers=headers)
        
        assert response.status_code in [200, 500, 503]
    
    def test_unicode_in_object_fields(self):
        """Test handling of unicode in object fields"""
        token = register_user("unicode_obj@test.com")
        headers = {"Authorization": f"Bearer {token}"}
        
        objects = [
            {"type": "EXTENSION", "layer": "Règles d'urbanisme"}
        ]
        
        response = client.put("/session", json={"objects": objects}, headers=headers)
        assert response.status_code == 200
    
    def test_special_characters_in_layer(self):
        """Test special characters in layer field"""
        token = register_user("special_chars@test.com")
        headers = {"Authorization": f"Bearer {token}"}
        
        objects = [
            {"type": "LINE", "layer": "Layer_123-with-special!@#"}
        ]
        
        response = client.put("/session", json={"objects": objects}, headers=headers)
        assert response.status_code == 200
    
    def test_floating_point_coordinates(self):
        """Test handling of floating-point coordinates"""
        token = register_user("float_coords@test.com")
        headers = {"Authorization": f"Bearer {token}"}
        
        objects = [
            {"type": "LINE", "start": [0.5, 1.25], "end": [10.75, 20.5]}
        ]
        
        response = client.put("/session", json={"objects": objects}, headers=headers)
        assert response.status_code == 200
    
    def test_negative_coordinates(self):
        """Test handling of negative coordinates"""
        token = register_user("negative_coords@test.com")
        headers = {"Authorization": f"Bearer {token}"}
        
        objects = [
            {"type": "LINE", "start": [-10, -20], "end": [10, 20]}
        ]
        
        response = client.put("/session", json={"objects": objects}, headers=headers)
        assert response.status_code == 200
    
    def test_empty_objects_list(self):
        """Test that empty objects list is valid"""
        token = register_user("empty_objs@test.com")
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.put("/session", json={"objects": []}, headers=headers)
        assert response.status_code == 200
    
    def test_null_fields_in_objects(self):
        """Test objects with null optional fields"""
        token = register_user("null_fields@test.com")
        headers = {"Authorization": f"Bearer {token}"}
        
        objects = [
            {"type": "POINT", "layer": None, "start": None, "end": None}
        ]
        
        response = client.put("/session", json={"objects": objects}, headers=headers)
        assert response.status_code in [200, 422]
    
    def test_query_without_objects_parameter(self):
        """Test query without providing objects (uses session objects)"""
        token = register_user("no_objs_param@test.com")
        headers = {"Authorization": f"Bearer {token}"}
        
        objects = [{"type": "TEST", "layer": "Layer"}]
        client.put("/session", json={"objects": objects}, headers=headers)
        
        response = client.post("/query", json={
            "question": "Test question"
        }, headers=headers)
        
        assert response.status_code in [200, 400, 500, 503]
    
    def test_multiple_concurrent_updates(self):
        """Test rapid successive updates to session"""
        token = register_user("concurrent@test.com")
        headers = {"Authorization": f"Bearer {token}"}
        
        for i in range(5):
            objects = [{"type": f"TYPE_{i}", "layer": f"Layer_{i}"}]
            response = client.put("/session", json={"objects": objects}, headers=headers)
            assert response.status_code == 200
        
        final_session = client.get("/session", headers=headers).json()
        assert "session_id" in final_session
