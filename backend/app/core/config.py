import os
from pathlib import Path
import secrets
from dotenv import load_dotenv

ENV_PATH = Path(__file__).resolve().parents[2] / ".env"
load_dotenv(dotenv_path=ENV_PATH)


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    return raw.strip().lower() in {"1", "true", "yes"}


def _parse_origins(raw: str) -> list[str]:
    origins: list[str] = []
    for item in raw.split(","):
        cleaned = item.strip().rstrip("/")
        # Never allow wildcard origins when allow_credentials=True is enabled.
        if cleaned and cleaned != "*":
            origins.append(cleaned)
    return origins


IS_VERCEL = _env_bool("VERCEL", False)
IS_SERVERLESS = IS_VERCEL or _env_bool("SERVERLESS", False)

APP_NAME = os.getenv("APP_NAME", "S_Chat API")
APP_VERSION = os.getenv("APP_VERSION", "0.3.0")
ENVIRONMENT = os.getenv(
    "ENVIRONMENT",
    "production" if IS_VERCEL else "development",
).strip().lower()
IS_PRODUCTION = ENVIRONMENT == "production"

PRODUCTION_FRONTEND_URL = "https://s-chat-iota.vercel.app"
DEFAULT_LOCAL_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]

FRONTEND_URL = os.getenv(
    "FRONTEND_URL",
    PRODUCTION_FRONTEND_URL if IS_PRODUCTION else "http://localhost:3000",
).strip().rstrip("/")

_RAW_CORS_ORIGINS = _parse_origins(os.getenv("CORS_ORIGINS", ""))


def build_allowed_origins() -> list[str]:
    """Build deduplicated CORS origins without exposing localhost in production."""
    candidates: list[str] = [PRODUCTION_FRONTEND_URL]
    if not IS_PRODUCTION:
        candidates.extend(DEFAULT_LOCAL_ORIGINS)

    if FRONTEND_URL and FRONTEND_URL != "*":
        candidates.append(FRONTEND_URL)

    candidates.extend(_RAW_CORS_ORIGINS)
    return list(dict.fromkeys(candidates))


ALLOWED_ORIGINS = build_allowed_origins()

# Ollama AI Runtime
_DEFAULT_OLLAMA_URL = "" if IS_SERVERLESS else "http://127.0.0.1:11434"
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", _DEFAULT_OLLAMA_URL).strip().rstrip("/")
OLLAMA_API_KEY = os.getenv("OLLAMA_API_KEY", "").strip()
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen3:4b")
# Controls whether internal thinking is forwarded/shown to the client (false = hide reasoning)
OLLAMA_THINK = _env_bool("OLLAMA_THINK", default=False)
# "auto" inspects /api/show so thinking-only models (e.g. Qwen3-4B-Thinking-2507) keep
# Ollama's thinking/content parser intact instead of leaking <think> text into content.
OLLAMA_THINK_PARAM_MODE = os.getenv("OLLAMA_THINK_PARAM_MODE", "auto").strip().lower()
OLLAMA_CONNECT_TIMEOUT_SECONDS = float(
    os.getenv("OLLAMA_CONNECT_TIMEOUT_SECONDS", "15.0")
)
OLLAMA_TIMEOUT_SECONDS = float(
    os.getenv("OLLAMA_TIMEOUT_SECONDS", "55.0" if IS_SERVERLESS else "300.0")
)
OLLAMA_KEEP_ALIVE = os.getenv("OLLAMA_KEEP_ALIVE", "30m")
OLLAMA_NUM_CTX = int(os.getenv("OLLAMA_NUM_CTX", "4096"))
OLLAMA_NUM_PREDICT = int(os.getenv("OLLAMA_NUM_PREDICT", "4096"))
OLLAMA_GREETING_NUM_PREDICT = int(os.getenv("OLLAMA_GREETING_NUM_PREDICT", "1536"))
OLLAMA_TEMPERATURE = float(os.getenv("OLLAMA_TEMPERATURE", "0.6"))
OLLAMA_TOP_P = float(os.getenv("OLLAMA_TOP_P", "0.9"))
OLLAMA_WARMUP_ON_STARTUP = _env_bool(
    "OLLAMA_WARMUP_ON_STARTUP",
    default=not IS_SERVERLESS,
)

# Conversation context windowing (keeps prompt evaluation fast on CPU-hosted models)
CHAT_MAX_CONTEXT_MESSAGES = int(os.getenv("CHAT_MAX_CONTEXT_MESSAGES", "16"))
CHAT_MAX_CONTEXT_CHARS = int(os.getenv("CHAT_MAX_CONTEXT_CHARS", "6000"))

# Neon Database
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
DIRECT_DATABASE_URL = os.getenv("DIRECT_DATABASE_URL", "").strip()

# Auth & JWT
_EPHEMERAL_DEV_SECRET = secrets.token_urlsafe(48)
JWT_SECRET_KEY = (
    os.getenv("JWT_SECRET_KEY", "").strip()
    or os.getenv("SECRET_KEY", "").strip()
)
if not JWT_SECRET_KEY:
    if IS_PRODUCTION:
        raise RuntimeError("JWT_SECRET_KEY must be set in production")
    JWT_SECRET_KEY = _EPHEMERAL_DEV_SECRET

JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "15"))
REFRESH_TOKEN_EXPIRE_DAYS = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7"))
REFRESH_COOKIE_NAME = os.getenv("REFRESH_COOKIE_NAME", "schat_refresh_token")
COOKIE_SECURE = _env_bool("COOKIE_SECURE", default=IS_PRODUCTION)
COOKIE_SAMESITE = os.getenv("COOKIE_SAMESITE", "lax").strip().lower()

# Rate limiting
RATE_LIMIT_AUTH_PER_MINUTE = int(os.getenv("RATE_LIMIT_AUTH_PER_MINUTE", "30"))
RATE_LIMIT_CHAT_PER_MINUTE = int(os.getenv("RATE_LIMIT_CHAT_PER_MINUTE", "60"))
