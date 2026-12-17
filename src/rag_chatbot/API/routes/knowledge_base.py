import hashlib
import shutil
import threading
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from rag_chatbot.API.Schemas.knowledge_base import (
    KnowledgeBaseCreate,
    KnowledgeBaseResponse,
    SourceResponse,
    UrlIngestRequest,
    WebLoginRequest,
    WebSessionResponse,
)
from rag_chatbot.data_ingestion.browser_loader import (
    has_saved_session,
    login_and_save_session,
)
from rag_chatbot.data_ingestion.source_loader import is_url, load_source
from rag_chatbot.data_ingestion.text_splitter import split_documents
from rag_chatbot.database.models import KnowledgeBase, Source, get_db, get_session_factory
from rag_chatbot.database.vector_store import get_vector_store
from rag_chatbot.API.middleware.auth_middleware import get_current_user_id
from rag_chatbot.config import get_data_dir, is_local_mode


router = APIRouter(prefix="/api/knowledge-bases", tags=["Knowledge Bases"])


def _get_upload_dir() -> Path:
    """Return local user-data uploads dir in local mode, or ./data/uploads in server mode."""
    base = get_data_dir() / "uploads" if is_local_mode() else Path("data/uploads")
    base.mkdir(parents=True, exist_ok=True)
    return base
# UPLOAD_DIR = Path("data/uploads")
ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md"}

## batch wise processing on chunks
BATCH_SIZE = 20

# this for the when cancle the  source loading process  event  
_cancel_events: dict[str, threading.Event] = {}
_cancel_lock = threading.Lock()

## process on the uploaded source pdf 
def _process_source_in_background(
    source_id: str,
    kb_id: str,
    target: str,
    crawl: bool = False,
    use_browser: bool = False,
) -> None:
    """Load, split, embed, and store a file or URL in PGVector/Chroma in batches."""
    db = get_session_factory()()
    cancel_event = threading.Event()
    with _cancel_lock:
        _cancel_events[source_id] = cancel_event

    saved_count = 0
    try:
        source = db.query(Source).filter(Source.id == source_id).first()
        if not source:
            return

        # Pass use_browser so protected/JS pages use the saved Playwright session
        docs = load_source(
            target,
            crawl=crawl,
            cancel_check=cancel_event.is_set,
            use_browser=use_browser,
        )
        if not docs and cancel_event.is_set():
            source.status = "stopped"
            source.chunk_count = 0
            source.error_message = "Stopped by user before any chunks were saved."
            db.commit()
            return

        # split the chunks and deduplicate before embedding
        chunks = split_documents(docs)
        # store chunks that are not dupicate    
        unique_chunks = []  

        unique_ids = []
        seen_hashes: set[str] = set()
        for chunk in chunks:
            ## remove whitespace
            normalized = chunk.page_content.strip()
            if not normalized:
                continue
            # convert the txt into hash 
            chunk_hash = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
            # check this is in the seen hash 
            if chunk_hash in seen_hashes:
                continue

            # if not then add in the seen hash 
            seen_hashes.add(chunk_hash)
            chunk.metadata["source_id"] = source_id
            chunk.metadata["knowledge_base_id"] = kb_id
            unique_chunks.append(chunk)
            ## here we add the unique id to the chunks  
            unique_ids.append(f"{kb_id}_{chunk_hash}")

        # Store the vector in db
        vector_store = get_vector_store()

        # Store unique chunks in batches with deterministic IDs to prevent duplicates
        for i in range(0, len(unique_chunks), BATCH_SIZE):
            if cancel_event.is_set():
                break
            # First fetch first 20 from the batch 
            batch = unique_chunks[i : i + BATCH_SIZE]
            # assign the betch id to the i to batchsize 
            batch_ids = unique_ids[i : i + BATCH_SIZE]
            vector_store.add_documents(batch, ids=batch_ids)
            saved_count += len(batch)

            source.chunk_count = saved_count
            db.commit()

        if cancel_event.is_set():
            source.status = "stopped"
            source.error_message = f"Stopped by user ({saved_count} chunks saved)."
        else:
            source.status = "ready"
            source.error_message = None

        source.chunk_count = saved_count
        db.commit()

    except Exception as e:
        source = db.query(Source).filter(Source.id == source_id).first()
        if source:
            source.status = "failed"
            source.chunk_count = saved_count
            source.error_message = str(e)
            db.commit()
    finally:
        with _cancel_lock:
            _cancel_events.pop(source_id, None)
        db.close()

## check for the URL or SEssion already  present  
@router.get("/web-session", response_model=WebSessionResponse)
def check_web_session(
    url: str,
    user_id: str = Depends(get_current_user_id),
):
    """Check if a saved browser login session already exists for this URL's domain."""
    if not is_url(url):
        raise HTTPException(status_code=400, detail="Invalid URL.")
    return WebSessionResponse(url=url.strip(), has_session=has_saved_session(url))

