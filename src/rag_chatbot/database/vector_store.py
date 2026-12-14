import os
from dotenv import load_dotenv
from langchain_postgres import PGVector
from langchain_chroma import Chroma

from rag_chatbot.data_ingestion.embeddings import get_embedding_model

load_dotenv()

COLLECTION_NAME = "rag_documents"

from langchain_chroma import Chroma
from rag_chatbot.config import get_data_dir, is_local_mode

def get_vector_store():
    """Connect to Chroma (local mode) or PostgreSQL + PGVector (server mode)."""
    embedding_model = get_embedding_model()

    if is_local_mode():
        chroma_dir = get_data_dir() / "chroma"
        chroma_dir.mkdir(parents=True, exist_ok=True)
        return Chroma(
            collection_name=COLLECTION_NAME,
            embedding_function=embedding_model,
            persist_directory=str(chroma_dir),
        )

    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise ValueError("DATABASE_URL is missing from .env file")

    try:
        return PGVector(
            embeddings=embedding_model,
            collection_name=COLLECTION_NAME,
            connection=database_url,
            use_jsonb=True,
        )
    except Exception as e:
        raise RuntimeError(f"Failed to initialize PGVector store: {e}") from e

# Store into db  
def store_documents(chunks, knowledge_base_id: str = "default"):
    """Tag chunks with knowledge_base_id and store them in PGVector."""
    if not chunks:
        print("No document chunks to store.")
        return None

    try:
        for chunk in chunks:
            chunk.metadata["knowledge_base_id"] = knowledge_base_id

        vector_store = get_vector_store()
        inserted_ids = vector_store.add_documents(chunks)

        print(f"Successfully stored {len(inserted_ids)} chunks in PGVector.")
        return vector_store
    except Exception as e:
        raise RuntimeError(f"Failed to store documents in PGVector: {e}") from e


if __name__ == "__main__":
    from rag_chatbot.data_ingestion.pdf_loader import load_pdf_documents
    from rag_chatbot.data_ingestion.text_splitter import split_documents

    documents = load_pdf_documents()
    chunks = split_documents(documents)
    store_documents(chunks, knowledge_base_id="default")
