from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Application settings loaded from environment variables / .env file.

    Why a settings class?
    - Keeps secrets out of source code
    - One place to read configuration
    - Easy to change values per environment (dev/prod)
    """

    model_config = SettingsConfigDict(
        # Root .env sits one level above backend/
        env_file=("../.env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "School Student Management System"
    app_env: str = "development"

    database_url: str
    # Clever Cloud / managed MySQL often requires TLS
    database_ssl: bool = False

    jwt_secret_key: str
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    # Comma-separated browser origins allowed to call the API
    cors_origins: str = "http://127.0.0.1:5173,http://localhost:5173"

    # Path 2 OCR: mock | textract
    ocr_provider: str = "mock"
    # Textract is NOT available in af-south-1 — use e.g. eu-west-1
    aws_region: str = "eu-west-1"
    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""
    aws_textract_s3_bucket: str = ""

    @field_validator("database_ssl", mode="before")
    @classmethod
    def parse_bool(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().lower() in {"1", "true", "yes", "on"}
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        origins: list[str] = []
        for part in self.cors_origins.split(","):
            # Strip quotes/spaces/trailing slash (common Render env mistakes)
            cleaned = part.strip().strip("\"'").rstrip("/")
            if cleaned:
                origins.append(cleaned)
        return origins


settings = Settings()
