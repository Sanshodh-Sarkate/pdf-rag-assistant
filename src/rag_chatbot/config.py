import json
import os
from pathlib import Path

from dotenv import load_dotenv


load_dotenv()

## This  check app mode local or server 
def get_app_mode() -> str:
    """Return 'local' (SQLite + Chroma) or 'server' (PostgreSQL + PGVector)."""
    return os.getenv("APP_MODE", "server").strip().lower()


def is_local_mode() -> bool:
    return get_app_mode() == "local"

# get or create dir for storing the file locally  
def get_data_dir() -> Path:
    """Folder where local SQLite DB, Chroma vectors, uploads, and config live."""
    # check first custom dir from env 
    custom_dir = os.getenv("RAG_DATA_DIR")
    # if not custom_dir then used home/ragchatbot 
    base = Path(custom_dir) if custom_dir else Path.home() / ".rag-chatbot"
    # create dir    
    base.mkdir(parents=True, exist_ok=True)
    return base


    ## This store the  user config application data 
def get_config_path() -> Path:
        return get_data_dir() / "config.json"


# This store the  local config data  
def load_local_config() -> dict:
    path = get_config_path()
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}        


def save_local_config(provider: str, api_key: str, model: str | None = None) -> dict:
    data = {
        "provider": provider.strip().lower(),
        "model": model.strip() if model else None,
        "api_key": api_key.strip(),
    }
    get_config_path().write_text(json.dumps(data, indent=2), encoding="utf-8")
    return data

