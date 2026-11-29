from fastapi import HTTPException, Request
from fastapi.routing import APIRoute

from app.core.config import MAX_FILE_SIZE
from app.core.security import require_api_key

# Allow multipart headers and boundaries in addition to a full-size file.
MAX_UPLOAD_BODY = MAX_FILE_SIZE + 64 * 1024


class UploadRoute(APIRoute):
    def get_route_handler(self):
        parse_and_dispatch = super().get_route_handler()

        async def handle(request: Request):
            await require_api_key(request.headers.get("X-API-Key"))
            declared_length = request.headers.get("content-length")
            if declared_length is not None:
                try:
                    size = int(declared_length)
                except ValueError:
                    raise HTTPException(400, "Invalid Content-Length.") from None
                if size < 0:
                    raise HTTPException(400, "Invalid Content-Length.")
                if size > MAX_UPLOAD_BODY:
                    raise HTTPException(413, "Upload request exceeds the size limit.")

            received = 0

            async def bounded_receive():
                nonlocal received
                message = await request.receive()
                if message["type"] == "http.request":
                    received += len(message.get("body", b""))
                    if received > MAX_UPLOAD_BODY:
                        raise HTTPException(413, "Upload request exceeds the size limit.")
                return message

            return await parse_and_dispatch(Request(request.scope, receive=bounded_receive))

        return handle
