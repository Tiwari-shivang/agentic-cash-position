import os
from dataclasses import dataclass
from dotenv import load_dotenv


load_dotenv()


@dataclass(frozen=True)
class SchedulerConfig:
    timezone: str = os.getenv("SCHEDULER_TIMEZONE", "Asia/Kolkata")
    hour: int = int(os.getenv("SCHEDULER_HOUR", "6"))
    minute: int = int(os.getenv("SCHEDULER_MINUTE", "0"))


@dataclass(frozen=True)
class DriftConfig:
    drift_threshold_fraction: float = float(os.getenv("DRIFT_THRESHOLD_FRACTION", "0.02"))
    min_trade_value: float = float(os.getenv("MIN_TRADE_VALUE", "0"))


@dataclass(frozen=True)
class Settings:
    db_dsn: str = os.getenv("DB_DSN", "")
    db_connection_string: str = os.getenv("DB_CONNECTION_STRING", "")
    scheduler: SchedulerConfig = SchedulerConfig()
    drift: DriftConfig = DriftConfig()


settings = Settings()
