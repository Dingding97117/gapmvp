"""SQLite persistence for MVP-1.

The schema follows section 4 of ``07-开发计划.md``.  Connections are short
lived and always opened with ``foreign_keys=ON`` so that project deletion is a
single cascading operation.  WAL mode keeps reads responsive while the
background pipeline writes progress.
"""

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from typing import Any, Dict, Iterable, List, Optional, Tuple

from . import config


RUN_UPDATE_FIELDS = {
    "status",
    "stage",
    "progress",
    "message",
    "usage_json",
    "finished_at",
}


def now_iso() -> str:
    return datetime.now().strftime("%Y-%m-%dT%H:%M:%S")


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(str(config.DB_PATH), timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 30000")
    return conn


@contextmanager
def get_conn():
    conn = connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


SCHEMA = """
CREATE TABLE IF NOT EXISTS projects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    direction TEXT DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    filename TEXT NOT NULL,
    storage_path TEXT NOT NULL,
    size INTEGER NOT NULL DEFAULT 0,
    sha256 TEXT,
    page_count INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'pending',
    error TEXT,
    ocr_used INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS pages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    page_no INTEGER NOT NULL,
    text TEXT NOT NULL DEFAULT '',
    UNIQUE(document_id, page_no)
);

CREATE TABLE IF NOT EXISTS summaries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id INTEGER NOT NULL UNIQUE REFERENCES documents(id) ON DELETE CASCADE,
    language TEXT,
    research_question TEXT,
    method TEXT,
    data TEXT,
    findings TEXT,
    limitations TEXT,
    future_work TEXT,
    raw_json TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS claims (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    page_no INTEGER,
    quote TEXT NOT NULL,
    claim TEXT NOT NULL,
    verified INTEGER NOT NULL DEFAULT 0,
    reason TEXT
);

CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    provider TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'queued',
    stage TEXT,
    progress INTEGER NOT NULL DEFAULT 0,
    message TEXT,
    usage_json TEXT,
    created_at TEXT NOT NULL,
    finished_at TEXT
);

CREATE TABLE IF NOT EXISTS gaps (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    type TEXT,
    title TEXT,
    description TEXT,
    confidence TEXT,
    reason TEXT,
    counter_evidence TEXT,
    possible_direction TEXT,
    status TEXT NOT NULL DEFAULT 'open'
);

CREATE TABLE IF NOT EXISTS gap_evidence (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    gap_id INTEGER NOT NULL REFERENCES gaps(id) ON DELETE CASCADE,
    document_id INTEGER REFERENCES documents(id) ON DELETE CASCADE,
    page_no INTEGER,
    quote TEXT NOT NULL,
    verification_status TEXT NOT NULL DEFAULT 'unverified'
);

CREATE TABLE IF NOT EXISTS topics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    title TEXT,
    gap_id INTEGER REFERENCES gaps(id) ON DELETE CASCADE,
    research_question TEXT,
    methods TEXT,
    data_sources TEXT,
    innovation TEXT,
    feasibility TEXT,
    risks TEXT,
    confidence TEXT,
    status TEXT NOT NULL DEFAULT 'candidate'
);

CREATE TABLE IF NOT EXISTS topic_evidence (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    topic_id INTEGER NOT NULL REFERENCES topics(id) ON DELETE CASCADE,
    document_id INTEGER REFERENCES documents(id) ON DELETE CASCADE,
    page_no INTEGER,
    quote TEXT NOT NULL,
    verification_status TEXT NOT NULL DEFAULT 'unverified'
);

CREATE TABLE IF NOT EXISTS ai_usage (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    run_id INTEGER REFERENCES runs(id) ON DELETE CASCADE,
    provider TEXT NOT NULL,
    model TEXT,
    purpose TEXT NOT NULL,
    input_scope TEXT,
    output_summary TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS research_plans (
    project_id INTEGER PRIMARY KEY REFERENCES projects(id) ON DELETE CASCADE,
    sections_json TEXT NOT NULL DEFAULT '{}',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS quota_config (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    amount_cny REAL NOT NULL DEFAULT 0,
    period TEXT NOT NULL DEFAULT 'monthly',
    used_cny REAL NOT NULL DEFAULT 0,
    period_start TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_ai_usage_project ON ai_usage(project_id);
CREATE INDEX IF NOT EXISTS idx_documents_project ON documents(project_id);
CREATE INDEX IF NOT EXISTS idx_pages_document ON pages(document_id);
CREATE INDEX IF NOT EXISTS idx_summaries_document ON summaries(document_id);
CREATE INDEX IF NOT EXISTS idx_claims_document ON claims(document_id);
CREATE INDEX IF NOT EXISTS idx_runs_project ON runs(project_id);
CREATE INDEX IF NOT EXISTS idx_gaps_run ON gaps(run_id);
CREATE INDEX IF NOT EXISTS idx_gap_evidence_gap ON gap_evidence(gap_id);
CREATE INDEX IF NOT EXISTS idx_topics_run ON topics(run_id);
CREATE INDEX IF NOT EXISTS idx_topic_evidence_topic ON topic_evidence(topic_id);
"""


def init_db() -> None:
    config.ensure_dirs()
    with get_conn() as conn:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.executescript(SCHEMA)
        conn.execute(
            """
            INSERT OR IGNORE INTO quota_config
                (id, amount_cny, period, used_cny, period_start, updated_at)
            VALUES (1, 0, 'monthly', 0, ?, ?)
            """,
            (now_iso()[:7], now_iso()),
        )
        columns = [
            row[1]
            for row in conn.execute("PRAGMA table_info(documents)").fetchall()
        ]
        if "ocr_used" not in columns:
            conn.execute(
                "ALTER TABLE documents ADD COLUMN ocr_used INTEGER NOT NULL DEFAULT 0"
            )


# ---------------------------------------------------------------------------
# Projects
# ---------------------------------------------------------------------------


def create_project(name: str, direction: str = "") -> Dict[str, Any]:
    with get_conn() as conn:
        cursor = conn.execute(
            "INSERT INTO projects (name, direction, created_at) VALUES (?, ?, ?)",
            (name, direction or "", now_iso()),
        )
        project_id = int(cursor.lastrowid)
    project = get_project(project_id)
    if project is None:
        raise RuntimeError("创建项目失败")
    return project


def update_project(
    project_id: int,
    name: Optional[str] = None,
    direction: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    fields: List[str] = []
    values: List[Any] = []
    if name is not None:
        fields.append("name = ?")
        values.append(name)
    if direction is not None:
        fields.append("direction = ?")
        values.append(direction)
    if not fields:
        return get_project(project_id)
    values.append(project_id)
    with get_conn() as conn:
        conn.execute(
            "UPDATE projects SET {} WHERE id = ?".format(", ".join(fields)),
            values,
        )
    return get_project(project_id)


def get_project(project_id: int) -> Optional[Dict[str, Any]]:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM projects WHERE id = ?", (project_id,)
        ).fetchone()
    return dict(row) if row else None


def _run_dict(row: sqlite3.Row) -> Dict[str, Any]:
    data = dict(row)
    raw = data.pop("usage_json", None)
    usage = None
    if raw:
        try:
            usage = json.loads(raw)
        except (TypeError, ValueError):
            usage = None
    data["usage"] = usage
    return data


def list_projects() -> List[Dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT p.*,
                   (SELECT COUNT(*) FROM documents d
                     WHERE d.project_id = p.id) AS document_count,
                   (SELECT COUNT(*) FROM documents d
                     WHERE d.project_id = p.id AND d.status = 'parsed')
                     AS parsed_count
              FROM projects p
             ORDER BY p.id DESC
            """
        ).fetchall()
        projects: List[Dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            run_row = conn.execute(
                """
                SELECT * FROM runs
                 WHERE project_id = ?
                 ORDER BY id DESC LIMIT 1
                """,
                (item["id"],),
            ).fetchone()
            item["run"] = _run_dict(run_row) if run_row else None
            projects.append(item)
    return projects


def delete_project(project_id: int) -> Optional[Dict[str, Any]]:
    project = get_project(project_id)
    if project is None:
        return None
    with get_conn() as conn:
        conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
    return project


# ---------------------------------------------------------------------------
# Documents and pages
# ---------------------------------------------------------------------------


def add_document(
    project_id: int,
    filename: str,
    storage_path: str,
    size: int,
    sha256: str,
) -> Dict[str, Any]:
    with get_conn() as conn:
        cursor = conn.execute(
            """
            INSERT INTO documents
                (project_id, filename, storage_path, size, sha256,
                 page_count, status, error, created_at)
            VALUES (?, ?, ?, ?, ?, 0, 'pending', NULL, ?)
            """,
            (project_id, filename, storage_path, size, sha256, now_iso()),
        )
        document_id = int(cursor.lastrowid)
    document = get_document(document_id)
    if document is None:
        raise RuntimeError("写入文献失败")
    return document


def delete_document(
    project_id: int, document_id: int
) -> Optional[Dict[str, Any]]:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM documents WHERE id = ? AND project_id = ?",
            (document_id, project_id),
        ).fetchone()
        if row is None:
            return None
        conn.execute(
            "DELETE FROM documents WHERE id = ? AND project_id = ?",
            (document_id, project_id),
        )
    return dict(row)


def get_document(document_id: int) -> Optional[Dict[str, Any]]:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM documents WHERE id = ?", (document_id,)
        ).fetchone()
    return dict(row) if row else None


def list_documents(project_id: int) -> List[Dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM documents WHERE project_id = ? ORDER BY id ASC",
            (project_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def count_documents(project_id: int) -> int:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS n FROM documents WHERE project_id = ?",
            (project_id,),
        ).fetchone()
    return int(row["n"]) if row else 0


def project_has_sha(project_id: int, sha256: str) -> bool:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT 1 FROM documents WHERE project_id = ? AND sha256 = ? LIMIT 1",
            (project_id, sha256),
        ).fetchone()
    return row is not None


def mark_document_parsed(
    document_id: int, page_count: int, ocr_used: bool = False
) -> None:
    with get_conn() as conn:
        conn.execute(
            """
            UPDATE documents
               SET status = 'parsed', page_count = ?, error = NULL,
                   ocr_used = ?
             WHERE id = ?
            """,
            (page_count, 1 if ocr_used else 0, document_id),
        )


def mark_document_failed(document_id: int, error: str, page_count: int = 0) -> None:
    with get_conn() as conn:
        conn.execute(
            """
            UPDATE documents
               SET status = 'failed', page_count = ?, error = ?
             WHERE id = ?
            """,
            (page_count, error, document_id),
        )


def save_pages(document_id: int, pages: Iterable[Tuple[int, str]]) -> None:
    rows = [(document_id, int(page_no), text or "") for page_no, text in pages]
    with get_conn() as conn:
        conn.execute("DELETE FROM pages WHERE document_id = ?", (document_id,))
        conn.executemany(
            "INSERT INTO pages (document_id, page_no, text) VALUES (?, ?, ?)",
            rows,
        )


def clear_pages(document_id: int) -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM pages WHERE document_id = ?", (document_id,))


def get_pages(document_id: int) -> List[Tuple[int, str]]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT page_no, text FROM pages WHERE document_id = ? ORDER BY page_no ASC",
            (document_id,),
        ).fetchall()
    return [(int(row["page_no"]), row["text"] or "") for row in rows]


def count_pages(document_id: int) -> int:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS n FROM pages WHERE document_id = ?", (document_id,)
        ).fetchone()
    return int(row["n"]) if row else 0


# ---------------------------------------------------------------------------
# Summaries and claims
# ---------------------------------------------------------------------------


def clear_analysis(project_id: int) -> None:
    """Remove summaries/claims before a fresh analysis run."""
    with get_conn() as conn:
        conn.execute(
            """
            DELETE FROM claims
             WHERE document_id IN (
                   SELECT id FROM documents WHERE project_id = ?
             )
            """,
            (project_id,),
        )
        conn.execute(
            """
            DELETE FROM summaries
             WHERE document_id IN (
                   SELECT id FROM documents WHERE project_id = ?
             )
            """,
            (project_id,),
        )


def save_summary(document_id: int, summary: Dict[str, Any], raw_json: str = "") -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM summaries WHERE document_id = ?", (document_id,))
        conn.execute(
            """
            INSERT INTO summaries
                (document_id, language, research_question, method, data,
                 findings, limitations, future_work, raw_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                document_id,
                summary.get("language") or "",
                summary.get("research_question") or "",
                summary.get("method") or "",
                summary.get("data") or "",
                summary.get("findings") or "",
                summary.get("limitations") or "",
                summary.get("future_work") or "",
                raw_json,
                now_iso(),
            ),
        )


def list_summaries(project_id: int) -> List[Dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT s.document_id, s.language, s.research_question, s.method,
                   s.data, s.findings, s.limitations, s.future_work,
                   s.created_at, d.filename
              FROM summaries s
              JOIN documents d ON d.id = s.document_id
             WHERE d.project_id = ?
             ORDER BY s.document_id ASC
            """,
            (project_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def get_summary(document_id: int) -> Optional[Dict[str, Any]]:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM summaries WHERE document_id = ?", (document_id,)
        ).fetchone()
    return dict(row) if row else None


def replace_claims(document_id: int, claims: List[Dict[str, Any]]) -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM claims WHERE document_id = ?", (document_id,))
        for item in claims:
            conn.execute(
                """
                INSERT INTO claims
                    (document_id, page_no, quote, claim, verified, reason)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    document_id,
                    item.get("page_no"),
                    item.get("quote") or "",
                    item.get("claim") or "",
                    1 if item.get("verified") else 0,
                    item.get("reason"),
                ),
            )


