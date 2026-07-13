class AppException(Exception):
    """Base exception for all application-level errors.

    Raised by services/routers and translated to an HTTP response by the
    global exception handler registered in app.main.
    """

    def __init__(self, message: str, code: str, status_code: int = 500):
        self.message = message
        self.code = code
        self.status_code = status_code


class NotFoundError(AppException):
    def __init__(self, resource: str):
        super().__init__(f"{resource} not found", "NOT_FOUND", 404)


class ConflictError(AppException):
    def __init__(self, message: str):
        super().__init__(message, "CONFLICT", 409)


class TenantMismatchError(AppException):
    """Raised when a user attempts to access a resource outside the
    agency/client scope (tenant) they belong to."""

    def __init__(self, message: str = "Resource does not belong to your organization"):
        super().__init__(message, "TENANT_MISMATCH", 403)


class RateLimitError(AppException):
    """Reserved for future AI endpoint rate limiting."""

    def __init__(self, message: str = "Rate limit exceeded"):
        super().__init__(message, "RATE_LIMIT_EXCEEDED", 429)
