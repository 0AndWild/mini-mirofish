import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

from backend.config import settings


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def _connect() -> Iterator[sqlite3.Connection]:
    db_path = Path(settings.db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    try:
        yield connection
        connection.commit()
    finally:
        connection.close()


def _row_to_dict(row: sqlite3.Row) -> Dict[str, Any]:
    return dict(row)


def _require_document(cursor: sqlite3.Cursor, document_id: int) -> None:
    cursor.execute("SELECT id FROM documents WHERE id = ?", (document_id,))
    if cursor.fetchone() is None:
        raise KeyError(f"document_id={document_id} 문서를 찾을 수 없습니다.")


def init_db() -> None:
    with _connect() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS documents (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              filename TEXT NOT NULL,
              content TEXT NOT NULL,
              created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS entities (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              document_id INTEGER NOT NULL,
              name TEXT NOT NULL,
              type TEXT NOT NULL,
              description TEXT,
              FOREIGN KEY(document_id) REFERENCES documents(id)
            );

            CREATE TABLE IF NOT EXISTS relations (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              document_id INTEGER NOT NULL,
              source TEXT NOT NULL,
              relation TEXT NOT NULL,
              target TEXT NOT NULL,
              evidence TEXT,
              FOREIGN KEY(document_id) REFERENCES documents(id)
            );

            CREATE TABLE IF NOT EXISTS agent_profiles (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              document_id INTEGER NOT NULL,
              entity_name TEXT NOT NULL,
              persona TEXT,
              goals TEXT,
              stance TEXT,
              speaking_style TEXT,
              likely_actions TEXT,
              FOREIGN KEY(document_id) REFERENCES documents(id)
            );

            CREATE TABLE IF NOT EXISTS simulation_logs (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              document_id INTEGER NOT NULL,
              round INTEGER NOT NULL,
              agent_name TEXT NOT NULL,
              action TEXT NOT NULL,
              content TEXT NOT NULL,
              created_at TEXT NOT NULL,
              FOREIGN KEY(document_id) REFERENCES documents(id)
            );

            CREATE TABLE IF NOT EXISTS reports (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              document_id INTEGER NOT NULL,
              topic TEXT NOT NULL,
              report TEXT NOT NULL,
              created_at TEXT NOT NULL,
              FOREIGN KEY(document_id) REFERENCES documents(id)
            );
            """
        )


def create_document(filename: str, content: str) -> int:
    with _connect() as conn:
        cursor = conn.execute(
            "INSERT INTO documents (filename, content, created_at) VALUES (?, ?, ?)",
            (filename, content, _now()),
        )
        return int(cursor.lastrowid)


def get_document(document_id: int) -> Dict[str, Any]:
    with _connect() as conn:
        row = conn.execute("SELECT * FROM documents WHERE id = ?", (document_id,)).fetchone()
    if row is None:
        raise KeyError(f"document_id={document_id} 문서를 찾을 수 없습니다.")
    return _row_to_dict(row)


def list_documents() -> List[Dict[str, Any]]:
    with _connect() as conn:
        rows = conn.execute("SELECT * FROM documents ORDER BY id DESC").fetchall()
    return [_row_to_dict(row) for row in rows]


def delete_document(document_id: int) -> Dict[str, Any]:
    with _connect() as conn:
        cursor = conn.cursor()
        _require_document(cursor, document_id)
        row = conn.execute("SELECT * FROM documents WHERE id = ?", (document_id,)).fetchone()
        conn.execute("DELETE FROM reports WHERE document_id = ?", (document_id,))
        conn.execute("DELETE FROM simulation_logs WHERE document_id = ?", (document_id,))
        conn.execute("DELETE FROM agent_profiles WHERE document_id = ?", (document_id,))
        conn.execute("DELETE FROM relations WHERE document_id = ?", (document_id,))
        conn.execute("DELETE FROM entities WHERE document_id = ?", (document_id,))
        conn.execute("DELETE FROM documents WHERE id = ?", (document_id,))
    document = _row_to_dict(row)
    deleted_files = _delete_document_files(document["filename"])
    return {"deleted_document": document, "deleted_files": deleted_files}


def _delete_document_files(filename: str) -> List[str]:
    if not filename:
        return []

    upload_root = Path(settings.upload_dir).resolve()
    candidates = [
        upload_root / filename,
        upload_root / "url" / filename,
    ]
    deleted = []
    for candidate in candidates:
        resolved = candidate.resolve()
        if upload_root not in resolved.parents and resolved != upload_root:
            continue
        if resolved.is_file():
            resolved.unlink()
            deleted.append(str(resolved))
    return deleted


def clear_graph(document_id: int) -> None:
    with _connect() as conn:
        _require_document(conn.cursor(), document_id)
        conn.execute("DELETE FROM relations WHERE document_id = ?", (document_id,))
        conn.execute("DELETE FROM entities WHERE document_id = ?", (document_id,))


def add_entities(document_id: int, entities: List[Dict[str, Any]]) -> None:
    with _connect() as conn:
        _require_document(conn.cursor(), document_id)
        conn.executemany(
            "INSERT INTO entities (document_id, name, type, description) VALUES (?, ?, ?, ?)",
            [
                (document_id, entity["name"], entity["type"], entity.get("description"))
                for entity in entities
            ],
        )


def add_relations(document_id: int, relations: List[Dict[str, Any]]) -> None:
    with _connect() as conn:
        _require_document(conn.cursor(), document_id)
        conn.executemany(
            """
            INSERT INTO relations (document_id, source, relation, target, evidence)
            VALUES (?, ?, ?, ?, ?)
            """,
            [
                (
                    document_id,
                    relation["source"],
                    relation["relation"],
                    relation["target"],
                    relation.get("evidence"),
                )
                for relation in relations
            ],
        )


def get_entities(document_id: int) -> List[Dict[str, Any]]:
    with _connect() as conn:
        _require_document(conn.cursor(), document_id)
        rows = conn.execute(
            "SELECT name, type, description FROM entities WHERE document_id = ? ORDER BY id",
            (document_id,),
        ).fetchall()
    return [_row_to_dict(row) for row in rows]


def get_relations(document_id: int) -> List[Dict[str, Any]]:
    with _connect() as conn:
        _require_document(conn.cursor(), document_id)
        rows = conn.execute(
            """
            SELECT source, relation, target, evidence
            FROM relations
            WHERE document_id = ?
            ORDER BY id
            """,
            (document_id,),
        ).fetchall()
    return [_row_to_dict(row) for row in rows]


def get_entity_relations(document_id: int, entity_name: str) -> List[Dict[str, Any]]:
    with _connect() as conn:
        _require_document(conn.cursor(), document_id)
        rows = conn.execute(
            """
            SELECT source, relation, target, evidence
            FROM relations
            WHERE document_id = ? AND (source = ? OR target = ?)
            ORDER BY id
            """,
            (document_id, entity_name, entity_name),
        ).fetchall()
    return [_row_to_dict(row) for row in rows]


def get_graph(document_id: int) -> Dict[str, List[Dict[str, Any]]]:
    return {"entities": get_entities(document_id), "relations": get_relations(document_id)}


def clear_agent_profiles(document_id: int) -> None:
    with _connect() as conn:
        _require_document(conn.cursor(), document_id)
        conn.execute("DELETE FROM agent_profiles WHERE document_id = ?", (document_id,))


def save_agent_profiles(document_id: int, profiles: List[Dict[str, Any]]) -> None:
    with _connect() as conn:
        _require_document(conn.cursor(), document_id)
        conn.executemany(
            """
            INSERT INTO agent_profiles
            (document_id, entity_name, persona, goals, stance, speaking_style, likely_actions)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    document_id,
                    profile["name"],
                    profile.get("persona"),
                    json.dumps(profile.get("goals", []), ensure_ascii=False),
                    profile.get("stance"),
                    profile.get("speaking_style"),
                    json.dumps(profile.get("likely_actions", []), ensure_ascii=False),
                )
                for profile in profiles
            ],
        )


