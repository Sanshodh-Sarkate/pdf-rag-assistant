# Track A — Complete Windows Desktop `.exe` Implementation Documentation

> **Project:** Reusable RAG Chatbot (`pdf-rag-assistant`)  
> **Scope:** Track A Only — Standalone Windows Desktop Application (`.exe`)  
> **Current Branch:** `feat/local-mode-backend` (includes merged PR `#31` from `feat/local-setup-ui`, plus local Track A Step A3/A4 work)

---

## 1. Executive Summary & Current Status

Track A converts the React + FastAPI + LangChain RAG Chatbot from a developer/server stack (requiring Python, virtual environments, PostgreSQL, and `pgvector`) into a **standalone Windows desktop application** (`Reusable-RAG-Chatbot-Setup.exe`). End users install it via a standard Windows wizard and run it with zero manual setup—using local **SQLite**, **ChromaDB**, and their own LLM API key stored in `~/.rag-chatbot/`.

### Track A Implementation Status

| Stage | Sub-step | Status | Key Deliverables Verified in Repo |
| :--- | :--- | :--- | :--- |
| **A1** | Local Mode Backend | **Completed** | `config.py`, `models.py` (SQLite), `vector_store.py` (Chroma), `auth_middleware.py` (`local` bypass), `llm.py`, `routes/setup.py` |
| **A2** | React Setup Wizard & Floating UI | **Completed** | `SetupWizardPage.jsx`, `FloatingOnlyPage.jsx`, `client.js`, `AuthContext.jsx`, `App.jsx` |
| **A3** | Part 1 — Backend & Frontend Prep | **Completed** | `knowledge_base.py` (`_get_upload_dir()`), `run_local_backend.py`, `frontend/vite.config.js` (`base: './'`), `frontend/dist/` |
| **A3** | Part 2 — PyInstaller Packaging | **Completed** | `desktop/backend/rag-backend/rag-backend.exe` + `_internal/`, `rag-backend.spec`, `.gitignore` |
| **A3** | Part 3 — Electron Desktop Shell | **Completed** | `desktop/package.json`, `desktop/main.js`, `desktop/node_modules/electron/` |
| **A3** | Part 4 — Integration Testing | **Partially Completed** | `npm start` launched Electron cleanly; full end-to-end UI/upload/chat/tray checklist ready for final sign-off |
| **A4** | `electron-builder` NSIS Installer | **Completed** | `desktop/package.json` (`build` + `nsis`), `desktop/dist/Reusable-RAG-Chatbot-Setup.exe` (`397,552,970` bytes) |
| **A4** | Installed App Testing | **Pending** | Install & run `Reusable-RAG-Chatbot-Setup.exe` from Program Files / Start Menu |
| **A4** | GitHub Releases & Landing Page | **Pending** | Upload `.exe` to GitHub Releases; create `landing/index.html` with download button |

---

## 2. Stage A1 — Local Mode Backend

### 2.1 Why Stage A1 Was Needed
In server mode, the backend requires a running PostgreSQL + `pgvector` database and JWT user accounts (`users` table). Non-technical desktop users cannot install PostgreSQL or manage database migrations. Stage A1 adds `APP_MODE=local` so the exact same FastAPI codebase runs completely offline/locally for data storage while keeping server mode intact when `APP_MODE=server`.

### 2.2 Local Mode Configuration & Data Directory (`src/rag_chatbot/config.py`)
`src/rag_chatbot/config.py` controls mode detection and local user-data storage:
- **`get_app_mode()`**: Reads `APP_MODE` from environment (defaults to `"server"`).
- **`is_local_mode()`**: Returns `True` when `get_app_mode() == "local"`.
- **`get_data_dir()`**: Resolves `RAG_DATA_DIR` if set, otherwise defaults to `Path.home() / ".rag-chatbot"` (on Windows: `C:\Users\<username>\.rag-chatbot`). Creates the directory automatically with `mkdir(parents=True, exist_ok=True)`.
- **`get_config_path()` / `load_local_config()` / `save_local_config()`**: Reads and writes `config.json` inside `get_data_dir()` containing `provider`, `model`, and `api_key`.

