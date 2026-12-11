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
        role_steps = [
            ("explorer", 1, None),
            ("builder", 1, None),
            ("integrator", 1, "start-integration"),
            ("reviewer", 1, "start-review"),
            ("verifier", None, "verify"),
        ]
        for role, wave_num, transition in role_steps:
            if transition == "start-integration":
                self.policy.wave_transition(
                    run_id=self.run_id,
                    actor_member_id=se_id,
                    action="start-integration",
                    wave_number=1,
                )
            elif transition == "start-review":
                self.policy.wave_transition(
                    run_id=self.run_id,
                    actor_member_id=se_id,
                    action="start-review",
                    wave_number=1,
                    merged_commit="2222222",
                )
            elif transition == "verify":
                self.policy.wave_transition(
                    run_id=self.run_id,
                    actor_member_id=se_id,
                    action="reset-wave",
                    wave_number=1,
                    end_commit="2222222",
                )
                self.policy.wave_transition(
                    run_id=self.run_id,
                    actor_member_id=se_id,
                    action="start-verify",
                )
            m = self.policy.register_member(
                run_id=self.run_id,
                actor_member_id=se_id,
                role=role,
                wave_number=wave_num,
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
        self.assertEqual(len(rejected), len(role_steps))

    def test_no_thread_send_to_reviewer_enforced(self) -> None:
        se_id = self._register_se_and_open_wave1()
        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se_id,
            action="start-integration",
            wave_number=1,
        )
        self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=se_id,
            role="integrator",
            wave_number=1,
            thread_id="thread-int",
            model="codex/gpt-6.1-terra",
            member_id="int-1",
        )
        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se_id,
            action="start-review",
            wave_number=1,
            merged_commit="2222222",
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
        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se_id,
            action="start-integration",
            wave_number=1,
        )
        self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=se_id,
            role="integrator",
            wave_number=1,
            thread_id="thread-int",
            model="codex/gpt-6.1-terra",
            member_id="int-1",
        )
        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se_id,
            action="start-review",
            wave_number=1,
            merged_commit="2222222",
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
            to_role="senior-engineer",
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
            to_role="senior-engineer",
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
            to_role="senior-engineer",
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

    def test_reviewer_routes_review_blocking_to_se_and_blocks_direct_integrator(self) -> None:
        se_id = self._register_se_and_open_wave1()
        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se_id,
            action="start-integration",
            wave_number=1,
        )
        self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=se_id,
            role="integrator",
            wave_number=1,
            thread_id="thread-int1",
            model="codex/gpt-6.1-terra",
            member_id="int-1",
        )
        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se_id,
            action="start-review",
            wave_number=1,
            merged_commit="2222222",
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
        # Direct reviewer -> integrator is rejected to avoid wakeup races
        direct = self.policy.prepare_message(
            run_id=self.run_id,
            from_member_id="r1",
            to_role="integrator",
            kind="review-blocking",
            summary="Should route via SE",
        )
        self.assertFalse(direct["allowed"])
        self.assertIn("senior-engineer", direct["reason"].lower())

        # Reviewer -> senior-engineer succeeds even when an active integrator exists
        via_se = self.policy.prepare_message(
            run_id=self.run_id,
            from_member_id="r1",
            to_role="senior-engineer",
            kind="review-blocking",
            summary="Blocker routed cleanly to SE",
        )
        self.assertTrue(via_se["allowed"])
        self.assertEqual(via_se["recommendedMode"], "queue")
        self.assertEqual(via_se["roundCount"], 1)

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

        # PO binds threadId onto se-1 without repeating role/model
        bound_se = self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=self.po_id,
            thread_id="thread-se-1",
            member_id="se-1",
        )
        self.assertEqual(bound_se["threadId"], "thread-se-1")
        self.assertEqual(bound_se["model"], "claudeAgent/claude-sonnet-5-5")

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
                thread_id="thread-se-other",
                member_id="se-1",
            )
        self.assertEqual(ctx_rebind.exception.code, "conflict")

        # Transition to start-review before registering reviewers
        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id="se-1",
            action="start-review",
            wave_number=1,
            merged_commit="2222222",
        )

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
                thread_id=f"thread-rev-{idx}",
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
        snap_compact = self.store.get_roster_snapshot(self.run_id, include_recent_messages=5)
        final_compact = [m for m in snap_compact["recentMessages"] if m["kind"] == "final-report" and m["allowed"]]
        self.assertEqual(len(final_compact), 1)
        self.assertNotIn("details", final_compact[0])
        self.assertTrue(final_compact[0]["hasDetails"])

        snap = self.store.get_roster_snapshot(
            self.run_id,
            include_recent_messages=5,
            include_message_details=True,
        )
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

    def test_cleanup_and_verifying_post_wave_builder_and_reviewer(self) -> None:
        se_id = self._register_se_and_open_wave1()
        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se_id,
            action="start-review",
            wave_number=1,
            merged_commit="111aaaa",
        )
        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se_id,
            action="reset-wave",
            wave_number=1,
            end_commit="111aaaa",
        )
        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se_id,
            action="start-cleanup",
        )

        # Rejects phantom waveNumber >= 1 during cleanup
        with self.assertRaises(TeamBoardError) as ctx_phantom:
            self.policy.register_member(
                run_id=self.run_id,
                actor_member_id=se_id,
                role="reviewer",
                wave_number=2,
                thread_id="t-bad",
                model="codex/gpt-6.1-terra",
                member_id="rev-phantom",
            )
        self.assertEqual(ctx_phantom.exception.code, "invalid_argument")

        # Cleanup builder & reviewer omit waveNumber or pass 0 -> stored as waveNumber=0
        b_clean = self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=se_id,
            role="builder",
            thread_id="t-bclean",
            model="opencode/opencode-go/deepseek-v4.1-flash",
            member_id="builder-cleanup",
        )
        self.assertEqual(b_clean["waveNumber"], 0)

        r_clean = self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=se_id,
            role="reviewer",
            wave_number=0,
            thread_id="t-rclean",
            model="codex/gpt-6.1-terra",
            member_id="reviewer-cleanup",
        )
        self.assertEqual(r_clean["waveNumber"], 0)

        # Post-wave reviewer can send review-blocking to SE without creating a phantom wave 0 row
        blk = self.policy.prepare_message(
            run_id=self.run_id,
            from_member_id="reviewer-cleanup",
            to_role="senior-engineer",
            kind="review-blocking",
            summary="Cleanup fix missed null guard",
        )
        self.assertTrue(blk["allowed"])
        self.assertEqual(blk["roundCount"], 1)
        self.assertIsNone(self.store.get_wave(self.run_id, 0))

        # Post-wave reviewer can log backlog issue with waveNumber=0
        iss = self.policy.manage_backlog(
            run_id=self.run_id,
            action="log",
            wave_number=0,
            reported_by="reviewer-cleanup",
            severity="polish",
            files=["src/a.py"],
            summary="Minor copy tweak",
        )
        self.assertEqual(iss["issue"]["waveNumber"], 0)
        self.policy.manage_backlog(
            run_id=self.run_id,
            action="update",
            actor_member_id=se_id,
            issue_id=iss["issue"]["issueId"],
            status="fixed",
            resolution_note="Tweaked copy",
        )

        # Verifying stage also supports post-verify fix builder and delta reviewer
        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se_id,
            action="start-verify",
        )
        b_ver = self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=se_id,
            role="builder",
            thread_id="t-bver",
            model="codex/gpt-6-luna",
            member_id="builder-post-verify",
        )
        self.assertEqual(b_ver["waveNumber"], 0)
        r_ver = self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=se_id,
            role="reviewer",
            thread_id="t-rver",
            model="codex/gpt-6.1-terra",
            member_id="reviewer-post-verify",
        )
        self.assertEqual(r_ver["waveNumber"], 0)

    def test_complete_run_rejects_open_backlog_and_warns_on_unverified_commit_delta(self) -> None:
        se_id = self._register_se_and_open_wave1()
        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se_id,
            action="start-review",
            wave_number=1,
            merged_commit="aaaa111",
        )
        self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=se_id,
            role="reviewer",
            wave_number=1,
            thread_id="t-rev1",
            model="codex/gpt-6.1-terra",
            member_id="rev-1",
        )
        logged = self.policy.manage_backlog(
            run_id=self.run_id,
            action="log",
            wave_number=1,
            reported_by="rev-1",
            severity="minor",
            files=["src/x.py"],
            summary="Untriaged issue",
        )
        issue_id = logged["issue"]["issueId"]
        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se_id,
            action="reset-wave",
            wave_number=1,
            end_commit="aaaa111",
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
            thread_id="t-ver1",
            model="claudeAgent/claude-sonnet-5-5",
            member_id="ver-1",
        )
        self.policy.update_member(
            run_id=self.run_id,
            member_id="ver-1",
            status="done",
            head_sha="aaaa111",
            handoff_note="L1 PASS on aaaa111",
        )

        # Open backlog blocks complete-run
        with self.assertRaises(TeamBoardError) as ctx_open:
            self.policy.wave_transition(
                run_id=self.run_id,
                actor_member_id=se_id,
                action="complete-run",
                final_commit="bbbb222",
            )
        self.assertEqual(ctx_open.exception.code, "open_backlog")

        # accepted-risk/wontfix require non-empty resolutionNote
        with self.assertRaises(TeamBoardError) as ctx_note:
            self.policy.manage_backlog(
                run_id=self.run_id,
                action="update",
                actor_member_id=se_id,
                issue_id=issue_id,
                status="accepted-risk",
                resolution_note="   ",
            )
        self.assertEqual(ctx_note.exception.code, "invalid_argument")

        # Resolve backlog item, then complete-run with a newer final_commit -> warns unverifiedCommitDelta
        self.policy.manage_backlog(
            run_id=self.run_id,
            action="update",
            actor_member_id=se_id,
            issue_id=issue_id,
            status="accepted-risk",
            resolution_note="Low-risk cosmetic issue deferred",
        )
        done = self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se_id,
            action="complete-run",
            final_commit="bbbb222",
            summary="Done with doc fix",
        )
        self.assertEqual(done["waveStage"], "completed")
        self.assertEqual(done["finalCommit"], "bbbb222")
        self.assertIn("unverifiedCommitDelta", done)
        self.assertEqual(done["unverifiedCommitDelta"]["latestVerifierHeadSha"], "aaaa111")

        # Matching prefix commit produces no unverifiedCommitDelta
        run2 = self.store.init_run(
            project_root="/repo/app",
            feature_branch="feat/match",
            goal="Verify matching SHA",
            constraints=[],
            non_goals=[],
            verification_plan="L0",
            po_thread_id="t-po-2",
        )
        r2_id = run2["runId"]
        self.policy.register_member(
            run_id=r2_id,
            actor_member_id=run2["poMemberId"],
            role="senior-engineer",
            thread_id="t-se-2",
            model="codex/gpt-6.1-terra",
            member_id="se-1",
        )
        self.policy.wave_transition(run_id=r2_id, actor_member_id="se-1", action="open-wave", wave_number=1)
        self.policy.wave_transition(run_id=r2_id, actor_member_id="se-1", action="start-review", wave_number=1)
        self.policy.wave_transition(run_id=r2_id, actor_member_id="se-1", action="reset-wave", wave_number=1)
        self.policy.wave_transition(run_id=r2_id, actor_member_id="se-1", action="start-verify")
        self.policy.register_member(
            run_id=r2_id,
            actor_member_id="se-1",
            role="verifier",
            thread_id="t-v2",
            model="codex/gpt-6-luna",
            member_id="ver-1",
        )
        self.policy.update_member(run_id=r2_id, member_id="ver-1", status="done", head_sha="deadbee")
        done2 = self.policy.wave_transition(
            run_id=r2_id,
            actor_member_id="se-1",
            action="complete-run",
            final_commit="deadbeef1234",
        )
        self.assertNotIn("unverifiedCommitDelta", done2)

    def test_register_member_stage_compatibility_and_actor_guards(self) -> None:
        self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=self.po_id,
            role="senior-engineer",
            thread_id="t-se",
            model="codex/gpt-6.1-terra",
            member_id="se-1",
        )
        # In planning: builder, integrator, reviewer, verifier are blocked; explorer is allowed
        for bad_role in ("builder", "integrator", "reviewer", "verifier"):
            with self.assertRaises(TeamBoardError) as ctx:
                self.policy.register_member(
                    run_id=self.run_id,
                    actor_member_id="se-1",
                    role=bad_role,
                    wave_number=1 if bad_role != "verifier" else None,
                    thread_id=f"t-{bad_role}",
                    model="codex/gpt-6-luna",
                )
            self.assertEqual(ctx.exception.code, "invalid_transition", msg=f"{bad_role} should fail in planning")

        exp = self.policy.register_member(
            run_id=self.run_id,
            actor_member_id="se-1",
            role="explorer",
            thread_id="t-exp",
            model="codex/gpt-6-luna",
            member_id="exp-1",
        )
        self.assertEqual(exp["role"], "explorer")

        self.policy.wave_transition(run_id=self.run_id, actor_member_id="se-1", action="open-wave", wave_number=1)
        # Mismatched waveNumber in building is rejected
        with self.assertRaises(TeamBoardError) as ctx_w:
            self.policy.register_member(
                run_id=self.run_id,
                actor_member_id="se-1",
                role="builder",
                wave_number=2,
                thread_id="t-b2",
                model="codex/gpt-6-luna",
            )
        self.assertEqual(ctx_w.exception.code, "invalid_transition")

        self.policy.register_member(
            run_id=self.run_id,
            actor_member_id="se-1",
            role="builder",
            wave_number=1,
            thread_id="t-b1",
            model="codex/gpt-6-luna",
            member_id="b1",
        )
        # Builder cannot update SE or triage backlog
        with self.assertRaises(TeamBoardError) as ctx_upd:
            self.policy.update_member(
                run_id=self.run_id,
                actor_member_id="b1",
                member_id="se-1",
                status="failed",
            )
        self.assertEqual(ctx_upd.exception.code, "forbidden")

        iss = self.policy.manage_backlog(
            run_id=self.run_id,
            action="log",
            wave_number=1,
            reported_by="b1",
            severity="minor",
            summary="Small note",
        )
        with self.assertRaises(TeamBoardError) as ctx_bl:
            self.policy.manage_backlog(
                run_id=self.run_id,
                action="update",
                actor_member_id="b1",
                issue_id=iss["issue"]["issueId"],
                status="wontfix",
                resolution_note="Builder trying to close",
            )
        self.assertEqual(ctx_bl.exception.code, "forbidden")

        # SE marks b1 failed -> failed member blocked from record_decision and backlog log
        self.policy.update_member(
            run_id=self.run_id,
            actor_member_id="se-1",
            member_id="b1",
            status="failed",
            handoff_note="quota error",
        )
        with self.assertRaises(TeamBoardError) as ctx_dec:
            self.policy.record_decision(
                run_id=self.run_id,
                author_member_id="b1",
                topic="Dead",
                decision="Should fail",
            )
        self.assertEqual(ctx_dec.exception.code, "forbidden")

        with self.assertRaises(TeamBoardError) as ctx_log:
            self.policy.manage_backlog(
                run_id=self.run_id,
                action="log",
                wave_number=1,
                reported_by="b1",
                severity="minor",
                summary="From dead builder",
            )
        self.assertEqual(ctx_log.exception.code, "forbidden")

    def test_se_crash_recovery_replacement_flow(self) -> None:
        se1 = self._register_se_and_open_wave1()
        # Simulate se-1 dying mid-wave: PO marks se-1 failed
        failed_se1 = self.policy.update_member(
            run_id=self.run_id,
            actor_member_id=self.po_id,
            member_id=se1,
            status="failed",
            handoff_note="SE thread exhausted context mid-Wave 1",
        )
        self.assertEqual(failed_se1["status"], "failed")

        # Failed se-1 can no longer transition waves
        with self.assertRaises(TeamBoardError) as ctx_dead_se:
            self.policy.wave_transition(
                run_id=self.run_id,
                actor_member_id=se1,
                action="start-review",
                wave_number=1,
            )
        self.assertEqual(ctx_dead_se.exception.code, "forbidden")

        # PO pre-registers replacement se-2 during active building stage and binds threadId omitting role/model
        self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=self.po_id,
            role="senior-engineer",
            model="claudeAgent/claude-sonnet-5-5",
            member_id="se-2",
        )
        se2 = self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=self.po_id,
            member_id="se-2",
            thread_id="thread-se-2",
        )
        self.assertEqual(se2["threadId"], "thread-se-2")

        # se-2 resumes Wave 1 cleanly to completion
        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id="se-2",
            action="start-review",
            wave_number=1,
            merged_commit="abc1234",
        )
        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id="se-2",
            action="reset-wave",
            wave_number=1,
            end_commit="abc1234",
        )
        done = self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id="se-2",
            action="complete-run",
            summary="Resumed and completed by se-2",
        )
        self.assertEqual(done["waveStage"], "completed")

    def test_observer_survives_next_wave_reset_and_caps_tactical_tip(self) -> None:
        se = self._register_se_and_open_wave1()
        self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=se,
            role="builder",
            wave_number=1,
            thread_id="thread-b1",
            model="codex/gpt-6-luna",
            member_id="b1",
        )
        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se,
            action="start-review",
            wave_number=1,
            merged_commit="aaa1111",
        )
        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se,
            action="reset-wave",
            wave_number=1,
            end_commit="aaa1111",
        )

        # Observer cannot target the active/upcoming wave (currentWave=2)
        with self.assertRaises(TeamBoardError) as ctx_bad_wave:
            self.policy.register_member(
                run_id=self.run_id,
                actor_member_id=se,
                role="observer",
                wave_number=2,
                thread_id="thread-obs-bad",
                model="codex/gpt-6-luna",
            )
        self.assertEqual(ctx_bad_wave.exception.code, "invalid_transition")

        # Register observer for just-reset Wave 1 during planning stage
        obs = self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=se,
            role="observer",
            wave_number=1,
            thread_id="thread-obs1",
            model="codex/gpt-6-luna",
            member_id="observer-w1-1",
        )
        self.assertEqual(obs["role"], "observer")
        self.assertEqual(obs["waveNumber"], 1)

        # Observer cannot send non-tactical-tip kinds (e.g., blocker or handoff) to SE
        blocked_kind = self.policy.prepare_message(
            run_id=self.run_id,
            from_member_id="observer-w1-1",
            to_role="senior-engineer",
            kind="blocker",
            summary="Observer must stay non-blocking",
        )
        self.assertFalse(blocked_kind["allowed"])

        # Open and reset Wave 2 — observer-w1-1 must NOT be retired
        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se,
            action="open-wave",
            wave_number=2,
            base_commit="aaa1111",
        )
        self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=se,
            role="builder",
            wave_number=2,
            thread_id="thread-b2",
            model="codex/gpt-6-luna",
            member_id="b2",
        )

        # Non-observer builder cannot send tactical-tip
        bad_builder_tip = self.policy.prepare_message(
            run_id=self.run_id,
            from_member_id="b2",
            to_role="senior-engineer",
            kind="tactical-tip",
            summary="Should fail",
        )
        self.assertFalse(bad_builder_tip["allowed"])

        # PO firewall still blocks observer -> product-owner
        blocked_po = self.policy.prepare_message(
            run_id=self.run_id,
            from_member_id="observer-w1-1",
            to_role="product-owner",
            kind="tactical-tip",
            summary="Bypass PO firewall",
        )
        self.assertFalse(blocked_po["allowed"])
        self.assertIn("PO firewall", blocked_po["reason"])

        # Observer may send at most 1 tactical-tip to senior-engineer
        tip1 = self.policy.prepare_message(
            run_id=self.run_id,
            from_member_id="observer-w1-1",
            to_role="senior-engineer",
            kind="tactical-tip",
            summary="Set NODE_ENV=test before running vitest",
        )
        self.assertTrue(tip1["allowed"])
        self.assertEqual(tip1["recommendedMode"], "queue")

        tip2 = self.policy.prepare_message(
            run_id=self.run_id,
            from_member_id="observer-w1-1",
            to_role="senior-engineer",
            kind="tactical-tip",
            summary="Second tip should be rejected",
        )
        self.assertFalse(tip2["allowed"])
        self.assertIn("cap", tip2["reason"].lower())

        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se,
            action="start-review",
            wave_number=2,
            merged_commit="bbb2222",
        )
        reset2 = self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se,
            action="reset-wave",
            wave_number=2,
            end_commit="bbb2222",
        )
        self.assertNotIn("observer-w1-1", reset2["retiredMemberIds"])
        self.assertEqual(self.store.get_member(self.run_id, "observer-w1-1")["status"], "active")

    def test_observer_can_log_and_finish_after_complete_run(self) -> None:
        se = self._register_se_and_open_wave1()
        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se,
            action="start-review",
            wave_number=1,
            merged_commit="aaa1111",
        )
        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se,
            action="reset-wave",
            wave_number=1,
            end_commit="aaa1111",
        )
        self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=se,
            role="observer",
            wave_number=1,
            thread_id="thread-obs1",
            model="codex/gpt-6-luna",
            member_id="observer-w1-1",
        )
        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se,
            action="complete-run",
            summary="Completed before observer finished",
        )

        # Even though close_run_members marked observer-w1-1 'done', late logging & done update must succeed
        logged = self.policy.manage_retro(
            action="log",
            run_id=self.run_id,
            actor_member_id="observer-w1-1",
            wave_number=1,
            subject_role="builder",
            subject_model="codex/gpt-6-luna",
            lens="command-thrash",
            scope="repo",
            severity="medium",
            rule_coverage="no-rule",
            summary="Late observer finding logged cleanly",
            evidence=["b1"],
        )
        self.assertEqual(logged["action"], "log")
        self.assertEqual(logged["event"]["lens"], "command-thrash")

        done_obs = self.policy.update_member(
            run_id=self.run_id,
            member_id="observer-w1-1",
            status="done",
            handoff_note="Logged 1 friction event",
        )
        self.assertEqual(done_obs["handoffNote"], "Logged 1 friction event")

        # Post-complete terminal guards still hold:
        # 1) Late observer cannot set a non-terminal status like 'active'
        with self.assertRaises(TeamBoardError) as ctx_obs_active:
            self.policy.update_member(
                run_id=self.run_id,
                member_id="observer-w1-1",
                status="active",
            )
        self.assertEqual(ctx_obs_active.exception.code, "run_closed")

        # 2) SE cannot update itself after complete-run
        with self.assertRaises(TeamBoardError) as ctx_se_upd:
            self.policy.update_member(
                run_id=self.run_id,
                member_id=se,
                status="done",
            )
        self.assertEqual(ctx_se_upd.exception.code, "run_closed")

        # Aborted runs must reject retro logging
        aborted = self.store.init_run(
            project_root="/repo/app",
            feature_branch="feat/abort",
            goal="Abort test",
            constraints=[],
            non_goals=[],
            verification_plan="L0",
            po_thread_id="t-po-abort",
        )
        self.policy.wave_transition(
            run_id=aborted["runId"],
            actor_member_id="po-1",
            action="abort-run",
            summary="Aborted",
        )
        with self.assertRaises(TeamBoardError) as ctx_aborted:
            self.policy.manage_retro(
                action="log",
                run_id=aborted["runId"],
                actor_member_id="po-1",
                subject_role="orchestrator",
                lens="cost-hotspot",
                scope="workflow",
                severity="low",
                rule_coverage="no-rule",
                summary="Should reject on aborted run",
            )
        self.assertEqual(ctx_aborted.exception.code, "run_closed")

    def test_synthesizer_lifecycle_and_guards(self) -> None:
        se = self._register_se_and_open_wave1()

        # Cannot register synthesizer before complete-run
        with self.assertRaises(TeamBoardError) as ctx_early:
            self.policy.register_member(
                run_id=self.run_id,
                actor_member_id=self.po_id,
                role="synthesizer",
                model="codex/gpt-6.1-terra",
                member_id="synthesizer-1",
            )
        self.assertEqual(ctx_early.exception.code, "invalid_transition")

        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se,
            action="start-review",
            wave_number=1,
            merged_commit="aaa1111",
        )
        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se,
            action="reset-wave",
            wave_number=1,
            end_commit="aaa1111",
        )
        self.policy.wave_transition(
            run_id=self.run_id,
            actor_member_id=se,
            action="complete-run",
            summary="Done",
        )

        # Non-PO cannot register synthesizer
        with self.assertRaises(TeamBoardError) as ctx_non_po:
            self.policy.register_member(
                run_id=self.run_id,
                actor_member_id=se,
                role="synthesizer",
                model="codex/gpt-6.1-terra",
                member_id="synthesizer-1",
            )
        self.assertEqual(ctx_non_po.exception.code, "forbidden")

        # PO pre-registers and binds synthesizer-1 during completed stage
        pre = self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=self.po_id,
            role="synthesizer",
            model="codex/gpt-6.1-terra",
            member_id="synthesizer-1",
        )
        self.assertEqual(pre["role"], "synthesizer")
        # SE cannot bind or update synthesizer
        with self.assertRaises(TeamBoardError) as ctx_se_bind:
            self.policy.register_member(
                run_id=self.run_id,
                actor_member_id=se,
                member_id="synthesizer-1",
                thread_id="thread-syn-se",
            )
        self.assertEqual(ctx_se_bind.exception.code, "forbidden")

        bound = self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=self.po_id,
            member_id="synthesizer-1",
            thread_id="thread-syn-1",
        )
        self.assertEqual(bound["threadId"], "thread-syn-1")

        with self.assertRaises(TeamBoardError) as ctx_se_upd_syn:
            self.policy.update_member(
                run_id=self.run_id,
                actor_member_id=se,
                member_id="synthesizer-1",
                status="failed",
            )
        self.assertEqual(ctx_se_upd_syn.exception.code, "forbidden")

        # Duplicate active synthesizer is rejected
        with self.assertRaises(TeamBoardError) as ctx_dup:
            self.policy.register_member(
                run_id=self.run_id,
                actor_member_id=self.po_id,
                role="synthesizer",
                model="codex/gpt-6.1-terra",
                member_id="synthesizer-2",
            )
        self.assertEqual(ctx_dup.exception.code, "conflict")

        # Synthesizer cannot message SE or wave roles
        blocked_msg = self.policy.prepare_message(
            run_id=self.run_id,
            from_member_id="synthesizer-1",
            to_role="senior-engineer",
            kind="handoff",
            summary="Should be rejected",
        )
        self.assertFalse(blocked_msg["allowed"])

        # Synthesizer can log/list/history/update retro and mark itself done
        logged = self.policy.manage_retro(
            action="log",
            run_id=self.run_id,
            actor_member_id="synthesizer-1",
            subject_role="reviewer",
            lens="worked-well",
            scope="workflow",
            severity="low",
            rule_coverage="rule-fired-correctly",
            summary="Fresh reviewer caught edge case on Pass 1",
        )
        listed = self.policy.manage_retro(action="list", run_id=self.run_id)
        self.assertEqual(len(listed["events"]), 1)

        hist = self.policy.manage_retro(action="history", run_id=self.run_id)
        self.assertEqual(len(hist["currentRunEvents"]), 1)

        upd = self.policy.manage_retro(
            action="update",
            actor_member_id="synthesizer-1",
            run_id=self.run_id,
            event_id=logged["event"]["eventId"],
            status="watching",
        )
        self.assertEqual(upd["event"]["status"], "watching")

        # If synthesizer-1 fails, PO can mark failed and register replacement synthesizer-2
        self.policy.update_member(
            run_id=self.run_id,
            actor_member_id=self.po_id,
            member_id="synthesizer-1",
            status="failed",
            handoff_note="Quota error",
        )
        syn2 = self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=self.po_id,
            role="synthesizer",
            model="claudeAgent/claude-sonnet-5-5",
            thread_id="thread-syn-2",
            member_id="synthesizer-2",
        )
        self.assertEqual(syn2["memberId"], "synthesizer-2")
        done_syn2 = self.policy.update_member(
            run_id=self.run_id,
            member_id="synthesizer-2",
            status="done",
            handoff_note="Process Improvement Brief complete",
        )
        self.assertEqual(done_syn2["status"], "done")

        # Duplicate synthesizer is STILL rejected once existing synthesizer is 'done'
        with self.assertRaises(TeamBoardError) as ctx_dup_done:
            self.policy.register_member(
                run_id=self.run_id,
                actor_member_id=self.po_id,
                role="synthesizer",
                model="codex/gpt-6.1-terra",
                member_id="synthesizer-3",
            )
        self.assertEqual(ctx_dup_done.exception.code, "conflict")

        # Aborted run rejects synthesizer registration
        aborted = self.store.init_run(
            project_root="/repo/app",
            feature_branch="feat/aborted-syn",
            goal="Aborted",
            constraints=[],
            non_goals=[],
            verification_plan="L0",
            po_thread_id="t-po-ab",
        )
        self.policy.wave_transition(
            run_id=aborted["runId"],
            actor_member_id="po-1",
            action="abort-run",
            summary="Aborted",
        )
        with self.assertRaises(TeamBoardError) as ctx_ab:
            self.policy.register_member(
                run_id=aborted["runId"],
                actor_member_id="po-1",
                role="synthesizer",
                model="codex/gpt-6.1-terra",
            )
        self.assertEqual(ctx_ab.exception.code, "run_closed")

    def test_manage_retro_validation_and_standalone_history(self) -> None:
        se = self._register_se_and_open_wave1()
        self.policy.register_member(
            run_id=self.run_id,
            actor_member_id=se,
            role="builder",
            wave_number=1,
            thread_id="t-b1",
            model="codex/gpt-6-luna",
            member_id="b1",
        )

        # Invalid scope, subjectRole, severity, ruleCoverage rejected
        for bad_kwargs in (
            {"scope": "invalid-scope"},
            {"subject_role": "invalid-role"},
            {"severity": "critical"},
            {"rule_coverage": "unknown-coverage"},
        ):
            params = {
                "action": "log",
                "run_id": self.run_id,
                "actor_member_id": se,
                "subject_role": "builder",
                "lens": "command-thrash",
                "scope": "workflow",
                "severity": "medium",
                "rule_coverage": "no-rule",
                "summary": "Validation test",
            }
            params.update(bad_kwargs)
            with self.assertRaises(TeamBoardError) as ctx_bad:
                self.policy.manage_retro(**params)
            self.assertEqual(ctx_bad.exception.code, "invalid_argument")

        # 'explorer' is accepted as subjectRole and lens is normalized to lowercase
        ev = self.policy.manage_retro(
            action="log",
            run_id=self.run_id,
            actor_member_id=se,
            subject_role="explorer",
            lens="Brief-Gap",
            scope="workflow",
            severity="medium",
            rule_coverage="no-rule",
            summary="Missing test command in brief",
        )["event"]
        self.assertEqual(ev["subjectRole"], "explorer")
        self.assertEqual(ev["lens"], "brief-gap")

        # Invalid status on update rejected
        with self.assertRaises(TeamBoardError) as ctx_status:
            self.policy.manage_retro(action="update", event_id=ev["eventId"], status="bogus")
        self.assertEqual(ctx_status.exception.code, "invalid_argument")

        # Unauthorized role (builder) cannot update retro events
        with self.assertRaises(TeamBoardError) as ctx_unauth:
            self.policy.manage_retro(
                action="update",
                run_id=self.run_id,
                actor_member_id="b1",
                event_id=ev["eventId"],
                status="watching",
            )
        self.assertEqual(ctx_unauth.exception.code, "forbidden")

        # Cross-run update mismatch (passing run B's runId for run A's event) rejected
        run_b = self.store.init_run(
            project_root="/repo/other",
            feature_branch="feat/b",
            goal="Run B",
            constraints=[],
            non_goals=[],
            verification_plan="L0",
            po_thread_id="t-po-b",
        )
        with self.assertRaises(TeamBoardError) as ctx_xrun:
            self.policy.manage_retro(
                action="update",
                run_id=run_b["runId"],
                actor_member_id="po-1",
                event_id=ev["eventId"],
                status="watching",
            )
        self.assertEqual(ctx_xrun.exception.code, "forbidden")

        # addressed/dismissed require non-empty resolutionNote
        with self.assertRaises(TeamBoardError) as ctx_note:
            self.policy.manage_retro(
                action="update",
                event_id=ev["eventId"],
                status="addressed",
            )
        self.assertEqual(ctx_note.exception.code, "invalid_argument")

        # Standalone /retro history & update work without actorMemberId or runId
        hist = self.policy.manage_retro(action="history", project_root="/repo/app")
        self.assertEqual(len(hist["recentEvents"]), 1)

        updated = self.policy.manage_retro(
            action="update",
            event_id=ev["eventId"],
            status="addressed",
            resolution_note="Added L0 command to roles.md",
        )
        self.assertEqual(updated["event"]["status"], "addressed")


if __name__ == "__main__":
    unittest.main()
