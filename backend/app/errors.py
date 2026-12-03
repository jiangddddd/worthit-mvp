from fastapi.responses import JSONResponse


class ApiError(Exception):
    def __init__(self, status_code: int, code: str, message: str, details: dict | None = None):
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or {}


def error_response(request_id: str, status_code: int, code: str, message: str, details: dict | None = None):
    return JSONResponse(status_code=status_code, content={
        "error": {"code": code, "message": message, "details": details or {}},
        "request_id": request_id,
    })
