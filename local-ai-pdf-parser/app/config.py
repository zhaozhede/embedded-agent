import os
from pathlib import Path
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    APP_HOST: str = "127.0.0.1"
    APP_PORT: int = 7860
    DATA_DIR: str = "./data"

    VISION_PROVIDER: str = "kimi"
    KIMI_API_KEY: str = ""
    MOONSHOT_API_KEY: str = ""
    KIMI_BASE_URL: str = "https://api.moonshot.cn/v1"
    KIMI_MODEL: str = "kimi-k2.6"

    MAX_UPLOAD_MB: int = 500
    MAX_PARSE_WORKERS: int = 2
    MAX_VISION_WORKERS: int = 1

    ENABLE_VISION: bool = True
    OPEN_BROWSER: bool = True

    MARKDOWN_MODE: str = "hybrid"
    KEEP_PAGE_BREAKS: bool = True
    KEEP_FIGURE_IMAGES: bool = True
    KEEP_TABLE_FORMAT: bool = True
    REMOVE_REPEATED_HEADERS: bool = True
    REMOVE_REPEATED_FOOTERS: bool = True

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()

DATA_DIR = Path(settings.DATA_DIR)
UPLOADS_DIR = DATA_DIR / "uploads"
LIBRARY_DIR = DATA_DIR / "library"
CACHE_DIR = DATA_DIR / "cache"
TMP_DIR = DATA_DIR / "tmp"
DB_PATH = DATA_DIR / "app.sqlite3"

for d in [DATA_DIR, UPLOADS_DIR, LIBRARY_DIR, CACHE_DIR, TMP_DIR]:
    d.mkdir(parents=True, exist_ok=True)
