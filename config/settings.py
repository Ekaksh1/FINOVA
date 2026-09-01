import os
from datetime import datetime
from typing import Optional

from dotenv import load_dotenv

load_dotenv(".env.local")


class Settings:
    PROJECT_NAME: str = "FINOVA"
    VERSION: str = "0.1.0"
    API_V1_STR: str = "/api/v1"
    ENVIRONMENT: str = os.getenv("ENVIRONMENT", "development")

    DATABASE_URL: Optional[str] = os.getenv("DATABASE_URL")
    SECRET_KEY: Optional[str] = os.getenv("SECRET_KEY")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    @classmethod
    def validate(cls):
        if cls.ENVIRONMENT == "production":
            missing = []
            if not cls.DATABASE_URL:
                missing.append("DATABASE_URL")
            if not cls.SECRET_KEY:
                missing.append("SECRET_KEY")
            if missing:
                raise ValueError(f"Missing required environment variables for production: {', '.join(missing)}")

    DATA_DIR: str = os.getenv("DATA_DIR", "./data")
    RAW_DATA_PATH: str = os.path.join(DATA_DIR, "raw")
    PROCESSED_DATA_PATH: str = os.path.join(DATA_DIR, "processed")
    GENERATED_DATA_PATH: str = os.path.join(DATA_DIR, "generated")

    RECONCILIATION_TOLERANCE_SECONDS: int = 3600
    RECONCILIATION_AMOUNT_TOLERANCE: float = 0.01

    ANOMALY_ISOLATION_FOREST_CONTAMINATION: float = 0.05
    ANOMALY_SCORE_THRESHOLD: float = 0.5

    RISK_ANOMALY_WEIGHT: float = 0.6
    RISK_FINANCIAL_WEIGHT: float = 0.25
    RISK_BEHAVIORAL_WEIGHT: float = 0.1
    RISK_CONTEXT_WEIGHT: float = 0.05

    RISK_THRESHOLD_LOW: float = 25.0
    RISK_THRESHOLD_MEDIUM: float = 50.0
    RISK_THRESHOLD_HIGH: float = 75.0

    LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "ollama")
    LLM_MODEL: str = os.getenv("LLM_MODEL", "llama3.2")
    LLM_API_KEY: Optional[str] = os.getenv("LLM_API_KEY")
    OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")

    SUPABASE_URL: Optional[str] = os.getenv("SUPABASE_URL")
    SUPABASE_KEY: Optional[str] = os.getenv("SUPABASE_KEY")
    SUPABASE_ENABLED: bool = bool(os.getenv("SUPABASE_URL") and os.getenv("SUPABASE_KEY"))

    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    LOG_FILE: str = os.getenv("LOG_FILE", "./logs/finova.log")

    RANDOM_SEED: int = int(os.getenv("RANDOM_SEED", "42"))
    SYNTHETIC_TRANSACTION_COUNT: int = int(os.getenv("SYNTHETIC_TRANSACTION_COUNT", "100000"))
    ANOMALY_INJECTION_RATE: float = float(os.getenv("ANOMALY_INJECTION_RATE", "0.05"))

    @classmethod
    def ensure_directories(cls):
        for path in [cls.RAW_DATA_PATH, cls.PROCESSED_DATA_PATH, cls.GENERATED_DATA_PATH, os.path.dirname(cls.LOG_FILE)]:
            os.makedirs(path, exist_ok=True)


settings = Settings()
