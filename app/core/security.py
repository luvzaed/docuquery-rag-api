import secrets

from fastapi import HTTPException, Security
from fastapi.security import APIKeyHeader

from app.core import config

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


async def require_api_key(api_key: str | None = Security(api_key_header)) -> None:
    if len(config.API_KEY) < 32 or config.API_KEY.startswith("replace-"):
        raise HTTPException(status_code=503, detail="API authentication is not configured.")
    if not api_key or not secrets.compare_digest(api_key.encode("utf-8"), config.API_KEY.encode("utf-8")):
        raise HTTPException(status_code=401, detail="Missing or invalid X-API-Key.")
