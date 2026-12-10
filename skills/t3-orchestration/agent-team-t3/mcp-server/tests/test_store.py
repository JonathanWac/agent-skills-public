from __future__ import annotations

import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

MCP_SERVER_DIR = Path(__file__).resolve().parent.parent
if str(MCP_SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(MCP_SERVER_DIR))

from store import TeamBoardError, TeamStore, default_db_path


class TestTeamStore(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_dir = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_auto_creates_missing_db_parent_dir(self) -> None:
        nested_db = self.tmp_dir / "nested" / "deep" / "runs.db"
        self.assertFalse(nested_db.parent.exists())

        store = TeamStore(nested_db)
        self.assertTrue(nested_db.exists())

        conn = sqlite3.connect(nested_db)
        try:
            mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
        finally:
            conn.close()
        self.assertEqual(mode.lower(), "wal")
        self.assertEqual(store.db_path, nested_db)

    def test_default_db_path_honors_env_override(self) -> None:
        override = str(self.tmp_dir / "env-override" / "board.db")
        old = os.environ.get("T3_TEAM_DB_PATH")
        try:
            os.environ["T3_TEAM_DB_PATH"] = override
            self.assertEqual(default_db_path(), Path(override))
        finally:
            if old is None:
                os.environ.pop("T3_TEAM_DB_PATH", None)
            else:
                os.environ["T3_TEAM_DB_PATH"] = old

    def test_init_run_and_roster_snapshot(self) -> None:
        store = TeamStore(self.tmp_dir / "runs.db")
        created = store.init_run(
            project_root="/repo/app",
            feature_branch="feat/invites",
            goal="Implement campaign invites",
            constraints=["No schema break"],
            non_goals=["Email sending"],
            verification_plan="Run L0 + L1 fixture check",
            po_thread_id="thread-po-1",
        )
        self.assertIn("runId", created)
        self.assertEqual(created["featureBranch"], "feat/invites")
        self.assertEqual(created["poMemberId"], "po-1")

        snapshot = store.get_roster_snapshot(created["runId"])
        self.assertEqual(snapshot["runId"], created["runId"])
        self.assertEqual(snapshot["goal"], "Implement campaign invites")
        self.assertEqual(snapshot["constraints"], ["No schema break"])
        self.assertEqual(snapshot["nonGoals"], ["Email sending"])
        self.assertEqual(snapshot["featureBranch"], "feat/invites")
        self.assertEqual(snapshot["currentWave"], 0)
        self.assertEqual(snapshot["waveStage"], "planning")
        self.assertEqual(snapshot["openBacklogCount"], 0)
        self.assertEqual(len(snapshot["members"]), 1)
        self.assertEqual(snapshot["members"][0]["memberId"], "po-1")
        self.assertEqual(snapshot["members"][0]["role"], "product-owner")
        self.assertEqual(snapshot["members"][0]["threadId"], "thread-po-1")
        self.assertEqual(snapshot["decisions"], [])
        self.assertEqual(snapshot["recentMessages"], [])

    def test_member_decision_backlog_and_wave_retirement(self) -> None:
        store = TeamStore(self.tmp_dir / "runs.db")
        run = store.init_run(
            project_root="/repo/app",
            feature_branch="feat/waves",
            goal="Wave lifecycle test",
            constraints=[],
            non_goals=[],
            verification_plan="L0",
            po_thread_id="thread-po",
        )
        run_id = run["runId"]

        se = store.register_member(
            run_id=run_id,
            role="senior-engineer",
            thread_id="thread-se",
            model="antigravity/gemini-4-neon",
            member_id="se-1",
        )
        self.assertEqual(se["memberId"], "se-1")

        b1 = store.register_member(
            run_id=run_id,
            role="builder",
            wave_number=1,
            thread_id="thread-b1",
            model="claudeAgent/claude-haiku-5-5",
            member_id="builder-ui",
            branch="t3/wave-1-ui",
            owned_paths=["src/ui/"],
            task_summary="Build invite modal",
            status="working",
        )
        self.assertEqual(b1["ownedPaths"], ["src/ui/"])
        self.assertEqual(b1["status"], "working")

        store.register_member(
            run_id=run_id,
            role="integrator",
            wave_number=1,
            thread_id="thread-int1",
            model="codex/gpt-6.1-terra",
            member_id="integrator-w1",
        )
        store.register_member(
            run_id=run_id,
            role="reviewer",
            wave_number=1,
            thread_id="thread-rev1",
            model="codex/gpt-6.1-terra",
            member_id="reviewer-w1-p1",
        )

        updated = store.update_member(
            run_id=run_id,
            member_id="builder-ui",
            status="ready",
            branch="t3/wave-1-ui",
            head_sha="abc1234",
            handoff_note="Modal complete, L0 green",
        )
        self.assertEqual(updated["status"], "ready")
        self.assertEqual(updated["headSha"], "abc1234")

        decision = store.record_decision(
            run_id=run_id,
            author_member_id="se-1",
            wave_number=1,
            topic="Invite API",
            decision="POST /api/invites returns 201 {inviteId, code}",
            affects_paths=["src/api/", "src/ui/"],
        )
        self.assertIn("decisionId", decision)

        issue = store.log_issue(
            run_id=run_id,
            wave_number=1,
            reported_by="reviewer-w1-p1",
            severity="edge-case",
            files=["src/ui/InviteModal.tsx"],
            summary="Trim leading/trailing whitespace on custom code",
            suggested_fix="Call .trim() on input submit",
        )
        self.assertEqual(issue["status"], "open")

        retired_ids = store.retire_wave_members(run_id, 1)
        self.assertEqual(
            set(retired_ids),
            {"builder-ui", "integrator-w1", "reviewer-w1-p1"},
        )

        active_members = store.list_members(run_id, include_retired=False)
        self.assertEqual({m["memberId"] for m in active_members}, {"po-1", "se-1"})
        all_members = store.list_members(run_id, include_retired=True)
        self.assertEqual(len(all_members), 5)

        snapshot = store.get_roster_snapshot(run_id, include_retired=False)
        self.assertEqual(len(snapshot["decisions"]), 1)
        self.assertEqual(snapshot["openBacklogCount"], 1)

        resolved = store.update_issue(
            run_id=run_id,
            issue_id=issue["issueId"],
            status="fixed",
            resolution_note="Trimmed in cleanup sweep",
        )
        self.assertEqual(resolved["status"], "fixed")
        self.assertEqual(store.list_issues(run_id, status="open"), [])
        self.assertEqual(len(store.list_issues(run_id, status="fixed")), 1)

    def test_unknown_ids_raise_team_board_error(self) -> None:
        store = TeamStore(self.tmp_dir / "runs.db")
        with self.assertRaises(TeamBoardError) as ctx1:
            store.get_run("missing-run")
        self.assertEqual(ctx1.exception.code, "not_found")

        run = store.init_run(
            project_root="/repo/app",
            feature_branch="feat/x",
            goal="test",
            constraints=[],
            non_goals=[],
            verification_plan="L0",
            po_thread_id="t-po",
        )
        with self.assertRaises(TeamBoardError) as ctx2:
            store.get_member(run["runId"], "missing-member")
        self.assertEqual(ctx2.exception.code, "not_found")

        with self.assertRaises(TeamBoardError) as ctx3:
            store.update_issue(run_id=run["runId"], issue_id="missing-issue", status="fixed")
        self.assertEqual(ctx3.exception.code, "not_found")

    def test_concurrent_multiprocess_writes(self) -> None:
        db_path = self.tmp_dir / "concurrent.db"
        store = TeamStore(db_path)
        run = store.init_run(
            project_root="/repo/app",
            feature_branch="feat/concurrency",
            goal="Stress test SQLite WAL",
            constraints=[],
            non_goals=[],
            verification_plan="L0",
            po_thread_id="thread-po",
        )
        run_id = run["runId"]
        store.register_member(
            run_id=run_id,
            role="senior-engineer",
            thread_id="thread-se",
            model="antigravity/gemini-4-neon",
            member_id="se-1",
        )
        for idx in range(4):
            store.register_member(
                run_id=run_id,
                role="builder",
                wave_number=1,
                thread_id=f"thread-b{idx}",
                model="codex/gpt-6-luna",
                member_id=f"builder-{idx}",
                status="working",
            )

        worker_script = self.tmp_dir / "worker.py"
        worker_script.write_text(
            "\n".join(
                [
                    "import sys",
                    f"sys.path.insert(0, {str(MCP_SERVER_DIR)!r})",
                    "from store import TeamStore",
                    "db_path, run_id, member_id = sys.argv[1], sys.argv[2], sys.argv[3]",
                    "store = TeamStore(db_path)",
                    "for i in range(10):",
                    "    with store.transaction() as conn:",
                    "        store.log_message(",
                    "            run_id=run_id,",
                    "            wave_number=1,",
                    "            from_member_id=member_id,",
                    "            to_member_id='se-1',",
                    "            kind='tech-question',",
                    "            summary=f'msg {i} from {member_id}',",
                    "            details=None,",
                    "            allowed=True,",
                    "            conn=conn,",
                    "        )",
                    "        store.update_member(",
                    "            run_id=run_id,",
                    "            member_id=member_id,",
                    "            status='working',",
                    "            handoff_note=f'step {i}',",
                    "            conn=conn,",
                    "        )",
                ]
            ),
            encoding="utf-8",
        )

        procs = [
            subprocess.Popen(
                [sys.executable, "-B", str(worker_script), str(db_path), run_id, f"builder-{idx}"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            for idx in range(4)
        ]
        for proc in procs:
            out, err = proc.communicate(timeout=30)
            self.assertEqual(proc.returncode, 0, msg=f"Worker failed: {out}\n{err}")

        total = store.count_allowed_messages(
            run_id=run_id,
            wave_number=1,
            kind="tech-question",
        )
        self.assertEqual(total, 40)

    def test_roster_omits_message_details_by_default_and_finds_latest_verifier(self) -> None:
        store = TeamStore(self.tmp_dir / "compact.db")
        run = store.init_run(
            project_root="/repo/app",
            feature_branch="feat/compact",
            goal="Compact roster test",
            constraints=[],
            non_goals=[],
            verification_plan="L0",
            po_thread_id="thread-po",
        )
        run_id = run["runId"]
        store.register_member(
            run_id=run_id,
            role="senior-engineer",
            thread_id="thread-se",
            model="codex/gpt-6.1-terra",
            member_id="se-1",
        )
        store.log_message(
            run_id=run_id,
            wave_number=1,
            from_member_id="se-1",
            to_member_id="po-1",
            kind="final-report",
            summary="Done",
            details="Very long report body",
            allowed=True,
        )
        store.log_message(
            run_id=run_id,
            wave_number=1,
            from_member_id="se-1",
            to_member_id="po-1",
            kind="wave-update",
            summary="Wave 1 ok",
            details=None,
            allowed=True,
        )

        compact = store.get_roster_snapshot(run_id, include_recent_messages=5)
        self.assertEqual(len(compact["recentMessages"]), 2)
        self.assertNotIn("details", compact["recentMessages"][0])
        self.assertTrue(compact["recentMessages"][0]["hasDetails"])
        self.assertNotIn("details", compact["recentMessages"][1])
        self.assertFalse(compact["recentMessages"][1]["hasDetails"])

        detailed = store.get_roster_snapshot(
            run_id,
            include_recent_messages=5,
            include_message_details=True,
        )
        self.assertEqual(detailed["recentMessages"][0]["details"], "Very long report body")
        self.assertIsNone(detailed["recentMessages"][1]["details"])

        # Latest non-failed verifier with non-empty headSha
        self.assertIsNone(store.find_latest_verifier_with_sha(run_id))
        store.register_member(
            run_id=run_id,
            role="verifier",
            thread_id="t-v1",
            model="codex/gpt-6-luna",
            member_id="ver-1",
        )
        store.update_member(run_id=run_id, member_id="ver-1", status="done", head_sha="aaa1111")
        store.register_member(
            run_id=run_id,
            role="verifier",
            thread_id="t-v2",
            model="codex/gpt-6-luna",
            member_id="ver-2",
        )
        store.update_member(run_id=run_id, member_id="ver-2", status="failed", head_sha="bbb2222")
        latest = store.find_latest_verifier_with_sha(run_id)
        self.assertIsNotNone(latest)
        assert latest is not None
        self.assertEqual(latest["memberId"], "ver-1")
        self.assertEqual(latest["headSha"], "aaa1111")


if __name__ == "__main__":
    unittest.main()
