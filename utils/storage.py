"""
Persistent storage for DocuMind AI using SQLite + disk-backed FAISS/NumPy.
Includes owner_id scoping so concurrent visitors on a deployed app stay completely isolated.
"""

from __future__ import annotations

import json
import shutil
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import faiss
import numpy as np

from config import DATA_DIR, DB_PATH, INDEX_DIR

DEFAULT_OWNER_ID = "local"
DEFAULT_WORKSPACE_NAME = "My Documents"


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _ensure_dirs() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    INDEX_DIR.mkdir(parents=True, exist_ok=True)


def workspace_index_dir(workspace_id: str) -> Path:
    return INDEX_DIR / workspace_id


@contextmanager
def get_connection():
    _ensure_dirs()
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    """Create or migrate database schema safely."""
    with get_connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS workspaces (
                id TEXT PRIMARY KEY,
                owner_id TEXT NOT NULL DEFAULT 'local',
                name TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE (owner_id, name)
            );

            CREATE TABLE IF NOT EXISTS documents (
                id TEXT PRIMARY KEY,
                workspace_id TEXT NOT NULL,
                file_name TEXT NOT NULL,
                file_hash TEXT NOT NULL,
                file_type TEXT NOT NULL,
                page_count INTEGER NOT NULL DEFAULT 0,
                chunk_count INTEGER NOT NULL DEFAULT 0,
                char_count INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                FOREIGN KEY (workspace_id) REFERENCES workspaces(id) ON DELETE CASCADE,
                UNIQUE (workspace_id, file_hash)
            );

            CREATE TABLE IF NOT EXISTS pages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                workspace_id TEXT NOT NULL,
                document_id TEXT NOT NULL,
                file_name TEXT NOT NULL,
                page INTEGER NOT NULL,
                text TEXT NOT NULL,
                FOREIGN KEY (workspace_id) REFERENCES workspaces(id) ON DELETE CASCADE,
                FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS chunks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                workspace_id TEXT NOT NULL,
                document_id TEXT NOT NULL,
                chunk_id INTEGER NOT NULL,
                file_name TEXT NOT NULL,
                page INTEGER NOT NULL,
                text TEXT NOT NULL,
                FOREIGN KEY (workspace_id) REFERENCES workspaces(id) ON DELETE CASCADE,
                FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                workspace_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                sources_json TEXT,
                debug_json TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY (workspace_id) REFERENCES workspaces(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS artifacts (
                workspace_id TEXT NOT NULL,
                kind TEXT NOT NULL,
                content_json TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (workspace_id, kind),
                FOREIGN KEY (workspace_id) REFERENCES workspaces(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_documents_ws ON documents(workspace_id);
            CREATE INDEX IF NOT EXISTS idx_pages_ws ON pages(workspace_id);
            CREATE INDEX IF NOT EXISTS idx_chunks_ws ON chunks(workspace_id);
            CREATE INDEX IF NOT EXISTS idx_messages_ws ON messages(workspace_id);
            """
        )

        # Seamless migration for existing v4.0 DBs created before owner_id existed:
        # rebuild workspaces table so uniqueness is scoped to (owner_id, name).
        cols = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(workspaces)").fetchall()
        }
        if "owner_id" not in cols:
            conn.execute("PRAGMA foreign_keys = OFF;")
            conn.executescript(
                """
                CREATE TABLE workspaces_new (
                    id TEXT PRIMARY KEY,
                    owner_id TEXT NOT NULL DEFAULT 'local',
                    name TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE (owner_id, name)
                );
                INSERT INTO workspaces_new (id, owner_id, name, created_at, updated_at)
                SELECT id, 'local', name, created_at, updated_at FROM workspaces;
                DROP TABLE workspaces;
                ALTER TABLE workspaces_new RENAME TO workspaces;
                """
            )
            conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_workspaces_owner ON workspaces(owner_id)"
        )


def ensure_owner_workspace(owner_id: str = DEFAULT_OWNER_ID) -> dict[str, Any]:
    """Ensure the given owner has at least one notebook/workspace and return their list."""
    init_db()
    existing = list_workspaces(owner_id=owner_id)
    if existing:
        return existing[0]
    return create_workspace(DEFAULT_WORKSPACE_NAME, owner_id=owner_id)


# ---------------------------------------------------------------------------
# Workspaces (Notebooks)
# ---------------------------------------------------------------------------

def list_workspaces(owner_id: str = DEFAULT_OWNER_ID) -> list[dict[str, Any]]:
    init_db()
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT w.id, w.owner_id, w.name, w.created_at, w.updated_at,
                   COUNT(DISTINCT d.id) AS doc_count
            FROM workspaces w
            LEFT JOIN documents d ON d.workspace_id = w.id
            WHERE w.owner_id = ?
            GROUP BY w.id
            ORDER BY w.updated_at DESC, w.created_at ASC
            """,
            (owner_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def create_workspace(name: str, owner_id: str = DEFAULT_OWNER_ID) -> dict[str, Any]:
    init_db()
    clean_name = name.strip()
    if not clean_name:
        raise ValueError("Please enter a notebook name.")

    ws_id = uuid.uuid4().hex[:12]
    now = _utc_now()
    with get_connection() as conn:
        existing = conn.execute(
            "SELECT id FROM workspaces WHERE owner_id = ? AND lower(name) = lower(?)",
            (owner_id, clean_name),
        ).fetchone()
        if existing:
            raise ValueError(f"You already have a notebook named '{clean_name}'.")
        conn.execute(
            "INSERT INTO workspaces (id, owner_id, name, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
            (ws_id, owner_id, clean_name, now, now),
        )
    return {
        "id": ws_id,
        "owner_id": owner_id,
        "name": clean_name,
        "created_at": now,
        "updated_at": now,
        "doc_count": 0,
    }


def delete_workspace(workspace_id: str, owner_id: str = DEFAULT_OWNER_ID) -> None:
    init_db()
    with get_connection() as conn:
        count = conn.execute(
            "SELECT COUNT(*) AS c FROM workspaces WHERE owner_id = ?",
            (owner_id,),
        ).fetchone()["c"]
        if count <= 1:
            raise ValueError("You need at least one notebook.")
        conn.execute(
            "DELETE FROM workspaces WHERE id = ? AND owner_id = ?",
            (workspace_id, owner_id),
        )

    idx_dir = workspace_index_dir(workspace_id)
    if idx_dir.exists():
        shutil.rmtree(idx_dir, ignore_errors=True)


def clear_owner_data(owner_id: str) -> None:
    """Delete all notebooks, documents, chats, and indexes for a single user/session."""
    init_db()
    ws_ids = [w["id"] for w in list_workspaces(owner_id=owner_id)]
    with get_connection() as conn:
        conn.execute("DELETE FROM workspaces WHERE owner_id = ?", (owner_id,))
    for ws_id in ws_ids:
        idx_dir = workspace_index_dir(ws_id)
        if idx_dir.exists():
            shutil.rmtree(idx_dir, ignore_errors=True)
    ensure_owner_workspace(owner_id=owner_id)


# ---------------------------------------------------------------------------
# Documents, Pages & Chunks
# ---------------------------------------------------------------------------

def list_documents(workspace_id: str) -> list[dict[str, Any]]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, workspace_id, file_name, file_hash, file_type,
                   page_count, chunk_count, char_count, created_at
            FROM documents
            WHERE workspace_id = ?
            ORDER BY created_at ASC
            """,
            (workspace_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def has_document_hash(workspace_id: str, file_hash: str) -> bool:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT 1 FROM documents WHERE workspace_id = ? AND file_hash = ?",
            (workspace_id, file_hash),
        ).fetchone()
        return row is not None


def save_document(
    workspace_id: str,
    file_name: str,
    file_hash: str,
    file_type: str,
    pages: list[dict],
    chunks: list[dict],
) -> str:
    doc_id = uuid.uuid4().hex[:12]
    char_count = sum(len(p["text"]) for p in pages)
    now = _utc_now()

    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO documents (
                id, workspace_id, file_name, file_hash, file_type,
                page_count, chunk_count, char_count, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                doc_id,
                workspace_id,
                file_name,
                file_hash,
                file_type,
                len(pages),
                len(chunks),
                char_count,
                now,
            ),
        )

        conn.executemany(
            """
            INSERT INTO pages (workspace_id, document_id, file_name, page, text)
            VALUES (?, ?, ?, ?, ?)
            """,
            [
                (workspace_id, doc_id, p["file_name"], int(p["page"]), p["text"])
                for p in pages
            ],
        )

        conn.executemany(
            """
            INSERT INTO chunks (workspace_id, document_id, chunk_id, file_name, page, text)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    workspace_id,
                    doc_id,
                    int(c["chunk_id"]),
                    c["file_name"],
                    int(c["page"]),
                    c["text"],
                )
                for c in chunks
            ],
        )

        conn.execute(
            "UPDATE workspaces SET updated_at = ? WHERE id = ?",
            (now, workspace_id),
        )

    return doc_id


def delete_document(workspace_id: str, document_id: str) -> None:
    with get_connection() as conn:
        conn.execute(
            "DELETE FROM documents WHERE id = ? AND workspace_id = ?",
            (document_id, workspace_id),
        )
        conn.execute(
            "UPDATE workspaces SET updated_at = ? WHERE id = ?",
            (_utc_now(), workspace_id),
        )


def load_pages(workspace_id: str) -> list[dict[str, Any]]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT document_id, file_name, page, text
            FROM pages
            WHERE workspace_id = ?
            ORDER BY id ASC
            """,
            (workspace_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def load_chunks(workspace_id: str) -> list[dict[str, Any]]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT chunk_id, document_id, file_name, page, text
            FROM chunks
            WHERE workspace_id = ?
            ORDER BY id ASC
            """,
            (workspace_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def get_next_chunk_id(workspace_id: str) -> int:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT MAX(chunk_id) AS m FROM chunks WHERE workspace_id = ?",
            (workspace_id,),
        ).fetchone()
        return (row["m"] + 1) if row["m"] is not None else 0


# ---------------------------------------------------------------------------
# Vector Artifacts on Disk
# ---------------------------------------------------------------------------

def save_vector_artifacts(workspace_id: str, index: faiss.Index, embeddings: np.ndarray) -> None:
    idx_dir = workspace_index_dir(workspace_id)
    idx_dir.mkdir(parents=True, exist_ok=True)
    faiss.write_index(index, str(idx_dir / "faiss.index"))
    np.save(str(idx_dir / "embeddings.npy"), np.asarray(embeddings, dtype="float32"))


def load_vector_artifacts(workspace_id: str) -> tuple[faiss.Index | None, np.ndarray | None]:
    idx_dir = workspace_index_dir(workspace_id)
    index_path = idx_dir / "faiss.index"
    emb_path = idx_dir / "embeddings.npy"
    if not index_path.exists() or not emb_path.exists():
        return None, None
    index = faiss.read_index(str(index_path))
    embeddings = np.load(str(emb_path))
    return index, embeddings


def clear_vector_artifacts(workspace_id: str) -> None:
    idx_dir = workspace_index_dir(workspace_id)
    if idx_dir.exists():
        shutil.rmtree(idx_dir, ignore_errors=True)


# ---------------------------------------------------------------------------
# Messages & Artifacts
# ---------------------------------------------------------------------------

def append_message(
    workspace_id: str,
    role: str,
    content: str,
    sources: list[dict] | None = None,
    debug: list[dict] | None = None,
) -> None:
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO messages (workspace_id, role, content, sources_json, debug_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                workspace_id,
                role,
                content,
                json.dumps(sources or []),
                json.dumps(debug or []),
                _utc_now(),
            ),
        )


