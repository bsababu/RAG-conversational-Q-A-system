"""Deterministic agentic orchestration.

This module provides rule-driven planning that dispatches to safe deterministic
flows (verification, query analysis, object matching). It intentionally avoids
generative planning to prevent hallucination; instead it follows simple heuristics
and calls deterministic helpers.
"""
from typing import List, Dict, Any
import logging
from verification import verify_objects_against_chroma

logger = logging.getLogger(__name__)


def _classify_query(question: str) -> str:
    """Classify query type based on keywords (deterministic, no LLM)."""
    q = (question or "").lower()
    
    assessment_keywords = ["can i", "is this permitted", "will this comply", "does this", 
                          "measurement", "size", "area", "depth", "height", "width"]
    info_keywords = ["what does", "explain", "summary", "tell me", "rule", "guideline",
                     "threshold", "limit", "requirement"]
    
    assessment_score = sum(1 for kw in assessment_keywords if kw in q)
    info_score = sum(1 for kw in info_keywords if kw in q)
    
    if assessment_score > info_score:
        return "assessment"
    elif info_score > assessment_score:
        return "information"
    return "clarification"


def _analyze_objects(ephemeral_objects: List[Dict]) -> Dict[str, Any]:
    """Analyze object list structure and types."""
    if not ephemeral_objects:
        return {"count": 0, "types": [], "has_measurements": False}
    
    obj_types = {}
    has_measurements = False
    
    for obj in ephemeral_objects:
        obj_type = obj.get("type", "unknown")
        obj_types[obj_type] = obj_types.get(obj_type, 0) + 1
        
        if any(k in obj for k in ["start", "end", "points", "width", "height", "depth", "area"]):
            has_measurements = True
    
    return {
        "count": len(ephemeral_objects),
        "types": list(obj_types.keys()),
        "type_distribution": obj_types,
        "has_measurements": has_measurements
    }


def _match_objects_to_document(ephemeral_objects: List[Dict], collection) -> Dict[str, Any]:
    """Check which object types are mentioned in document."""
    if not ephemeral_objects:
        return {"matched": [], "unmatched": []}
    
    try:
        docs = []
        try:
            res = collection.get(include=["documents"]) or {}
            documents = res.get("documents", [])
            if isinstance(documents, list):
                for inner in documents:
                    if isinstance(inner, list):
                        docs.extend([d for d in inner if isinstance(d, str)])
        except Exception:
            docs = []
        
        corpus = "\n\n".join(docs).lower() if docs else ""
        
        matched = []
        unmatched = []
        
        for obj in ephemeral_objects:
            obj_type = (obj.get("type") or "").lower()
            if obj_type and obj_type in corpus:
                matched.append(obj_type)
            else:
                unmatched.append(obj_type)
        
        return {
            "matched": list(set(matched)),
            "unmatched": list(set(unmatched))
        }
    except Exception as e:
        logger.error(f"Error matching objects to document: {e}")
        return {"matched": [], "unmatched": []}


def plan_and_execute(question: str, ephemeral_objects: List[Dict], collection) -> Dict[str, Any]:
    """Deterministic planner that classifies query and takes appropriate action.
    
    Actions:
    - verify: Check ephemeral objects against document
    - analyze: Provide structural analysis of objects
    - classify: Determine query type and suggest next steps
    - none: Use /query endpoint for full RAG response
    """
    q = (question or "").lower()
    
    verify_keywords = ("verify", "check", "validate", "consistent", "consistency")
    if any(tok in q for tok in verify_keywords):
        issues = verify_objects_against_chroma(ephemeral_objects, collection=collection)
        return {
            "action": "verify",
            "issues": issues,
            "summary": f"Found {len(issues)} object(s) with potential issues"
        }
    
    analyze_keywords = ("how many", "count", "structure", "composition", "breakdown")
    if any(tok in q for tok in analyze_keywords) and ephemeral_objects:
        obj_analysis = _analyze_objects(ephemeral_objects)
        doc_match = _match_objects_to_document(ephemeral_objects, collection)
        return {
            "action": "analyze",
            "objects": obj_analysis,
            "document_match": doc_match,
            "summary": f"Objects: {obj_analysis['count']} total, {len(obj_analysis['types'])} types; {len(doc_match['matched'])} types mentioned in document"
        }
    
    classify_keywords = ("what type", "kind of", "type of query", "should i ask")
    if any(tok in q for tok in classify_keywords):
        query_type = _classify_query(question)
        return {
            "action": "classify",
            "query_type": query_type,
            "recommendation": f"This appears to be a {query_type} query. Use /query for detailed answer."
        }
    
    return {
        "action": "none",
        "recommendation": "Use /query endpoint for RAG response"
    }