### 2.3 SQLite Database Integration (`src/rag_chatbot/database/models.py`)
In `get_engine()`:
- When `is_local_mode()` is `True`, SQLAlchemy connects to `sqlite:///{get_data_dir() / "app.db"}` with `check_same_thread=False`.
- It immediately calls `Base.metadata.create_all(bind=_engine)` so all 6 tables (`knowledge_bases`, `sources`, `chat_sessions`, `chat_messages`, `api_keys`, `users`) are auto-created on first launch without requiring Alembic.

### 2.4 ChromaDB Vector Storage Integration (`src/rag_chatbot/database/vector_store.py`)
In `get_vector_store()`:
- When `is_local_mode()` is `True`, it creates `get_data_dir() / "chroma"` and returns a persistent `langchain_chroma.Chroma` instance (`collection_name="rag_documents"`, `embedding_function=embedding_model`, `persist_directory=str(chroma_dir)`).
- `retrieve_documents()` in `src/rag_chatbot/retrieval/retriever.py` calls `get_vector_store().similarity_search_with_relevance_scores(...)` with `filter={"knowledge_base_id": knowledge_base_id}` and `RELEVANCE_THRESHOLD = 0.20`, working identically against both ChromaDB and PGVector.

### 2.5 Local Mode Authentication Handling (`src/rag_chatbot/API/middleware/auth_middleware.py`)
In `get_current_user_id()`:
- Checks `if is_local_mode() or not auth_enabled: return "local"`.
- Every knowledge-base and chat route automatically scopes records to `owner_id = "local"` without requiring a JWT token or login screen.

### 2.6 LLM Configuration Fallback (`src/rag_chatbot/chains/llm.py`)
In `get_llm()`:
- Loads `local_cfg = load_local_config() if is_local_mode() else {}`.
- Resolves `selected_provider`, `selected_model`, and `resolved_api_key` in priority order: explicit request parameter -> `config.json` -> `.env` environment variable -> `DEFAULT_MODELS`.
- Supports `groq`, `openai`, `gemini`, and `huggingface`.

### 2.7 Setup APIs (`src/rag_chatbot/API/routes/setup.py` & `src/rag_chatbot/API/main.py`)
`setup.router` (prefix `/api/setup`) is registered in `src/rag_chatbot/API/main.py` alongside `CORSMiddleware` (`allow_origins=["*"]`) and `/health`:
- **`GET /api/setup/status`**: Returns `app_mode`, `auth_enabled` (`False` in local mode), `configured` (`bool(cfg.get("api_key"))` in local mode), `provider`, and `model`.
- **`POST /api/setup/save`**: Accepts `LocalSetupRequest` (`provider`, `api_key`, optional `model`), invokes `get_llm(..., streaming=False).invoke("Say OK")` to validate the key live, and saves it to `~/.rag-chatbot/config.json` via `save_local_config()`.

---

## 3. Stage A2 — React Setup Wizard & Floating Interface

### 3.1 API Client Updates (`frontend/src/api/client.js`)
- `API_URL` defaults to `http://127.0.0.1:8000` (`import.meta.env.VITE_API_URL || "http://127.0.0.1:8000"`).
- Added `getSetupStatus()` (`GET /api/setup/status`) and `saveLocalSetup({ provider, model, api_key })` (`POST /api/setup/save`) using `apiRequest()`.

### 3.2 Local Auth Bypass (`frontend/src/context/AuthContext.jsx`)
- `AuthProvider({ children, localMode = false })` initializes `user` to `{ id: "local", name: "Local User" }` and `loading` to `false` when `localMode` is `true`, skipping `getMe()` and JWT `localStorage` checks.

### 3.3 First-Run Setup Wizard (`frontend/src/pages/SetupWizardPage.jsx`)
- Renders a clean form for **LLM Provider** (`groq`, `openai`, `gemini`, `huggingface`), **Model (optional)**, and **API Key**.
- Submits via `saveLocalSetup()`. On success, invokes `onComplete()`, transitioning the user straight to `DashboardPage`.

### 3.4 Floating-Only Window View (`frontend/src/pages/FloatingOnlyPage.jsx`)
- Sets `document.body.style.background = "transparent"` so Electron's frameless transparent window has no opaque rectangle around the floating button/chatbox.
- Fetches `listKnowledgeBases()` and renders `<FloatingChatWidget />` inside a `100vw x 100vh` transparent container.