def load_messages(workspace_id: str) -> list[dict[str, Any]]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT role, content, sources_json, debug_json, created_at
            FROM messages
            WHERE workspace_id = ?
            ORDER BY id ASC
            """,
            (workspace_id,),
        ).fetchall()
        messages = []
        for r in rows:
            messages.append(
                {
                    "role": r["role"],
                    "content": r["content"],
                    "sources": json.loads(r["sources_json"] or "[]"),
                    "debug": json.loads(r["debug_json"] or "[]"),
                    "created_at": r["created_at"],
                }
            )
        return messages


def clear_messages(workspace_id: str) -> None:
    with get_connection() as conn:
        conn.execute("DELETE FROM messages WHERE workspace_id = ?", (workspace_id,))


def save_artifact(workspace_id: str, kind: str, data: Any) -> None:
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO artifacts (workspace_id, kind, content_json, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(workspace_id, kind) DO UPDATE SET
                content_json = excluded.content_json,
                updated_at = excluded.updated_at
            """,
            (workspace_id, kind, json.dumps(data), _utc_now()),
        )


def load_artifacts(workspace_id: str) -> dict[str, Any]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT kind, content_json FROM artifacts WHERE workspace_id = ?",
            (workspace_id,),
        ).fetchall()
        out: dict[str, Any] = {}
        for r in rows:
            try:
                out[r["kind"]] = json.loads(r["content_json"])
            except json.JSONDecodeError:
                out[r["kind"]] = None
        return out


def clear_artifacts(workspace_id: str) -> None:
    with get_connection() as conn:
        conn.execute("DELETE FROM artifacts WHERE workspace_id = ?", (workspace_id,))
