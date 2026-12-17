from langchain_core.documents import Document
from rag_chatbot.database.vector_store import get_vector_store
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS
RELEVANCE_THRESHOLD = 0.20
_OPTSTOPWORDS = {
    "what", "where", "when", "which", "who", "whom", "whose", "why", "how",
    "this", "that", "these", "those", "with", "from", "about", "into", "your",
    "have", "does", "will", "would", "could", "should", "there", "their", "give",
    "tell", "show", "find", "explain", "list",
}

# GET ALL STOPWORDS 
_STOPWORDS =  ENGLISH_STOP_WORDS | _OPTSTOPWORDS


# EXTRACT KEYWORDS AND REMOVE THE STOPWORDS 
def _extract_keywords(query: str) -> list[str]:
    words = [w.strip(".,?!:;\"'()[]{}").lower() for w in query.split()]
    return [w for w in words if len(w) >= 4 and w not in _STOPWORDS]

## RETRIVE DOUMENTS
def retrieve_documents(
    query: str,
    knowledge_base_id: str = "default",
    k: int = 8,
) -> list[Document]:
    """Retrieve unique relevant documents filtered by knowledge_base_id."""
    if not query or not query.strip():
        return []

    try:
        # VECTOR STORE 
        vector_store = get_vector_store()
        fetch_k = max(k * 5, 40)
          
    #      FETCH THE RESULT BASED ON KEYWORD MATCHING SCORES
        results = vector_store.similarity_search_with_relevance_scores(
            query=query,
            k=fetch_k,  
            filter={"knowledge_base_id": knowledge_base_id},
        )
         
        # KEYWORDS   sattva tech company
        keywords = _extract_keywords(query)
        seen_contents: set[str] = set()  ## AVOID THE DUPLICATION  USING SET
        candidates: list[tuple[float, Document]] = []

        for doc, score in results:
            # CHECK SCORE  
            if score < RELEVANCE_THRESHOLD:
                continue

            # REMOVE THE WHITESPACE  
            normalized = doc.page_content.strip()

            # IF THIS IN THE OUE SET  SO AVOID IT TO STORE 
            if normalized in seen_contents:
                continue

            # IF NOT ADD THIS  
            seen_contents.add(normalized)

            # convert into lower  
            text_lower = normalized.lower()

            # This check the how many kewords present in the  chuks 
            keyword_hits = sum(1 for kw in keywords if kw in text_lower)

            # then we  add the extra score to each word that present  in the  chunks 
            boosted_score = score + (0.15 * keyword_hits)

            # append the bostrap score and doc 
            candidates.append((boosted_score, doc))
        
        ## sort the highest to lower
        candidates.sort(key=lambda item: item[0], reverse=True)
        # start the loop and skip the score just take first 8 and return
        relevant_documents = [doc for _, doc in candidates[:k]]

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
