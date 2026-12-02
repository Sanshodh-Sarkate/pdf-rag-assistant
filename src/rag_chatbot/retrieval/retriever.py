from langchain_core.documents import Document
from rag_chatbot.database.vector_store import get_vector_store

RELEVANCE_THRESHOLD = 0.20


def retrieve_documents(
    query: str,
    knowledge_base_id: str = "default",
    k: int = 4,
) -> list[Document]:
    """Retrieve relevant documents from PGVector filtered by knowledge_base_id."""
    if not query or not query.strip():
        return []

    try:
        vector_store = get_vector_store()

        results = vector_store.similarity_search_with_relevance_scores(
            query=query,
            k=k,
            filter={"knowledge_base_id": knowledge_base_id},
        )

        relevant_documents = [
            doc for doc, score in results if score >= RELEVANCE_THRESHOLD
        ]

        print(f"Relevant Documents: {len(relevant_documents)}")
        return relevant_documents
    except Exception as e:
        print(f"Error retrieving documents for query '{query}': {e}")
        return []


if __name__ == "__main__":
    question = "What is the difference between Mode A (Local Desktop Edition) and Mode B (Server & Developer Edition)?"
    documents = retrieve_documents(question, knowledge_base_id="default")

    print(f"\nUser Question: {question}")
    print(f"Retrieved Documents: {len(documents)}")

    for i, document in enumerate(documents, start=1):
        print(f"\nResult: {i}")
        print("Source:", document.metadata.get("source"))
        print("Page:", document.metadata.get("page"))
        print("Content:", document.page_content[:300])
