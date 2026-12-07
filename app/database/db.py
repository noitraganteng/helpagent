"""SQLite engine, session factory and schema creation."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.database.models import Base


class Database:
    def __init__(self, path: Path | str = ":memory:") -> None:
        self.path = Path(path) if path != ":memory:" else Path(":memory:")
        url = "sqlite://" if str(path) == ":memory:" else f"sqlite:///{self.path}"
        self.engine = create_engine(
            url,
            future=True,
            connect_args={"check_same_thread": False},
        )
        event.listen(self.engine, "connect", _configure_sqlite)
        self._session_factory = sessionmaker(
            bind=self.engine, expire_on_commit=False, future=True
        )

    def create_schema(self) -> None:
        Base.metadata.create_all(self.engine)
        self._migrate()

    def _migrate(self) -> None:
        """Add columns introduced after the first release (SQLite-safe)."""
        with self.engine.begin() as connection:
            rows = connection.exec_driver_sql("PRAGMA table_info(messages)").fetchall()
            if not rows:
                return
            columns = {row[1] for row in rows}
            if "attachments" not in columns:
                connection.exec_driver_sql(
                    "ALTER TABLE messages ADD COLUMN attachments TEXT NOT NULL DEFAULT ''"
                )
            if "context_text" not in columns:
                connection.exec_driver_sql(
                    "ALTER TABLE messages ADD COLUMN context_text TEXT NOT NULL DEFAULT ''"
                )

    @contextmanager
    def session(self) -> Iterator[Session]:
        session = self._session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    @property
    def session_factory(self) -> sessionmaker[Session]:
        return self._session_factory


def _configure_sqlite(dbapi_connection, _record) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA synchronous=NORMAL")
    cursor.execute("PRAGMA temp_store=MEMORY")
    cursor.execute("PRAGMA cache_size=-8000")
    cursor.execute("PRAGMA busy_timeout=5000")
    cursor.close()
