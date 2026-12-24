from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = f"sqlite:///{ROOT / 'twiggy.db'}"
    data_dir: Path = ROOT / "data"
    token_ttl_hours: int = 24 * 7
    confirmation_ttl_seconds: int = 600
    high_value_threshold: int = 2000
    max_quantity_per_dish: int = 20
    default_budget: int = 500
    delivery_speed_kmph: float = 20.0
    sim_seconds_per_minute: float = 2.0  # 1 delivery-minute lasts this many real seconds
    enforce_open_hours: bool = False  # is_open is always enforced; open_hours only if true
    enable_eval_endpoint: bool = True
    public_url: str = "http://localhost:8000"


settings = Settings()
