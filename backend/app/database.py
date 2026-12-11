from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime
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
                    plan_json TEXT,
                    assets_json TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            columns = {
                row["name"] for row in connection.execute("PRAGMA table_info(video_jobs)")
            }
            if "plan_json" not in columns:
                connection.execute("ALTER TABLE video_jobs ADD COLUMN plan_json TEXT")
            if "assets_json" not in columns:
                connection.execute("ALTER TABLE video_jobs ADD COLUMN assets_json TEXT")

    @staticmethod
    def _decode(row: sqlite3.Row | None) -> dict[str, Any] | None:
        if row is None:
            return None
        record = dict(row)
        raw_plan = record.pop("plan_json", None)
        record["plan"] = json.loads(raw_plan) if raw_plan else None
        raw_assets = record.pop("assets_json", None)
        record["assets"] = json.loads(raw_assets) if raw_assets else None
        return record

    def create(self, job: dict[str, Any]) -> dict[str, Any]:
        now = datetime.now(UTC).isoformat()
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
        return self._decode(row)

    def list(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM video_jobs ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [self._decode(row) for row in rows]

    def save_plan(self, job_id: UUID, plan: dict[str, Any]) -> dict[str, Any] | None:
        now = datetime.now(UTC).isoformat()
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE video_jobs
                SET plan_json = ?, status = ?, progress = ?, error = NULL, updated_at = ?
                WHERE id = ?
                """,
                (json.dumps(plan, ensure_ascii=False), "planned", 10, now, str(job_id)),
            )
        return self.get(job_id)

    def mark_plan_failed(self, job_id: UUID, message: str) -> None:
        now = datetime.now(UTC).isoformat()
        with self._connect() as connection:
            connection.execute(
                "UPDATE video_jobs SET status = ?, error = ?, updated_at = ? WHERE id = ?",
                ("planning_failed", message[:1000], now, str(job_id)),
            )

    def save_assets(
        self, job_id: UUID, assets: list[dict[str, Any]]
    ) -> dict[str, Any] | None:
        now = datetime.now(UTC).isoformat()
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE video_jobs
                SET assets_json = ?, status = ?, progress = ?, error = NULL, updated_at = ?
                WHERE id = ?
                """,
                (json.dumps(assets, ensure_ascii=False), "assets_ready", 25, now, str(job_id)),
            )
        return self.get(job_id)
