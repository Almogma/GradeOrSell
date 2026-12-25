"""Errors a caller can act on. The web app translates `code`; `message` is for developers."""


class AppError(Exception):
    status = 400
    code = "bad_request"
    message = "The request could not be completed."

    def __init__(self, message: str | None = None) -> None:
        super().__init__(message or self.message)
        self.message = message or self.message
        self.context: dict[str, str] = {}


class NotFoundError(AppError):
    status = 404
    code = "not_found"
    message = "This item does not exist or is not yours."


class NotAuthenticatedError(AppError):
    status = 401
    code = "not_authenticated"
    message = "Sign in to continue."


class ForbiddenError(AppError):
    status = 403
    code = "forbidden"
    message = "Your account is not allowed to do this."


class RateLimitedError(AppError):
    status = 429
    code = "rate_limited"
    message = "Too many attempts. Wait before trying again."

    def __init__(self, retry_after: int) -> None:
        super().__init__()
        self.retry_after = retry_after


class ServiceUnavailableError(AppError):
    status = 503
    code = "service_unavailable"
    message = "A required service is not reachable."


class LinkExpiredError(AppError):
    code = "link_expired"
    message = "This link was used already or is too old. Ask for a new one."
