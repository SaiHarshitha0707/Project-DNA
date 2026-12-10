import logging
from pathlib import Path
from urllib.parse import quote_plus
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BASE_DIR.parent


class Settings(BaseSettings):
    """Application settings loaded from environment variables or backend/.env."""

    app_name: str = "Project DNA API"
    environment: str = "development"  # development | production | test
    log_level: str = "INFO"
    hf_token: str = ""
    colab_rag_url: str = ""
    colab_rag_api_key: str = ""

    # Database: prefers DATABASE_URL, then Railway's MYSQL_URL / MYSQL* vars
    database_url: str = ""
    mysql_url: str = ""
    mysqlhost: str = ""
    mysqlport: int = 3306
    mysqluser: str = ""
    mysqlpassword: str = ""
    mysqldatabase: str = ""

    # Connection pool sizing for MySQL
    db_pool_size: int = 10
    db_max_overflow: int = 20
    db_pool_recycle: int = 1800

    # JWT Security (override JWT_SECRET in production)
    jwt_secret: str = "dev-only-insecure-secret-change-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 1440

    # Optional initial admin bootstrap (via env vars or `python -m app.create_admin`)
    initial_admin_name: str = "Lab Staff"
    initial_admin_email: str = ""
    initial_admin_password: str = ""

    # Supabase Storage for component images
    supabase_url: str = ""
    supabase_service_key: str = ""
    supabase_bucket: str = "component-images"
    max_upload_bytes: int = 5 * 1024 * 1024

    # CORS origins (comma-separated) for local development
    cors_origins: str = "http://localhost:8000,http://127.0.0.1:8000"

    frontend_dir: Path = PROJECT_ROOT / "frontend"

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def effective_database_url(self) -> str:
        """
        Resolve the SQLAlchemy MySQL connection string.
        Normalizes `mysql://` (commonly provided by Railway) to `mysql+pymysql://`.
        """
        raw_url = (self.database_url or self.mysql_url).strip()
        if raw_url:
            if raw_url.startswith("mysql://"):
                return "mysql+pymysql://" + raw_url[len("mysql://"):]
            return raw_url

        if self.mysqlhost and self.mysqluser and self.mysqldatabase:
            encoded_pw = quote_plus(self.mysqlpassword)
            return (
                f"mysql+pymysql://{self.mysqluser}:{encoded_pw}"
                f"@{self.mysqlhost}:{self.mysqlport}/{self.mysqldatabase}"
            )

        raise RuntimeError(
            "MySQL database configuration is missing. Set DATABASE_URL (mysql+pymysql://...) "
            "or Railway's MYSQLHOST/MYSQLUSER/MYSQLPASSWORD/MYSQLDATABASE environment variables."
        )


settings = Settings()

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
