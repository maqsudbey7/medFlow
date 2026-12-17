class AppError(Exception):
    """Business error. The frontend translates `code`; no user-facing text lives here."""

    def __init__(self, status: int, code: str, details: dict | None = None):
        super().__init__(code)
        self.status, self.code, self.details = status, code, details or {}


def not_found() -> AppError:
    return AppError(404, "not_found")


def forbidden(code: str = "forbidden") -> AppError:
    return AppError(403, code)