### 3.5 Application Routing (`frontend/src/App.jsx`)
- Checks `new URLSearchParams(window.location.search).get("mode") === "floating"`:
  - If `true`, immediately renders `<FloatingOnlyPage />` (skipping setup status checks).
  - Otherwise, calls `getSetupStatus()`:
    - If `app_mode === "local"` and `!setupStatus.configured`, renders `<SetupWizardPage />`.
    - Otherwise, wraps `<MainView localMode={isLocal} />` in `<AuthProvider localMode={isLocal}>`, rendering `<DashboardPage />` directly in local mode (bypassing `<LoginPage />`).

---

## 4. Stage A3 — PyInstaller & Electron Desktop Application

### Part 1 — Backend Preparation & Frontend Build

#### 1. Desktop-Safe Upload Path (`src/rag_chatbot/API/routes/knowledge_base.py`)
Previously, `knowledge_base.py` used a hardcoded relative `UPLOAD_DIR = Path("data/uploads")`. When installed in `C:\Program Files\...`, a packaged `.exe` cannot write to its own install directory.
We replaced it with `_get_upload_dir()`:

```python
def _get_upload_dir() -> Path:
    """Return local user-data uploads dir in local mode, or ./data/uploads in server mode."""
    base = get_data_dir() / "uploads" if is_local_mode() else Path("data/uploads")
    base.mkdir(parents=True, exist_ok=True)
    return base
```

And updated `upload_file()` to use `kb_dir = _get_upload_dir() / kb_id`. In local mode, uploaded PDFs/DOCX/TXT/MD files are saved to `~/.rag-chatbot/uploads/<kb_id>/`.

#### 2. Local Backend Entrypoint (`run_local_backend.py`)
Created at the repository root to serve as the PyInstaller entry script:

```python
import multiprocessing
import os
import sys
from pathlib import Path

import uvicorn

def main() -> None:
    # Required for PyInstaller on Windows to avoid spawning duplicate processes
    multiprocessing.freeze_support()

    # Force local desktop mode (SQLite + Chroma + ~/.rag-chatbot)
    os.environ["APP_MODE"] = "local"

    src_dir = Path(__file__).resolve().parent / "src"
    if src_dir.exists() and str(src_dir) not in sys.path:
        sys.path.insert(0, str(src_dir))

    # Import app object directly (PyInstaller needs the object, not a string + reload)
    from rag_chatbot.API.main import app

    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="info")

if __name__ == "__main__":
    main()
```

- **`multiprocessing.freeze_support()`**: Prevents Windows PyInstaller executables from infinitely respawning subprocesses.
- **`os.environ["APP_MODE"] = "local"`**: Set *before* importing `rag_chatbot.API.main` so all modules (`config.py`, `models.py`, `vector_store.py`) initialize in local mode.
- **`sys.path.insert(0, str(src_dir))`**: Ensures `src/rag_chatbot` is importable when running directly from source (`python run_local_backend.py`).
- **`uvicorn.run(app, ...)`**: Passes the imported FastAPI `app` object directly rather than a module string (`"rag_chatbot.API.main:app"`), which is required for frozen PyInstaller binaries.

#### 3. Relative Frontend Asset Paths (`frontend/vite.config.js`)
Added `base: './'` so Vite generates relative `./assets/...` references instead of `/assets/...`, allowing Electron to load `frontend/dist/index.html` over the `file://` protocol:

```javascript
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  base: './',
  plugins: [react()],
})
```

---

### Part 2 — PyInstaller Packaging (`rag-backend.exe`)

1. **Why PyInstaller + `--onedir`:**
   - End users do not have Python, `.venv`, or `uv` installed.
   - `--onedir` places `rag-backend.exe` alongside `_internal/` (DLLs and Python libraries), allowing startup in ~1–2 seconds. By contrast, `--onefile` would extract hundreds of megabytes (`torch`, `transformers`, `chromadb`, `onnxruntime`) into `%TEMP%` on every launch.
