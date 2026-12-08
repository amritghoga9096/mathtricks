"""Consistent error envelope — never leak stack traces or secrets externally.

Envelope shape (API standards):
    { "error": { "code": "...", "message": "...", "details": ...? } }
"""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.exceptions import AppError

logger = logging.getLogger("app.errors")


def envelope(code: str, message: str, details: object | None = None) -> dict:
    body: dict = {"code": code, "message": message}
    if details is not None:
        body["details"] = details
    return {"error": body}


def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    code = {
        400: "bad_request",
        401: "unauthorized",
        403: "forbidden",
        404: "not_found",
        409: "conflict",
        422: "validation_error",
        429: "rate_limited",
        500: "internal_error",
    }.get(exc.status_code, "error")
    detail = exc.detail
    message = detail if isinstance(detail, str) else "Request failed"
    details = detail if not isinstance(detail, str) else None
    return JSONResponse(
        status_code=exc.status_code,
        content=envelope(code, message, details),
        headers=getattr(exc, "headers", None),
    )


def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    # Strip any input values that may echo secrets; keep field locations only.
    safe_details = [
        {"loc": list(err.get("loc", ())), "msg": err.get("msg", ""), "type": err.get("type", "")}
        for err in exc.errors()
    ]
    return JSONResponse(
        status_code=422,
        content=envelope("validation_error", "Request validation failed", safe_details),
    )


def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    request_id = getattr(request.state, "request_id", None)
    logger.exception("unhandled_error", extra={"request_id": request_id})
    # Full traceback goes to logs only — never to the client.
    return JSONResponse(
        status_code=500,
        content=envelope("internal_error", "An unexpected error occurred"),
    )


def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content=envelope(exc.code, exc.message, exc.details),
        headers=exc.headers,
    )


def register_error_handlers(app: FastAPI) -> None:
    # Register on Starlette's HTTPException (parent) so router-raised 404s and
    # fastapi.HTTPException raises both get the envelope.
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)
