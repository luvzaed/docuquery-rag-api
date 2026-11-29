from fastapi import APIRouter, Depends, UploadFile, File, HTTPException, Query, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import MAX_FILE_SIZE
from app.core.database import get_db
from app.core.security import require_api_key
from app.api.upload_route import UploadRoute
from app.models.document import Document
from app.schemas.document import DocumentCreate, DocumentResponse
from app.services.embedding import generate_embedding, fit_upload_chunks
from app.services.ingestion import clean_filename, extract_chunks

router = APIRouter(prefix="/documents", tags=["Documents"], dependencies=[Depends(require_api_key)])
uploads = APIRouter(route_class=UploadRoute)


@router.post("/", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def create_document(payload: DocumentCreate, db: AsyncSession = Depends(get_db)):
    vector = await run_in_threadpool(generate_embedding, payload.content)
    new_doc = Document(title=payload.title, content=payload.content, embedding=vector)
    try:
        db.add(new_doc)
        await db.flush()
        response = DocumentResponse.model_validate(new_doc)
        await db.commit()
    except Exception:
        await db.rollback()
        raise
    return response


@uploads.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_document(file: UploadFile = File(...), db: AsyncSession = Depends(get_db)):
    try:
        filename = clean_filename(file.filename)
        contents = await file.read(MAX_FILE_SIZE + 1)
        if len(contents) > MAX_FILE_SIZE:
            raise HTTPException(status_code=413, detail="File too large. Maximum allowed size is 10 MB.")
        chunks = await run_in_threadpool(extract_chunks, contents, filename)
        chunks = await run_in_threadpool(fit_upload_chunks, chunks)
        try:
            for i, chunk in enumerate(chunks, start=1):
                vector = await run_in_threadpool(generate_embedding, chunk)
                db.add(Document(title=f"{filename} (part {i})", content=chunk, embedding=vector))
            await db.commit()
        except Exception:
            await db.rollback()
            raise
        return {"filename": filename, "chunks_stored": len(chunks), "status": "Ingested successfully"}
    finally:
        await file.close()


@router.get("/", response_model=list[DocumentResponse])
async def list_documents(
    db: AsyncSession = Depends(get_db),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    result = await db.execute(select(Document).order_by(Document.id).offset(offset).limit(limit))
    return result.scalars().all()


router.include_router(uploads)
