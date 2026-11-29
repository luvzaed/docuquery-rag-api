from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import require_api_key
from app.schemas.query import QueryRequest, QueryResponse
from app.services.retrieval import retrieve_chunks

router = APIRouter(prefix="/query", tags=["Search"], dependencies=[Depends(require_api_key)])


@router.post("/", response_model=QueryResponse)
async def semantic_search(payload: QueryRequest, db: AsyncSession = Depends(get_db)):
    results = await retrieve_chunks(payload.query, payload.limit, db)
    return QueryResponse(query=payload.query, results=results)
