import json

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from rag_chatbot.API.Schemas.chat import (
    ChatMessageResponse,
    ChatRequest,
    ChatResponse,
    ChatSessionResponse,
)
from rag_chatbot.API.middleware.auth_middleware import (get_current_user_id , resolve_chat_auth)

from rag_chatbot.chains.rag_chain import create_rag_chain
from rag_chatbot.database.models import (
    ChatMessage,
    ChatSession,
    KnowledgeBase,
    get_db,
    get_session_factory,

)

router = APIRouter(prefix="/api/chat", tags=["Chat"])

# for check the chat session
def _get_or_create_session(
    db: Session, kb_id: str, session_id: str | None, question: str, user_id: str
) -> ChatSession:
    kb = (
        db.query(KnowledgeBase)
        .filter(KnowledgeBase.id == kb_id, KnowledgeBase.owner_id == user_id)
        .first()
    )
    if not kb:
        raise HTTPException(status_code=404, detail="Knowledge base not found")

    if session_id:
        session = (
            db.query(ChatSession)
            .filter(
                ChatSession.id == session_id,
                ChatSession.knowledge_base_id == kb_id,
                ChatSession.owner_id == user_id,
            )
            .first()
        )
        if not session:
            raise HTTPException(status_code=404, detail="Chat session not found")
        return session

    session = ChatSession(knowledge_base_id=kb_id, owner_id=user_id, title=question[:60])
    db.add(session)
    db.commit()
    db.refresh(session)
    return session

## LOad history 
def _load_history(db: Session, session_id: str) -> list[tuple[str, str]]:
    rows = (
        db.query(ChatMessage)
        .filter(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.created_at)
        .all()
    )
    return [("human" if r.role == "user" else "ai", r.content) for r in rows] 


def _assert_kb_access(auth: dict, knowledge_base_id: str) -> str:
    scoped_kb_id = auth.get("scoped_kb_id")
    if scoped_kb_id and scoped_kb_id != knowledge_base_id:
        raise HTTPException(
            status_code=403,
            detail="API key is not authorized for this knowledge base",
        )
    return auth["user_id"]


# this is for the  create the normal chat
@router.post("",response_model=ChatResponse)
def chat(payload: ChatRequest , db: Session =  Depends(get_db) , user_id: str = Depends(get_current_user_id) ,  auth : dict  = Depends(resolve_chat_auth)):
    user_id = _assert_kb_access(auth, payload.knowledge_base_id)
    session = _get_or_create_session(
        db, payload.knowledge_base_id, payload.session_id, payload.question, user_id
    )
    history = _load_history(db,session.id)

    db.add(ChatMessage(session_id = session.id ,role = "user", content=payload.question))
    db.commit()

    chain = create_rag_chain(knowledge_base_id=session.knowledge_base_id , provider=payload.provider , model=payload.model , api_key=payload.api_key)
    answer  = chain.invoke({"question": payload.question , "chat_history":history})

    db.add(ChatMessage(session_id=session.id, role="assistant", content=answer))
    db.commit()
    return ChatResponse(session_id=session.id, answer=answer)

## This  is helpful for the SSE base output
@router.post("/stream")
def chat_stream(payload: ChatRequest, db: Session = Depends(get_db) , user_id: str = Depends(get_current_user_id) , auth: dict = Depends(resolve_chat_auth),
):
    user_id = _assert_kb_access(auth, payload.knowledge_base_id)
    session = _get_or_create_session(
        db, payload.knowledge_base_id, payload.session_id, payload.question, user_id
    )
    history = _load_history(db, session.id)

    db.add(ChatMessage(session_id=session.id, role="user", content=payload.question))
    db.commit()

    chain = create_rag_chain(
        knowledge_base_id=payload.knowledge_base_id,
        provider=payload.provider,
        model=payload.model,
        api_key=payload.api_key,
    )

    def event_generator():
        full_answer = []
        yield f"data: {json.dumps({'type': 'session', 'session_id': session.id})}\n\n"
        for token in chain.stream({"question": payload.question, "chat_history": history}):
            full_answer.append(token)
            yield f"data: {json.dumps({'type': 'token', 'content': token})}\n\n"

        save_db = get_session_factory()()
        try:
            save_db.add(
                ChatMessage(session_id=session.id, role="assistant", content="".join(full_answer))
            )
            save_db.commit()
        finally:
            save_db.close()

        yield f"data: {json.dumps({'type': 'done'})}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")

## Get all session 
@router.get("/sessions/{kb_id}", response_model=list[ChatSessionResponse])
def list_sessions(kb_id: str, db: Session = Depends(get_db), user_id: str = Depends(get_current_user_id)):
    return (
        db.query(ChatSession)
        .filter(ChatSession.knowledge_base_id == kb_id, ChatSession.owner_id == user_id)
        .order_by(ChatSession.created_at.desc())
        .all()
    )


@router.get("/sessions/{session_id}/messages", response_model=list[ChatMessageResponse])
def list_messages(session_id: str, db: Session = Depends(get_db), user_id: str = Depends(get_current_user_id)):
    session = (
        db.query(ChatSession)
        .filter(ChatSession.id == session_id, ChatSession.owner_id == user_id)
        .first()
    )
    if not session:
        raise HTTPException(status_code=404, detail="Chat session not found")
    return (
        db.query(ChatMessage)
        .filter(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.created_at)
        .all()
    )

     
    