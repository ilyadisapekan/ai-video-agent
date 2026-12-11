import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import UUID


class JobRepository:
    def __init__(self, database_path: str) -> None:
        self.database_path = str(Path(database_path).expanduser())
        Path(self.database_path).resolve().parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path, timeout=15)
        connection.row_factory = sqlite3.Row
        return connection

    def initialize(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS video_jobs (
                    id TEXT PRIMARY KEY,
                    prompt TEXT NOT NULL,
                    video_format TEXT NOT NULL,
                    aspect_ratio TEXT NOT NULL,
                    language TEXT NOT NULL,
                    target_duration_seconds INTEGER NOT NULL,
                    style TEXT NOT NULL,
                    status TEXT NOT NULL,
                    progress INTEGER NOT NULL DEFAULT 0,
                    error TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )

    def create(self, job: dict[str, Any]) -> dict[str, Any]:
        now = datetime.now(timezone.utc).isoformat()
        record = {**job, "created_at": now, "updated_at": now}
        columns = ", ".join(record.keys())
        placeholders = ", ".join("?" for _ in record)
        values = tuple(str(value) if isinstance(value, UUID) else value for value in record.values())
        with self._connect() as connection:
            connection.execute(
                f"INSERT INTO video_jobs ({columns}) VALUES ({placeholders})", values
            )
        return self.get(UUID(str(job["id"])))

    def get(self, job_id: UUID) -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM video_jobs WHERE id = ?", (str(job_id),)
            ).fetchone()
        return dict(row) if row else None

    def list(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM video_jobs ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(row) for row in rows]
