"""Idempotent: loads the dataset if the restaurants table is empty."""
import json

from sqlalchemy import select

from app import models
from app.core.config import settings
from app.core.db import Base, SessionLocal, engine


def seed() -> None:
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        if db.scalar(select(models.Restaurant.id).limit(1)):
            return
        for model, name in ((models.Restaurant, "restaurants"), (models.Dish, "dishes")):
            rows = json.loads((settings.data_dir / f"{name}.json").read_text(encoding="utf-8"))
            db.add_all(model(**row) for row in rows)
            db.flush()
        db.commit()


if __name__ == "__main__":
    seed()
    print("Seeded.")
