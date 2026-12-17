"""SQLAlchemy database engine and session configuration for Neon via pg8000."""

from collections.abc import Generator
import ssl
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import NullPool

from app.core.config import DATABASE_URL, IS_PRODUCTION, IS_SERVERLESS


class Base(DeclarativeBase):
    """Base declarative class for future SQLAlchemy ORM models."""


def normalize_neon_pg8000_url(raw_url: str) -> tuple[str, dict[str, object]]:
    """Normalize a PostgreSQL/Neon URL for SQLAlchemy's pg8000 dialect.

    Strips libpq-specific query parameters (sslmode, channel_binding) that
    pg8000 does not accept as keyword arguments and converts them into a
    Python SSLContext in ``connect_args``.
    """
    cleaned = raw_url.strip()
    if not cleaned:
        raise ValueError("DATABASE_URL is not configured in backend/.env")

    parsed = urlsplit(cleaned)
    scheme = parsed.scheme.lower()
    if scheme in ("postgres", "postgresql", "postgresql+psycopg", "postgresql+pg8000"):
        target_scheme = "postgresql+pg8000"
    else:
        raise ValueError(f"Unsupported database scheme: {parsed.scheme!r}")

    query_pairs = parse_qsl(parsed.query, keep_blank_values=True)
    sslmode = "require"
    filtered_pairs: list[tuple[str, str]] = []

    for key, value in query_pairs:
        lower_key = key.lower()
        if lower_key == "sslmode":
            sslmode = value.lower() or "require"
        elif lower_key == "channel_binding":
            # libpq-only parameter not accepted by pg8000.connect()
            continue
        else:
            filtered_pairs.append((key, value))

    normalized_url = urlunsplit(
        (
            target_scheme,
            parsed.netloc,
            parsed.path,
            urlencode(filtered_pairs),
            parsed.fragment,
        )
    )

    connect_args: dict[str, object] = {}
    if sslmode != "disable":
        ssl_ctx = ssl.create_default_context()
        if sslmode == "require":
            # In libpq, sslmode=require encrypts transport via TLS without failing on
            # custom CA chains; verify_mode stays default unless verify-ca/verify-full
            # or system CA verifies Neon's public certificate cleanly.
            ssl_ctx.check_hostname = True
            ssl_ctx.verify_mode = ssl.CERT_REQUIRED
        connect_args["ssl_context"] = ssl_ctx

    return normalized_url, connect_args


def create_db_engine(database_url: str | None = None) -> Engine:
    """Create a SQLAlchemy Engine configured for Neon over pg8000.

    Uses NullPool in serverless/production environments (where Neon's -pooler
    handles pooling across ephemeral workers) and local connection pooling in
    long-lived development processes.
    """
    target_url = database_url if database_url is not None else DATABASE_URL
    normalized_url, connect_args = normalize_neon_pg8000_url(target_url)

    if IS_SERVERLESS or IS_PRODUCTION:
        return create_engine(
            normalized_url,
            connect_args=connect_args,
            poolclass=NullPool,
            pool_pre_ping=True,
        )

    return create_engine(
        normalized_url,
        connect_args=connect_args,
        pool_pre_ping=True,
        pool_recycle=300,
        pool_size=5,
        max_overflow=10,
    )


engine: Engine | None = create_db_engine() if DATABASE_URL else None
SessionLocal = (
    sessionmaker(bind=engine, autocommit=False, autoflush=False, class_=Session)
    if engine is not None
    else None
)


def get_db() -> Generator[Session, None, None]:
    """Yield a SQLAlchemy session per request."""
    if SessionLocal is None:
        raise RuntimeError("Database engine is not initialized (DATABASE_URL missing).")
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def verify_database_connection() -> tuple[bool, int | None]:
    """Execute SELECT 1 against Neon via SQLAlchemy and return (ok, value)."""
    if engine is None:
        raise RuntimeError("Database engine is not initialized (DATABASE_URL missing).")
    with engine.connect() as conn:
        result = conn.execute(text("SELECT 1")).scalar_one()
        return (result == 1, int(result) if result is not None else None)
