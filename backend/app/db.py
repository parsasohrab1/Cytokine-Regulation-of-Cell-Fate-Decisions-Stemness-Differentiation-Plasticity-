from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

BACKEND_DIR = Path(__file__).resolve().parents[1]


class Base(DeclarativeBase):
    pass


def normalize_database_url(url: str) -> str:
    prefix = "sqlite:///./"
    if url.startswith(prefix):
        path = (BACKEND_DIR / url[len(prefix) :]).resolve()
        return "sqlite:///" + path.as_posix()
    return url


def init_db(url: str):
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    engine = create_engine(url, connect_args=connect_args, future=True)
    session_factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, future=True)
    from app import models  # noqa: F401

    Base.metadata.create_all(engine)
    return engine, session_factory
