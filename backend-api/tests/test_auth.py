"""
Tests for authentication and user management
"""
import pytest
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

def test_register_user():
    """Test user registration"""
    response = client.post("/register", json={
        "email": "test@example.com",
        "password": "testpassword123"
    })
    assert response.status_code == 200
    assert "access_token" in response.json()

def test_register_duplicate_email():
    """Test registration with duplicate email"""
    client.post("/register", json={
        "email": "duplicate@example.com",
        "password": "testpassword123"
    })
    response = client.post("/register", json={
        "email": "duplicate@example.com",
        "password": "testpassword123"
    })
    assert response.status_code == 400

def test_login_success():
    """Test successful login"""
    client.post("/register", json={
        "email": "login@example.com",
        "password": "testpassword123"
    })
    response = client.post("/login", json={
        "email": "login@example.com",
        "password": "testpassword123"
    })
    assert response.status_code == 200
    assert "access_token" in response.json()

def test_login_invalid_credentials():
    """Test login with invalid credentials"""
    response = client.post("/login", json={
        "email": "nonexistent@example.com",
        "password": "wrongpassword"
    })
    assert response.status_code == 401

def test_health_check():
    """Test health check endpoint"""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"