def list_claims(project_id: int) -> List[Dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT c.*, d.filename
              FROM claims c
              JOIN documents d ON d.id = c.document_id
             WHERE d.project_id = ?
             ORDER BY c.document_id ASC, c.id ASC
            """,
            (project_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def list_verified_claims(project_id: int) -> List[Dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT c.*, d.filename
              FROM claims c
              JOIN documents d ON d.id = c.document_id
             WHERE d.project_id = ? AND c.verified = 1
             ORDER BY c.document_id ASC, c.id ASC
            """,
            (project_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def update_claim_verification(
    claim_id: int,
    page_no: Optional[int],
    verified: bool,
    reason: Optional[str],
    quote: Optional[str] = None,
) -> None:
    with get_conn() as conn:
        if quote is not None:
            conn.execute(
                """
                UPDATE claims
                   SET page_no = ?, verified = ?, reason = ?, quote = ?
                 WHERE id = ?
                """,
                (page_no, 1 if verified else 0, reason, quote, claim_id),
            )
        else:
            conn.execute(
                "UPDATE claims SET page_no = ?, verified = ?, reason = ? WHERE id = ?",
                (page_no, 1 if verified else 0, reason, claim_id),
            )


# ---------------------------------------------------------------------------
# Runs
# ---------------------------------------------------------------------------


def create_run(project_id: int, provider: str) -> Dict[str, Any]:
    """Create a run; only the latest run is retained per project."""
    with get_conn() as conn:
        conn.execute("DELETE FROM runs WHERE project_id = ?", (project_id,))
        cursor = conn.execute(
            """
            INSERT INTO runs
                (project_id, provider, status, stage, progress, message,
                 usage_json, created_at, finished_at)
            VALUES (?, ?, 'running', 'queued', 0, '任务已创建', NULL, ?, NULL)
            """,
            (project_id, provider, now_iso()),
        )
        run_id = int(cursor.lastrowid)
    run = get_run(run_id)
    if run is None:
        raise RuntimeError("创建运行失败")
    return run


def get_run(run_id: int) -> Optional[Dict[str, Any]]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    return _run_dict(row) if row else None


def get_latest_run(project_id: int) -> Optional[Dict[str, Any]]:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM runs WHERE project_id = ? ORDER BY id DESC LIMIT 1",
            (project_id,),
        ).fetchone()
    return _run_dict(row) if row else None


def update_run(run_id: int, **fields: Any) -> None:
    updates = {key: value for key, value in fields.items() if key in RUN_UPDATE_FIELDS}
    if not updates:
        return
    columns = ", ".join("{} = ?".format(key) for key in updates)
    values = list(updates.values()) + [run_id]
    with get_conn() as conn:
        conn.execute(
            "UPDATE runs SET {} WHERE id = ?".format(columns),
            values,
        )


def project_has_active_run(project_id: int) -> bool:
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT 1 FROM runs
             WHERE project_id = ? AND status IN ('queued', 'running')
             LIMIT 1
            """,
            (project_id,),
        ).fetchone()
    return row is not None


def mark_stale_runs() -> int:
    with get_conn() as conn:
        cursor = conn.execute(
            """
            UPDATE runs
               SET status = 'failed',
                   message = '应用重启，上次运行已中断，请重新运行。',
                   finished_at = ?
             WHERE status IN ('queued', 'running')
            """,
            (now_iso(),),
        )
        return cursor.rowcount


# ---------------------------------------------------------------------------
# Gaps and topics
# ---------------------------------------------------------------------------


def save_gap(run_id: int, gap: Dict[str, Any]) -> int:
    with get_conn() as conn:
        cursor = conn.execute(
            """
            INSERT INTO gaps
                (run_id, type, title, description, confidence, reason,
                 counter_evidence, possible_direction, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                gap.get("type") or "",
                gap.get("title") or "",
                gap.get("description") or "",
                gap.get("confidence") or "中",
                gap.get("reason") or "",
                gap.get("counter_evidence") or "",
                gap.get("possible_direction") or "",
                gap.get("status") or "open",
            ),
        )
        return int(cursor.lastrowid)


