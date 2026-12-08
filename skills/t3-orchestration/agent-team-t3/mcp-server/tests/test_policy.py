from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

MCP_SERVER_DIR = Path(__file__).resolve().parent.parent
if str(MCP_SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(MCP_SERVER_DIR))

from policy import TeamPolicy
from store import TeamBoardError, TeamStore


class TestTeamPolicy(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.store = TeamStore(Path(self._tmp.name) / "policy.db")
        self.policy = TeamPolicy(self.store)
        run = self.store.init_run(
            project_root="/repo/app",
            feature_branch="feat/team",
            goal="Test team policy",
            constraints=["Keep L0 green"],
            non_goals=["Push to remote"],
            verification_plan="Run L0",
            po_thread_id="thread-po",
        )
        self.run_id = run["runId"]
        self.po_id = run["poMemberId"]

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _register_se_and_open_wave1(self) -> str:
        se = self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=self.po_id,
            role="senior-engineer",
            thread_id="thread-se",
            model="antigravity/gemini-4-neon",
            member_id="se-1",
        )
        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se["memberId"],
            action="open-wave",
            wave_number=1,
            title="Wave 1: Core",
            base_commit="1111111",
        )
        return se["memberId"]

    def test_po_authority_and_retired_member_restrictions(self) -> None:
        # PO can register senior-engineer, but NOT wave roles
        se = self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=self.po_id,
            role="senior-engineer",
            thread_id="thread-se",
            model="antigravity/gemini-4-neon",
            member_id="se-1",
        )
        self.assertEqual(se["role"], "senior-engineer")

        with self.assertRaises(TeamBoardError) as ctx_reg:
            self.policy.register_member(
                run_id=self.run_id,
                actor_member_id=self.po_id,
                role="builder",
                wave_number=1,
                thread_id="thread-b1",
                model="codex/gpt-6-luna",
            )
        self.assertEqual(ctx_reg.exception.code, "forbidden")

        # PO cannot open waves
        with self.assertRaises(TeamBoardError) as ctx_open:
            self.policy.wave_transition(
                run_id=self.run_id,
                actor_member_id=self.po_id,
                action="open-wave",
                wave_number=1,
                base_commit="1111111",
            )
        self.assertEqual(ctx_open.exception.code, "forbidden")

        # Open wave 1, register builder, integrate, review, reset-wave
        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id="se-1",
            action="open-wave",
            wave_number=1,
            base_commit="1111111",
        )
        self.policy.register_member(
            run_id=self.run_id,
            actor_member_id="se-1",
            role="builder",
            wave_number=1,
            thread_id="thread-b1",
            model="claudeAgent/claude-haiku-5-5",
            member_id="b1",
        )
        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id="se-1",
            action="start-integration",
            wave_number=1,
        )
        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id="se-1",
            action="start-review",
            wave_number=1,
            merged_commit="2222222",
        )
        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id="se-1",
            action="reset-wave",
            wave_number=1,
            end_commit="2222222",
        )

        # Updating a retired member raises TeamBoardError("retired")
        with self.assertRaises(TeamBoardError) as ctx_upd:
            self.policy.update_member(
                run_id=self.run_id,
                member_id="b1",
                status="working",
            )
        self.assertEqual(ctx_upd.exception.code, "retired")

        # Messaging to or from a retired member is rejected
        res_to = self.policy.prepare_message(
            run_id=self.run_id,
            from_member_id="se-1",
            to_member_id="b1",
            kind="directive",
            summary="Follow up",
        )
        self.assertFalse(res_to["allowed"])
        self.assertIn("retired", res_to["reason"].lower())

        res_from = self.policy.prepare_message(
            run_id=self.run_id,
            from_member_id="b1",
            to_role="senior-engineer",
            kind="tech-question",
            summary="Late question",
        )
        self.assertFalse(res_from["allowed"])
        self.assertIn("retired", res_from["reason"].lower())

        # PO CAN abort-run
        aborted = self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=self.po_id,
            action="abort-run",
            summary="User cancelled",
        )
        self.assertEqual(aborted["waveStage"], "aborted")

    def test_worker_to_po_firewall_enforced(self) -> None:
        se_id = self._register_se_and_open_wave1()
        worker_roles = ["explorer", "builder", "integrator", "reviewer", "verifier"]
        for role in worker_roles:
            m = self.policy.register_member(
                run_id=self.run_id,
                actor_member_id=se_id,
                role=role,
                wave_number=1,
                thread_id=f"thread-{role}",
                model="codex/gpt-6-luna",
                member_id=f"m-{role}",
            )
            res = self.policy.prepare_message(
                run_id=self.run_id,
                from_member_id=m["memberId"],
                to_role="product-owner",
                kind="product-question",
                summary=f"Direct question from {role}",
            )
            self.assertFalse(res["allowed"], msg=f"{role} should not message PO")
            self.assertEqual(res["escalateTo"], "senior-engineer")
            self.assertIn("product-owner", res["reason"].lower())

        snapshot = self.store.get_roster_snapshot(self.run_id, include_recent_messages=20)
        rejected = [msg for msg in snapshot["recentMessages"] if not msg["allowed"]]
        self.assertEqual(len(rejected), len(worker_roles))

    def test_no_thread_send_to_reviewer_enforced(self) -> None:
        se_id = self._register_se_and_open_wave1()
        self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=se_id,
            role="integrator",
            wave_number=1,
            thread_id="thread-int",
            model="codex/gpt-6.1-terra",
            member_id="int-1",
        )
        self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=se_id,
            role="reviewer",
            wave_number=1,
            thread_id="thread-rev1",
            model="codex/gpt-6.1-terra",
            member_id="rev-1",
        )

        for sender in (se_id, "int-1"):
            res = self.policy.prepare_message(
                run_id=self.run_id,
                from_member_id=sender,
                to_role="reviewer",
                kind="fix-ready",
                summary="Please re-check",
            )
            self.assertFalse(res["allowed"])
            self.assertIn("delegate_task", res["reason"])

    def test_contract_update_working_vs_finished_and_pair_cap(self) -> None:
        se_id = self._register_se_and_open_wave1()
        self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=se_id,
            role="builder",
            wave_number=1,
            thread_id="thread-b1",
            model="claudeAgent/claude-haiku-5-5",
            member_id="b1",
        )
        self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=se_id,
            role="builder",
            wave_number=1,
            thread_id="thread-b2",
            model="codex/gpt-6-luna",
            member_id="b2",
        )

        # Up to 3 contract-updates between b2 and working b1 succeed with steer mode
        for expected_round in (1, 2, 3):
            res = self.policy.prepare_message(
                run_id=self.run_id,
                from_member_id="b2",
                to_member_id="b1",
                kind="contract-update",
                summary=f"Added field v{expected_round}",
                details="campaignSlug: string",
            )
            self.assertTrue(res["allowed"])
            self.assertEqual(res["recommendedMode"], "steer")
            self.assertEqual(res["targetThreadId"], "thread-b1")
            self.assertEqual(res["roundCount"], expected_round)
            self.assertEqual(res["remainingRounds"], 3 - expected_round)
            self.assertIn("[Team Board", res["formattedEnvelope"])

        # 4th contract-update hits the pair cap and escalates to senior-engineer
        res4 = self.policy.prepare_message(
            run_id=self.run_id,
            from_member_id="b2",
            to_member_id="b1",
            kind="contract-update",
            summary="Too many revisions",
        )
        self.assertFalse(res4["allowed"])
        self.assertEqual(res4["escalateTo"], "senior-engineer")

    def test_contract_update_blocked_when_sibling_finished(self) -> None:
        se_id = self._register_se_and_open_wave1()
        self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=se_id,
            role="builder",
            wave_number=1,
            thread_id="thread-b1",
            model="claudeAgent/claude-haiku-5-5",
            member_id="b1",
        )
        self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=se_id,
            role="builder",
            wave_number=1,
            thread_id="thread-b2",
            model="codex/gpt-6-luna",
            member_id="b2",
        )
        self.policy.update_member(
            run_id=self.run_id,
            member_id="b1",
            status="ready",
            branch="t3/w1-b1",
            head_sha="aaaa111",
        )

        res = self.policy.prepare_message(
            run_id=self.run_id,
            from_member_id="b2",
            to_member_id="b1",
            kind="contract-update",
            summary="Added campaignSlug",
        )
        self.assertFalse(res["allowed"])
        self.assertIn("integrator", res["reason"].lower())

    def test_review_round_cap_enforced_across_messages_and_registrations(self) -> None:
        se_id = self._register_se_and_open_wave1()
        self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=se_id,
            role="integrator",
            wave_number=1,
            thread_id="thread-int",
            model="codex/gpt-6.1-terra",
            member_id="int-1",
        )
        self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=se_id,
            role="reviewer",
            wave_number=1,
            thread_id="thread-rev1",
            model="codex/gpt-6.1-terra",
            member_id="reviewer-1",
        )
        r1 = self.policy.prepare_message(
            run_id=self.run_id,
            from_member_id="reviewer-1",
            to_role="integrator",
            kind="review-blocking",
            summary="Missing null check",
        )
        self.assertTrue(r1["allowed"])
        self.assertEqual(r1["recommendedMode"], "queue")
        self.assertEqual(r1["roundCount"], 1)
        self.assertEqual(r1["remainingRounds"], 1)

        self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=se_id,
            role="reviewer",
            wave_number=1,
            thread_id="thread-rev2",
            model="codex/gpt-6.1-terra",
            member_id="reviewer-2",
        )
        r2 = self.policy.prepare_message(
            run_id=self.run_id,
            from_member_id="reviewer-2",
            to_role="integrator",
            kind="review-blocking",
            summary="Null check fixed, boundary off by 1",
        )
        self.assertTrue(r2["allowed"])
        self.assertEqual(r2["roundCount"], 2)
        self.assertEqual(r2["remainingRounds"], 0)

        # Pass 3 reviewer registration succeeds (to verify Fix 2), but cannot send a 3rd blocking handoff
        self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=se_id,
            role="reviewer",
            wave_number=1,
            thread_id="thread-rev3",
            model="codex/gpt-6.1-terra",
            member_id="reviewer-3",
        )
        r3 = self.policy.prepare_message(
            run_id=self.run_id,
            from_member_id="reviewer-3",
            to_role="integrator",
            kind="review-blocking",
            summary="Still failing",
        )
        self.assertFalse(r3["allowed"])
        self.assertEqual(r3["escalateTo"], "senior-engineer")

        # 4th reviewer registration in Wave 1 is hard-rejected
        with self.assertRaises(TeamBoardError) as ctx_rev4:
            self.policy.register_member(
                run_id=self.run_id,
                actor_member_id=se_id,
                role="reviewer",
                wave_number=1,
                thread_id="thread-rev4",
                model="codex/gpt-6.1-terra",
                member_id="reviewer-4",
            )
        self.assertEqual(ctx_rev4.exception.code, "round_cap_exceeded")
        self.assertIn("senior-engineer", ctx_rev4.exception.message)

    def test_wave_state_transitions_and_reset_wave(self) -> None:
        se = self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=self.po_id,
            role="senior-engineer",
            thread_id="thread-se",
            model="antigravity/gemini-4-neon",
            member_id="se-1",
        )
        se_id = se["memberId"]

        # Illegal jump: start-review before open-wave
        with self.assertRaises(TeamBoardError) as ctx_bad:
            self.policy.wave_transition(
                run_id=self.run_id,
                actor_member_id=se_id,
                action="start-review",
                wave_number=1,
            )
        self.assertEqual(ctx_bad.exception.code, "invalid_transition")

        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se_id,
            action="open-wave",
            wave_number=1,
            title="Wave 1",
            base_commit="aaa0001",
        )
        self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=se_id,
            role="builder",
            wave_number=1,
            thread_id="t-b1",
            model="codex/gpt-6-luna",
            member_id="b1",
        )
        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se_id,
            action="start-integration",
            wave_number=1,
        )
        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se_id,
            action="start-review",
            wave_number=1,
            merged_commit="bbb0002",
        )
        reset = self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se_id,
            action="reset-wave",
            wave_number=1,
            end_commit="ccc0003",
        )
        self.assertEqual(reset["retiredMemberIds"], ["b1"])
        self.assertEqual(reset["endCommit"], "ccc0003")
        run = self.store.get_run(self.run_id)
        self.assertEqual(run["currentWave"], 2)
        self.assertEqual(run["waveStage"], "planning")

        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se_id,
            action="start-cleanup",
        )
        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se_id,
            action="start-verify",
        )
        done = self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se_id,
            action="complete-run",
            summary="All waves & verification passed",
        )
        self.assertEqual(done["waveStage"], "completed")

    def test_backlog_actions_and_validation(self) -> None:
        se_id = self._register_se_and_open_wave1()
        created = self.policy.manage_backlog(
            run_id=self.run_id,
            action="log",
            wave_number=1,
            reported_by=se_id,
            severity="minor",
            files=["src/a.py"],
            summary="Improve error wording",
            suggested_fix="Include field name",
        )
        self.assertEqual(created["issue"]["status"], "open")

        listed = self.policy.manage_backlog(
            run_id=self.run_id,
            action="list",
            status="open",
        )
        self.assertEqual(len(listed["issues"]), 1)

        updated = self.policy.manage_backlog(
            run_id=self.run_id,
            action="update",
            issue_id=created["issue"]["issueId"],
            status="accepted-risk",
            resolution_note="Deferred out of v1 scope",
        )
        self.assertEqual(updated["issue"]["status"], "accepted-risk")

        with self.assertRaises(TeamBoardError) as ctx_sev:
            self.policy.manage_backlog(
                run_id=self.run_id,
                action="log",
                wave_number=1,
                reported_by=se_id,
                severity="critical",
                files=["src/a.py"],
                summary="Wrong severity",
            )
        self.assertEqual(ctx_sev.exception.code, "invalid_argument")

        with self.assertRaises(TeamBoardError) as ctx_st:
            self.policy.manage_backlog(
                run_id=self.run_id,
                action="update",
                issue_id=created["issue"]["issueId"],
                status="closed",
            )
        self.assertEqual(ctx_st.exception.code, "invalid_argument")

    def test_wave_transition_rejects_mismatched_wave_number(self) -> None:
        se_id = self._register_se_and_open_wave1()
        self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=se_id,
            role="builder",
            wave_number=1,
            thread_id="t-b1",
            model="codex/gpt-6-luna",
            member_id="b1",
        )
        with self.assertRaises(TeamBoardError) as ctx_int:
            self.policy.wave_transition(
                run_id=self.run_id,
                actor_member_id=se_id,
                action="start-integration",
                wave_number=2,
            )
        self.assertEqual(ctx_int.exception.code, "invalid_transition")

        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se_id,
            action="start-integration",
            wave_number=1,
        )
        with self.assertRaises(TeamBoardError) as ctx_rev:
            self.policy.wave_transition(
                run_id=self.run_id,
                actor_member_id=se_id,
                action="start-review",
                wave_number=2,
                merged_commit="2222222",
            )
        self.assertEqual(ctx_rev.exception.code, "invalid_transition")

        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se_id,
            action="start-review",
            wave_number=1,
            merged_commit="2222222",
        )
        with self.assertRaises(TeamBoardError) as ctx_reset:
            self.policy.wave_transition(
                run_id=self.run_id,
                actor_member_id=se_id,
                action="reset-wave",
                wave_number=2,
                end_commit="2222222",
            )
        self.assertEqual(ctx_reset.exception.code, "invalid_transition")
        self.assertEqual(self.store.get_member(self.run_id, "b1")["status"], "working")

    def test_terminal_run_blocks_mutations_and_messages(self) -> None:
        se_id = self._register_se_and_open_wave1()
        self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=se_id,
            role="builder",
            wave_number=1,
            thread_id="t-b1",
            model="codex/gpt-6-luna",
            member_id="b1",
        )
        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=self.po_id,
            action="abort-run",
            summary="Stopped",
        )

        with self.assertRaises(TeamBoardError) as ctx_reg:
            self.policy.register_member(
                run_id=self.run_id,
                actor_member_id=se_id,
                role="builder",
                wave_number=1,
                thread_id="t-b2",
                model="codex/gpt-6-luna",
                member_id="b2",
            )
        self.assertEqual(ctx_reg.exception.code, "run_closed")

        with self.assertRaises(TeamBoardError) as ctx_upd:
            self.policy.update_member(run_id=self.run_id, member_id="b1", status="ready")
        self.assertEqual(ctx_upd.exception.code, "run_closed")

        with self.assertRaises(TeamBoardError) as ctx_dec:
            self.policy.record_decision(
                run_id=self.run_id,
                author_member_id=se_id,
                topic="Late",
                decision="Should fail",
            )
        self.assertEqual(ctx_dec.exception.code, "run_closed")

        msg = self.policy.prepare_message(
            run_id=self.run_id,
            from_member_id="b1",
            to_role="senior-engineer",
            kind="tech-question",
            summary="After abort",
        )
        self.assertFalse(msg["allowed"])
        self.assertIn("aborted", msg["reason"].lower())

        with self.assertRaises(TeamBoardError) as ctx_log:
            self.policy.manage_backlog(
                run_id=self.run_id,
                action="log",
                wave_number=1,
                reported_by=se_id,
                severity="minor",
                files=["a.py"],
                summary="Late issue",
            )
        self.assertEqual(ctx_log.exception.code, "run_closed")

        # Read-only backlog list still works on terminal runs
        listed = self.policy.manage_backlog(run_id=self.run_id, action="list")
        self.assertEqual(listed["issues"], [])

    def test_duplicate_senior_engineer_rejected(self) -> None:
        self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=self.po_id,
            role="senior-engineer",
            thread_id="thread-se-1",
            model="antigravity/gemini-4-neon",
            member_id="se-1",
        )
        with self.assertRaises(TeamBoardError) as ctx_dup:
            self.policy.register_member(
                run_id=self.run_id,
                actor_member_id=self.po_id,
                role="senior-engineer",
                thread_id="thread-se-2",
                model="antigravity/gemini-4-neon",
                member_id="se-2",
            )
        self.assertEqual(ctx_dup.exception.code, "conflict")

    def test_wave_update_and_final_report_after_complete_run(self) -> None:
        se_id = self._register_se_and_open_wave1()
        # Wave boundary progress update from SE -> PO is allowed
        upd = self.policy.prepare_message(
            run_id=self.run_id,
            from_member_id=se_id,
            to_role="product-owner",
            kind="wave-update",
            summary="Wave 1 passed review at abc1234",
        )
        self.assertTrue(upd["allowed"])
        self.assertEqual(upd["recommendedMode"], "queue")
        self.assertEqual(upd["targetThreadId"], "thread-po")

        # Complete wave directly from building (solo-se / single-builder shortcut) and finish run
        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se_id,
            action="start-review",
            wave_number=1,
            merged_commit="abc1234",
        )
        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se_id,
            action="reset-wave",
            wave_number=1,
            end_commit="abc1234",
        )
        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se_id,
            action="complete-run",
            summary="Solo-SE run complete (L0 only)",
        )

        # Final report from SE -> PO is allowed even after complete-run (with non-empty details)
        rep = self.policy.prepare_message(
            run_id=self.run_id,
            from_member_id=se_id,
            to_role="product-owner",
            kind="final-report",
            summary="All checks green at abc1234",
            details="Commits: abc1234. L0: green. Verification: L0 only. Gaps: None.",
        )
        self.assertTrue(rep["allowed"])
        self.assertEqual(rep["recommendedMode"], "queue")
        self.assertEqual(rep["targetThreadId"], "thread-po")
        self.assertIn("Commits: abc1234", rep["formattedEnvelope"])

        # Non-final-report messages remain blocked after complete-run
        late_upd = self.policy.prepare_message(
            run_id=self.run_id,
            from_member_id=se_id,
            to_role="product-owner",
            kind="wave-update",
            summary="Too late",
        )
        self.assertFalse(late_upd["allowed"])
        self.assertIn("completed", late_upd["reason"].lower())

        # Targeting non-PO with final-report after complete-run is rejected
        bad_target = self.policy.prepare_message(
            run_id=self.run_id,
            from_member_id=se_id,
            to_member_id=se_id,
            kind="final-report",
            summary="Self report",
        )
        self.assertFalse(bad_target["allowed"])
        self.assertIn("completed", bad_target["reason"].lower())

    def test_solo_se_review_blocking_and_cap(self) -> None:
        se_id = self._register_se_and_open_wave1()
        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se_id,
            action="start-review",
            wave_number=1,
            merged_commit="111aaaa",
        )
        self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=se_id,
            role="reviewer",
            wave_number=1,
            thread_id="thread-r1",
            model="codex/gpt-6.1-terra",
            member_id="r1",
        )

        # With no integrator registered in Wave 1, reviewer may send review-blocking to SE
        b1 = self.policy.prepare_message(
            run_id=self.run_id,
            from_member_id="r1",
            to_role="senior-engineer",
            kind="review-blocking",
            summary="Missing guard on empty input",
        )
        self.assertTrue(b1["allowed"])
        self.assertEqual(b1["recommendedMode"], "queue")
        self.assertEqual(b1["roundCount"], 1)
        self.assertEqual(b1["remainingRounds"], 1)

        self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=se_id,
            role="reviewer",
            wave_number=1,
            thread_id="thread-r2",
            model="codex/gpt-6.1-terra",
            member_id="r2",
        )
        b2 = self.policy.prepare_message(
            run_id=self.run_id,
            from_member_id="r2",
            to_role="senior-engineer",
            kind="review-blocking",
            summary="Still missing edge case",
        )
        self.assertTrue(b2["allowed"])
        self.assertEqual(b2["roundCount"], 2)
        self.assertEqual(b2["remainingRounds"], 0)

        self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=se_id,
            role="reviewer",
            wave_number=1,
            thread_id="thread-r3",
            model="codex/gpt-6.1-terra",
            member_id="r3",
        )
        b3 = self.policy.prepare_message(
            run_id=self.run_id,
            from_member_id="r3",
            to_role="senior-engineer",
            kind="review-blocking",
            summary="Third blocking round rejected",
        )
        self.assertFalse(b3["allowed"])
        self.assertEqual(b3["escalateTo"], "senior-engineer")

    def test_reviewer_cannot_bypass_active_integrator_for_review_blocking(self) -> None:
        se_id = self._register_se_and_open_wave1()
        self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=se_id,
            role="integrator",
            wave_number=1,
            thread_id="thread-int1",
            model="codex/gpt-6.1-terra",
            member_id="int-1",
        )
        self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=se_id,
            role="reviewer",
            wave_number=1,
            thread_id="thread-r1",
            model="codex/gpt-6.1-terra",
            member_id="r1",
        )
        res = self.policy.prepare_message(
            run_id=self.run_id,
            from_member_id="r1",
            to_role="senior-engineer",
            kind="review-blocking",
            summary="Should go to integrator",
        )
        self.assertFalse(res["allowed"])
        self.assertIn("integrator", res["reason"].lower())

    def test_complete_run_rejected_before_any_wave_runs(self) -> None:
        self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=self.po_id,
            role="senior-engineer",
            thread_id="thread-se",
            model="codex/gpt-6.1-terra",
            member_id="se-1",
        )
        with self.assertRaises(TeamBoardError) as ctx:
            self.policy.wave_transition(
                run_id=self.run_id,
                actor_member_id="se-1",
                action="complete-run",
            )
        self.assertEqual(ctx.exception.code, "invalid_transition")

    def test_pre_registration_and_thread_id_binding(self) -> None:
        # PO pre-registers SE without threadId before delegate_task returns
        pre_se = self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=self.po_id,
            role="senior-engineer",
            thread_id=None,
            model="claudeAgent/claude-sonnet-5-5",
            member_id="se-1",
        )
        self.assertEqual(pre_se["threadId"], "")

        # Pre-registered SE can immediately mutate board and message PO
        opened = self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id="se-1",
            action="open-wave",
            wave_number=1,
            base_commit="1111111",
        )
        self.assertEqual(opened["waveStage"], "building")
        q = self.policy.prepare_message(
            run_id=self.run_id,
            from_member_id="se-1",
            to_role="product-owner",
            kind="product-question",
            summary="Need clarification",
        )
        self.assertTrue(q["allowed"])

        # PO cannot message SE until threadId is bound
        early_msg = self.policy.prepare_message(
            run_id=self.run_id,
            from_member_id=self.po_id,
            to_role="senior-engineer",
            kind="product-answer",
            summary="Answer before bind",
        )
        self.assertFalse(early_msg["allowed"])
        self.assertIn("threadid", early_msg["reason"].lower())

        # A second SE still conflicts while se-1 is pre-registered
        with self.assertRaises(TeamBoardError) as ctx_se2:
            self.policy.register_member(
                run_id=self.run_id,
                actor_member_id=self.po_id,
                role="senior-engineer",
                thread_id="thread-se-2",
                model="claudeAgent/claude-sonnet-5-5",
                member_id="se-2",
            )
        self.assertEqual(ctx_se2.exception.code, "conflict")

        # PO binds threadId onto se-1 without conflict
        bound_se = self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=self.po_id,
            role="senior-engineer",
            thread_id="thread-se-1",
            model="claudeAgent/claude-sonnet-5-5",
            member_id="se-1",
        )
        self.assertEqual(bound_se["threadId"], "thread-se-1")

        # Now PO -> SE messaging succeeds
        ans = self.policy.prepare_message(
            run_id=self.run_id,
            from_member_id=self.po_id,
            to_role="senior-engineer",
            kind="product-answer",
            summary="Answer after bind",
        )
        self.assertTrue(ans["allowed"])
        self.assertEqual(ans["targetThreadId"], "thread-se-1")

        # Re-binding an already-bound member raises conflict
        with self.assertRaises(TeamBoardError) as ctx_rebind:
            self.policy.register_member(
                run_id=self.run_id,
                actor_member_id=self.po_id,
                role="senior-engineer",
                thread_id="thread-se-other",
                model="claudeAgent/claude-sonnet-5-5",
                member_id="se-1",
            )
        self.assertEqual(ctx_rebind.exception.code, "conflict")

        # Pre-registering and binding 3 reviewers must NOT count binding as a second pass
        for idx in (1, 2, 3):
            pre_rev = self.policy.register_member(
                run_id=self.run_id,
                actor_member_id="se-1",
                role="reviewer",
                wave_number=1,
                thread_id="",
                model="codex/gpt-6.1-terra",
                member_id=f"rev-{idx}",
            )
            self.assertEqual(pre_rev["threadId"], "")
            bound_rev = self.policy.register_member(
                run_id=self.run_id,
                actor_member_id="se-1",
                role="reviewer",
                wave_number=1,
                thread_id=f"thread-rev-{idx}",
                model="codex/gpt-6.1-terra",
                member_id=f"rev-{idx}",
            )
            self.assertEqual(bound_rev["threadId"], f"thread-rev-{idx}")

        # 4th reviewer still hits the cap
        with self.assertRaises(TeamBoardError) as ctx_cap:
            self.policy.register_member(
                run_id=self.run_id,
                actor_member_id="se-1",
                role="reviewer",
                wave_number=1,
                thread_id=None,
                model="codex/gpt-6.1-terra",
                member_id="rev-4",
            )
        self.assertEqual(ctx_cap.exception.code, "round_cap_exceeded")

    def test_final_report_requires_non_empty_details(self) -> None:
        se_id = self._register_se_and_open_wave1()
        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se_id,
            action="start-review",
            wave_number=1,
            merged_commit="abc1234",
        )
        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se_id,
            action="reset-wave",
            wave_number=1,
            end_commit="abc1234",
        )
        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se_id,
            action="complete-run",
            summary="Done",
        )

        for bad_details in (None, "", "   \n  "):
            res = self.policy.prepare_message(
                run_id=self.run_id,
                from_member_id=se_id,
                to_role="product-owner",
                kind="final-report",
                summary="Done at abc1234",
                details=bad_details,
            )
            self.assertFalse(res["allowed"])
            self.assertIn("details", res["reason"].lower())

        ok = self.policy.prepare_message(
            run_id=self.run_id,
            from_member_id=se_id,
            to_role="product-owner",
            kind="final-report",
            summary="Done at abc1234",
            details="Full report body persisted on board.",
        )
        self.assertTrue(ok["allowed"])
        snap = self.store.get_roster_snapshot(self.run_id, include_recent_messages=5)
        final_msgs = [m for m in snap["recentMessages"] if m["kind"] == "final-report" and m["allowed"]]
        self.assertEqual(len(final_msgs), 1)
        self.assertEqual(final_msgs[0]["details"], "Full report body persisted on board.")

    def test_failed_reviewer_excluded_from_wave_cap_and_preserved_on_reset(self) -> None:
        se_id = self._register_se_and_open_wave1()
        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se_id,
            action="start-review",
            wave_number=1,
            merged_commit="aaa1111",
        )
        self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=se_id,
            role="reviewer",
            wave_number=1,
            thread_id="thread-rev-dead",
            model="cursor/grok-4.6",
            member_id="rev-w1-p1",
        )
        failed = self.policy.update_member(
            run_id=self.run_id,
            member_id="rev-w1-p1",
            status="failed",
            handoff_note="resource_exhausted before review started",
        )
        self.assertEqual(failed["status"], "failed")

        # Failed member cannot send messages or be updated again
        dead_msg = self.policy.prepare_message(
            run_id=self.run_id,
            from_member_id="rev-w1-p1",
            to_role="senior-engineer",
            kind="blocker",
            summary="Should be rejected",
        )
        self.assertFalse(dead_msg["allowed"])
        self.assertIn("failed", dead_msg["reason"].lower())

        with self.assertRaises(TeamBoardError) as ctx_dead_upd:
            self.policy.update_member(
                run_id=self.run_id,
                member_id="rev-w1-p1",
                status="done",
            )
        self.assertEqual(ctx_dead_upd.exception.code, "conflict")

        # All 3 real reviewer passes can still register (failed pass does not burn cap)
        for idx in (1, 2, 3):
            self.policy.register_member(
                run_id=self.run_id,
                actor_member_id=se_id,
                role="reviewer",
                wave_number=1,
                thread_id=f"thread-rev-real-{idx}",
                model="claudeAgent/claude-sonnet-5-5",
                member_id=f"rev-w1-real-{idx}",
            )

        # A 4th non-failed reviewer is still rejected
        with self.assertRaises(TeamBoardError) as ctx_cap:
            self.policy.register_member(
                run_id=self.run_id,
                actor_member_id=se_id,
                role="reviewer",
                wave_number=1,
                thread_id="thread-rev-real-4",
                model="claudeAgent/claude-sonnet-5-5",
                member_id="rev-w1-real-4",
            )
        self.assertEqual(ctx_cap.exception.code, "round_cap_exceeded")

        # reset-wave preserves status='failed' instead of overwriting to 'retired'
        reset = self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se_id,
            action="reset-wave",
            wave_number=1,
            end_commit="aaa1111",
        )
        self.assertNotIn("rev-w1-p1", reset["retiredMemberIds"])
        self.assertEqual(self.store.get_member(self.run_id, "rev-w1-p1")["status"], "failed")

    def test_complete_run_and_abort_run_close_active_members(self) -> None:
        se_id = self._register_se_and_open_wave1()
        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se_id,
            action="start-review",
            wave_number=1,
            merged_commit="aaa1111",
        )
        self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=se_id,
            role="reviewer",
            wave_number=1,
            thread_id="thread-rev-1",
            model="codex/gpt-6.1-terra",
            member_id="rev-1",
        )
        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se_id,
            action="reset-wave",
            wave_number=1,
            end_commit="aaa1111",
        )
        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se_id,
            action="start-verify",
        )
        self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=se_id,
            role="verifier",
            thread_id="thread-ver-1",
            model="claudeAgent/claude-sonnet-5-5",
            member_id="ver-1",
        )
        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se_id,
            action="complete-run",
            summary="All done",
        )

        self.assertEqual(self.store.get_member(self.run_id, self.po_id)["status"], "done")
        self.assertEqual(self.store.get_member(self.run_id, se_id)["status"], "done")
        self.assertEqual(self.store.get_member(self.run_id, "ver-1")["status"], "done")
        self.assertEqual(self.store.get_member(self.run_id, "rev-1")["status"], "retired")

        # SE can still send final-report to PO after both are marked done
        rep = self.policy.prepare_message(
            run_id=self.run_id,
            from_member_id=se_id,
            to_role="product-owner",
            kind="final-report",
            summary="Done",
            details="Full handback report.",
        )
        self.assertTrue(rep["allowed"])

        # Separate run for abort-run member closure
        run2 = self.store.init_run(
            project_root="/repo/app",
            feature_branch="feat/abort",
            goal="Abort test",
            constraints=[],
            non_goals=[],
            verification_plan="L0",
            po_thread_id="thread-po-2",
        )
        r2_id = run2["runId"]
        self.policy.register_member(
            run_id=r2_id,
            actor_member_id=run2["poMemberId"],
            role="senior-engineer",
            thread_id="thread-se-2",
            model="claudeAgent/claude-sonnet-5-5",
            member_id="se-1",
        )
        self.policy.wave_transition(
            run_id=r2_id,
            actor_member_id="se-1",
            action="open-wave",
            wave_number=1,
            base_commit="111",
        )
        self.policy.register_member(
            run_id=r2_id,
            actor_member_id="se-1",
            role="builder",
            wave_number=1,
            thread_id="thread-b1",
            model="codex/gpt-6-luna",
            member_id="b1",
        )
        self.policy.wave_transition(
            run_id=r2_id,
            actor_member_id=run2["poMemberId"],
            action="abort-run",
            summary="Cancelled",
        )
        self.assertEqual(self.store.get_member(r2_id, run2["poMemberId"])["status"], "retired")
        self.assertEqual(self.store.get_member(r2_id, "se-1")["status"], "retired")
        self.assertEqual(self.store.get_member(r2_id, "b1")["status"], "retired")


if __name__ == "__main__":
    unittest.main()
