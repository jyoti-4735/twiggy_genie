import secrets
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import models, schemas
from app.core import security
from app.core.clock import utcnow
from app.core.config import settings
from app.core.errors import DomainError
from app.domain.safety import normalize_allergens


def _city_centre(db: Session, city: str) -> tuple[str, float, float]:
    row = db.execute(
        select(models.Restaurant.city, func.avg(models.Restaurant.lat),
               func.avg(models.Restaurant.lng))
        .where(func.lower(models.Restaurant.city) == city.strip().lower())
        .group_by(models.Restaurant.city)
    ).first()
    if not row:
        cities = db.scalars(select(models.Restaurant.city).distinct()).all()
        raise DomainError("UNKNOWN_CITY", f"We deliver in: {', '.join(sorted(cities))}.", 422)
    return row[0], float(row[1]), float(row[2])


def create_user(db: Session, profile: schemas.Profile, email: str,
                password: str | None) -> models.User:
    city, lat, lng = _city_centre(db, profile.city)
    user = models.User(
        email=email.lower(),
        password_hash=security.hash_password(password) if password else None,
        name=profile.name,
        address=profile.address or f"City centre, {city}",
        city=city,
        lat=profile.lat if profile.lat is not None else lat,
        lng=profile.lng if profile.lng is not None else lng,
        diet=profile.diet,
        allergens=normalize_allergens(profile.allergens),
        budget=profile.budget or settings.default_budget,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise DomainError("EMAIL_TAKEN", "That email is already registered.", 409) from None
    return user


def create_eval_user(db: Session, profile: schemas.Profile) -> str:
    user = create_user(db, profile, f"eval-{secrets.token_hex(8)}@eval.invalid", None)
    return issue_token(db, user)


def login(db: Session, email: str, password: str) -> str:
    user = db.scalar(select(models.User).where(models.User.email == email.lower()))
    if not user or not user.password_hash or not security.verify_password(password,
                                                                         user.password_hash):
        raise DomainError("BAD_CREDENTIALS", "Wrong email or password.", 401)
    return issue_token(db, user)


def issue_token(db: Session, user: models.User) -> str:
    token = security.new_token()
    db.add(models.ApiToken(token_hash=security.hash_token(token), user_id=user.id,
                           expires_at=utcnow() + timedelta(hours=settings.token_ttl_hours)))
    db.commit()
    return token


def user_for_token(db: Session, token: str) -> models.User:
    row = db.get(models.ApiToken, security.hash_token(token))
    if not row or row.expires_at < utcnow():
        raise DomainError("UNAUTHORIZED", "Missing, invalid or expired token.", 401)
    return db.get(models.User, row.user_id)


def update_profile(db: Session, user: models.User, patch: schemas.ProfileUpdate) -> models.User:
    data = patch.model_dump(exclude_none=True)
    if "city" in data:
        data["city"], lat, lng = _city_centre(db, data["city"])
        data.setdefault("lat", lat)
        data.setdefault("lng", lng)
    if "allergens" in data:
        data["allergens"] = normalize_allergens(data["allergens"])
    for key, value in data.items():
        setattr(user, key, value)
    db.commit()
    return user