2. **Explicit Collection Flags:**
   - `--paths src`: Resolves `rag_chatbot.*` imports.
   - `--collect-all chromadb`, `--collect-all sentence_transformers`, `--collect-all langchain_chroma`: Copies internal migrations, data files, and native extensions missed by static analysis.
   - `--collect-submodules uvicorn`, `--collect-submodules pydantic`: Ensures dynamic protocol/loop/validator imports are included.
   - `--hidden-import sqlalchemy.dialects.sqlite`, `langchain_groq`, `langchain_openai`, `langchain_google_genai`, `langchain_huggingface`, `pypdf`, `docx2txt`, `bs4`: Includes providers and loaders imported lazily inside functions.
3. **Output:**
   - `desktop/backend/rag-backend/rag-backend.exe` and `desktop/backend/rag-backend/_internal/`.
   - `rag-backend.spec` generated at root (ignored via `.gitignore`).

---

### Part 3 — Electron Desktop Application (`desktop/`)

1. **`.gitignore` Additions:**
   Added `desktop/backend/`, `desktop/node_modules/`, `desktop/dist/`, and `*.spec` to `.gitignore` so large binaries and dependencies are not committed to Git.

2. **`desktop/package.json`:**
   Configures Electron (`^35.0.0`), `electron-builder` (`^26.0.12`), `"main": "main.js"`, `"start": "electron ."`, and `"dist": "electron-builder --win"`.

3. **`desktop/main.js` Internals:**
   - **Path Resolution:**
     - `getBackendExePath()`: Returns `resources/backend/rag-backend/rag-backend.exe` when `app.isPackaged` is `true`, or `desktop/backend/rag-backend/rag-backend.exe` in development.
     - `getFrontendIndexPath()`: Returns `resources/frontend/index.html` when `app.isPackaged` is `true`, or `../frontend/dist/index.html` in development.
   - **Backend Lifecycle:**
     - `checkHealth()` / `waitForBackend(30000)`: Polls `http://127.0.0.1:8000/health` every `500ms` (up to `30s`).
     - `startBackend()`: Checks if port `8000` is already healthy; otherwise spawns `rag-backend.exe` with `windowsHide: true` and `stdio: "ignore"` so no console window flashes.
     - `stopBackend()`: Uses `taskkill /pid <pid> /T /F` on Windows (`execSync`) to terminate `rag-backend.exe` and any child processes cleanly.
   - **Windows:**
     - `createMainWindow()`: `1200x800` `BrowserWindow` (`contextIsolation: true`, `nodeIntegration: false`) loading `index.html`. Closing hides it to the System Tray unless `isQuitting` is `true`.
     - `createFloatingWindow()`: `420x620` frameless (`frame: false`), transparent (`transparent: true`), `alwaysOnTop: true`, `skipTaskbar: true`, initially hidden (`show: false`), loading `index.html` with `{ query: { mode: "floating" } }`.
   - **System Tray & Global Shortcut:**
     - `createTray()`: Creates a `Tray` icon (`nativeImage.createEmpty()`) with menu items **Open Dashboard**, **Toggle Floating Chat (Ctrl+Shift+Space)**, and **Quit**.
     - `globalShortcut.register("CommandOrControl+Shift+Space", toggleFloatingWindow)` toggles the floating window from any Windows application.
   - **App Lifecycle:**
     - `app.whenReady()` starts the backend, creates both windows + tray, and registers the shortcut.
     - `app.on("before-quit")` sets `isQuitting = true`, unregisters shortcuts, and calls `stopBackend()`.
     - `app.on("window-all-closed")` intentionally stays open so the app remains accessible in the System Tray.

---

### Part 4 — Integration Testing Checklist

| Test Case | Verification Steps | Status |
| :--- | :--- | :--- |
| Electron Launch | Run `npm start` inside `desktop/` | **Verified** |
| Setup Wizard | First launch with no `~/.rag-chatbot/config.json` prompts for provider/key and saves it | Ready to verify |
| Dashboard Navigation | Subsequent launches go directly to `DashboardPage` without login | Ready to verify |
| PDF Upload & Local Storage | Upload a PDF; verify file appears in `~/.rag-chatbot/uploads/<kb_id>/` | Ready to verify |
| ChromaDB Ingestion & RAG Chat | Wait for `ready` status; ask a question and verify grounded answer + citations | Ready to verify |
| Floating Chat & Global Hotkey | Press `Ctrl+Shift+Space` to show/hide transparent `?mode=floating` window | Ready to verify |
| System Tray & Clean Shutdown | Right-click Tray -> **Quit**; confirm `rag-backend.exe` is no longer running | Ready to verify |

