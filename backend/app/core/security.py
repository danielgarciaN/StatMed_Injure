"""Acceso a la API: token compartido entre el servidor de Next.js y FastAPI.

El navegador nunca ve este token ni habla con la API directamente: las páginas se
renderizan en el servidor de Next.js, que es quien llama a FastAPI.
"""

import secrets

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

bearer = HTTPBearer(auto_error=False)


def require_access(
    request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(bearer)
) -> None:
    token = request.app.state.settings.api_access_token
    expected = token.get_secret_value() if token else ""
    if not expected:  # desarrollo local sin token configurado
        return
    if not credentials or not secrets.compare_digest(credentials.credentials, expected):
        raise HTTPException(401, "Token de API no válido", headers={"WWW-Authenticate": "Bearer"})
