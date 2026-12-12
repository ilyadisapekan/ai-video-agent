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
                    render_json TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            columns = {
                row["name"] for row in connection.execute("PRAGMA table_info(video_jobs)")
            }
            for column in ("plan_json", "assets_json", "render_json"):
                if column not in columns:
                    connection.execute(f"ALTER TABLE video_jobs ADD COLUMN {column} TEXT")

    @staticmethod
    def _decode(row: sqlite3.Row | None) -> dict[str, Any] | None:
        if row is None:
            return None
        record = dict(row)
        for column, field in (
            ("plan_json", "plan"),
            ("assets_json", "assets"),
            ("render_json", "render"),
        ):
            raw = record.pop(column, None)
            record[field] = json.loads(raw) if raw else None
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


    def start_pipeline(self, job_id: UUID) -> bool:
        now = datetime.now(UTC).isoformat()
        with self._connect() as connection:
            cursor = connection.execute(
                """
                UPDATE video_jobs
                SET status = ?, progress = ?, error = NULL, updated_at = ?
                WHERE id = ? AND status IN (
                    'queued', 'planned', 'assets_ready', 'planning_failed',
                    'assets_failed', 'render_failed', 'pipeline_failed'
                )
                """,
                ("pipeline_queued", 1, now, str(job_id)),
            )
        return cursor.rowcount == 1


    def recover_interrupted_pipeline_jobs(self) -> int:
        now = datetime.now(UTC).isoformat()
        with self._connect() as connection:
            cursor = connection.execute(
                """
                UPDATE video_jobs
                SET status = ?, progress = 1, error = NULL, updated_at = ?
                WHERE status IN (
                    'planning', 'planned', 'generating_assets', 'assets_ready',
                    'rendering', 'pipeline_running'
                )
                """,
                ("pipeline_queued", now),
            )
        return cursor.rowcount

    def claim_next_pipeline_job(self) -> UUID | None:
        now = datetime.now(UTC).isoformat()
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                """
                SELECT id FROM video_jobs
                WHERE status = 'pipeline_queued'
                ORDER BY created_at ASC
                LIMIT 1
                """
            ).fetchone()
            if row is None:
                return None
            cursor = connection.execute(
                """
                UPDATE video_jobs
                SET status = ?, updated_at = ?
                WHERE id = ? AND status = 'pipeline_queued'
                """,
                ("pipeline_running", now, row["id"]),
            )
            if cursor.rowcount != 1:
                return None
            return UUID(row["id"])

    def set_pipeline_stage(self, job_id: UUID, stage: str, progress: int) -> None:
        now = datetime.now(UTC).isoformat()
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE video_jobs
                SET status = ?, progress = ?, updated_at = ?
                WHERE id = ?
                """,
                (stage, max(0, min(progress, 99)), now, str(job_id)),
            )

    def mark_pipeline_failed(self, job_id: UUID, message: str) -> None:
        now = datetime.now(UTC).isoformat()
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE video_jobs
                SET status = ?, error = ?, updated_at = ?
                WHERE id = ?
                """,
                ("pipeline_failed", message[:1000], now, str(job_id)),
            )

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

    def save_render(
        self, job_id: UUID, render: dict[str, Any]
    ) -> dict[str, Any] | None:
        now = datetime.now(UTC).isoformat()
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE video_jobs
                SET render_json = ?, status = ?, progress = ?, error = NULL, updated_at = ?
                WHERE id = ?
                """,
                (json.dumps(render, ensure_ascii=False), "completed", 100, now, str(job_id)),
            )
        return self.get(job_id)

    def mark_render_failed(self, job_id: UUID, message: str) -> None:
        now = datetime.now(UTC).isoformat()
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE video_jobs SET status = ?, error = ?, updated_at = ?
                WHERE id = ?
                """,
                ("render_failed", message[:1000], now, str(job_id)),
            )