---

## 5. Stage A4 — Windows EXE Installer & Distribution

### 5.1 Completed in Stage A4
1. **Installed `electron-builder` (`^26.0.12`)** in `desktop/package.json`.
2. **Configured `build` in `desktop/package.json`:**
   - `"files": ["main.js"]` prevents duplicating `desktop/backend/` inside `resources/app.asar`.
   - `"extraResources"` copies `backend/rag-backend` -> `resources/backend/rag-backend` and `../frontend/dist` -> `resources/frontend`, matching `getBackendExePath()` and `getFrontendIndexPath()` in `desktop/main.js`.
   - `"win"` targets 64-bit `"nsis"` with `"oneClick": false`, `"allowToChangeInstallationDirectory": true`, Desktop/Start Menu shortcuts, and `"artifactName": "Reusable-RAG-Chatbot-Setup.exe"`.
3. **Generated the Windows Installer:**
   - Running `npm run dist` inside `desktop/` produced `desktop/dist/Reusable-RAG-Chatbot-Setup.exe` (`397,552,970` bytes / ~379 MB).

### 5.2 Pending in Stage A4
1. **Installed Application Testing (Pending):**
   - Run `desktop\dist\Reusable-RAG-Chatbot-Setup.exe`, install to Windows, launch from the Desktop/Start Menu shortcut, and verify full end-to-end functionality outside the dev workspace.
2. **GitHub Releases Publishing (Pending):**
   - Create a GitHub Release (e.g. `v0.1.0`) and attach `Reusable-RAG-Chatbot-Setup.exe`.
3. **Landing Page Creation (`landing/index.html`) (Pending):**
   - Create `landing/index.html` with a download button pointing to `https://github.com/<owner>/RAG_ChatBot/releases/latest/download/Reusable-RAG-Chatbot-Setup.exe` and deploy it (e.g. GitHub Pages / Vercel).

---

## 6. Complete Windows PowerShell Command Reference

> Commands are grouped by **Actually Executed** vs **Planned / Reference**.

### 6.1 Actually Executed Commands

| Step | Directory | Command | Purpose & Expected Output |
| :--- | :--- | :--- | :--- |
| Git branch | `RAG_ChatBot` | `git checkout -b feat/electron-desktop-app` | Creates/switches to Track A desktop branch |
| Local backend test | `RAG_ChatBot` | `.\.venv\Scripts\python.exe run_local_backend.py` | Starts FastAPI in `APP_MODE=local` on `http://127.0.0.1:8000` |
| Frontend build | `RAG_ChatBot\frontend` | `npm run build` | Compiles React app into `frontend/dist/` with `base: './'` |
| Install PyInstaller | `RAG_ChatBot` | `uv pip install --python .\.venv\Scripts\python.exe pyinstaller` | Installs `pyinstaller.exe` into `.venv\Scripts\` |
| Package backend | `RAG_ChatBot` | `.\.venv\Scripts\pyinstaller.exe --noconfirm --onedir --name rag-backend --distpath desktop/backend --paths src --collect-all chromadb --collect-all sentence_transformers --collect-all langchain_chroma --collect-submodules uvicorn --collect-submodules pydantic --hidden-import sqlalchemy.dialects.sqlite --hidden-import langchain_groq --hidden-import langchain_openai --hidden-import langchain_google_genai --hidden-import langchain_huggingface --hidden-import pypdf --hidden-import docx2txt --hidden-import bs4 run_local_backend.py` | Builds `desktop/backend/rag-backend/rag-backend.exe` |
| Test backend `.exe` | `RAG_ChatBot` | `.\desktop\backend\rag-backend\rag-backend.exe` | Verifies frozen backend starts on `http://127.0.0.1:8000` |
| Install Electron | `RAG_ChatBot\desktop` | `npm install` | Installs `electron` and dependencies in `desktop/node_modules/` |
| Fix Electron zip (Node 26) | `RAG_ChatBot` | `Expand-Archive -Path "$env:LOCALAPPDATA\electron\Cache\...\electron-v35.7.5-win32-x64.zip" -DestinationPath "desktop\node_modules\electron\dist" -Force` | Extracts `electron.exe` when `extract-zip` exited silently under Node v26.3.0 |
| Run Electron dev | `RAG_ChatBot\desktop` | `npm start` | Launches Electron with `rag-backend.exe` + `frontend/dist/` |
| Install electron-builder | `RAG_ChatBot\desktop` | `npm install --save-dev electron-builder` | Adds `electron-builder` to `desktop/package.json` |
| Build `.exe` installer | `RAG_ChatBot\desktop` | `npm run dist` | Generates `desktop/dist/Reusable-RAG-Chatbot-Setup.exe` |

