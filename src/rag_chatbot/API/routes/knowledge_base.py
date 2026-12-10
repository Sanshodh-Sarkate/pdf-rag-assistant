import shutil 
from pathlib import Path  

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from rag_chatbot.API.Schemas.knowledge_base import (
    KnowledgeBaseCreate,
    KnowledgeBaseResponse,
    SourceResponse,
    UrlIngestRequest    
)

from rag_chatbot.data_ingestion.source_loader import load_source
from rag_chatbot.data_ingestion.text_splitter import split_documents
from rag_chatbot.database.models import KnowledgeBase, Source, get_db, get_session_factory
from rag_chatbot.database.vector_store import store_documents
from rag_chatbot.API.middleware.auth_middleware import (get_current_user_id)
router = APIRouter(prefix="/api/knowledge-bases", tags=["Knowledge Bases"])  


UPLOAD_DIR = Path("data/uploads")
ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md"}


def _process_source_in_background(source_id: str, kb_id:str,  target: str ,  crawl: bool =  False) -> None:
        """Load, split, embed, and store a file or URL in PGVector in the background."""
      
    #    First call: Returns the SessionFactory object. It is configured to create
    #    database sessions using your database engine.
    #    Second call: Executes that factory to create an actual database session (db),
    #    which you use to perform queries and other database operations.
       
        db =  get_session_factory()()

        try: 
            source = db.query(Source).filter(Source.id == source_id).first()
            if not source:
               return
            
            docs  = load_source(target ,  crawl=crawl)
            chunks = split_documents(docs)

            for chunk in chunks:
                chunk.metadata["source_id"] = source_id

            store_documents(chunks, knowledge_base_id=kb_id)

            source.status = "ready"
            source.chunk_count = len(chunks)
            source.error_message = None 
            db.commit()

        except Exception as e :
            source = db.query(Source).filter(Source.id == source_id).first()
            if source:    
              source.status = "failed"    
              source.error_message = str(e)
              db.commit()
        finally:
          db.close()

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


@router.get("/{kb_id}/sources", response_model=list[SourceResponse])
def list_sources(kb_id: str, db: Session = Depends(get_db), user_id: str = Depends(get_current_user_id)):
    _get_owned_kb(db, kb_id, user_id)
    return (
        db.query(Source)
        .filter(Source.knowledge_base_id == kb_id)
        .order_by(Source.created_at.desc())
        .all()
    )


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

    kb_dir = UPLOAD_DIR / kb_id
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
        _process_source_in_background, source.id, kb_id, payload.url.strip(),payload.crawl
    )
    return source    


