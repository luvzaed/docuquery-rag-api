from fastapi.concurrency import run_in_threadpool
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import Document
from app.schemas.query import SearchResult
from app.services.embedding import generate_embedding


async def retrieve_chunks(question: str, limit: int, db: AsyncSession) -> list[SearchResult]:
    vector = await run_in_threadpool(generate_embedding, question)
    distance = Document.embedding.cosine_distance(vector)
    statement = (
        select(Document.id, Document.title, Document.content, distance.label("distance"))
        .where(Document.embedding.is_not(None))
        .order_by(distance, Document.id)
        .limit(limit)
    )
    result = await db.execute(statement)
    chunks = [
        SearchResult(
            id=row.id, title=row.title, content=row.content,
            similarity_score=round(1.0 - float(row.distance), 4),
        )
        for row in result.all()
    ]
    # Release the read transaction before potentially slow LLM generation.
    await db.rollback()
    return chunks
