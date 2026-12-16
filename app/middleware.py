"""Custom HTTP middleware: request id, timing and access logging."""
import logging
import time
import uuid
from collections.abc import Awaitable, Callable

from fastapi import Request, Response

logger = logging.getLogger("loan_api")


async def request_logging_middleware(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Wrap every request: measure time, tag it with an id, log one line."""
    request_id = uuid.uuid4().hex[:8]
    started = time.perf_counter()

    response = await call_next(request)  # run the real endpoint

    elapsed_ms = (time.perf_counter() - started) * 1000
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Process-Time-Ms"] = f"{elapsed_ms:.2f}"
    logger.info(
        "id=%s %s %s -> %s in %.2f ms",
        request_id,
        request.method,
        request.url.path,
        response.status_code,
        elapsed_ms,
    )
    return response