### 6.2 Planned / Reference Commands

| Step | Directory | Command | Purpose |
| :--- | :--- | :--- | :--- |
| Dependency check | `RAG_ChatBot` | `.\.venv\Scripts\python.exe -m pip check` / `uv pip check` | Verifies no broken Python package dependencies before packaging |
| Package inspection | `RAG_ChatBot` | `uv pip show pyinstaller chromadb langchain-chroma` | Inspects installed package versions |
| API health check | Any | `Invoke-RestMethod http://127.0.0.1:8000/health` | Confirms `status: ok` |
| Setup status check | Any | `Invoke-RestMethod http://127.0.0.1:8000/api/setup/status` | Confirms `app_mode: local` and `auth_enabled: False` |
| Stop port 8000 conflict | Any | `Get-NetTCPConnection -LocalPort 8000 -State Listen \| Select-Object OwningProcess` then `Stop-Process -Id <PID> -Force` | Frees port `8000` if an old `uvicorn` process is running |
| Commit Track A | `RAG_ChatBot` | `git add . ; git commit -m "feat: package standalone Windows desktop app"` | Commits Track A desktop files (ignored binaries stay untracked) |

---

## 7. Complete Folder Structure

```text
RAG_ChatBot/
├── .gitignore                                # Ignores .venv, .env, desktop/backend/, desktop/node_modules/, desktop/dist/, *.spec
├── run_local_backend.py                      # PyInstaller entrypoint forcing APP_MODE=local on 127.0.0.1:8000
├── rag-backend.spec                          # Generated PyInstaller spec (git-ignored)
├── src/rag_chatbot/
│   ├── config.py                             # APP_MODE, get_data_dir() (~/.rag-chatbot), config.json helpers
│   ├── API/
│   │   ├── main.py                           # FastAPI app, CORSMiddleware, /health, setup/kb/chat/auth routers
│   │   ├── middleware/auth_middleware.py     # Returns "local" user when is_local_mode() is True
│   │   └── routes/
│   │       ├── setup.py                      # GET /api/setup/status, POST /api/setup/save
│   │       ├── knowledge_base.py             # _get_upload_dir() -> ~/.rag-chatbot/uploads in local mode
│   │       └── chat.py                       # /api/chat and /api/chat/stream SSE endpoints
│   ├── chains/llm.py                         # Reads provider/model/api_key from config.json in local mode
│   ├── database/
│   │   ├── models.py                         # SQLite engine + auto create_all() in local mode
│   │   └── vector_store.py                   # Persistent Chroma vector store in local mode
│   └── retrieval/retriever.py                # Similarity search filtered by knowledge_base_id
├── frontend/
│   ├── vite.config.js                        # Configured with base: './' for file:// loading in Electron
│   ├── dist/                                 # Production build (index.html, assets/*.js, assets/*.css)
│   └── src/
│       ├── App.jsx                           # Routes ?mode=floating vs SetupWizardPage vs DashboardPage
│       ├── api/client.js                     # API client + getSetupStatus() + saveLocalSetup()
│       ├── context/AuthContext.jsx           # localMode user bypass
│       └── pages/
│           ├── SetupWizardPage.jsx           # First-run LLM provider & API key wizard
│           └── FloatingOnlyPage.jsx          # Transparent ?mode=floating wrapper for FloatingChatWidget
├── desktop/
│   ├── package.json                          # Electron + electron-builder + NSIS build config
│   ├── main.js                               # Spawns/stops rag-backend.exe, windows, tray, Ctrl+Shift+Space
│   ├── backend/rag-backend/                  # PyInstaller --onedir output (git-ignored)
│   │   ├── rag-backend.exe                   # Standalone FastAPI/Uvicorn executable
│   │   └── _internal/                        # Bundled Python runtime, DLLs, and packages
│   └── dist/                                 # electron-builder output (git-ignored)
│       ├── Reusable-RAG-Chatbot-Setup.exe    # Final Windows NSIS installer (~379 MB)
│       └── win-unpacked/                     # Unpacked Electron app directory
└── landing/                                  # [PENDING] Static download website
    └── index.html                            # [PENDING] Landing page linking to GitHub Releases .exe

User Runtime Data Directory (Windows):
C:\Users\<username>\.rag-chatbot\
├── app.db                                    # Auto-created SQLite database
├── config.json                               # Saved LLM provider, model, and API key
├── chroma/                                   # Persistent ChromaDB vector embeddings
└── uploads/<kb_id>/                          # Uploaded PDF/DOCX/TXT/MD source files
```

