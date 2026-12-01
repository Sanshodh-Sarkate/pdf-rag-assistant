import os  
from dotenv  import  load_dotenv
from langchain_groq import ChatGroq
load_dotenv()
# model  define  with groq  
def get_llm():
    groq_api_key = os.getenv('GROQ_API_KEY')
    if not groq_api_key:
        raise ValueError("GROQ_API_KEY is missing from .env file")

    try:
        llm = ChatGroq(model="open  ai/gpt-oss-20b", temperature=0, groq_api_key=groq_api_key)
        return llm
    except Exception as e:
        raise RuntimeError(f"Failed to initialize ChatGroq LLM: {e}") from e 


if __name__ == "__main__":
    llm = get_llm()

    response = llm.invoke("What is Retrieval Augmented Generation?")

    print(response.content)
 