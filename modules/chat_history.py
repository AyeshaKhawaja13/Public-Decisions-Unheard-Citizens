import json
import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class ChatHistoryStore:
    """Persist chat records and only the local document copies needed to reopen them."""

    def __init__(self, directory: str | Path | None = None):
        if directory is not None:
            self.directory = Path(directory)
        elif os.getenv("PUBLIC_DECISIONS_HISTORY_DIR"):
            self.directory = Path(os.environ["PUBLIC_DECISIONS_HISTORY_DIR"])
        elif os.getenv("LOCALAPPDATA"):
            self.directory = Path(os.environ["LOCALAPPDATA"]) / "PublicDecisions" / "history"
        else:
            self.directory = Path.home() / ".public_decisions" / "history"
        self.documents_directory = self.directory / "documents"
        self.directory.mkdir(parents=True, exist_ok=True)
        self.documents_directory.mkdir(parents=True, exist_ok=True)
        self.database_path = self.directory / "history.sqlite3"
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection = self._connect()
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def _initialize(self) -> None:
        with self._connection() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS documents (
                    source_id TEXT PRIMARY KEY,
                    source_name TEXT NOT NULL,
                    source_kind TEXT NOT NULL CHECK (source_kind IN ('sample', 'upload')),
                    title TEXT NOT NULL,
                    metadata_json TEXT NOT NULL,
                    stored_filename TEXT,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY,
                    source_id TEXT NOT NULL REFERENCES documents(source_id) ON DELETE CASCADE,
                    title TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
                    role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
                    content TEXT NOT NULL,
                    passages_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS conversations_updated_at
                    ON conversations(updated_at DESC);
                CREATE INDEX IF NOT EXISTS messages_conversation_id
                    ON messages(conversation_id, id);
                """
            )

    def save_document(
        self,
        source_id: str,
        source_name: str,
        source_kind: str,
        title: str,
        metadata: dict,
        source_bytes: bytes | None = None,
    ) -> dict:
        if source_kind not in {"sample", "upload"}:
            raise ValueError("Unsupported document source kind.")
        stored_filename = None
        created_file = None
        existing = self.get_document(source_id)

        if source_kind == "upload":
            suffix = Path(source_name).suffix.casefold()
            if suffix not in {".pdf", ".docx", ".png", ".jpg", ".jpeg", ".webp"}:
                raise ValueError("Unsupported document file type for local history.")
            if not source_bytes:
                if existing is None or not self._stored_file_exists(existing):
                    raise ValueError("The uploaded document is unavailable for local chat history.")
            elif existing is None or not self._stored_file_exists(existing):
                stored_filename = f"{uuid.uuid4().hex}{suffix}"
                destination = self.documents_directory / stored_filename
                temporary = self.documents_directory / f"{stored_filename}.tmp"
                temporary.write_bytes(source_bytes)
                os.replace(temporary, destination)
                created_file = destination
            else:
                stored_filename = existing["stored_filename"]
        elif existing is not None:
            stored_filename = existing["stored_filename"]

        try:
            with self._connection() as connection:
                connection.execute(
                    """
                    INSERT INTO documents (
                        source_id, source_name, source_kind, title, metadata_json,
                        stored_filename, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(source_id) DO UPDATE SET
                        source_name = excluded.source_name,
                        source_kind = excluded.source_kind,
                        title = excluded.title,
                        metadata_json = excluded.metadata_json,
                        stored_filename = CASE
                            WHEN excluded.stored_filename IS NOT NULL
                            THEN excluded.stored_filename
                            ELSE documents.stored_filename
                        END
                    """,
                    (
                        source_id,
                        source_name,
                        source_kind,
                        title or source_name,
                        json.dumps(metadata or {}, ensure_ascii=False),
                        stored_filename,
                        _utc_now(),
                    ),
                )
        except Exception:
            if created_file is not None:
                created_file.unlink(missing_ok=True)
            raise
        return self.get_document(source_id)

    def _stored_file_exists(self, document: dict) -> bool:
        filename = document.get("stored_filename")
        if not filename or Path(filename).name != filename:
            return False
        return (self.documents_directory / filename).is_file()

    def load_document_bytes(self, source_id: str) -> bytes:
        document = self.get_document(source_id)
        if document is None:
            raise FileNotFoundError("The document reference is no longer available.")
        if document["source_kind"] != "upload" or not self._stored_file_exists(document):
            raise FileNotFoundError("The locally stored uploaded document is unavailable.")
        return (self.documents_directory / document["stored_filename"]).read_bytes()

    def get_document(self, source_id: str) -> dict | None:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT * FROM documents WHERE source_id = ?", (source_id,)
            ).fetchone()
        return self._document_record(row) if row else None

    @staticmethod
    def _document_record(row: sqlite3.Row) -> dict:
        record = dict(row)
        record["metadata"] = json.loads(record.pop("metadata_json"))
        return record

    def create_conversation(self, source_id: str, title: str) -> str:
        conversation_id = uuid.uuid4().hex
        now = _utc_now()
        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO conversations (id, source_id, title, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (conversation_id, source_id, title, now, now),
            )
        return conversation_id

    def latest_for_document(self, source_id: str) -> dict | None:
        with self._connection() as connection:
            row = connection.execute(
                """
                SELECT id FROM conversations
                WHERE source_id = ?
                ORDER BY updated_at DESC, created_at DESC
                LIMIT 1
                """,
                (source_id,),
            ).fetchone()
        return self.get_conversation(row["id"]) if row else None

    def list_conversations(self) -> list[dict]:
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT c.id, c.title, c.created_at, c.updated_at, d.source_id,
                       d.source_name, d.source_kind, d.title AS document_title
                FROM conversations c
                JOIN documents d ON d.source_id = c.source_id
                ORDER BY c.updated_at DESC, c.created_at DESC
                """
            ).fetchall()
        return [dict(row) for row in rows]

    def get_conversation(self, conversation_id: str) -> dict | None:
        with self._connection() as connection:
            row = connection.execute(
                """
                SELECT c.id, c.title, c.created_at, c.updated_at,
                       d.source_id, d.source_name, d.source_kind, d.title AS document_title,
                       d.metadata_json, d.stored_filename
                FROM conversations c
                JOIN documents d ON d.source_id = c.source_id
                WHERE c.id = ?
                """,
                (conversation_id,),
            ).fetchone()
            if row is None:
                return None
            messages = connection.execute(
                """
                SELECT role, content, passages_json
                FROM messages WHERE conversation_id = ? ORDER BY id
                """,
                (conversation_id,),
            ).fetchall()
        record = dict(row)
        record["metadata"] = json.loads(record.pop("metadata_json"))
        record["messages"] = [
            {
                "role": message["role"],
                "content": message["content"],
                "passages": json.loads(message["passages_json"]),
            }
            for message in messages
        ]
        return record

    def append_message(
        self,
        conversation_id: str,
        role: str,
        content: str,
        passages: list[dict] | None = None,
    ) -> None:
        if role not in {"user", "assistant"}:
            raise ValueError("Conversation messages must be user or assistant messages.")
        content = content.strip()
        if not content:
            raise ValueError("Conversation messages cannot be empty.")
        now = _utc_now()
        with self._connection() as connection:
            conversation = connection.execute(
                "SELECT title FROM conversations WHERE id = ?", (conversation_id,)
            ).fetchone()
            if conversation is None:
                raise KeyError("Conversation does not exist.")
            first_user_message = role == "user" and connection.execute(
                "SELECT 1 FROM messages WHERE conversation_id = ? AND role = 'user' LIMIT 1",
                (conversation_id,),
            ).fetchone() is None
            connection.execute(
                """
                INSERT INTO messages (
                    conversation_id, role, content, passages_json, created_at
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (
                    conversation_id,
                    role,
                    content,
                    json.dumps(passages or [], ensure_ascii=False),
                    now,
                ),
            )
            if first_user_message:
                title = " ".join(content.split())
                if len(title) > 72:
                    title = title[:69].rstrip() + "..."
                connection.execute(
                    "UPDATE conversations SET title = ?, updated_at = ? WHERE id = ?",
                    (title, now, conversation_id),
                )
            else:
                connection.execute(
                    "UPDATE conversations SET updated_at = ? WHERE id = ?",
                    (now, conversation_id),
                )

    def delete_conversation(self, conversation_id: str) -> None:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT source_id FROM conversations WHERE id = ?", (conversation_id,)
            ).fetchone()
            if row is None:
                return
            source_id = row["source_id"]
            connection.execute("DELETE FROM conversations WHERE id = ?", (conversation_id,))
            remaining = connection.execute(
                "SELECT 1 FROM conversations WHERE source_id = ? LIMIT 1", (source_id,)
            ).fetchone()
            if remaining is None:
                document = connection.execute(
                    "SELECT stored_filename FROM documents WHERE source_id = ?",
                    (source_id,),
                ).fetchone()
                connection.execute("DELETE FROM documents WHERE source_id = ?", (source_id,))
            else:
                document = None
        if document and document["stored_filename"]:
            filename = document["stored_filename"]
            if Path(filename).name == filename:
                (self.documents_directory / filename).unlink(missing_ok=True)
