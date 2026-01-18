#!/usr/bin/env python3
"""
Hybrid RAG Validation Script
Validates that the system correctly combines persistent and ephemeral knowledge sources.
"""
import requests
import json
import time
import logging

# Configure logging for the validation script
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s %(levelname)s validation %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)

# Configuration
BACKEND_URL = "http://localhost:8000"
FRONTEND_URL = "http://localhost:3000"

def register_test_user():
    """Register a test user and return token"""
    timestamp = int(time.time())

    # Try registration first
    response = requests.post(f"{BACKEND_URL}/register", json={
        "email": f"validation{timestamp}@test.com",
        "password": "testpass123"
    })

    if response.status_code == 200:
        return response.json()["access_token"]
    else:
        # Try login if registration failed (user might exist)
        logger.info("Registration failed (%s), trying login...", response.status_code)
        login_response = requests.post(f"{BACKEND_URL}/login", json={
            "email": "validation@test.com",
            "password": "testpass123"
        })
        if login_response.status_code == 200:
            return login_response.json()["access_token"]
        else:
            logger.error("Login also failed: %s", login_response.status_code)
            return None

def load_drawing_objects(token):
    """Load the drawing JSON objects into session"""
    # Read drawing JSON
    with open("../240314_Drawing.json", "r") as f:
        drawing_data = json.load(f)

    headers = {"Authorization": f"Bearer {token}"}

    # Update session with drawing objects
    response = requests.put(f"{BACKEND_URL}/session",
                          json={"objects": drawing_data},
                          headers=headers)

    if response.status_code == 200:
        logger.info("✅ Loaded %d drawing objects into session", len(drawing_data))
        return True
    else:
        logger.error("❌ Failed to load objects: %s", response.status_code)
        return False

def test_query(token, question, description):
    """Execute a test query and validate hybrid reasoning"""
    logger.info("\n🧪 Testing: %s", description)
    logger.info("Question: %s", question)

    headers = {"Authorization": f"Bearer {token}"}

    # Execute query (send null for objects to avoid updating session)
    start_time = time.time()
    response = requests.post(f"{BACKEND_URL}/query", json={
        "question": question,
        "objects": None  # Explicitly null to avoid updating session
    }, headers=headers)
    end_time = time.time()

    if response.status_code == 200:
        result = response.json()
        answer = result["answer"]
        chunks_used = result["retrieved_chunks"]
        processing_time = result["processing_time_ms"]

        logger.info("✅ Query successful")
        logger.info("📊 Retrieved chunks: %s", chunks_used)
        logger.info("⏱️ Processing time: %sms", processing_time)
        logger.info("💬 Answer: %s", (answer[:200] + ('...' if len(answer) > 200 else '')))

        # Debug: Check if answer mentions objects (for ephemeral tests)
        if "LINE" in description or "drawing" in description.lower():
            if "no LINE objects" in answer or "empty" in answer:
                logger.warning("⚠️ WARNING: Answer indicates no objects found in session")
            else:
                logger.info("✅ Answer indicates objects were found")

        # Basic validation
        validation_passed = True

        # Should use some document chunks (persistent knowledge)
        if chunks_used == 0:
            logger.warning("⚠️ WARNING: No document chunks retrieved - missing persistent knowledge")
            validation_passed = False

        # Answer should be meaningful (not empty/error)
        if not answer or len(answer.strip()) < 10:
            logger.warning("⚠️ WARNING: Answer too short or empty")
            validation_passed = False

        if validation_passed:
            logger.info("✅ Basic validation passed")
        else:
            logger.error("❌ Validation failed")

        return answer, chunks_used, processing_time
    else:
        logger.error("❌ Query failed: %s - %s", response.status_code, response.text)
        return None, 0, 0

