from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app import models
from app.core.db import get_db
from app.core.errors import DomainError
from app.services import auth

_bearer = HTTPBearer(auto_error=False)
DB = Annotated[Session, Depends(get_db)]


def current_user(db: DB, creds: Annotated[HTTPAuthorizationCredentials | None,
                                          Depends(_bearer)]) -> models.User:
    if not creds:
        raise DomainError("UNAUTHORIZED", "Send a bearer token.", 401)
    return auth.user_for_token(db, creds.credentials)


CurrentUser = Annotated[models.User, Depends(current_user)]
