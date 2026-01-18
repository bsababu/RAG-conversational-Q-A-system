#!/bin/bash
# Helper script to ingest PDF into ChromaDB

PDF_PATH="./data/240213 Permitted Development Rights.pdf"

if [ ! -f "$PDF_PATH" ]; then
    echo "Error: PDF file not found at $PDF_PATH"
    echo "Please ensure the PDF is in the parent directory"
    exit 1
fi

echo "Ingesting PDF: $PDF_PATH"
docker-compose exec ai-agent-service python ingestion.py /app/data/document.pdf

if [ $? -eq 0 ]; then
    echo "Ingestion completed successfully!"
else
    echo "Ingestion failed. Check logs: docker-compose logs ai-agent-service"
    exit 1
fi

