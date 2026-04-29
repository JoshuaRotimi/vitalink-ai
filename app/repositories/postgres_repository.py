import ast
import json
from contextlib import contextmanager
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
import psycopg2
import psycopg2.extras
import psycopg2.extensions
import psycopg2.pool
from datetime import datetime, timezone
from threading import Lock

from app.core.config import settings
from app.models.schemas import (
    AuditLogRecord,
    Channel,
    ConversationCreate,
    ConversationRead,
    ConversationStatus,
    DashboardSummary,
    MessageCreate,
    MessageRead,
    UserCreate,
    UserRead,
)

def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class PostgresRepository:
    def __init__(self, db_url: str | None = None) -> None:
        self.db_url = self._normalize_db_url(db_url or settings.postgres_db_url)
        if not self.db_url:
            raise ValueError("postgres_db_url is not configured.")
        self._lock = Lock()
        self._pool = psycopg2.pool.ThreadedConnectionPool(
            minconn=1,
            maxconn=10,
            dsn=self.db_url,
        )

    @staticmethod
    def _normalize_db_url(db_url: str) -> str:
        if not db_url:
            return db_url

        parsed = urlsplit(db_url)
        if not parsed.hostname or not parsed.hostname.endswith("render.com"):
            return db_url

        query = dict(parse_qsl(parsed.query, keep_blank_values=True))
        if "sslmode" in query:
            return db_url

        query["sslmode"] = "require"
        return urlunsplit(
            (
                parsed.scheme,
                parsed.netloc,
                parsed.path,
                urlencode(query),
                parsed.fragment,
            )
        )

    @contextmanager
    def _connect(self):
        conn = self._pool.getconn()
        try:
            yield conn
        except Exception:
            if not conn.closed:
                conn.rollback()
            raise
        finally:
            if conn.closed:
                self._pool.putconn(conn, close=True)
            else:
                if conn.info.transaction_status != psycopg2.extensions.TRANSACTION_STATUS_IDLE:
                    conn.rollback()
                self._pool.putconn(conn)

    @staticmethod
    def _encode_json(payload: dict) -> str:
        return json.dumps(payload)

    @staticmethod
    def _decode_json(payload: str) -> dict:
        if not payload:
            return {}
        try:
            decoded = json.loads(payload)
        except json.JSONDecodeError:
            try:
                decoded = ast.literal_eval(payload)
            except (SyntaxError, ValueError):
                return {}
        return decoded if isinstance(decoded, dict) else {}

    def bootstrap(self) -> None:
        with self._lock, self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS users (
                        id TEXT PRIMARY KEY,
                        email TEXT NOT NULL UNIQUE,
                        full_name TEXT NOT NULL,
                        role TEXT NOT NULL,
                        password_hash TEXT NOT NULL DEFAULT '',
                        created_at TEXT NOT NULL
                    );
                    """
                )
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS conversations (
                        id TEXT PRIMARY KEY,
                        customer_id TEXT NOT NULL,
                        channel TEXT NOT NULL,
                        customer_name TEXT,
                        customer_contact TEXT,
                        language TEXT NOT NULL,
                        status TEXT NOT NULL,
                        handoff_required INTEGER NOT NULL DEFAULT 0,
                        created_at TEXT NOT NULL,
                        last_active_at TEXT NOT NULL
                    );
                    """
                )
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS messages (
                        id TEXT PRIMARY KEY,
                        conversation_id TEXT NOT NULL,
                        direction TEXT NOT NULL,
                        content TEXT NOT NULL,
                        metadata_json TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        FOREIGN KEY (conversation_id) REFERENCES conversations(id)
                    );
                    """
                )
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS audit_logs (
                        id TEXT PRIMARY KEY,
                        actor TEXT NOT NULL,
                        action TEXT NOT NULL,
                        entity_type TEXT NOT NULL,
                        entity_id TEXT NOT NULL,
                        payload_json TEXT NOT NULL,
                        created_at TEXT NOT NULL
                    );
                    """
                )
                
                # Check for password_hash column (useful if migrating an older schema, but Postgres ALTER is different)
                cur.execute(
                    """
                    SELECT column_name 
                    FROM information_schema.columns 
                    WHERE table_name='users' and column_name='password_hash';
                    """
                )
                if not cur.fetchone():
                    cur.execute("ALTER TABLE users ADD COLUMN password_hash TEXT NOT NULL DEFAULT ''")
            conn.commit()

    def create_user(self, user_id: str, payload: UserCreate) -> UserRead:
        import bcrypt  # local import
        created_at = utc_now_iso()
        password_hash = bcrypt.hashpw(payload.password.encode(), bcrypt.gensalt()).decode()
        with self._lock, self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO users (id, email, full_name, role, password_hash, created_at)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (user_id, payload.email, payload.full_name, payload.role.value, password_hash, created_at),
                )
            conn.commit()
        return UserRead(
            id=user_id,
            email=payload.email,
            full_name=payload.full_name,
            role=payload.role,
            created_at=datetime.fromisoformat(created_at),
        )

    def count_users(self) -> int:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT COUNT(*) FROM users")
                return cur.fetchone()[0]

    def get_user_by_email(self, email: str) -> tuple[UserRead, str] | None:
        """Returns (UserRead, password_hash) or None."""
        with self._connect() as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(
                    "SELECT * FROM users WHERE email = %s", (email,)
                )
                row = cur.fetchone()
        if row is None:
            return None
        user = UserRead(
            id=row["id"],
            email=row["email"],
            full_name=row["full_name"],
            role=row["role"],
            created_at=datetime.fromisoformat(row["created_at"]),
        )
        return user, row["password_hash"]

    def list_users(self) -> list[UserRead]:
        with self._connect() as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute("SELECT * FROM users ORDER BY created_at DESC")
                rows = cur.fetchall()
        return [
            UserRead(
                id=row["id"],
                email=row["email"],
                full_name=row["full_name"],
                role=row["role"],
                created_at=datetime.fromisoformat(row["created_at"]),
            )
            for row in rows
        ]

    def create_conversation(self, conversation_id: str, payload: ConversationCreate) -> ConversationRead:
        now = utc_now_iso()
        with self._lock, self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO conversations (
                        id, customer_id, channel, customer_name, customer_contact,
                        language, status, handoff_required, created_at, last_active_at
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        conversation_id,
                        payload.customer_id,
                        payload.channel.value,
                        payload.customer_name,
                        payload.customer_contact,
                        payload.language,
                        ConversationStatus.active.value,
                        0,
                        now,
                        now,
                    ),
                )
            conn.commit()
        return ConversationRead(
            id=conversation_id,
            customer_id=payload.customer_id,
            channel=payload.channel,
            customer_name=payload.customer_name,
            customer_contact=payload.customer_contact,
            language=payload.language,
            status=ConversationStatus.active,
            created_at=datetime.fromisoformat(now),
            last_active_at=datetime.fromisoformat(now),
            handoff_required=False,
        )

    def get_conversation(self, conversation_id: str) -> ConversationRead | None:
        with self._connect() as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(
                    "SELECT * FROM conversations WHERE id = %s",
                    (conversation_id,),
                )
                row = cur.fetchone()
        if row is None:
            return None
        return ConversationRead(
            id=row["id"],
            customer_id=row["customer_id"],
            channel=row["channel"],
            customer_name=row["customer_name"],
            customer_contact=row["customer_contact"],
            language=row["language"],
            status=row["status"],
            created_at=datetime.fromisoformat(row["created_at"]),
            last_active_at=datetime.fromisoformat(row["last_active_at"]),
            handoff_required=bool(row["handoff_required"]),
        )

    def get_latest_customer_conversation(
        self,
        customer_id: str,
        channel: Channel,
    ) -> ConversationRead | None:
        with self._connect() as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT *
                    FROM conversations
                    WHERE customer_id = %s AND channel = %s
                    ORDER BY last_active_at DESC
                    LIMIT 1
                    """,
                    (customer_id, channel.value),
                )
                row = cur.fetchone()
        if row is None:
            return None
        return ConversationRead(
            id=row["id"],
            customer_id=row["customer_id"],
            channel=row["channel"],
            customer_name=row["customer_name"],
            customer_contact=row["customer_contact"],
            language=row["language"],
            status=row["status"],
            created_at=datetime.fromisoformat(row["created_at"]),
            last_active_at=datetime.fromisoformat(row["last_active_at"]),
            handoff_required=bool(row["handoff_required"]),
        )

    def add_message(self, message_id: str, conversation_id: str, payload: MessageCreate) -> MessageRead:
        created_at = utc_now_iso()
        metadata_json = self._encode_json(payload.metadata)
        with self._lock, self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO messages (id, conversation_id, direction, content, metadata_json, created_at)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (
                        message_id,
                        conversation_id,
                        payload.direction.value,
                        payload.content,
                        metadata_json,
                        created_at,
                    ),
                )
                cur.execute(
                    """
                    UPDATE conversations
                    SET last_active_at = %s
                    WHERE id = %s
                    """,
                    (created_at, conversation_id),
                )
            conn.commit()
        return MessageRead(
            id=message_id,
            conversation_id=conversation_id,
            direction=payload.direction,
            content=payload.content,
            metadata=payload.metadata,
            created_at=datetime.fromisoformat(created_at),
        )

    def list_customer_messages(self, customer_id: str, limit: int = 12) -> list[MessageRead]:
        with self._connect() as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT m.*
                    FROM messages m
                    JOIN conversations c ON c.id = m.conversation_id
                    WHERE c.customer_id = %s
                    ORDER BY m.created_at DESC
                    LIMIT %s
                    """,
                    (customer_id, limit),
                )
                rows = cur.fetchall()
        return [
            MessageRead(
                id=row["id"],
                conversation_id=row["conversation_id"],
                direction=row["direction"],
                content=row["content"],
                metadata=self._decode_json(row["metadata_json"]),
                created_at=datetime.fromisoformat(row["created_at"]),
            )
            for row in reversed(rows)
        ]

    def mark_handoff(self, conversation_id: str, required: bool) -> None:
        next_status = ConversationStatus.escalated.value if required else ConversationStatus.active.value
        with self._lock, self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE conversations
                    SET handoff_required = %s, status = %s, last_active_at = %s
                    WHERE id = %s
                    """,
                    (1 if required else 0, next_status, utc_now_iso(), conversation_id),
                )
            conn.commit()

    def write_audit_log(self, record: AuditLogRecord) -> None:
        with self._lock, self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO audit_logs (id, actor, action, entity_type, entity_id, payload_json, created_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        record.id,
                        record.actor,
                        record.action,
                        record.entity_type,
                        record.entity_id,
                        self._encode_json(record.payload),
                        record.created_at.isoformat(),
                    ),
                )
            conn.commit()

    def dashboard_summary(self) -> DashboardSummary:
        with self._connect() as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute("SELECT COUNT(*) as cnt FROM conversations")
                total_conversations = cur.fetchone()["cnt"]
                
                cur.execute(
                    "SELECT COUNT(*) as cnt FROM conversations WHERE status = %s",
                    (ConversationStatus.active.value,),
                )
                active_conversations = cur.fetchone()["cnt"]
                
                cur.execute(
                    "SELECT COUNT(*) as cnt FROM conversations WHERE handoff_required = 1",
                )
                escalations = cur.fetchone()["cnt"]
                
                cur.execute(
                    """
                    SELECT COUNT(*) as cnt
                    FROM messages
                    WHERE DATE(created_at) = CURRENT_DATE
                    """
                )
                messages_today = cur.fetchone()["cnt"]
                
                cur.execute(
                    """
                    SELECT channel, COUNT(*) AS count
                    FROM conversations
                    GROUP BY channel
                    """
                )
                channel_rows = cur.fetchall()

        return DashboardSummary(
            total_conversations=total_conversations,
            active_conversations=active_conversations,
            escalations=escalations,
            messages_today=messages_today,
            channel_breakdown={row["channel"]: row["count"] for row in channel_rows},
        )
