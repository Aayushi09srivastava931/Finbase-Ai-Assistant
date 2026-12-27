"""Application settings, read from environment variables and backend/.env."""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Settings:
    llm_api_key: str = ""
    llm_model: str = "gemini-3.5-flash-lite"
    llm_timeout_seconds: float = 30.0

    data_dir: Path = BACKEND_DIR / "data"
    vector_db_path: Path = BACKEND_DIR / "vector_store"
    model_cache_dir: Path = BACKEND_DIR / "model_cache"
    log_dir: Path = BACKEND_DIR / "logs"
    frontend_urls: tuple[str, ...] = ("http://localhost:5173",)

    embedding_backend: str = "sentence-transformers"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"

    chunk_size: int = 700
    chunk_overlap: int = 100

    top_k: int = 5
    search_mode: str = "hybrid"  # "vector" or "hybrid" (vector + BM25)
    use_category_filter: bool = False
    # Also search each half of a two-part question on its own.
    split_questions: bool = True
    # Cosine similarity the best match must reach before the LLM is called.
    min_similarity: float = 0.30

    max_question_chars: int = 500
    history_turns: int = 4


def _resolve(value: str) -> Path:
    path = Path(value).expanduser()
    return path if path.is_absolute() else (BACKEND_DIR / path).resolve()


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    load_dotenv(BACKEND_DIR / ".env")
    env = os.environ.get
    defaults = Settings()

    api_key = (env("LLM_API_KEY") or env("GEMINI_API_KEY") or "").strip()
    if api_key == "your_api_key":
        api_key = ""

    return Settings(
        llm_api_key=api_key,
        llm_model=env("LLM_MODEL", defaults.llm_model).strip() or defaults.llm_model,
        llm_timeout_seconds=float(env("LLM_TIMEOUT_SECONDS", defaults.llm_timeout_seconds)),
        data_dir=_resolve(env("DATA_DIR", "data")),
        vector_db_path=_resolve(env("VECTOR_DB_PATH", "vector_store")),
        model_cache_dir=_resolve(env("MODEL_CACHE_DIR", "model_cache")),
        log_dir=_resolve(env("LOG_DIR", "logs")),
        frontend_urls=tuple(
            url.strip().rstrip("/")
            for url in env("FRONTEND_URL", defaults.frontend_urls[0]).split(",")
            if url.strip()
        ),
        embedding_backend=env("EMBEDDING_BACKEND", defaults.embedding_backend).strip().lower(),
        embedding_model=env("EMBEDDING_MODEL", defaults.embedding_model).strip(),
        chunk_size=int(env("CHUNK_SIZE", defaults.chunk_size)),
        chunk_overlap=int(env("CHUNK_OVERLAP", defaults.chunk_overlap)),
        top_k=int(env("TOP_K", defaults.top_k)),
        search_mode=env("SEARCH_MODE", defaults.search_mode).strip().lower(),
        use_category_filter=env("USE_CATEGORY_FILTER", "false").strip().lower() == "true",
        min_similarity=float(env("MIN_SIMILARITY", defaults.min_similarity)),
    )
