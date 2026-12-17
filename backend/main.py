import json
import logging
import time
import uuid

from fastapi import APIRouter, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text

from config import get_settings
from database import engine
from routers import auth, clinic, extras, operations, patients, scheduling
from utils.errors import AppError
from web import mount_web

logger = logging.getLogger("medflow")
logging.basicConfig(level=logging.INFO, format="%(message)s")

development = get_settings().environment == "development"
app = FastAPI(title="MedFlow API", version="0.5.0",
              docs_url="/api/docs" if development else None, redoc_url=None,
              openapi_url="/api/openapi.json" if development else None)


def _error(status: int, code: str, details: dict | None = None) -> JSONResponse:
    return JSONResponse({"error": {"code": code, "details": details or {}}}, status_code=status)


@app.exception_handler(AppError)
def app_error(request: Request, error: AppError):
    return _error(error.status, error.code, error.details)


@app.exception_handler(RequestValidationError)
def validation_error(request: Request, error: RequestValidationError):
    # Field names and error types only: never echo submitted values (passwords, medical data).
    fields = {".".join(str(p) for p in e["loc"][1:]): e["type"] for e in error.errors()}
    return _error(422, "validation_error", {"fields": fields})


@app.middleware("http")
async def request_context(request: Request, call_next):
    request_id = uuid.uuid4().hex
    started = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        logger.exception("unhandled request_id=%s path=%s", request_id, request.url.path)
        response = _error(500, "internal_error", {"request_id": request_id})
    logger.info(json.dumps({"request_id": request_id, "method": request.method,
                            "path": request.url.path, "status": response.status_code,
                            # count only (no addresses): tells the operator the proxy depth
                            "xff_hops": len([p for p in request.headers.get("x-forwarded-for", "").split(",") if p.strip()]),
                            "ms": round((time.perf_counter() - started) * 1000, 1)}))
    response.headers.update({
        "X-Request-ID": request_id,
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "no-referrer",
        "Cache-Control": "public, max-age=31536000, immutable"
        if request.url.path.startswith("/assets/") and response.status_code == 200 else "no-store",
    })
    return response


api = APIRouter(prefix="/api/v1")
api.include_router(auth.router)
api.include_router(patients.router)
api.include_router(clinic.router)
api.include_router(scheduling.router)
api.include_router(operations.router)
api.include_router(extras.router)


@api.get("/health", tags=["health"])
def health():
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    return {"status": "ok"}


app.include_router(api)

if get_settings().static_dir:  # must stay last: it catches every other path
    mount_web(app, get_settings().static_dir)