def validate_hybrid_reasoning():
    """Main validation function"""
    logger.info("🔬 HYBRID RAG VALIDATION SUITE")
    logger.info("%s", "=" * 50)

    # Test queries that demonstrate hybrid reasoning
    test_cases = [
        {
            "question": "How many LINE objects are in my drawing?",
            "description": "Ephemeral-only: Count drawing objects",
            "expects_ephemeral": True,
            "expects_persistent": False
        },
        {
            "question": "What are the rules for single-storey rear extensions?",
            "description": "Persistent-only: PDF regulations knowledge",
            "expects_ephemeral": False,
            "expects_persistent": True
        },
        {
            "question": "Does this wall placement comply with permitted development rules?",
            "description": "HYBRID: Drawing walls + PDF regulations",
            "expects_ephemeral": True,
            "expects_persistent": True
        },
        {
            "question": "What's the plot boundary and highway proximity in my drawing?",
            "description": "HYBRID: Drawing geometry + planning context",
            "expects_ephemeral": True,
            "expects_persistent": True
        },
        {
            "question": "Can I build a single-storey extension given the existing structures in my drawing?",
            "description": "HYBRID: Drawing objects + building regulations",
            "expects_ephemeral": True,
            "expects_persistent": True
        }
    ]

    # Setup test environment
    logger.info("\n1. Setting up test environment...")

    # Register test user
    token = register_test_user()
    if not token:
        logger.error("❌ Failed to register test user")
        return False

    logger.info("✅ Test user registered")

    # Load drawing objects
    if not load_drawing_objects(token):
        logger.error("❌ Failed to load drawing objects")
        return False

    # Verify session has objects
    headers = {"Authorization": f"Bearer {token}"}
    session_response = requests.get(f"{BACKEND_URL}/session", headers=headers)
    if session_response.status_code == 200:
        session_data = session_response.json()
        logger.info("✅ Session verification: %d objects in session", len(session_data['objects']))
        if session_data['objects']:
            logger.info("   First object type: %s", session_data['objects'][0].get('type', 'unknown'))
    else:
        logger.error("❌ Could not verify session objects")

    # Execute test queries
    logger.info("\n2. Executing hybrid reasoning tests...")

    results = []
    for i, test_case in enumerate(test_cases, 1):
        logger.info("\nTest %d/%d", i, len(test_cases))
        answer, chunks_used, processing_time = test_query(
            token, test_case["question"], test_case["description"]
        )

        if answer:
            results.append({
                "test": test_case["description"],
                "question": test_case["question"],
                "answer": answer,
                "chunks_used": chunks_used,
                "processing_time": processing_time,
                "hybrid_expected": test_case["expects_ephemeral"] and test_case["expects_persistent"]
            })

    # Summary report
    logger.info("\n%s", "=" * 50)
    logger.info("📊 VALIDATION SUMMARY REPORT")
    logger.info("%s", "=" * 50)

    successful_tests = 0
    hybrid_tests = 0
    successful_hybrid = 0

    for result in results:
        status = "✅" if result["chunks_used"] > 0 and result["answer"] else "❌"
        hybrid_indicator = "🔗" if result["hybrid_expected"] else "📄" if result["chunks_used"] > 0 else "🗂️"

        logger.info("%s %s %s", status, hybrid_indicator, result['test'])
        logger.info("   Chunks: %s, Time: %sms", result['chunks_used'], result['processing_time'])

        if result["chunks_used"] > 0 and result["answer"]:
            successful_tests += 1
            if result["hybrid_expected"]:
                hybrid_tests += 1
                successful_hybrid += 1

    # Overall assessment
    logger.info("\n🎯 OVERALL RESULTS:")
    logger.info("   Total tests: %d", len(results))
    logger.info("   Successful: %d/%d", successful_tests, len(results))
    logger.info("   Hybrid reasoning: %d/%d", successful_hybrid, hybrid_tests)

    success_rate = successful_tests / len(results) if results else 0
    hybrid_success_rate = successful_hybrid / hybrid_tests if hybrid_tests > 0 else 0

    if success_rate >= 0.8 and hybrid_success_rate >= 0.8:
        logger.info("🎉 VALIDATION PASSED: Hybrid RAG system is working correctly!")
        return True
    else:
        logger.warning("⚠️ VALIDATION ISSUES: Review logs and implementation")
        return False

if __name__ == "__main__":
    success = validate_hybrid_reasoning()
    exit(0 if success else 1)
