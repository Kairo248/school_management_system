from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings


class Base(DeclarativeBase):
    """
    Base class for all SQLAlchemy models.

    Every table model will inherit from this so Alembic can discover them.
    """


# Engine = connection factory to MySQL
engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,  # checks connection health before using it
)

# SessionLocal = factory that creates DB sessions (one unit of work)
SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
)


def get_db() -> Generator[Session, None, None]:
    """
    FastAPI dependency that provides a database session per request.

    Analogy: borrow a clipboard, do your work, return it.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
