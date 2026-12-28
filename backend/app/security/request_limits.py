"""How much and how long one request may send.

The size is limited by the framework itself (max_body_size), also when a request does not name its length.
The time is limited here: otherwise somebody could send one byte per minute and keep connections open
until the server has no room for anybody else.
"""

import asyncio
import time

from starlette.datastructures import Headers
from starlette.exceptions import HTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.config import get_settings

MAX_JSON_BYTES = 1024 * 1024  # the longest text field has 20,000 characters
FORM_OVERHEAD_BYTES = 1024 * 1024  # the other parts of an upload form
MAX_UPLOAD_BYTES = get_settings().max_file_bytes + FORM_OVERHEAD_BYTES
BODY_SECONDS = 30
UPLOAD_SECONDS = 180  # 15 MB on a slow connection; the website itself gives up after 120 seconds


def is_upload(headers: Headers) -> bool:
    return headers.get("content-type", "").startswith("multipart/")


def names_too_much(headers: Headers) -> bool:
    """The framework counts the bytes itself. This earlier check only gives the usual error format in the usual case."""
    length = headers.get("content-length", "")
    return length.isdigit() and int(length) > (MAX_UPLOAD_BYTES if is_upload(headers) else MAX_JSON_BYTES)


class BodyTimeLimit:
    """Ends a request that is still not complete after the time limit."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        deadline = time.monotonic() + (UPLOAD_SECONDS if is_upload(Headers(scope=scope)) else BODY_SECONDS)
        complete = False

        async def receive_in_time() -> Message:
            nonlocal complete
            if complete:  # afterwards the server only waits for the end of the connection
                return await receive()
            try:
                message = await asyncio.wait_for(receive(), max(deadline - time.monotonic(), 0))
            except TimeoutError as error:
                raise HTTPException(408, "The request took too long. Please try again.") from error
            complete = message["type"] != "http.request" or not message.get("more_body", False)
            return message

        await self.app(scope, receive_in_time, send)