---

## 8. Architecture & Workflow Diagrams

### 8.1 Application Startup Flow
```mermaid
flowchart TD
    Launch["User Launches Desktop App"] --> Spawn["Electron main.js spawns rag-backend.exe"]
    Spawn --> Health["Poll GET http://127.0.0.1:8000/health"]
    Health -->|Ready 200 OK| Win["Create Main Window (frontend/dist/index.html)"]
    Health -->|Timeout 30s| Err["Show Startup Failed Dialog & Quit"]
    Win --> Status["Frontend calls GET /api/setup/status"]
    Status -->|"configured: false"| Wizard["Render SetupWizardPage"]
    Status -->|"configured: true"| Dash["Render DashboardPage (AuthContext localMode=true)"]
```

### 8.2 First-Time Setup Wizard Flow
```mermaid
flowchart LR
    Wizard["SetupWizardPage Form"] -->|"POST /api/setup/save"| Route["routes/setup.py"]
    Route --> TestLLM["get_llm().invoke('Say OK')"]
    TestLLM -->|Invalid Key| Error["Return HTTP 400 Error"]
    TestLLM -->|Valid Key| Save["save_local_config() -> ~/.rag-chatbot/config.json"]
    Save --> Done["onComplete() -> Switch to DashboardPage"]
```

### 8.3 Local Configuration Flow
```mermaid
flowchart TD
    Env["run_local_backend.py sets APP_MODE=local"] --> Config["config.py: is_local_mode() == True"]
    Config --> Dir["get_data_dir() -> ~/.rag-chatbot/"]
    Dir --> DB["models.py: SQLite app.db + create_all()"]
    Dir --> Vec["vector_store.py: ChromaDB chroma/"]
    Dir --> Cfg["llm.py: load_local_config() from config.json"]
    Dir --> Up["knowledge_base.py: uploads/"]
```

### 8.4 Document Upload and Ingestion Flow
```mermaid
sequenceDiagram
    participant UI as DashboardPage / SourcePanel
    participant API as POST /api/knowledge-bases/{kb_id}/upload
    participant FS as ~/.rag-chatbot/uploads/{kb_id}
    participant BG as Background Task
    participant VS as ChromaDB (~/.rag-chatbot/chroma)

    UI->>API: Upload PDF/DOCX/TXT/MD
    API->>FS: Save file via _get_upload_dir()
    API-->>UI: 202 Accepted (status: processing)
    API->>BG: _process_source_in_background()
    BG->>BG: load_source() + split_documents()
    BG->>VS: add_documents(batch) in batches of 20
    BG->>API: Update Source status = ready
```

### 8.5 RAG Question-Answering Flow
```mermaid
flowchart TD
    Ask["User sends question"] --> ChatAPI["POST /api/chat/stream"]
    ChatAPI --> SaveUser["Save user message to SQLite app.db"]
    ChatAPI --> Chain["create_rag_chain(kb_id)"]
    Chain --> Ret["retrieve_documents() -> ChromaDB (score >= 0.20)"]
    Ret --> LLM["get_llm() using ~/.rag-chatbot/config.json"]
    LLM -->|SSE token events| Stream["Stream answer to UI"]
    Stream --> SaveAI["Save assistant message to SQLite app.db"]
```

