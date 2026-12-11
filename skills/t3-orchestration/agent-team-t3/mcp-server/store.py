from __future__ import annotations

import contextlib
import json
import os
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def default_db_path() -> Path:
    override = os.environ.get("T3_TEAM_DB_PATH")
    if override and override.strip():
        return Path(override.strip())
    return Path.home() / ".t3-team" / "runs.db"


class TeamBoardError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS runs (
    run_id TEXT PRIMARY KEY,
    project_root TEXT NOT NULL,
    feature_branch TEXT NOT NULL,
    goal TEXT NOT NULL,
    constraints_json TEXT NOT NULL,
    non_goals_json TEXT NOT NULL,
    verification_plan TEXT NOT NULL,
    po_thread_id TEXT NOT NULL,
    current_wave INTEGER NOT NULL DEFAULT 0,
    wave_stage TEXT NOT NULL DEFAULT 'planning',
    max_peer_review_rounds INTEGER NOT NULL DEFAULT 2,
    max_peer_contract_rounds INTEGER NOT NULL DEFAULT 3,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS waves (
    run_id TEXT NOT NULL,
    wave_number INTEGER NOT NULL,
    title TEXT,
    base_commit TEXT,
    merged_commit TEXT,
    end_commit TEXT,
    review_rounds_used INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'open',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (run_id, wave_number),
    FOREIGN KEY (run_id) REFERENCES runs(run_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS members (
    run_id TEXT NOT NULL,
    member_id TEXT NOT NULL,
    role TEXT NOT NULL,
    wave_number INTEGER,
    thread_id TEXT NOT NULL,
    model TEXT NOT NULL,
    branch TEXT,
    head_sha TEXT,
    owned_paths_json TEXT NOT NULL,
    task_summary TEXT,
    status TEXT NOT NULL DEFAULT 'active',
    handoff_note TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (run_id, member_id),
    FOREIGN KEY (run_id) REFERENCES runs(run_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS decisions (
    decision_id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL,
    wave_number INTEGER,
    author_member_id TEXT NOT NULL,
    topic TEXT NOT NULL,
    decision TEXT NOT NULL,
    affects_paths_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (run_id) REFERENCES runs(run_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS issues (
    issue_id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL,
    wave_number INTEGER NOT NULL,
    reported_by TEXT NOT NULL,
    severity TEXT NOT NULL,
    files_json TEXT NOT NULL,
    summary TEXT NOT NULL,
    suggested_fix TEXT,
    status TEXT NOT NULL DEFAULT 'open',
    resolution_note TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (run_id) REFERENCES runs(run_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS messages (
    message_id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL,
    wave_number INTEGER,
    from_member_id TEXT NOT NULL,
    to_member_id TEXT,
    kind TEXT NOT NULL,
    summary TEXT NOT NULL,
    details TEXT,
    allowed INTEGER NOT NULL,
    rejection_reason TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (run_id) REFERENCES runs(run_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS friction_events (
    event_id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL,
    project_root TEXT NOT NULL,
    wave_number INTEGER,
    reporter_member_id TEXT NOT NULL,
    subject_role TEXT NOT NULL,
    subject_model TEXT,
    lens TEXT NOT NULL,
    scope TEXT NOT NULL,
    severity TEXT NOT NULL,
    rule_coverage TEXT NOT NULL,
    summary TEXT NOT NULL,
    evidence_json TEXT NOT NULL,
    suspected_source TEXT,
    tactical_tip TEXT,
    candidate_fix TEXT,
    status TEXT NOT NULL DEFAULT 'open',
    resolution_note TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (run_id) REFERENCES runs(run_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_members_run_wave ON members(run_id, wave_number, status);
CREATE INDEX IF NOT EXISTS idx_messages_run_wave_kind ON messages(run_id, wave_number, kind, allowed);
CREATE INDEX IF NOT EXISTS idx_issues_run_status ON issues(run_id, status);
CREATE INDEX IF NOT EXISTS idx_decisions_run ON decisions(run_id, created_at);
CREATE INDEX IF NOT EXISTS idx_friction_run ON friction_events(run_id, wave_number, created_at);
CREATE INDEX IF NOT EXISTS idx_friction_project_lens ON friction_events(project_root, lens, status);
CREATE INDEX IF NOT EXISTS idx_friction_scope_lens ON friction_events(scope, lens, status);
"""


def _row_to_run(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "runId": row["run_id"],
        "projectRoot": row["project_root"],
        "featureBranch": row["feature_branch"],
        "goal": row["goal"],
        "constraints": json.loads(row["constraints_json"]),
        "nonGoals": json.loads(row["non_goals_json"]),
        "verificationPlan": row["verification_plan"],
        "poThreadId": row["po_thread_id"],
        "currentWave": row["current_wave"],
        "waveStage": row["wave_stage"],
        "maxPeerReviewRounds": row["max_peer_review_rounds"],
        "maxPeerContractRounds": row["max_peer_contract_rounds"],
        "createdAt": row["created_at"],
        "updatedAt": row["updated_at"],
    }


def _row_to_wave(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "runId": row["run_id"],
        "waveNumber": row["wave_number"],
        "title": row["title"],
        "baseCommit": row["base_commit"],
        "mergedCommit": row["merged_commit"],
        "endCommit": row["end_commit"],
        "reviewRoundsUsed": row["review_rounds_used"],
        "status": row["status"],
        "createdAt": row["created_at"],
        "updatedAt": row["updated_at"],
    }


def _row_to_member(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "runId": row["run_id"],
        "memberId": row["member_id"],
        "role": row["role"],
        "waveNumber": row["wave_number"],
        "threadId": row["thread_id"],
        "model": row["model"],
        "branch": row["branch"],
        "headSha": row["head_sha"],
        "ownedPaths": json.loads(row["owned_paths_json"]),
        "taskSummary": row["task_summary"],
        "status": row["status"],
        "handoffNote": row["handoff_note"],
        "createdAt": row["created_at"],
        "updatedAt": row["updated_at"],
    }


def _row_to_decision(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "decisionId": row["decision_id"],
        "runId": row["run_id"],
        "waveNumber": row["wave_number"],
        "authorMemberId": row["author_member_id"],
        "topic": row["topic"],
        "decision": row["decision"],
        "affectsPaths": json.loads(row["affects_paths_json"]),
        "createdAt": row["created_at"],
    }


def _row_to_issue(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "issueId": row["issue_id"],
        "runId": row["run_id"],
        "waveNumber": row["wave_number"],
        "reportedBy": row["reported_by"],
        "severity": row["severity"],
        "files": json.loads(row["files_json"]),
        "summary": row["summary"],
        "suggestedFix": row["suggested_fix"],
        "status": row["status"],
        "resolutionNote": row["resolution_note"],
        "createdAt": row["created_at"],
        "updatedAt": row["updated_at"],
    }


def _row_to_message(row: sqlite3.Row, *, include_details: bool = True) -> dict[str, Any]:
    raw_details = row["details"]
    has_details = bool(raw_details is not None and str(raw_details).strip())
    payload: dict[str, Any] = {
        "messageId": row["message_id"],
        "runId": row["run_id"],
        "waveNumber": row["wave_number"],
        "fromMemberId": row["from_member_id"],
        "toMemberId": row["to_member_id"],
        "kind": row["kind"],
        "summary": row["summary"],
        "hasDetails": has_details,
        "allowed": bool(row["allowed"]),
        "rejectionReason": row["rejection_reason"],
        "createdAt": row["created_at"],
    }
    if include_details:
        payload["details"] = raw_details
    return payload


def _row_to_friction_event(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "eventId": row["event_id"],
        "runId": row["run_id"],
        "projectRoot": row["project_root"],
        "waveNumber": row["wave_number"],
        "reporterMemberId": row["reporter_member_id"],
        "subjectRole": row["subject_role"],
        "subjectModel": row["subject_model"],
        "lens": row["lens"],
        "scope": row["scope"],
        "severity": row["severity"],
        "ruleCoverage": row["rule_coverage"],
        "summary": row["summary"],
        "evidence": json.loads(row["evidence_json"]),
        "suspectedSource": row["suspected_source"],
        "tacticalTip": row["tactical_tip"],
        "candidateFix": row["candidate_fix"],
        "status": row["status"],
        "resolutionNote": row["resolution_note"],
        "createdAt": row["created_at"],
        "updatedAt": row["updated_at"],
    }


class TeamStore:
    def __init__(self, db_path: Path | str | None = None) -> None:
        self.db_path = Path(db_path) if db_path is not None else default_db_path()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout=5000")
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    def _init_schema(self) -> None:
        conn = self._connect()
        try:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("BEGIN IMMEDIATE")
            try:
                for stmt in _SCHEMA_SQL.strip().split(";"):
                    s = stmt.strip()
                    if s:
                        conn.execute(s)
                conn.execute("COMMIT")
            except Exception:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise
        finally:
            conn.close()

    @contextlib.contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            try:
                yield conn
                conn.execute("COMMIT")
            except Exception:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise
        finally:
            conn.close()

    @contextlib.contextmanager
    def _use_conn(
        self,
        conn: sqlite3.Connection | None,
        *,
        write: bool,
    ) -> Iterator[sqlite3.Connection]:
        if conn is not None:
            yield conn
            return
        if write:
            with self.transaction() as tx_conn:
                yield tx_conn
            return
        read_conn = self._connect()
        try:
            yield read_conn
        finally:
            read_conn.close()

    def init_run(
        self,
        *,
        project_root: str,
        feature_branch: str,
        goal: str,
        constraints: list[str],
        non_goals: list[str],
        verification_plan: str,
        po_thread_id: str,
        max_peer_review_rounds: int = 2,
        max_peer_contract_rounds: int = 3,
    ) -> dict[str, Any]:
        run_id = f"run-{uuid.uuid4().hex[:10]}"
        po_member_id = "po-1"
        now = _utc_now()
        with self.transaction() as conn:
            conn.execute(
                """
                INSERT INTO runs (
                    run_id, project_root, feature_branch, goal,
                    constraints_json, non_goals_json, verification_plan,
                    po_thread_id, current_wave, wave_stage,
                    max_peer_review_rounds, max_peer_contract_rounds,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, 'planning', ?, ?, ?, ?)
                """,
                (
                    run_id,
                    project_root,
                    feature_branch,
                    goal,
                    json.dumps(list(constraints)),
                    json.dumps(list(non_goals)),
                    verification_plan,
                    po_thread_id,
                    int(max_peer_review_rounds),
                    int(max_peer_contract_rounds),
                    now,
                    now,
                ),
            )
            conn.execute(
                """
                INSERT INTO members (
                    run_id, member_id, role, wave_number, thread_id, model,
                    branch, head_sha, owned_paths_json, task_summary,
                    status, handoff_note, created_at, updated_at
                ) VALUES (?, ?, 'product-owner', NULL, ?, 'main-chat', NULL, NULL, '[]', ?, 'active', NULL, ?, ?)
                """,
                (run_id, po_member_id, po_thread_id, goal, now, now),
            )
        return {
            "runId": run_id,
            "featureBranch": feature_branch,
            "poMemberId": po_member_id,
        }

    def get_run(self, run_id: str, *, conn: sqlite3.Connection | None = None) -> dict[str, Any]:
        with self._use_conn(conn, write=False) as c:
            row = c.execute("SELECT * FROM runs WHERE run_id = ?", (run_id,)).fetchone()
            if row is None:
                raise TeamBoardError("not_found", f"Run '{run_id}' does not exist.")
            return _row_to_run(row)

    def _generate_member_id(
        self,
        conn: sqlite3.Connection,
        run_id: str,
        role: str,
        wave_number: int | None,
    ) -> str:
        prefix = f"{role}-w{wave_number}" if wave_number is not None else role
        existing = conn.execute(
            "SELECT COUNT(*) FROM members WHERE run_id = ? AND role = ? AND ((wave_number IS NULL AND ? IS NULL) OR wave_number = ?)",
            (run_id, role, wave_number, wave_number),
        ).fetchone()[0]
        idx = existing + 1
        while True:
            candidate = f"{prefix}-{idx}"
            dup = conn.execute(
                "SELECT 1 FROM members WHERE run_id = ? AND member_id = ?",
                (run_id, candidate),
            ).fetchone()
            if dup is None:
                return candidate
            idx += 1

    def register_member(
        self,
        *,
        run_id: str,
        role: str,
        thread_id: str | None = "",
        model: str,
        wave_number: int | None = None,
        member_id: str | None = None,
        branch: str | None = None,
        owned_paths: list[str] | None = None,
        task_summary: str | None = None,
        status: str = "active",
        conn: sqlite3.Connection | None = None,
    ) -> dict[str, Any]:
        now = _utc_now()
        clean_thread_id = (thread_id or "").strip()
        with self._use_conn(conn, write=True) as c:
            self.get_run(run_id, conn=c)
            chosen_id = member_id or self._generate_member_id(c, run_id, role, wave_number)
            try:
                c.execute(
                    """
                    INSERT INTO members (
                        run_id, member_id, role, wave_number, thread_id, model,
                        branch, head_sha, owned_paths_json, task_summary,
                        status, handoff_note, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, NULL, ?, ?, ?, NULL, ?, ?)
                    """,
                    (
                        run_id,
                        chosen_id,
                        role,
                        wave_number,
                        clean_thread_id,
                        model,
                        branch,
                        json.dumps(list(owned_paths or [])),
                        task_summary,
                        status,
                        now,
                        now,
                    ),
                )
            except sqlite3.IntegrityError as exc:
                raise TeamBoardError(
                    "conflict",
                    f"Member '{chosen_id}' already exists in run '{run_id}'.",
                ) from exc
            return self.get_member(run_id, chosen_id, conn=c)

    def find_member(
        self,
        run_id: str,
        member_id: str,
        *,
        conn: sqlite3.Connection | None = None,
    ) -> dict[str, Any] | None:
        with self._use_conn(conn, write=False) as c:
            row = c.execute(
                "SELECT * FROM members WHERE run_id = ? AND member_id = ?",
                (run_id, member_id),
            ).fetchone()
            return _row_to_member(row) if row is not None else None

    def bind_member_thread(
        self,
        *,
        run_id: str,
        member_id: str,
        thread_id: str,
        model: str | None = None,
        branch: str | None = None,
        owned_paths: list[str] | None = None,
        task_summary: str | None = None,
        conn: sqlite3.Connection | None = None,
    ) -> dict[str, Any]:
        now = _utc_now()
        with self._use_conn(conn, write=True) as c:
            existing = self.get_member(run_id, member_id, conn=c)
            new_model = model if model is not None else existing["model"]
            new_branch = branch if branch is not None else existing["branch"]
            new_paths = json.dumps(list(owned_paths)) if owned_paths is not None else json.dumps(existing["ownedPaths"])
            new_summary = task_summary if task_summary is not None else existing["taskSummary"]
            c.execute(
                """
                UPDATE members
                SET thread_id = ?, model = ?, branch = ?, owned_paths_json = ?, task_summary = ?, updated_at = ?
                WHERE run_id = ? AND member_id = ?
                """,
                (thread_id.strip(), new_model, new_branch, new_paths, new_summary, now, run_id, member_id),
            )
            return self.get_member(run_id, member_id, conn=c)

    def get_member(
        self,
        run_id: str,
        member_id: str,
        *,
        conn: sqlite3.Connection | None = None,
    ) -> dict[str, Any]:
        with self._use_conn(conn, write=False) as c:
            row = c.execute(
                "SELECT * FROM members WHERE run_id = ? AND member_id = ?",
                (run_id, member_id),
            ).fetchone()
            if row is None:
                raise TeamBoardError(
                    "not_found",
                    f"Member '{member_id}' not found in run '{run_id}'.",
                )
            return _row_to_member(row)

    def find_active_member_by_role(
        self,
        run_id: str,
        role: str,
        *,
        wave_number: int | None = None,
        conn: sqlite3.Connection | None = None,
    ) -> dict[str, Any] | None:
        with self._use_conn(conn, write=False) as c:
            if wave_number is not None:
                row = c.execute(
                    """
                    SELECT * FROM members
                    WHERE run_id = ? AND role = ? AND wave_number = ? AND status NOT IN ('retired', 'failed')
                    ORDER BY created_at DESC LIMIT 1
                    """,
                    (run_id, role, wave_number),
                ).fetchone()
            else:
                row = c.execute(
                    """
                    SELECT * FROM members
                    WHERE run_id = ? AND role = ? AND status NOT IN ('retired', 'failed')
                    ORDER BY created_at DESC LIMIT 1
                    """,
                    (run_id, role),
                ).fetchone()
            return _row_to_member(row) if row is not None else None

    def update_member(
        self,
        *,
        run_id: str,
        member_id: str,
        status: str,
        branch: str | None = None,
        head_sha: str | None = None,
        handoff_note: str | None = None,
        conn: sqlite3.Connection | None = None,
    ) -> dict[str, Any]:
        now = _utc_now()
        with self._use_conn(conn, write=True) as c:
            existing = self.get_member(run_id, member_id, conn=c)
            new_branch = branch if branch is not None else existing["branch"]
            new_sha = head_sha if head_sha is not None else existing["headSha"]
            new_note = handoff_note if handoff_note is not None else existing["handoffNote"]
            c.execute(
                """
                UPDATE members
                SET status = ?, branch = ?, head_sha = ?, handoff_note = ?, updated_at = ?
                WHERE run_id = ? AND member_id = ?
                """,
                (status, new_branch, new_sha, new_note, now, run_id, member_id),
            )
            return self.get_member(run_id, member_id, conn=c)

    def list_members(
        self,
        run_id: str,
        *,
        include_retired: bool = False,
        wave_number: int | None = None,
        conn: sqlite3.Connection | None = None,
    ) -> list[dict[str, Any]]:
        with self._use_conn(conn, write=False) as c:
            self.get_run(run_id, conn=c)
            clauses = ["run_id = ?"]
            params: list[Any] = [run_id]
            if not include_retired:
                clauses.append("status != 'retired'")
            if wave_number is not None:
                clauses.append("wave_number = ?")
                params.append(wave_number)
            sql = f"SELECT * FROM members WHERE {' AND '.join(clauses)} ORDER BY created_at ASC, member_id ASC"
            rows = c.execute(sql, params).fetchall()
            return [_row_to_member(r) for r in rows]

    def record_decision(
        self,
        *,
        run_id: str,
        author_member_id: str,
        topic: str,
        decision: str,
        wave_number: int | None = None,
        affects_paths: list[str] | None = None,
        conn: sqlite3.Connection | None = None,
    ) -> dict[str, Any]:
        decision_id = f"dec-{uuid.uuid4().hex[:8]}"
        now = _utc_now()
        with self._use_conn(conn, write=True) as c:
            self.get_member(run_id, author_member_id, conn=c)
            c.execute(
                """
                INSERT INTO decisions (
                    decision_id, run_id, wave_number, author_member_id,
                    topic, decision, affects_paths_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    decision_id,
                    run_id,
                    wave_number,
                    author_member_id,
                    topic,
                    decision,
                    json.dumps(list(affects_paths or [])),
                    now,
                ),
            )
            row = c.execute(
                "SELECT * FROM decisions WHERE decision_id = ?",
                (decision_id,),
            ).fetchone()
            return _row_to_decision(row)

    def list_decisions(
        self,
        run_id: str,
        *,
        conn: sqlite3.Connection | None = None,
    ) -> list[dict[str, Any]]:
        with self._use_conn(conn, write=False) as c:
            self.get_run(run_id, conn=c)
            rows = c.execute(
                "SELECT * FROM decisions WHERE run_id = ? ORDER BY created_at ASC, rowid ASC",
                (run_id,),
            ).fetchall()
            return [_row_to_decision(r) for r in rows]

    def log_issue(
        self,
        *,
        run_id: str,
        wave_number: int,
        reported_by: str,
        severity: str,
        files: list[str],
        summary: str,
        suggested_fix: str | None = None,
        conn: sqlite3.Connection | None = None,
    ) -> dict[str, Any]:
        issue_id = f"iss-{uuid.uuid4().hex[:8]}"
        now = _utc_now()
        with self._use_conn(conn, write=True) as c:
            self.get_member(run_id, reported_by, conn=c)
            c.execute(
                """
                INSERT INTO issues (
                    issue_id, run_id, wave_number, reported_by, severity,
                    files_json, summary, suggested_fix, status, resolution_note,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'open', NULL, ?, ?)
                """,
                (
                    issue_id,
                    run_id,
                    int(wave_number),
                    reported_by,
                    severity,
                    json.dumps(list(files)),
                    summary,
                    suggested_fix,
                    now,
                    now,
                ),
            )
            row = c.execute(
                "SELECT * FROM issues WHERE issue_id = ?",
                (issue_id,),
            ).fetchone()
            return _row_to_issue(row)

    def list_issues(
        self,
        run_id: str,
        *,
        status: str | None = None,
        conn: sqlite3.Connection | None = None,
    ) -> list[dict[str, Any]]:
        with self._use_conn(conn, write=False) as c:
            self.get_run(run_id, conn=c)
            if status is not None:
                rows = c.execute(
                    "SELECT * FROM issues WHERE run_id = ? AND status = ? ORDER BY created_at ASC, rowid ASC",
                    (run_id, status),
                ).fetchall()
            else:
                rows = c.execute(
                    "SELECT * FROM issues WHERE run_id = ? ORDER BY created_at ASC, rowid ASC",
                    (run_id,),
                ).fetchall()
            return [_row_to_issue(r) for r in rows]

    def update_issue(
        self,
        *,
        run_id: str,
        issue_id: str,
        status: str,
        resolution_note: str | None = None,
        conn: sqlite3.Connection | None = None,
    ) -> dict[str, Any]:
        now = _utc_now()
        with self._use_conn(conn, write=True) as c:
            row = c.execute(
                "SELECT * FROM issues WHERE run_id = ? AND issue_id = ?",
                (run_id, issue_id),
            ).fetchone()
            if row is None:
                raise TeamBoardError(
                    "not_found",
                    f"Issue '{issue_id}' not found in run '{run_id}'.",
                )
            new_note = resolution_note if resolution_note is not None else row["resolution_note"]
            c.execute(
                """
                UPDATE issues
                SET status = ?, resolution_note = ?, updated_at = ?
                WHERE run_id = ? AND issue_id = ?
                """,
                (status, new_note, now, run_id, issue_id),
            )
            updated = c.execute(
                "SELECT * FROM issues WHERE run_id = ? AND issue_id = ?",
                (run_id, issue_id),
            ).fetchone()
            return _row_to_issue(updated)

    def log_message(
        self,
        *,
        run_id: str,
        wave_number: int | None,
        from_member_id: str,
        to_member_id: str | None,
        kind: str,
        summary: str,
        details: str | None,
        allowed: bool,
        rejection_reason: str | None = None,
        conn: sqlite3.Connection | None = None,
    ) -> dict[str, Any]:
        message_id = f"msg-{uuid.uuid4().hex[:8]}"
        now = _utc_now()
        with self._use_conn(conn, write=True) as c:
            self.get_run(run_id, conn=c)
            c.execute(
                """
                INSERT INTO messages (
                    message_id, run_id, wave_number, from_member_id, to_member_id,
                    kind, summary, details, allowed, rejection_reason, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    message_id,
                    run_id,
                    wave_number,
                    from_member_id,
                    to_member_id,
                    kind,
                    summary,
                    details,
                    1 if allowed else 0,
                    rejection_reason,
                    now,
                ),
            )
            row = c.execute(
                "SELECT * FROM messages WHERE message_id = ?",
                (message_id,),
            ).fetchone()
            return _row_to_message(row)

    def count_allowed_messages(
        self,
        *,
        run_id: str,
        wave_number: int | None = None,
        kind: str,
        from_member_id: str | None = None,
        to_member_id: str | None = None,
        pair_unordered: tuple[str, str] | None = None,
        conn: sqlite3.Connection | None = None,
    ) -> int:
        with self._use_conn(conn, write=False) as c:
            clauses = ["run_id = ?", "kind = ?", "allowed = 1"]
            params: list[Any] = [run_id, kind]
            if wave_number is not None:
                clauses.append("wave_number = ?")
                params.append(int(wave_number))
            if from_member_id is not None:
                clauses.append("from_member_id = ?")
                params.append(from_member_id)
            if to_member_id is not None:
                clauses.append("to_member_id = ?")
                params.append(to_member_id)
            if pair_unordered is not None:
                a, b = pair_unordered
                clauses.append(
                    "((from_member_id = ? AND to_member_id = ?) OR (from_member_id = ? AND to_member_id = ?))"
                )
                params.extend([a, b, b, a])
            sql = f"SELECT COUNT(*) FROM messages WHERE {' AND '.join(clauses)}"
            return int(c.execute(sql, params).fetchone()[0])

    def get_wave(
        self,
        run_id: str,
        wave_number: int,
        *,
        conn: sqlite3.Connection | None = None,
    ) -> dict[str, Any] | None:
        with self._use_conn(conn, write=False) as c:
            row = c.execute(
                "SELECT * FROM waves WHERE run_id = ? AND wave_number = ?",
                (run_id, int(wave_number)),
            ).fetchone()
            return _row_to_wave(row) if row is not None else None

    def upsert_wave(
        self,
        *,
        run_id: str,
        wave_number: int,
        title: str | None = None,
        base_commit: str | None = None,
        merged_commit: str | None = None,
        end_commit: str | None = None,
        review_rounds_used: int | None = None,
        status: str | None = None,
        conn: sqlite3.Connection | None = None,
    ) -> dict[str, Any]:
        now = _utc_now()
        with self._use_conn(conn, write=True) as c:
            self.get_run(run_id, conn=c)
            existing = self.get_wave(run_id, wave_number, conn=c)
            if existing is None:
                c.execute(
                    """
                    INSERT INTO waves (
                        run_id, wave_number, title, base_commit, merged_commit,
                        end_commit, review_rounds_used, status, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        run_id,
                        int(wave_number),
                        title,
                        base_commit,
                        merged_commit,
                        end_commit,
                        int(review_rounds_used or 0),
                        status or "open",
                        now,
                        now,
                    ),
                )
            else:
                c.execute(
                    """
                    UPDATE waves
                    SET title = ?, base_commit = ?, merged_commit = ?, end_commit = ?,
                        review_rounds_used = ?, status = ?, updated_at = ?
                    WHERE run_id = ? AND wave_number = ?
                    """,
                    (
                        title if title is not None else existing["title"],
                        base_commit if base_commit is not None else existing["baseCommit"],
                        merged_commit if merged_commit is not None else existing["mergedCommit"],
                        end_commit if end_commit is not None else existing["endCommit"],
                        review_rounds_used if review_rounds_used is not None else existing["reviewRoundsUsed"],
                        status if status is not None else existing["status"],
                        now,
                        run_id,
                        int(wave_number),
                    ),
                )
            wave = self.get_wave(run_id, wave_number, conn=c)
            assert wave is not None
            return wave

    def update_run_state(
        self,
        *,
        run_id: str,
        current_wave: int | None = None,
        wave_stage: str | None = None,
        conn: sqlite3.Connection | None = None,
    ) -> dict[str, Any]:
        now = _utc_now()
        with self._use_conn(conn, write=True) as c:
            run = self.get_run(run_id, conn=c)
            new_wave = current_wave if current_wave is not None else run["currentWave"]
            new_stage = wave_stage if wave_stage is not None else run["waveStage"]
            c.execute(
                "UPDATE runs SET current_wave = ?, wave_stage = ?, updated_at = ? WHERE run_id = ?",
                (int(new_wave), new_stage, now, run_id),
            )
            return self.get_run(run_id, conn=c)

    def retire_wave_members(
        self,
        run_id: str,
        wave_number: int,
        *,
        conn: sqlite3.Connection | None = None,
    ) -> list[str]:
        now = _utc_now()
        with self._use_conn(conn, write=True) as c:
            self.get_run(run_id, conn=c)
            rows = c.execute(
                """
                SELECT member_id FROM members
                WHERE run_id = ? AND wave_number = ? AND status NOT IN ('retired', 'failed')
                  AND role NOT IN ('product-owner', 'senior-engineer')
                ORDER BY member_id ASC
                """,
                (run_id, int(wave_number)),
            ).fetchall()
            retired_ids = [r["member_id"] for r in rows]
            if retired_ids:
                c.execute(
                    """
                    UPDATE members
                    SET status = 'retired', updated_at = ?
                    WHERE run_id = ? AND wave_number = ? AND status NOT IN ('retired', 'failed')
                      AND role NOT IN ('product-owner', 'senior-engineer')
                    """,
                    (now, run_id, int(wave_number)),
                )
            return retired_ids

    def close_run_members(
        self,
        run_id: str,
        *,
        target_status: str,
        conn: sqlite3.Connection | None = None,
    ) -> list[str]:
        now = _utc_now()
        with self._use_conn(conn, write=True) as c:
            self.get_run(run_id, conn=c)
            rows = c.execute(
                """
                SELECT member_id FROM members
                WHERE run_id = ? AND status NOT IN ('retired', 'failed', 'done')
                ORDER BY member_id ASC
                """,
                (run_id,),
            ).fetchall()
            closed_ids = [r["member_id"] for r in rows]
            if closed_ids:
                c.execute(
                    """
                    UPDATE members
                    SET status = ?, updated_at = ?
                    WHERE run_id = ? AND status NOT IN ('retired', 'failed', 'done')
                    """,
                    (target_status, now, run_id),
                )
            return closed_ids

    def find_latest_verifier_with_sha(
        self,
        run_id: str,
        *,
        conn: sqlite3.Connection | None = None,
    ) -> dict[str, Any] | None:
        with self._use_conn(conn, write=False) as c:
            row = c.execute(
                """
                SELECT * FROM members
                WHERE run_id = ? AND role = 'verifier' AND status != 'failed'
                  AND head_sha IS NOT NULL AND TRIM(head_sha) != ''
                ORDER BY updated_at DESC, created_at DESC, rowid DESC
                LIMIT 1
                """,
                (run_id,),
            ).fetchone()
            return _row_to_member(row) if row is not None else None

    def get_roster_snapshot(
        self,
        run_id: str,
        *,
        include_retired: bool = False,
        include_recent_messages: int = 10,
        include_message_details: bool = False,
    ) -> dict[str, Any]:
        with self._use_conn(None, write=False) as c:
            run = self.get_run(run_id, conn=c)
            members = self.list_members(run_id, include_retired=include_retired, conn=c)
            decisions = self.list_decisions(run_id, conn=c)
            open_backlog_count = int(
                c.execute(
                    "SELECT COUNT(*) FROM issues WHERE run_id = ? AND status = 'open'",
                    (run_id,),
                ).fetchone()[0]
            )
            active_wave = (
                self.get_wave(run_id, run["currentWave"], conn=c)
                if run["currentWave"] > 0
                else None
            )
            recent_rows = c.execute(
                """
                SELECT * FROM messages
                WHERE run_id = ?
                ORDER BY created_at DESC, rowid DESC
                LIMIT ?
                """,
                (run_id, max(0, int(include_recent_messages))),
            ).fetchall()
            recent_messages = [
                _row_to_message(r, include_details=include_message_details)
                for r in reversed(recent_rows)
            ]
            return {
                "runId": run["runId"],
                "projectRoot": run["projectRoot"],
                "featureBranch": run["featureBranch"],
                "goal": run["goal"],
                "constraints": run["constraints"],
                "nonGoals": run["nonGoals"],
                "verificationPlan": run["verificationPlan"],
                "currentWave": run["currentWave"],
                "waveStage": run["waveStage"],
                "activeWave": active_wave,
                "maxPeerReviewRounds": run["maxPeerReviewRounds"],
                "maxPeerContractRounds": run["maxPeerContractRounds"],
                "members": members,
                "decisions": decisions,
                "openBacklogCount": open_backlog_count,
                "recentMessages": recent_messages,
            }

    def log_friction_event(
        self,
        *,
        run_id: str,
        reporter_member_id: str,
        subject_role: str,
        lens: str,
        scope: str,
        severity: str,
        rule_coverage: str,
        summary: str,
        wave_number: int | None = None,
        subject_model: str | None = None,
        evidence: list[str] | None = None,
        suspected_source: str | None = None,
        tactical_tip: str | None = None,
        candidate_fix: str | None = None,
        conn: sqlite3.Connection | None = None,
    ) -> dict[str, Any]:
        event_id = f"fr-{uuid.uuid4().hex[:8]}"
        now = _utc_now()
        with self._use_conn(conn, write=True) as c:
            run = self.get_run(run_id, conn=c)
            self.get_member(run_id, reporter_member_id, conn=c)
            c.execute(
                """
                INSERT INTO friction_events (
                    event_id, run_id, project_root, wave_number, reporter_member_id,
                    subject_role, subject_model, lens, scope, severity, rule_coverage,
                    summary, evidence_json, suspected_source, tactical_tip, candidate_fix,
                    status, resolution_note, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'open', NULL, ?, ?)
                """,
                (
                    event_id,
                    run_id,
                    run["projectRoot"],
                    int(wave_number) if wave_number is not None else None,
                    reporter_member_id,
                    subject_role,
                    subject_model,
                    lens.strip().lower(),
                    scope,
                    severity,
                    rule_coverage,
                    summary,
                    json.dumps(list(evidence or [])),
                    suspected_source,
                    tactical_tip,
                    candidate_fix,
                    now,
                    now,
                ),
            )
            row = c.execute(
                "SELECT * FROM friction_events WHERE event_id = ?",
                (event_id,),
            ).fetchone()
            return _row_to_friction_event(row)

    def get_friction_event(
        self,
        event_id: str,
        *,
        conn: sqlite3.Connection | None = None,
    ) -> dict[str, Any]:
        with self._use_conn(conn, write=False) as c:
            row = c.execute(
                "SELECT * FROM friction_events WHERE event_id = ?",
                (event_id,),
            ).fetchone()
            if row is None:
                raise TeamBoardError("not_found", f"Friction event '{event_id}' not found.")
            return _row_to_friction_event(row)

    def list_friction_events(
        self,
        run_id: str,
        *,
        wave_number: int | None = None,
        scope: str | None = None,
        severity: str | None = None,
        status: str | None = None,
        lens: str | None = None,
        conn: sqlite3.Connection | None = None,
    ) -> list[dict[str, Any]]:
        with self._use_conn(conn, write=False) as c:
            self.get_run(run_id, conn=c)
            clauses = ["run_id = ?"]
            params: list[Any] = [run_id]
            if wave_number is not None:
                clauses.append("wave_number = ?")
                params.append(int(wave_number))
            if scope is not None:
                clauses.append("scope = ?")
                params.append(scope)
            if severity is not None:
                clauses.append("severity = ?")
                params.append(severity)
            if status is not None:
                clauses.append("status = ?")
                params.append(status)
            if lens is not None:
                clauses.append("lens = ?")
                params.append(lens.strip().lower())
            sql = f"SELECT * FROM friction_events WHERE {' AND '.join(clauses)} ORDER BY created_at ASC, rowid ASC"
            rows = c.execute(sql, params).fetchall()
            return [_row_to_friction_event(r) for r in rows]

    def update_friction_event(
        self,
        *,
        event_id: str,
        status: str,
        resolution_note: str | None = None,
        conn: sqlite3.Connection | None = None,
    ) -> dict[str, Any]:
        now = _utc_now()
        with self._use_conn(conn, write=True) as c:
            existing = self.get_friction_event(event_id, conn=c)
            new_note = resolution_note if resolution_note is not None else existing["resolutionNote"]
            c.execute(
                """
                UPDATE friction_events
                SET status = ?, resolution_note = ?, updated_at = ?
                WHERE event_id = ?
                """,
                (status, new_note, now, event_id),
            )
            return self.get_friction_event(event_id, conn=c)

    def query_friction_history(
        self,
        *,
        run_id: str | None = None,
        project_root: str | None = None,
        scope: str | None = None,
        lens: str | None = None,
        status: str | None = None,
        limit: int = 50,
        include_run_metrics: bool = True,
        include_global: bool = True,
        conn: sqlite3.Connection | None = None,
    ) -> dict[str, Any]:
        safe_limit = max(1, min(int(limit), 500))
        with self._use_conn(conn, write=False) as c:
            current_run: dict[str, Any] | None = None
            current_run_events: list[dict[str, Any]] = []
            if run_id is not None:
                current_run = self.get_run(run_id, conn=c)
                current_run_events = self.list_friction_events(run_id, conn=c)

            effective_project = project_root if project_root is not None else (
                current_run["projectRoot"] if current_run is not None else None
            )

            clauses: list[str] = []
            params: list[Any] = []
            if effective_project is not None:
                if include_global:
                    clauses.append("(project_root = ? OR scope IN ('workflow', 'harness'))")
                else:
                    clauses.append("project_root = ?")
                params.append(effective_project)
            if scope is not None:
                clauses.append("scope = ?")
                params.append(scope)
            if lens is not None:
                clauses.append("lens = ?")
                params.append(lens.strip().lower())
            if status is not None:
                clauses.append("status = ?")
                params.append(status)

            where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
            all_rows = c.execute(
                f"SELECT * FROM friction_events {where_sql} ORDER BY created_at DESC, rowid DESC",
                params,
            ).fetchall()
            all_events = [_row_to_friction_event(r) for r in all_rows]
            recent_events = all_events[:safe_limit]

            recurrence_source = (
                all_events
                if status is not None
                else [ev for ev in all_events if ev["status"] != "dismissed"]
            )

            groups: dict[tuple[str, str, str], dict[str, Any]] = {}
            for ev in recurrence_source:
                src_key = (ev["suspectedSource"] or "").strip().lower()
                lens_key = ev["lens"].strip().lower()
                key = (lens_key, ev["scope"], src_key)
                grp = groups.get(key)
                if grp is None:
                    grp = {
                        "lens": lens_key,
                        "scope": ev["scope"],
                        "suspectedSource": ev["suspectedSource"],
                        "runIds": set(),
                        "eventCount": 0,
                        "latestAt": ev["createdAt"],
                        "sampleSummaries": [],
                    }
                    groups[key] = grp
                grp["runIds"].add(ev["runId"])
                grp["eventCount"] += 1
                if ev["createdAt"] > grp["latestAt"]:
                    grp["latestAt"] = ev["createdAt"]
                if len(grp["sampleSummaries"]) < 3 and ev["summary"] not in grp["sampleSummaries"]:
                    grp["sampleSummaries"].append(ev["summary"])

            recurrence_summary: list[dict[str, Any]] = []
            for grp in groups.values():
                run_count = len(grp["runIds"])
                event_count = grp["eventCount"]
                recurrence_summary.append(
                    {
                        "lens": grp["lens"],
                        "scope": grp["scope"],
                        "suspectedSource": grp["suspectedSource"],
                        "runCount": run_count,
                        "eventCount": event_count,
                        "meetsRuleOfTwo": run_count >= 2 or event_count >= 2,
                        "latestAt": grp["latestAt"],
                        "sampleSummaries": grp["sampleSummaries"],
                    }
                )
            recurrence_summary.sort(
                key=lambda item: (
                    item["meetsRuleOfTwo"],
                    item["runCount"],
                    item["eventCount"],
                    item["latestAt"],
                ),
                reverse=True,
            )

            result: dict[str, Any] = {
                "recurrenceSummary": recurrence_summary,
                "recentEvents": recent_events,
            }
            if run_id is not None:
                result["currentRunEvents"] = current_run_events

            if include_run_metrics:
                metrics_clauses: list[str] = []
                metrics_params: list[Any] = []
                if effective_project is not None:
                    metrics_clauses.append("r.project_root = ?")
                    metrics_params.append(effective_project)
                r_where = f"WHERE {' AND '.join(metrics_clauses)}" if metrics_clauses else ""

                total_runs = int(
                    c.execute(f"SELECT COUNT(*) FROM runs r {r_where}", metrics_params).fetchone()[0]
                )
                recent_run_rows = c.execute(
                    f"""
                    SELECT r.run_id, r.project_root, r.feature_branch, r.wave_stage, r.created_at, r.updated_at
                    FROM runs r
                    {r_where}
                    ORDER BY r.created_at DESC, r.rowid DESC
                    LIMIT 20
                    """,
                    metrics_params,
                ).fetchall()
                recent_runs = [
                    {
                        "runId": r["run_id"],
                        "projectRoot": r["project_root"],
                        "featureBranch": r["feature_branch"],
                        "waveStage": r["wave_stage"],
                        "createdAt": r["created_at"],
                        "updatedAt": r["updated_at"],
                    }
                    for r in recent_run_rows
                ]

                avg_row = c.execute(
                    f"""
                    SELECT AVG(w.review_rounds_used)
                    FROM waves w
                    JOIN runs r ON r.run_id = w.run_id
                    {r_where}
                    """,
                    metrics_params,
                ).fetchone()
                avg_review_rounds = round(float(avg_row[0]), 2) if avg_row and avg_row[0] is not None else 0.0

                failed_rows = c.execute(
                    f"""
                    SELECT m.model, COUNT(*) AS failed_count
                    FROM members m
                    JOIN runs r ON r.run_id = m.run_id
                    {r_where + (' AND ' if r_where else 'WHERE ')}m.status = 'failed'
                    GROUP BY m.model
                    ORDER BY failed_count DESC, m.model ASC
                    LIMIT 10
                    """,
                    metrics_params,
                ).fetchall()
                failed_by_model = [
                    {"model": r["model"], "failedCount": int(r["failed_count"])}
                    for r in failed_rows
                ]

                rej_rows = c.execute(
                    f"""
                    SELECT COALESCE(msg.rejection_reason, 'unknown') AS reason, COUNT(*) AS cnt
                    FROM messages msg
                    JOIN runs r ON r.run_id = msg.run_id
                    {r_where + (' AND ' if r_where else 'WHERE ')}msg.allowed = 0
                    GROUP BY reason
                    ORDER BY cnt DESC, reason ASC
                    LIMIT 10
                    """,
                    metrics_params,
                ).fetchall()
                top_rejections = [
                    {"reason": r["reason"], "count": int(r["cnt"])}
                    for r in rej_rows
                ]

                result["runMetrics"] = {
                    "totalRuns": total_runs,
                    "recentRuns": recent_runs,
                    "avgReviewRounds": avg_review_rounds,
                    "failedMembersByModel": failed_by_model,
                    "topPolicyRejections": top_rejections,
                }

            return result
