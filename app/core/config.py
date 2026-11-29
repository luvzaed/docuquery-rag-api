"""Configuration is loaded from the project .env or process environment."""
import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")

DATABASE_URL = os.getenv("DATABASE_URL", "")
API_KEY = os.getenv("API_KEY", "")
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2")
OLLAMA_TIMEOUT_SECONDS = 120.0
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
CORS_ORIGINS = [origin.strip() for origin in os.getenv("CORS_ORIGINS", "").split(",") if origin.strip()]

MAX_FILE_SIZE = 10 * 1024 * 1024
MAX_TEXT_CHARACTERS = 250_000
MAX_PDF_PAGES = 100
MAX_CHUNKS = 600
CHUNK_SIZE = 500
CHUNK_OVERLAP = 50


def validate_config() -> None:
    if len(API_KEY) < 32 or API_KEY.startswith("replace-"):
        raise RuntimeError("Set a random API_KEY of at least 32 characters in .env. Run scripts/setup_env.py.")
    if "*" in CORS_ORIGINS:
        raise RuntimeError("CORS_ORIGINS must list explicit origins; wildcard access is disabled.")
