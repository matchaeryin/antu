"""SQLite 存取：复现任务 + 每个任务的逐步进度。"""

import json
import sqlite3
import time
import uuid

from . import config

_SCHEMA = """
CREATE TABLE IF NOT EXISTS repro (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'draft',
    created_at TEXT NOT NULL,
    source_text TEXT,
    plan_json TEXT,
    progress_json TEXT,
    pair_code TEXT,
    updated_at TEXT
);
"""


def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(config.DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def init() -> None:
    with _conn() as conn:
        conn.executescript(_SCHEMA)


def _now() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def _row_to_task(row: sqlite3.Row) -> dict:
    task = dict(row)
    task["plan"] = json.loads(task.pop("plan_json") or "null")
    task["progress"] = json.loads(task.pop("progress_json") or "null")
    return task


def create(title: str, source_text: str, plan: dict) -> dict:
    task_id = uuid.uuid4().hex[:12]
    progress = {
        "current": 0,
        "items": [
            {"index": i, "state": "pending", "seconds": 0, "note": ""}
            for i, _ in enumerate(plan.get("steps") or [])
        ],
    }
    with _conn() as conn:
        conn.execute(
            "INSERT INTO repro (id, title, status, created_at, source_text, plan_json, progress_json, updated_at)"
            " VALUES (?, ?, 'ready', ?, ?, ?, ?, ?)",
            (
                task_id,
                title,
                _now(),
                source_text,
                json.dumps(plan, ensure_ascii=False),
                json.dumps(progress, ensure_ascii=False),
                _now(),
            ),
        )
    task = get(task_id)
    assert task is not None
    return task


def list_tasks() -> list[dict]:
    with _conn() as conn:
        rows = conn.execute(
            "SELECT id, title, status, created_at, pair_code, updated_at FROM repro ORDER BY created_at DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def get(task_id: str) -> dict | None:
    with _conn() as conn:
        row = conn.execute("SELECT * FROM repro WHERE id = ?", (task_id,)).fetchone()
    return _row_to_task(row) if row else None


def update_plan(task_id: str, plan: dict) -> dict | None:
    with _conn() as conn:
        conn.execute(
            "UPDATE repro SET plan_json = ?, updated_at = ? WHERE id = ?",
            (json.dumps(plan, ensure_ascii=False), _now(), task_id),
        )
    return get(task_id)


def update_progress(task_id: str, progress: dict) -> dict | None:
    items = progress.get("items") or []
    all_done = bool(items) and all(it.get("state") in ("done", "skipped") for it in items)
    status = "done" if all_done else "running"
    with _conn() as conn:
        conn.execute(
            "UPDATE repro SET progress_json = ?, status = ?, updated_at = ? WHERE id = ?",
            (json.dumps(progress, ensure_ascii=False), status, _now(), task_id),
        )
    return get(task_id)


def update_title(task_id: str, title: str) -> None:
    with _conn() as conn:
        conn.execute("UPDATE repro SET title = ?, updated_at = ? WHERE id = ?", (title, _now(), task_id))


def issue_pair_code(task_id: str, code: str) -> None:
    with _conn() as conn:
        conn.execute("UPDATE repro SET pair_code = ?, updated_at = ? WHERE id = ?", (code, _now(), task_id))


def find_by_pair(code: str) -> dict | None:
    with _conn() as conn:
        row = conn.execute("SELECT * FROM repro WHERE pair_code = ?", (code,)).fetchone()
    return _row_to_task(row) if row else None


def latest_paired() -> dict | None:
    """眼镜端免输入配对：取最近一次生成过配对码、且仍在进行的任务。"""
    with _conn() as conn:
        row = conn.execute(
            "SELECT * FROM repro WHERE pair_code IS NOT NULL AND status != 'done'"
            " ORDER BY updated_at DESC LIMIT 1"
        ).fetchone()
    return _row_to_task(row) if row else None


def delete(task_id: str) -> None:
    with _conn() as conn:
        conn.execute("DELETE FROM repro WHERE id = ?", (task_id,))
