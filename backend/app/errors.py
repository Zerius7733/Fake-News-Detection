"""Safe operational errors; submitted text and exception messages never enter responses."""

from starlette.responses import JSONResponse


class APIError(Exception):
    def __init__(self, code, message, status, field=None, headers=None):
        self.code, self.message, self.status, self.field, self.headers = code, message, status, field, headers


def error_response(code, message, status, field=None, headers=None):
    return JSONResponse({"error": {"code": code, "message": message, "field": field}},
                        status_code=status, headers=headers)
