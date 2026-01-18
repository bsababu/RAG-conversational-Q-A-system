"""
Ingestion Service - Isolated PDF processing
Processes PDF documents and creates embeddings in ChromaDB.
This is separate from the querying service to maintain isolation.
"""
import os
import logging
import sys
from pathlib import Path
import chromadb
from chromadb.config import Settings
from langchain_openai import OpenAIEmbeddings
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.document_loaders import PyPDFLoader
from typing import List

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='{"timestamp": "%(asctime)s", "level": "%(levelname)s", "service": "ingestion", "message": "%(message)s"}',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)

# Constants
VECTOR_DB_MAX_CHUNKS = 1000
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200

def ingest_pdf(pdf_path: str, collection_name: str = "permitted_development_rights"):
    """
    Ingest PDF document into ChromaDB.
    This function is isolated from the querying service.
    """
    logger.info(f"Starting ingestion of {pdf_path}")
    
    # Initialize ChromaDB
    try:
        chroma_client = chromadb.PersistentClient(
            path="./chroma_db",
            settings=Settings(anonymized_telemetry=False)
        )
    except TypeError as te:
        # Some chromadb installations may expose telemetry capture signature issues;
        # fall back to constructing without Settings as a defensive measure.
        logger.warning(f"Chroma client init telemetry issue: {te}; retrying without explicit Settings")
        try:
            chroma_client = chromadb.PersistentClient(path="./chroma_db")
        except Exception as e:
            logger.error(f"Failed to initialize ChromaDB client: {e}")
            raise

    # Get or create collection (protected against telemetry-related errors)
    try:
        collection = chroma_client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"}
        )
    except TypeError as te:
        logger.warning(f"ChromaDB get_or_create_collection telemetry issue: {te}; attempting get_collection")
        try:
            collection = chroma_client.get_collection(name=collection_name)
        except Exception as e:
            logger.error(f"Failed to get collection: {e}")
            raise
    
    # Check current chunk count
    current_count = collection.count()
    logger.info(f"Current chunks in collection: {current_count}")
    
    if current_count >= VECTOR_DB_MAX_CHUNKS:
        logger.warning(f"Collection at capacity ({current_count}/{VECTOR_DB_MAX_CHUNKS}). Consider clearing old data.")
        response = input("Continue anyway? (y/n): ")
        if response.lower() != 'y':
            logger.info("Ingestion cancelled")
            return
    
    # Load PDF
    try:
        loader = PyPDFLoader(pdf_path)
        documents = loader.load()
        logger.info(f"Loaded {len(documents)} pages from PDF")
    except Exception as e:
        logger.error(f"Failed to load PDF: {e}")
        raise
    
    # Split documents into chunks
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        length_function=len,
    )
    
    chunks = text_splitter.split_documents(documents)
    logger.info(f"Split into {len(chunks)} chunks")
    
    # Check if adding these chunks would exceed limit
    if current_count + len(chunks) > VECTOR_DB_MAX_CHUNKS:
        logger.warning(
            f"Adding {len(chunks)} chunks would exceed limit. "
            f"Truncating to {VECTOR_DB_MAX_CHUNKS - current_count} chunks"
        )
        chunks = chunks[:VECTOR_DB_MAX_CHUNKS - current_count]
    
    # Generate embeddings and store
    embeddings_model = OpenAIEmbeddings(
        model="text-embedding-3-small",
        openai_api_key=os.getenv("OPENAI_API_KEY")
    )
    
    # Extract texts and metadata
    texts = [chunk.page_content for chunk in chunks]
    metadatas = [
        {
            "source": pdf_path,
            "page": chunk.metadata.get("page", 0),
            "chunk_index": i
        }
        for i, chunk in enumerate(chunks)
    ]
    ids = [f"{Path(pdf_path).stem}_{i}" for i in range(len(chunks))]
    
    # Generate embeddings in batches
    logger.info("Generating embeddings...")
    try:
        embeddings_list = embeddings_model.embed_documents(texts)
        logger.info(f"Generated {len(embeddings_list)} embeddings")
    except Exception as e:
        logger.error(f"Failed to generate embeddings: {e}")
        raise
    
    # Add to collection with deduplication of existing ids
    try:
        existing_ids = set()
        try:
            # Try to fetch existing ids from collection
            existing_resp = collection.get(include=["ids"]) or {}
            # collection.get may return nested lists
            raw_ids = existing_resp.get("ids", [])
            for entry in raw_ids:
                if isinstance(entry, list):
                    existing_ids.update(entry)
                else:
                    existing_ids.add(entry)
        except Exception:
            # If get(ids) isn't supported, fall back to empty set
            existing_ids = set()

        new_ids = []
        new_texts = []
        new_metadatas = []
        new_embeddings = []

        for i, _id in enumerate(ids):
            if _id in existing_ids:
                logger.warning(f"Insert of existing embedding ID: {_id}")
                continue
            new_ids.append(_id)
            new_texts.append(texts[i])
            new_metadatas.append(metadatas[i])
            new_embeddings.append(embeddings_list[i])

        if new_ids:
            try:
                collection.add(
                    embeddings=new_embeddings,
                    documents=new_texts,
                    metadatas=new_metadatas,
                    ids=new_ids
                )
                logger.info(f"Successfully ingested {len(new_ids)} new chunks into ChromaDB")
            except TypeError as te:
                # Defensive: telemetry.capture signature mismatch sometimes surfaces as TypeError
                logger.warning(f"ChromaDB add telemetry issue: {te}; retrying add in safe mode")
                try:
                    collection.add(
                        embeddings=new_embeddings,
                        documents=new_texts,
                        metadatas=new_metadatas,
                        ids=new_ids
                    )
                except Exception as e:
                    logger.error(f"Failed to add to collection on retry: {e}")
                    raise
        else:
            logger.info("No new embeddings to add; skipping collection.add()")

        try:
            logger.info(f"Total chunks in collection: {collection.count()}")
        except Exception:
            pass

    except Exception as e:
        logger.error(f"Failed to add to collection: {e}")
        raise

if __name__ == "__main__":
    if len(sys.argv) < 2:
        logger.error("Usage: python ingestion.py <path_to_pdf>")
        sys.exit(1)

    pdf_path = sys.argv[1]
    if not os.path.exists(pdf_path):
        logger.error(f"PDF file not found: {pdf_path}")
        sys.exit(1)
    
    if not os.getenv("OPENAI_API_KEY"):
        logger.error("OPENAI_API_KEY environment variable not set")
        sys.exit(1)
    
    try:
        ingest_pdf(pdf_path)
        logger.info("Ingestion completed successfully")
    except Exception as e:
        logger.error(f"Ingestion failed: {e}")
        sys.exit(1)