### 8.6 Floating Chat Flow
```mermaid
flowchart TD
    Hotkey["Press Ctrl+Shift+Space or Tray Menu"] --> Toggle["main.js: toggleFloatingWindow()"]
    Toggle --> Win["Show frameless transparent alwaysOnTop window"]
    Win --> App["App.jsx detects ?mode=floating"]
    App --> Page["Render FloatingOnlyPage (transparent body)"]
    Page --> Widget["FloatingChatWidget streams from http://127.0.0.1:8000"]
```

### 8.7 Electron Backend Lifecycle
```mermaid
stateDiagram-v2
    [*] --> CheckingHealth: app.whenReady()
    CheckingHealth --> Running: Port 8000 responds 200
    CheckingHealth --> Spawning: Port 8000 offline
    Spawning --> Running: rag-backend.exe passes /health
    Spawning --> Failed: 30s timeout
    Running --> Stopping: Tray Quit (before-quit)
    Stopping --> [*]: taskkill /pid /T /F
```

### 8.8 Windows Installer Generation Flow
```mermaid
flowchart LR
    React["frontend/ (npm run build)"] --> Dist["frontend/dist/"]
    Py["run_local_backend.py (PyInstaller --onedir)"] --> Backend["desktop/backend/rag-backend/"]
    Dist --> EB["electron-builder --win (NSIS)"]
    Backend --> EB
    Main["desktop/main.js + package.json"] --> EB
    EB --> Setup["desktop/dist/Reusable-RAG-Chatbot-Setup.exe"]
```

### 8.9 GitHub Releases & Landing Page Download Flow (Planned)
```mermaid
flowchart LR
    Setup["Reusable-RAG-Chatbot-Setup.exe"] --> GH["GitHub Releases (v0.1.0)"]
    Landing["landing/index.html Download Button"] --> GH
    GH --> User["End User downloads & runs Windows Installer"]
```

---

## 9. Errors & Troubleshooting (Verified in Session)

1. **Vite `vite:command-lock` (`configureServer`) Error**
   - **Cause:** `npm run dev` was executed in `frontend/` while another Vite dev server (`PID 12020` at `http://localhost:5173/`) was already running and locked in `frontend/node_modules/.vite/lock/21dcc6baec36893c.json`.
   - **Solution:** Run `npm run build` (not `npm run dev`) to produce `frontend/dist/`, or stop the existing dev process first.
   - **Status:** Resolved.

2. **`python -m run_local_backend.py` ModuleNotFoundError**
   - **Cause:** Using `-m` with a `.py` filename and invoking global `C:\Python314\python.exe` instead of `.venv`.
   - **Solution:** Run `.\.venv\Scripts\python.exe run_local_backend.py` directly without `-m`.
   - **Status:** Resolved.

3. **Port 8000 Conflict (`[WinError 10048]`)**
   - **Cause:** A previous `uvicorn` process was still listening on `127.0.0.1:8000`.
   - **Solution:** Locate and stop the process using `Get-NetTCPConnection -LocalPort 8000 -State Listen` and `Stop-Process -Id <PID> -Force`.
   - **Status:** Resolved.

4. **`.\.venv\Scripts\pyinstaller.exe` Not Recognized**
   - **Cause:** The project uses `uv` (no `pip.exe` in `.venv`), and `pyinstaller` had not been installed into `.venv` yet.
   - **Solution:** Install into `.venv` with `uv pip install --python .\.venv\Scripts\python.exe pyinstaller`.
   - **Status:** Resolved.

5. **Electron Install Failure (`electron.exe` and `path.txt` Missing)**
   - **Cause:** Two issues combined: (a) `@electron/get` hit an incomplete cached `electron-v35.7.5-win32-x64.zip`, and (b) after forcing a fresh download with `force_no_cache='true'`, `extract-zip` in `desktop/node_modules/electron/install.js` silently exited without extracting under **Node.js v26.3.0**.
   - **Solution:** Extracted the downloaded zip into `desktop/node_modules/electron/dist` using PowerShell `Expand-Archive` and wrote `electron.exe` to `desktop/node_modules/electron/path.txt`.
   - **Status:** Resolved (`npm start` launched Electron cleanly).
