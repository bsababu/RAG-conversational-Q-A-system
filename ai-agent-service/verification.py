"""Verification utilities to conservatively check ephemeral objects against
persistent document text stored in the ChromaDB collection.

This implementation is intentionally conservative and deterministic: it performs
simple keyword/sub-string matching between object fields (type/name/label) and
document chunks retrieved from the provided collection. It avoids any LLM
inference to prevent hallucination.
"""
from typing import List, Dict, Optional
import logging

logger = logging.getLogger(__name__)


def _normalize(s: Optional[str]) -> str:
    return (s or "").strip().lower()


def verify_objects_against_chroma(objects: List[Dict], collection=None) -> List[Dict]:
    """Verify each object by checking whether any document chunk contains the
    object's type or label. Returns a list of issues; empty list means no issues found.
    """
    issues: List[Dict] = []

    if collection is None:
        raise ValueError("collection is required for verification")

    try:
        # Retrieve a reasonable sample of document chunks
        docs = []
        try:
            res = collection.get(include=["documents"]) or {}
            docs = []
            documents = res.get("documents", [])
            if isinstance(documents, list):
                for inner in documents:
                    if isinstance(inner, list):
                        docs.extend([d for d in inner if isinstance(d, str)])
        except Exception:
            docs = []

        corpus = "\n\n".join(docs).lower() if docs else ""

        for idx, obj in enumerate(objects):
            obj_type = _normalize(obj.get("type"))
            obj_label = _normalize(obj.get("label") or obj.get("name"))

            matched = False
            matched_snippet = None

            if obj_type and obj_type in corpus:
                matched = True
                matched_snippet = obj_type
            elif obj_label and obj_label in corpus:
                matched = True
                matched_snippet = obj_label

            if not matched:
                issues.append({
                    "index": idx,
                    "object": obj,
                    "issue": "no_supporting_text",
                    "reason": f"No document text contained object type/label: '{obj_type or obj_label}'"
                })

        return issues

    except Exception as e:
        logger.error(f"Verification error: {e}")
        raise
