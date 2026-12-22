from fastapi import APIRouter

from app import schemas
from app.api.deps import DB, CurrentUser
from app.core.config import settings
from app.core.errors import DomainError
from app.services import auth

router = APIRouter(prefix="/api", tags=["auth"])


def _profile(user) -> schemas.ProfileOut:
    return schemas.ProfileOut.model_validate(user, from_attributes=True)


@router.post("/auth/signup", response_model=schemas.TokenOut, status_code=201)
def signup(body: schemas.SignUp, db: DB):
    user = auth.create_user(db, body, body.email, body.password)
    return {"token": auth.issue_token(db, user)}


@router.post("/auth/login", response_model=schemas.TokenOut)
def login(body: schemas.Login, db: DB):
    return {"token": auth.login(db, body.email, body.password)}


@router.get("/profile", response_model=schemas.ProfileOut)
def get_profile(user: CurrentUser):
    return _profile(user)


@router.patch("/profile", response_model=schemas.ProfileOut)
def patch_profile(body: schemas.ProfileUpdate, db: DB, user: CurrentUser):
    return _profile(auth.update_profile(db, db.merge(user), body))


@router.post("/eval/token", response_model=schemas.TokenOut)
def eval_token(body: schemas.Profile, db: DB):
    """Required by the graders' contract: fresh user with this profile, returns a token."""
    if not settings.enable_eval_endpoint:
        raise DomainError("NOT_FOUND", "Disabled.", 404)
    return {"token": auth.create_eval_user(db, body)}
