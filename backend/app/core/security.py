import secrets

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

bearer = HTTPBearer(auto_error=False)


def require_access(
    request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(bearer)
):
    settings = request.app.state.settings
    token = settings.api_access_token
    if settings.data_source == "mock" and not (token and token.get_secret_value()):
        return
    if (
        not token
        or not credentials
        or not secrets.compare_digest(credentials.credentials, token.get_secret_value())
    ):
        raise HTTPException(
            401, "Valid server API token required", headers={"WWW-Authenticate": "Bearer"}
        )