def get_agent_profiles(document_id: int) -> List[Dict[str, Any]]:
    with _connect() as conn:
        _require_document(conn.cursor(), document_id)
        rows = conn.execute(
            """
            SELECT entity_name AS name, persona, goals, stance, speaking_style, likely_actions
            FROM agent_profiles
            WHERE document_id = ?
            ORDER BY id
            """,
            (document_id,),
        ).fetchall()

    profiles = []
    for row in rows:
        profile = _row_to_dict(row)
        profile["goals"] = json.loads(profile.get("goals") or "[]")
        profile["likely_actions"] = json.loads(profile.get("likely_actions") or "[]")
        profiles.append(profile)
    return profiles


def clear_simulation_logs(document_id: int) -> None:
    with _connect() as conn:
        _require_document(conn.cursor(), document_id)
        conn.execute("DELETE FROM simulation_logs WHERE document_id = ?", (document_id,))


def save_simulation_log(
    document_id: int,
    round: int,
    agent_name: str,
    action: str,
    content: str,
) -> None:
    with _connect() as conn:
        _require_document(conn.cursor(), document_id)
        conn.execute(
            """
            INSERT INTO simulation_logs
            (document_id, round, agent_name, action, content, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (document_id, round, agent_name, action, content, _now()),
        )


def get_simulation_logs(document_id: int) -> List[Dict[str, Any]]:
    with _connect() as conn:
        _require_document(conn.cursor(), document_id)
        rows = conn.execute(
            """
            SELECT id, round, agent_name, action, content, created_at
            FROM simulation_logs
            WHERE document_id = ?
            ORDER BY round, id
            """,
            (document_id,),
        ).fetchall()
    return [_row_to_dict(row) for row in rows]


def save_report(document_id: int, topic: str, report: str) -> int:
    with _connect() as conn:
        _require_document(conn.cursor(), document_id)
        cursor = conn.execute(
            "INSERT INTO reports (document_id, topic, report, created_at) VALUES (?, ?, ?, ?)",
            (document_id, topic, report, _now()),
        )
        return int(cursor.lastrowid)


def get_latest_report(document_id: int) -> Optional[Dict[str, Any]]:
    with _connect() as conn:
        _require_document(conn.cursor(), document_id)
        row = conn.execute(
            """
            SELECT id, topic, report, created_at
            FROM reports
            WHERE document_id = ?
            ORDER BY id DESC
            LIMIT 1
            """,
            (document_id,),
        ).fetchone()
    return _row_to_dict(row) if row is not None else None
