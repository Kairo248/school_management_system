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

    jwt_secret_key: str
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    # Path 2 OCR: mock | textract
    ocr_provider: str = "mock"
    # Textract is NOT available in af-south-1 — use e.g. eu-west-1
    aws_region: str = "eu-west-1"
    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""
    aws_textract_s3_bucket: str = ""


settings = Settings()
