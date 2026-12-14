import os
from dotenv import load_dotenv

from rag_chatbot.config import is_local_mode, load_local_config

load_dotenv()
# This is the default model  
DEFAULT_MODELS = {
    "groq": "openai/gpt-oss-20b",
    "openai": "gpt-4o-mini",
    "gemini": "gemini-3.5-flash-lite",
    "huggingface": "HuggingFaceH4/zephyr-7b-beta",
}

# get model and config the llm connection  
def get_llm(
    provider: str | None = None,
    model: str | None = None,
    api_key: str | None = None,
    temperature: float = 0.0,
    streaming: bool = True,
):
    """Return a configured LLM instance based on provider, model, and API key."""
    local_cfg = load_local_config() if is_local_mode() else {}
    selected_provider = (
        provider or local_cfg.get("provider") or os.getenv("LLM_PROVIDER", "groq")
    ).lower()
    selected_model = (
        model
        or local_cfg.get("model")
        or os.getenv("LLM_MODEL")
        or DEFAULT_MODELS.get(selected_provider)
    )
    resolved_api_key = api_key or local_cfg.get("api_key")

   ## if select the  GROQ
    if selected_provider == "groq":
        from langchain_groq import ChatGroq

        key = resolved_api_key or os.getenv("GROQ_API_KEY")
        if not key:
            raise ValueError("GROQ_API_KEY is missing")
        return ChatGroq(
            model=selected_model,
            temperature=temperature,
            groq_api_key=key,
            streaming=streaming,
        )

    if selected_provider == "openai":
        from langchain_openai import ChatOpenAI

        key = resolved_api_key or os.getenv("OPENAI_API_KEY")
        if not key:
            raise ValueError("OPENAI_API_KEY is missing")
        return ChatOpenAI(
            model=selected_model,
            temperature=temperature,
            api_key=key,
            streaming=streaming,
        )

    if selected_provider == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI

        key = resolved_api_key or os.getenv("GEMINI_API_KEY")
        if not key:
            raise ValueError("GEMINI_API_KEY is missing")
        return ChatGoogleGenerativeAI(
            model=selected_model,
            temperature=temperature,
            google_api_key=key,
        )

    if selected_provider == "huggingface":
        from langchain_huggingface import ChatHuggingFace, HuggingFaceEndpoint

        key = resolved_api_key or os.getenv("HUGGINGFACEHUB_API_TOKEN")
        if not key:
            raise ValueError("HUGGINGFACEHUB_API_TOKEN is missing")
        endpoint = HuggingFaceEndpoint(
            repo_id=selected_model,
            huggingfacehub_api_token=key,
            temperature=max(temperature, 0.01),
        )
        return ChatHuggingFace(llm=endpoint)

    raise ValueError(f"Unsupported LLM provider: {selected_provider}")


if __name__ == "__main__":
    import os  
    from  dotenv  import  load_dotenv
    load_dotenv()
    api_key = os.getenv('GEMINI_API_KEy')
    llm = get_llm("gemini" , "gemini-3.5-flash-lite" ,api_key , 0 ,  True )
    for chunk in llm.stream("In one sentence, what is RAG?"):
        print(chunk.content, end="", flush=True)
    print()