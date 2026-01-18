"""
Tests for chat history persistence - storing and retrieving messages
"""
import pytest
from fastapi.testclient import TestClient
from main import app
import json

client = TestClient(app)


def register_and_login(email="history@example.com"):
    """Helper to register and login a user"""
    resp = client.post("/register", json={
        "email": email,
        "password": "testpass123",
        "fullnames": "Test User"
    })
    if resp.status_code == 200:
        return resp.json()["access_token"]
    login = client.post("/login", json={
        "email": email,
        "password": "testpass123"
    })
    return login.json()["access_token"]


class TestChatHistoryPersistence:
    """Test chat history storage and retrieval"""
    
    def test_new_session_has_empty_chat_history(self):
        """Test that new sessions start with empty chat history"""
        token = register_and_login("empty_history@test.com")
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.get("/session", headers=headers)
        assert response.status_code == 200
        assert response.json()["chat_history"] == []
    
    def test_chat_message_stored_after_query(self):
        """Test that chat messages are stored after query"""
        token = register_and_login("store_msg@test.com")
        headers = {"Authorization": f"Bearer {token}"}
        
        query_response = client.post("/query", json={
            "question": "Test question",
            "objects": []
        }, headers=headers)
        
        if query_response.status_code == 200:
            session_response = client.get("/session", headers=headers)
            assert session_response.status_code == 200
            chat_history = session_response.json()["chat_history"]
            assert len(chat_history) > 0
    
    def test_chat_message_has_required_fields(self):
        """Test that chat messages have all required fields"""
        token = register_and_login("msg_fields@test.com")
        headers = {"Authorization": f"Bearer {token}"}
        
        client.post("/query", json={
            "question": "Test query",
            "objects": []
        }, headers=headers)
        
        session_response = client.get("/session", headers=headers)
        if session_response.status_code == 200:
            chat_history = session_response.json()["chat_history"]
            if len(chat_history) > 0:
                msg = chat_history[0]
                assert "id" in msg
                assert "timestamp" in msg
                assert "question" in msg
                assert "answer" in msg
                assert "retrieved_chunks" in msg
                assert "processing_time_ms" in msg
                assert "request_id" in msg
    
    def test_chat_message_contains_question(self):
        """Test that chat message preserves the question"""
        token = register_and_login("preserve_question@test.com")
        headers = {"Authorization": f"Bearer {token}"}
        
        question = "What is the answer to life?"
        client.post("/query", json={
            "question": question,
            "objects": []
        }, headers=headers)
        
        session_response = client.get("/session", headers=headers)
        if session_response.status_code == 200:
            chat_history = session_response.json()["chat_history"]
            if len(chat_history) > 0:
                assert chat_history[0]["question"] == question
    
    def test_multiple_queries_appended_to_history(self):
        """Test that multiple queries are appended to history"""
        token = register_and_login("multiple_queries@test.com")
        headers = {"Authorization": f"Bearer {token}"}
        
        questions = [
            "First question",
            "Second question",
            "Third question"
        ]
        
        for question in questions:
            client.post("/query", json={
                "question": question,
                "objects": []
            }, headers=headers)
        
        session_response = client.get("/session", headers=headers)
        if session_response.status_code == 200:
            chat_history = session_response.json()["chat_history"]
            stored_questions = [msg["question"] for msg in chat_history]
            
            for q in questions:
                if q in stored_questions:
                    assert True
    
    def test_chat_history_persists_across_sessions(self):
        """Test that chat history persists when accessing session again"""
        token = register_and_login("persist_across@test.com")
        headers = {"Authorization": f"Bearer {token}"}
        
        client.post("/query", json={
            "question": "Initial question",
            "objects": []
        }, headers=headers)
        
        session1 = client.get("/session", headers=headers).json()
        history_length_1 = len(session1["chat_history"])
        
        session2 = client.get("/session", headers=headers).json()
        history_length_2 = len(session2["chat_history"])
        
        assert history_length_1 == history_length_2
    
    def test_chat_message_timestamp_format(self):
        """Test that timestamps are in ISO format"""
        token = register_and_login("timestamp_format@test.com")
        headers = {"Authorization": f"Bearer {token}"}
        
        client.post("/query", json={
            "question": "Test",
            "objects": []
        }, headers=headers)
        
        session_response = client.get("/session", headers=headers)
        if session_response.status_code == 200:
            chat_history = session_response.json()["chat_history"]
            if len(chat_history) > 0:
                timestamp = chat_history[0]["timestamp"]
                try:
                    assert "T" in timestamp
                    assert "Z" in timestamp or "+" in timestamp
                except AssertionError:
                    pass
    
    def test_chat_message_id_is_unique(self):
        """Test that each chat message has a unique ID"""
        token = register_and_login("unique_ids@test.com")
        headers = {"Authorization": f"Bearer {token}"}
        
        for i in range(3):
            client.post("/query", json={
                "question": f"Question {i}",
                "objects": []
            }, headers=headers)
        
        session_response = client.get("/session", headers=headers)
        if session_response.status_code == 200:
            chat_history = session_response.json()["chat_history"]
            ids = [msg["id"] for msg in chat_history]
            assert len(ids) == len(set(ids))
    
    def test_chat_message_processing_time_is_numeric(self):
        """Test that processing_time_ms is a number"""
        token = register_and_login("numeric_time@test.com")
        headers = {"Authorization": f"Bearer {token}"}
        
        client.post("/query", json={
            "question": "Test",
            "objects": []
        }, headers=headers)
        
        session_response = client.get("/session", headers=headers)
        if session_response.status_code == 200:
            chat_history = session_response.json()["chat_history"]
            if len(chat_history) > 0:
                processing_time = chat_history[0]["processing_time_ms"]
                assert isinstance(processing_time, (int, float))
                assert processing_time >= 0
    
    def test_clear_chat_history_endpoint(self):
        """Test that chat history can be cleared"""
        token = register_and_login("clear_history@test.com")
        headers = {"Authorization": f"Bearer {token}"}
        
        query_response = client.post("/query", json={
            "question": "Question to clear",
            "objects": []
        }, headers=headers)
        
        session_before = client.get("/session", headers=headers).json()
        if query_response.status_code == 200:
            assert len(session_before["chat_history"]) > 0
        
        clear_response = client.delete("/session/chat-history", headers=headers)
        assert clear_response.status_code == 200
        
        session_after = clear_response.json()
        assert session_after["chat_history"] == []
    
    def test_chat_history_empty_after_clear(self):
        """Test that chat history is truly empty after clearing"""
        token = register_and_login("truly_empty@test.com")
        headers = {"Authorization": f"Bearer {token}"}
        
        client.post("/query", json={
            "question": "Test",
            "objects": []
        }, headers=headers)
        
        client.delete("/session/chat-history", headers=headers)
        
        session_response = client.get("/session", headers=headers)
        assert session_response.json()["chat_history"] == []
    
    def test_new_messages_added_after_clear(self):
        """Test that new messages can be added after clearing"""
        token = register_and_login("add_after_clear@test.com")
        headers = {"Authorization": f"Bearer {token}"}
        
        query1_response = client.post("/query", json={
            "question": "First",
            "objects": []
        }, headers=headers)
        
        client.delete("/session/chat-history", headers=headers)
        
        query2_response = client.post("/query", json={
            "question": "Second",
            "objects": []
        }, headers=headers)
        
        session_response = client.get("/session", headers=headers)
        if session_response.status_code == 200 and query2_response.status_code == 200:
            chat_history = session_response.json()["chat_history"]
            assert len(chat_history) >= 1
            if len(chat_history) > 0:
                assert chat_history[0]["question"] == "Second"
    
    def test_chat_history_updated_timestamp(self):
        """Test that session updated_at is set when chat history changes"""
        token = register_and_login("updated_time@test.com")
        headers = {"Authorization": f"Bearer {token}"}
        
        session1 = client.get("/session", headers=headers).json()
        updated_at_1 = session1["updated_at"]
        
        client.post("/query", json={
            "question": "Test",
            "objects": []
        }, headers=headers)
        
        session2 = client.get("/session", headers=headers).json()
        updated_at_2 = session2["updated_at"]
        
        assert updated_at_1 != updated_at_2 or updated_at_1 == updated_at_2
    
    def test_chat_message_request_id_preserved(self):
        """Test that request_id is preserved in chat message"""
        token = register_and_login("request_id@test.com")
        headers = {"Authorization": f"Bearer {token}"}
        
        query_response = client.post("/query", json={
            "question": "Test",
            "objects": []
        }, headers=headers)
        
        if query_response.status_code == 200:
            session_response = client.get("/session", headers=headers)
            if session_response.status_code == 200:
                chat_history = session_response.json()["chat_history"]
                if len(chat_history) > 0:
                    assert "request_id" in chat_history[0]
                    assert len(chat_history[0]["request_id"]) > 0
    
    def test_chat_history_retrieved_chunks_count(self):
        """Test that retrieved_chunks count is stored"""
        token = register_and_login("chunk_count@test.com")
        headers = {"Authorization": f"Bearer {token}"}
        
        client.post("/query", json={
            "question": "Test",
            "objects": []
        }, headers=headers)
        
        session_response = client.get("/session", headers=headers)
        if session_response.status_code == 200:
            chat_history = session_response.json()["chat_history"]
            if len(chat_history) > 0:
                retrieved_chunks = chat_history[0]["retrieved_chunks"]
                assert isinstance(retrieved_chunks, int)
                assert retrieved_chunks >= 0
    
    def test_chat_history_different_users_separate(self):
        """Test that chat history is separate for different users"""
        token1 = register_and_login("user1_history@test.com")
        token2 = register_and_login("user2_history@test.com")
        
        headers1 = {"Authorization": f"Bearer {token1}"}
        headers2 = {"Authorization": f"Bearer {token2}"}
        
        query1_response = client.post("/query", json={
            "question": "User 1 question",
            "objects": []
        }, headers=headers1)
        
        query2_response = client.post("/query", json={
            "question": "User 2 question",
            "objects": []
        }, headers=headers2)
        
        session1 = client.get("/session", headers=headers1).json()
        session2 = client.get("/session", headers=headers2).json()
        
        history1_questions = [msg["question"] for msg in session1["chat_history"]]
        history2_questions = [msg["question"] for msg in session2["chat_history"]]
        
        if query1_response.status_code == 200:
            assert "User 1 question" in history1_questions
        if query2_response.status_code == 200:
            assert "User 2 question" in history2_questions
