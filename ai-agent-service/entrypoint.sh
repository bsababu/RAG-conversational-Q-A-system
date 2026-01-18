#!/usr/bin/env bash
set -euo pipefail

LOG_PREFIX='[ai-agent-service:init]'
PDF_PATH=/app/data/document.pdf
SENTINEL=/app/.ingested

echo "$LOG_PREFIX starting init"

# If sentinel exists, skip
if [ -f "$SENTINEL" ]; then
  echo "$LOG_PREFIX sentinel present, skipping ingestion"
  exec "$@"
fi

# If no PDF, skip ingestion but continue
if [ ! -f "$PDF_PATH" ]; then
  echo "$LOG_PREFIX no PDF found at $PDF_PATH, skipping ingestion"
  exec "$@"
fi

echo "$LOG_PREFIX PDF found, checking ChromaDB for existing documents"

# Check collection count via small Python snippet
COL_COUNT=$(python - <<'PY'
import chromadb
from chromadb.config import Settings
try:
    c = chromadb.PersistentClient(path='./chroma_db', settings=Settings(anonymized_telemetry=False))
    coll = c.get_or_create_collection('permitted_development_rights')
    print(coll.count())
except Exception:
    # If the DB is inaccessible, print 0 so ingestion will try and likely fail with clearer logs
    print(0)
PY
)

echo "$LOG_PREFIX current collection count: ${COL_COUNT}"

if [ "$COL_COUNT" -gt 0 ]; then
  echo "$LOG_PREFIX collection non-empty, marking sentinel and skipping ingestion"
  touch "$SENTINEL"
  exec "$@"
fi

# Ensure OPENAI_API_KEY exists before attempting ingestion
if [ -z "${OPENAI_API_KEY:-}" ]; then
  echo "$LOG_PREFIX OPENAI_API_KEY not set — cannot run ingestion. Failing startup."
  exit 1
fi

echo "$LOG_PREFIX running ingestion for $PDF_PATH"
if python ingestion.py "$PDF_PATH"; then
  echo "$LOG_PREFIX ingestion succeeded, touching sentinel"
  touch "$SENTINEL"
  exec "$@"
else
  echo "$LOG_PREFIX ingestion failed — not starting service"
  exit 2
fi
