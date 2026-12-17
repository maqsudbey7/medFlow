"""Serve the built React app from the API process (single-service deployment)."""
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse

PAGE_HEADERS = {
    "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                               "img-src 'self' data:; frame-ancestors 'none'; base-uri 'self'; "
                               "form-action 'self'",
    "Strict-Transport-Security": "max-age=31536000",
    "X-Robots-Tag": "noindex",
}


def mount_web(app: FastAPI, directory: str) -> None:
    root = Path(directory).resolve()
    index = root / "index.html"
    if not index.is_file():
        raise RuntimeError(f"No index.html in {root}")

    @app.get("/{path:path}", include_in_schema=False)
    def page(path: str):
        if path == "api" or path.startswith("api/"):
            return JSONResponse({"error": {"code": "not_found", "details": {}}}, status_code=404)
        file = (root / path).resolve()
        if not (file.is_relative_to(root) and file.is_file()):
            file = index  # client-side routes such as /patients
        return FileResponse(file, headers=PAGE_HEADERS)
