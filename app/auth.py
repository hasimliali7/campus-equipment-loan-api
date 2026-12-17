"""Bearer-token authentication as a reusable FastAPI dependency."""
import secrets
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app import config

# auto_error=False lets us return a clean 401 ourselves when the header is missing.
bearer_scheme = HTTPBearer(auto_error=False)


def require_token(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> None:
    """Allow the request only if it carries 'Authorization: Bearer <API_TOKEN>'."""
    # compare_digest takes the same time for every input, so an attacker cannot
    # guess the token character by character by measuring response times.
    if credentials is None or not secrets.compare_digest(
        credentials.credentials.encode(), config.API_TOKEN.encode()
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing bearer token",
            headers={"WWW-Authenticate": "Bearer"},
        )
