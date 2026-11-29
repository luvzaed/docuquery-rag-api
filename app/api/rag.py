from fastapi import APIRouter, Depends
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import require_api_key
from app.schemas.query import QueryRequest
from app.schemas.rag import RAGResponse
from app.services.rag import cited_chunks, generate_rag_response, source_titles, stream_events
from app.services.retrieval import retrieve_chunks

router = APIRouter(prefix="/rag", tags=["RAG Generation"], dependencies=[Depends(require_api_key)])


@router.post("/", response_model=RAGResponse)
async def ask_question(payload: QueryRequest, db: AsyncSession = Depends(get_db)):
    chunks = await retrieve_chunks(payload.query, payload.limit, db)
    answer = await run_in_threadpool(generate_rag_response, payload.query, chunks)
    return RAGResponse(
        question=payload.query, answer=answer,
        sources=source_titles(chunks), citations=cited_chunks(answer, chunks),
    )


@router.post("/stream")
async def ask_question_stream(payload: QueryRequest, db: AsyncSession = Depends(get_db)):
    chunks = await retrieve_chunks(payload.query, payload.limit, db)
    return StreamingResponse(
        stream_events(payload.query, chunks),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