def save_gap_evidence(
    gap_id: int,
    document_id: int,
    page_no: Optional[int],
    quote: str,
    verification_status: str = "verified",
) -> None:
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO gap_evidence
                (gap_id, document_id, page_no, quote, verification_status)
            VALUES (?, ?, ?, ?, ?)
            """,
            (gap_id, document_id, page_no, quote, verification_status),
        )


def list_gaps(run_id: int) -> List[Dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM gaps WHERE run_id = ? ORDER BY id ASC", (run_id,)
        ).fetchall()
    return [dict(row) for row in rows]


def list_gap_evidence(gap_id: int) -> List[Dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT ge.*, d.filename
              FROM gap_evidence ge
              LEFT JOIN documents d ON d.id = ge.document_id
             WHERE ge.gap_id = ?
             ORDER BY ge.id ASC
            """,
            (gap_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def save_topic(run_id: int, topic: Dict[str, Any]) -> int:
    with get_conn() as conn:
        cursor = conn.execute(
            """
            INSERT INTO topics
                (run_id, title, gap_id, research_question, methods,
                 data_sources, innovation, feasibility, risks, confidence, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                topic.get("title") or "",
                topic.get("gap_id"),
                topic.get("research_question") or "",
                topic.get("methods") or "",
                topic.get("data_sources") or "",
                topic.get("innovation") or "",
                topic.get("feasibility") or "",
                topic.get("risks") or "",
                topic.get("confidence") or "中",
                topic.get("status") or "candidate",
            ),
        )
        return int(cursor.lastrowid)


def save_topic_evidence(
    topic_id: int,
    document_id: int,
    page_no: Optional[int],
    quote: str,
    verification_status: str = "verified",
) -> None:
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO topic_evidence
                (topic_id, document_id, page_no, quote, verification_status)
            VALUES (?, ?, ?, ?, ?)
            """,
            (topic_id, document_id, page_no, quote, verification_status),
        )


def list_topics(run_id: int) -> List[Dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM topics WHERE run_id = ? ORDER BY id ASC", (run_id,)
        ).fetchall()
    return [dict(row) for row in rows]


def list_topic_evidence(topic_id: int) -> List[Dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT te.*, d.filename
              FROM topic_evidence te
              LEFT JOIN documents d ON d.id = te.document_id
             WHERE te.topic_id = ?
             ORDER BY te.id ASC
            """,
            (topic_id,),
        ).fetchall()
    return [dict(row) for row in rows]


# ---------------------------------------------------------------------------
# AI usage / research plan / quota
# ---------------------------------------------------------------------------


def save_ai_usage(
    project_id: int,
    run_id: Optional[int],
    provider: str,
    model: str,
    purpose: str,
    input_scope: str,
    output_summary: str,
) -> int:
    with get_conn() as conn:
        cursor = conn.execute(
            """
            INSERT INTO ai_usage
                (project_id, run_id, provider, model, purpose,
                 input_scope, output_summary, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                project_id,
                run_id,
                provider,
                model,
                purpose,
                input_scope,
                output_summary,
                now_iso(),
            ),
        )
        return int(cursor.lastrowid)


def list_ai_usage(project_id: int) -> List[Dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM ai_usage WHERE project_id = ? ORDER BY id ASC",
            (project_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def get_research_plan(project_id: int) -> Optional[Dict[str, Any]]:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM research_plans WHERE project_id = ?", (project_id,)
        ).fetchone()
    return dict(row) if row else None


def save_research_plan(project_id: int, sections: Dict[str, Any]) -> Dict[str, Any]:
    payload = json.dumps(sections, ensure_ascii=False)
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO research_plans (project_id, sections_json, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(project_id) DO UPDATE SET
                sections_json = excluded.sections_json,
                updated_at = excluded.updated_at
            """,
            (project_id, payload, now_iso()),
        )
    return {"project_id": project_id, "sections": sections, "updated_at": now_iso()}


def _roll_quota(conn: sqlite3.Connection) -> Dict[str, Any]:
    row = conn.execute("SELECT * FROM quota_config WHERE id = 1").fetchone()
    if row is None:
        now = now_iso()
        conn.execute(
            """
            INSERT INTO quota_config
                (id, amount_cny, period, used_cny, period_start, updated_at)
            VALUES (1, 0, 'monthly', 0, ?, ?)
            """,
            (now[:7], now),
        )
        row = conn.execute("SELECT * FROM quota_config WHERE id = 1").fetchone()
    data = dict(row)
    current = now_iso()[:7]
    if data.get("period") == "monthly" and data.get("period_start") != current:
        conn.execute(
            "UPDATE quota_config SET used_cny = 0, period_start = ?, updated_at = ? WHERE id = 1",
            (current, now_iso()),
        )
        data["used_cny"] = 0
        data["period_start"] = current
    return data


def get_quota() -> Dict[str, Any]:
    with get_conn() as conn:
        data = _roll_quota(conn)
    amount = float(data.get("amount_cny") or 0)
    used = float(data.get("used_cny") or 0)
    return {
        "amount_cny": round(amount, 4),
        "used_cny": round(used, 4),
        "remaining_cny": None if amount <= 0 else round(max(0.0, amount - used), 4),
        "period": data.get("period") or "monthly",
        "period_start": data.get("period_start"),
        "unlimited": amount <= 0,
        "updated_at": data.get("updated_at"),
    }


def set_quota(amount_cny: float, period: str) -> Dict[str, Any]:
    amount = max(0.0, float(amount_cny or 0))
    period = period if period in ("monthly", "total") else "monthly"
    with get_conn() as conn:
        old = _roll_quota(conn)
        if old.get("period") != period:
            conn.execute(
                "UPDATE quota_config SET amount_cny = ?, period = ?, used_cny = 0, period_start = ?, updated_at = ? WHERE id = 1",
                (amount, period, now_iso()[:7], now_iso()),
            )
        else:
            conn.execute(
                "UPDATE quota_config SET amount_cny = ?, period = ?, updated_at = ? WHERE id = 1",
                (amount, period, now_iso()),
            )
    return get_quota()


def add_quota_usage(cost_cny: float) -> Dict[str, Any]:
    cost = max(0.0, float(cost_cny or 0))
    with get_conn() as conn:
        _roll_quota(conn)
        conn.execute(
            "UPDATE quota_config SET used_cny = ROUND(used_cny + ?, 6), updated_at = ? WHERE id = 1",
            (cost, now_iso()),
        )
    return get_quota()