# store the session and open browser window  
@router.post("/web-login", response_model=WebSessionResponse)
def web_login(
    payload: WebLoginRequest,
    user_id: str = Depends(get_current_user_id),
):
    """Open a browser window so the user can log in manually and save their session."""
    if not is_url(payload.url):
        raise HTTPException(status_code=400, detail="Invalid URL.")
    try:
        login_and_save_session(payload.url)
        return WebSessionResponse(url=payload.url.strip(), has_session=True)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


# creating a new Knowledge Base and saving it in PostgreSQL.
@router.post("" , response_model=KnowledgeBaseResponse ,  status_code =   201)
def create_knowledge_base(payload: KnowledgeBaseCreate, db: Session = Depends(get_db) ,user_id: str = Depends(get_current_user_id)):
    kb = KnowledgeBase(name=payload.name, description=payload.description, owner_id=user_id)
    db.add(kb)
    db.commit()         
    db.refresh(kb)
    return kb
    
## Get all  kb 
@router.get("",response_model = list[KnowledgeBaseResponse])
def list_knowledge_bases(db:Session = Depends(get_db) ,  user_id: str = Depends(get_current_user_id)):
   return db.query(KnowledgeBase).filter(KnowledgeBase.owner_id == user_id).all()

def _get_owned_kb(db: Session, kb_id: str, user_id: str) -> KnowledgeBase:
    """Fetch a KnowledgeBase only if it belongs to the current user."""
    kb = (
        db.query(KnowledgeBase)
        .filter(KnowledgeBase.id == kb_id, KnowledgeBase.owner_id == user_id)
        .first()
    )
    if not kb:
        raise HTTPException(status_code=404, detail="Knowledge base not found")
    return kb


# delete kb 
@router.delete("/{kb_id}", status_code=204)
def delete_knowledge_base(kb_id: str, db: Session = Depends(get_db), user_id: str = Depends(get_current_user_id)):
    kb = _get_owned_kb(db, kb_id, user_id)
    db.delete(kb)
    db.commit()

# get all source belong to the perticular kb id  
@router.get("/{kb_id}/sources", response_model=list[SourceResponse])
def list_sources(kb_id: str, db: Session = Depends(get_db), user_id: str = Depends(get_current_user_id)):
    _get_owned_kb(db, kb_id, user_id)
    return (
        db.query(Source)
        .filter(Source.knowledge_base_id == kb_id)
        .order_by(Source.created_at.desc())
        .all()
    )

# upload the  source 
@router.post("/{kb_id}/upload", response_model=SourceResponse, status_code=202)
def upload_file(
    kb_id: str,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user_id),
):
    _get_owned_kb(db, kb_id, user_id)

    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"Unsupported file type: {ext}")

    # kb_dir = UPLOAD_DIR / kb_id
    kb_dir = _get_upload_dir() / kb_id
    kb_dir.mkdir(parents=True, exist_ok=True)
    saved_path = kb_dir / file.filename

    with saved_path.open("wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    source = Source(
        knowledge_base_id=kb_id,
        name_or_url=file.filename,
        source_type=ext.lstrip("."),
        file_path=str(saved_path),
        status="processing",
    )
    db.add(source)
    db.commit()
    db.refresh(source) 

    background_tasks.add_task(
        _process_source_in_background, source.id, kb_id, str(saved_path)
    )
    return source

# upload the url link 
@router.post("/{kb_id}/url", response_model=SourceResponse, status_code=202)
def ingest_url(
    kb_id: str,
    payload: UrlIngestRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user_id),
):
    _get_owned_kb(db, kb_id, user_id)

    source = Source(
        knowledge_base_id=kb_id,
        name_or_url=payload.url.strip(),
        source_type="url",
        status="processing",
    )
    db.add(source)
    db.commit()
    db.refresh(source)

    background_tasks.add_task(
        _process_source_in_background,
        source.id,
        kb_id,
        payload.url.strip(),
        payload.crawl,
        payload.use_browser,
    )
    return source

## cancle the  suorce process 
@router.post("/{kb_id}/sources/{source_id}/stop", response_model=SourceResponse)
def stop_source_processing(
    kb_id: str,
    source_id: str,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user_id),
):
    """Gracefully stop an active source ingestion without deleting saved chunks."""
    _get_owned_kb(db, kb_id, user_id)   

    source = (
        db.query(Source)
        .filter(Source.id == source_id, Source.knowledge_base_id == kb_id)
        .first()
    )
    if not source:
        raise HTTPException(status_code=404, detail="Source not found")

    if source.status not in ("processing", "stopping"):
        return source

    with _cancel_lock:
        event = _cancel_events.get(source_id)

    if event:
        event.set()
        source.status = "stopping"
    else:
        source.status = "stopped"
        source.error_message = f"Stopped ({source.chunk_count} chunks saved)."

    db.commit()
    db.refresh(source)
    return source


