import multiprocessing
import os
import sys
from pathlib import Path

import uvicorn

# this main.py is used for the  running the app  localy  inside the exe file
def main() -> None:
   
    multiprocessing.freeze_support()

    # Force local desktop mode (SQLite + Chroma 
    os.environ["APP_MODE"] = "local"

	## here we add the src list in the python sercheble list  
    src_dir = Path(__file__).resolve().parent / "src"
    if src_dir.exists() and str(src_dir) not in sys.path:
        sys.path.insert(0, str(src_dir))
 
    from rag_chatbot.API.main import app

    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="info")


if __name__ == "__main__":
    main()