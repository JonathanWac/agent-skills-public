from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

MCP_SERVER_DIR = Path(__file__).resolve().parent.parent
SERVER_SCRIPT = MCP_SERVER_DIR / "server.py"

EXPECTED_TOOLS = {
    "team_init_run",
    "team_register_member",
    "team_roster",
    "team_update_member",
    "team_record_decision",
    "team_prepare_message",
    "team_backlog",
    "team_wave_transition",
    "team_retro",
}


class StdioMcpClient:
    def __init__(self, db_path: Path, cwd: Path | None = None) -> None:
        env = os.environ.copy()
        env["T3_TEAM_DB_PATH"] = str(db_path)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        self.proc = subprocess.Popen(
            [sys.executable, "-B", str(SERVER_SCRIPT)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            cwd=str(cwd) if cwd is not None else None,
            env=env,
        )
        self._next_id = 1

    def send_raw(self, raw_line: str) -> None:
        assert self.proc.stdin is not None
        self.proc.stdin.write(raw_line + "\n")
        self.proc.stdin.flush()

    def read_response(self) -> dict[str, Any]:
        assert self.proc.stdout is not None
        line = self.proc.stdout.readline()
        if not line:
            stderr = self.proc.stderr.read() if self.proc.stderr else ""
            raise RuntimeError(f"MCP server closed stdout unexpectedly. stderr={stderr!r}")
        return json.loads(line)

    def request(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        req_id = self._next_id
        self._next_id += 1
        msg: dict[str, Any] = {"jsonrpc": "2.0", "id": req_id, "method": method}
        if params is not None:
            msg["params"] = params
        self.send_raw(json.dumps(msg))
        return self.read_response()

    def call_tool(self, name: str, arguments: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
        resp = self.request("tools/call", {"name": name, "arguments": arguments})
        if "error" in resp:
            return resp, {}
        result = resp["result"]
        text = result["content"][0]["text"]
        return resp, json.loads(text)

    def close(self) -> None:
        if self.proc.stdin and not self.proc.stdin.closed:
            self.proc.stdin.close()
        try:
            self.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait(timeout=5)
        if self.proc.stdout and not self.proc.stdout.closed:
            self.proc.stdout.close()
        if self.proc.stderr and not self.proc.stderr.closed:
            self.proc.stderr.close()


class TestMcpStdioServer(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_dir = Path(self._tmp.name)
        self.db_path = self.tmp_dir / "stdio.db"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_initialize_and_tools_list(self) -> None:
        self.assertTrue(SERVER_SCRIPT.exists(), f"Missing {SERVER_SCRIPT}")
        # Launch from an arbitrary unrelated working directory to prove sys.path guard works
        client = StdioMcpClient(self.db_path, cwd=self.tmp_dir)
        try:
            init_resp = client.request(
                "initialize",
                {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "test"}},
            )
            self.assertEqual(init_resp["result"]["serverInfo"]["name"], "t3-team-board")
            self.assertEqual(init_resp["result"]["protocolVersion"], "2024-11-05")

            # Notification produces no response
            client.send_raw(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}))

            list_resp = client.request("tools/list")
            tools = list_resp["result"]["tools"]
            tool_names = {t["name"] for t in tools}
            self.assertEqual(tool_names, EXPECTED_TOOLS)
            for tool in tools:
                self.assertIn("description", tool)
                self.assertTrue(len(tool["description"]) > 10)
                self.assertEqual(tool["inputSchema"]["type"], "object")
        finally:
            client.close()

    def test_full_wave_lifecycle_over_stdio(self) -> None:
        self.assertTrue(SERVER_SCRIPT.exists(), f"Missing {SERVER_SCRIPT}")
        client = StdioMcpClient(self.db_path, cwd=self.tmp_dir)
        try:
            client.request("initialize", {"protocolVersion": "2024-11-05"})

            _, run = client.call_tool(
                "team_init_run",
                {
                    "projectRoot": "/repo/app",
                    "featureBranch": "feat/invites",
                    "goal": "Build invites",
                    "constraints": ["No breaking API changes"],
                    "nonGoals": ["Email delivery"],
                    "verificationPlan": "Run L0 + L1",
                    "poThreadId": "thread-po",
                },
            )
            run_id = run["runId"]
            po_id = run["poMemberId"]

            _, se = client.call_tool(
                "team_register_member",
                {
                    "runId": run_id,
                    "actorMemberId": po_id,
                    "memberId": "se-1",
                    "role": "senior-engineer",
                    "threadId": "thread-se",
                    "model": "antigravity/gemini-4-neon",
                },
            )
            self.assertEqual(se["memberId"], "se-1")

            _, opened = client.call_tool(
                "team_wave_transition",
                {
                    "runId": run_id,
                    "actorMemberId": "se-1",
                    "action": "open-wave",
                    "waveNumber": 1,
                    "title": "Wave 1",
                    "baseCommit": "aaa1111",
                },
            )
            self.assertEqual(opened["waveStage"], "building")

            _, dec = client.call_tool(
                "team_record_decision",
                {
                    "runId": run_id,
                    "authorMemberId": "se-1",
                    "waveNumber": 1,
                    "topic": "API",
                    "decision": "POST /api/invites -> 201 {inviteId, code}",
                    "affectsPaths": ["src/api/", "src/ui/"],
                },
            )
            self.assertIn("decisionId", dec)

            client.call_tool(
                "team_register_member",
                {
                    "runId": run_id,
                    "actorMemberId": "se-1",
                    "memberId": "b-ui",
                    "role": "builder",
                    "waveNumber": 1,
                    "threadId": "thread-b-ui",
                    "model": "claudeAgent/claude-haiku-5-5",
                    "ownedPaths": ["src/ui/"],
                },
            )
            client.call_tool(
                "team_register_member",
                {
                    "runId": run_id,
                    "actorMemberId": "se-1",
                    "memberId": "b-api",
                    "role": "builder",
                    "waveNumber": 1,
                    "threadId": "thread-b-api",
                    "model": "codex/gpt-6-luna",
                    "ownedPaths": ["src/api/"],
                },
            )
            # Allowed contract-update steer to working sibling while in building stage
            _, msg_ok = client.call_tool(
                "team_prepare_message",
                {
                    "runId": run_id,
                    "fromMemberId": "b-api",
                    "toMemberId": "b-ui",
                    "kind": "contract-update",
                    "summary": "Added campaignSlug",
                    "details": "Response now includes campaignSlug: string",
                },
            )
            self.assertTrue(msg_ok["allowed"])
            self.assertEqual(msg_ok["recommendedMode"], "steer")

            # Blocked worker -> PO firewall
            _, msg_blocked = client.call_tool(
                "team_prepare_message",
                {
                    "runId": run_id,
                    "fromMemberId": "b-ui",
                    "toRole": "product-owner",
                    "kind": "product-question",
                    "summary": "Can I change colors?",
                },
            )
            self.assertFalse(msg_blocked["allowed"])
            self.assertEqual(msg_blocked["escalateTo"], "senior-engineer")

            # Wave integration -> register integrator -> start-review -> register reviewer
            client.call_tool(
                "team_wave_transition",
                {"runId": run_id, "actorMemberId": "se-1", "action": "start-integration", "waveNumber": 1},
            )
            client.call_tool(
                "team_register_member",
                {
                    "runId": run_id,
                    "actorMemberId": "se-1",
                    "memberId": "int-1",
                    "role": "integrator",
                    "waveNumber": 1,
                    "threadId": "thread-int-1",
                    "model": "codex/gpt-6.1-terra",
                },
            )
            client.call_tool(
                "team_wave_transition",
                {
                    "runId": run_id,
                    "actorMemberId": "se-1",
                    "action": "start-review",
                    "waveNumber": 1,
                    "mergedCommit": "bbb2222",
                },
            )
            client.call_tool(
                "team_register_member",
                {
                    "runId": run_id,
                    "actorMemberId": "se-1",
                    "memberId": "rev-1",
                    "role": "reviewer",
                    "waveNumber": 1,
                    "threadId": "thread-rev-1",
                    "model": "codex/gpt-6.1-terra",
                },
            )

            # Backlog log, list, update (with actorMemberId)
            _, logged = client.call_tool(
                "team_backlog",
                {
                    "runId": run_id,
                    "action": "log",
                    "waveNumber": 1,
                    "reportedBy": "rev-1",
                    "severity": "polish",
                    "files": ["src/ui/Modal.tsx"],
                    "summary": "Add loading spinner",
                },
            )
            issue_id = logged["issue"]["issueId"]
            _, listed = client.call_tool("team_backlog", {"runId": run_id, "action": "list", "status": "open"})
            self.assertEqual(len(listed["issues"]), 1)
            _, updated = client.call_tool(
                "team_backlog",
                {
                    "runId": run_id,
                    "action": "update",
                    "actorMemberId": "se-1",
                    "issueId": issue_id,
                    "status": "accepted-risk",
                    "resolutionNote": "Defer to v2",
                },
            )
            self.assertEqual(updated["issue"]["status"], "accepted-risk")

            # Wave reset
            _, reset = client.call_tool(
                "team_wave_transition",
                {
                    "runId": run_id,
                    "actorMemberId": "se-1",
                    "action": "reset-wave",
                    "waveNumber": 1,
                    "endCommit": "bbb2222",
                },
            )
            self.assertEqual(set(reset["retiredMemberIds"]), {"b-ui", "b-api", "int-1", "rev-1"})

            _, roster = client.call_tool("team_roster", {"runId": run_id})
            self.assertEqual({m["memberId"] for m in roster["members"]}, {"po-1", "se-1"})
            self.assertEqual(roster["currentWave"], 2)
            self.assertEqual(roster["waveStage"], "planning")
            self.assertEqual(len(roster["decisions"]), 1)
            # Default roster omits message details and exposes hasDetails
            contract_msgs = [m for m in roster["recentMessages"] if m["kind"] == "contract-update"]
            self.assertEqual(len(contract_msgs), 1)
            self.assertNotIn("details", contract_msgs[0])
            self.assertTrue(contract_msgs[0]["hasDetails"])

            _, roster_full = client.call_tool(
                "team_roster",
                {"runId": run_id, "includeMessageDetails": True},
            )
            contract_full = [m for m in roster_full["recentMessages"] if m["kind"] == "contract-update"]
            self.assertEqual(contract_full[0]["details"], "Response now includes campaignSlug: string")
        finally:
            client.close()

    def test_malformed_json_and_missing_args_keep_server_alive(self) -> None:
        self.assertTrue(SERVER_SCRIPT.exists(), f"Missing {SERVER_SCRIPT}")
        client = StdioMcpClient(self.db_path, cwd=self.tmp_dir)
        try:
            # 1. Malformed JSON -> -32700 Parse error
            client.send_raw("{bad json")
            err_parse = client.read_response()
            self.assertEqual(err_parse["error"]["code"], -32700)

            # 2. Blank line -> ignored cleanly
            client.send_raw("   ")

            # 3. Unknown tool -> -32601 Method/tool not found
            resp_unknown, _ = client.call_tool("team_does_not_exist", {})
            self.assertEqual(resp_unknown["error"]["code"], -32601)

            # 4. Missing required fields -> structured isError=True tool error
            resp_missing, payload_missing = client.call_tool("team_init_run", {"goal": "Missing fields"})
            self.assertTrue(resp_missing["result"]["isError"])
            self.assertEqual(payload_missing["error"]["code"], "invalid_argument")

            # 4b. Malformed tools/call arguments framing -> JSON-RPC -32602
            resp_bad_args = client.request("tools/call", {"name": "team_roster", "arguments": ["not-a-dict"]})
            self.assertEqual(resp_bad_args["error"]["code"], -32602)

            # 5. Server still alive and responds cleanly to ping
            ping_resp = client.request("ping")
            self.assertEqual(ping_resp["result"], {})
        finally:
            client.close()

    def test_concurrent_server_subprocesses_enforce_review_cap(self) -> None:
        self.assertTrue(SERVER_SCRIPT.exists(), f"Missing {SERVER_SCRIPT}")
        setup_client = StdioMcpClient(self.db_path, cwd=self.tmp_dir)
        try:
            setup_client.request("initialize", {"protocolVersion": "2024-11-05"})
            _, run = setup_client.call_tool(
                "team_init_run",
                {
                    "projectRoot": "/repo/app",
                    "featureBranch": "feat/race",
                    "goal": "Concurrent review cap race",
                    "constraints": [],
                    "nonGoals": [],
                    "verificationPlan": "L0",
                    "poThreadId": "t-po",
                    "maxPeerReviewRounds": 2,
                },
            )
            run_id = run["runId"]
            setup_client.call_tool(
                "team_register_member",
                {
                    "runId": run_id,
                    "actorMemberId": run["poMemberId"],
                    "memberId": "se-1",
                    "role": "senior-engineer",
                    "threadId": "t-se",
                    "model": "antigravity/gemini-4-neon",
                },
            )
            setup_client.call_tool(
                "team_wave_transition",
                {"runId": run_id, "actorMemberId": "se-1", "action": "open-wave", "waveNumber": 1},
            )
            setup_client.call_tool(
                "team_wave_transition",
                {"runId": run_id, "actorMemberId": "se-1", "action": "start-integration", "waveNumber": 1},
            )
            setup_client.call_tool(
                "team_register_member",
                {
                    "runId": run_id,
                    "actorMemberId": "se-1",
                    "memberId": "int-1",
                    "role": "integrator",
                    "waveNumber": 1,
                    "threadId": "t-int",
                    "model": "codex/gpt-6.1-terra",
                },
            )
            setup_client.call_tool(
                "team_wave_transition",
                {"runId": run_id, "actorMemberId": "se-1", "action": "start-review", "waveNumber": 1},
            )
            for idx in (1, 2, 3):
                setup_client.call_tool(
                    "team_register_member",
                    {
                        "runId": run_id,
                        "actorMemberId": "se-1",
                        "memberId": f"rev-{idx}",
                        "role": "reviewer",
                        "waveNumber": 1,
                        "threadId": f"t-rev-{idx}",
                        "model": "codex/gpt-6.1-terra",
                    },
                )
        finally:
            setup_client.close()

        # Spawn 3 independent server.py stdio subprocesses and race review-blocking simultaneously
        clients = [StdioMcpClient(self.db_path, cwd=self.tmp_dir) for _ in range(3)]
        try:
            for idx, c in enumerate(clients, start=1):
                c.send_raw(
                    json.dumps(
                        {
                            "jsonrpc": "2.0",
                            "id": idx,
                            "method": "tools/call",
                            "params": {
                                "name": "team_prepare_message",
                                "arguments": {
                                    "runId": run_id,
                                    "fromMemberId": f"rev-{idx}",
                                    "toRole": "senior-engineer",
                                    "kind": "review-blocking",
                                    "summary": f"Concurrent finding {idx}",
                                },
                            },
                        }
                    )
                )

            payloads = []
            for c in clients:
                resp = c.read_response()
                self.assertNotIn("error", resp, msg=f"Unexpected RPC error: {resp}")
                self.assertFalse(resp["result"].get("isError", False), msg=f"Unexpected tool error: {resp}")
                payloads.append(json.loads(resp["result"]["content"][0]["text"]))

            allowed = [p for p in payloads if p["allowed"]]
            rejected = [p for p in payloads if not p["allowed"]]
            self.assertEqual(len(allowed), 2, msg=f"Expected exactly 2 allowed, got {payloads}")
            self.assertEqual(len(rejected), 1, msg=f"Expected exactly 1 rejected, got {payloads}")
            self.assertEqual(sorted(p["roundCount"] for p in allowed), [1, 2])
            self.assertEqual(rejected[0]["escalateTo"], "senior-engineer")
        finally:
            for c in clients:
                c.close()

    def test_preregister_bind_failed_status_and_final_report_details_over_stdio(self) -> None:
        client = StdioMcpClient(self.db_path, cwd=self.tmp_dir)
        try:
            client.request("initialize", {"protocolVersion": "2024-11-05"})
            _, run = client.call_tool(
                "team_init_run",
                {
                    "projectRoot": "/repo/app",
                    "featureBranch": "feat/prereg",
                    "goal": "Test pre-registration over stdio",
                    "constraints": [],
                    "nonGoals": [],
                    "verificationPlan": "L0",
                    "poThreadId": "thread-po",
                },
            )
            run_id = run["runId"]

            # Pre-register SE omitting threadId completely
            resp_pre, se_pre = client.call_tool(
                "team_register_member",
                {
                    "runId": run_id,
                    "actorMemberId": run["poMemberId"],
                    "memberId": "se-1",
                    "role": "senior-engineer",
                    "model": "claudeAgent/claude-sonnet-5-5",
                },
            )
            self.assertFalse(resp_pre["result"].get("isError", False))
            self.assertEqual(se_pre["threadId"], "")

            # Bind threadId afterwards omitting role and model
            resp_bind, se_bound = client.call_tool(
                "team_register_member",
                {
                    "runId": run_id,
                    "actorMemberId": run["poMemberId"],
                    "memberId": "se-1",
                    "threadId": "thread-se-1",
                },
            )
            self.assertFalse(resp_bind["result"].get("isError", False))
            self.assertEqual(se_bound["threadId"], "thread-se-1")
            self.assertEqual(se_bound["model"], "claudeAgent/claude-sonnet-5-5")

            # Open wave, mark failed reviewer, run cleanup reviewer + verifier, complete run with finalCommit
            client.call_tool(
                "team_wave_transition",
                {"runId": run_id, "actorMemberId": "se-1", "action": "open-wave", "waveNumber": 1},
            )
            client.call_tool(
                "team_wave_transition",
                {"runId": run_id, "actorMemberId": "se-1", "action": "start-review", "waveNumber": 1},
            )
            client.call_tool(
                "team_register_member",
                {
                    "runId": run_id,
                    "actorMemberId": "se-1",
                    "memberId": "rev-1",
                    "role": "reviewer",
                    "waveNumber": 1,
                    "model": "cursor/grok-4.6",
                },
            )
            resp_fail, failed = client.call_tool(
                "team_update_member",
                {
                    "runId": run_id,
                    "actorMemberId": "se-1",
                    "memberId": "rev-1",
                    "status": "failed",
                    "handoffNote": "quota exhausted",
                },
            )
            self.assertFalse(resp_fail["result"].get("isError", False))
            self.assertEqual(failed["status"], "failed")

            client.call_tool(
                "team_wave_transition",
                {"runId": run_id, "actorMemberId": "se-1", "action": "reset-wave", "waveNumber": 1},
            )
            client.call_tool(
                "team_wave_transition",
                {"runId": run_id, "actorMemberId": "se-1", "action": "start-cleanup"},
            )
            resp_rclean, rclean = client.call_tool(
                "team_register_member",
                {
                    "runId": run_id,
                    "actorMemberId": "se-1",
                    "memberId": "rev-cleanup",
                    "role": "reviewer",
                    "threadId": "t-rclean",
                    "model": "codex/gpt-6.1-terra",
                },
            )
            self.assertFalse(resp_rclean["result"].get("isError", False))
            self.assertEqual(rclean["waveNumber"], 0)

            client.call_tool(
                "team_wave_transition",
                {"runId": run_id, "actorMemberId": "se-1", "action": "start-verify"},
            )
            client.call_tool(
                "team_register_member",
                {
                    "runId": run_id,
                    "actorMemberId": "se-1",
                    "memberId": "ver-1",
                    "role": "verifier",
                    "threadId": "t-ver1",
                    "model": "codex/gpt-6-luna",
                },
            )
            client.call_tool(
                "team_update_member",
                {"runId": run_id, "memberId": "ver-1", "status": "done", "headSha": "111aaaa"},
            )
            _, done = client.call_tool(
                "team_wave_transition",
                {
                    "runId": run_id,
                    "actorMemberId": "se-1",
                    "action": "complete-run",
                    "finalCommit": "222bbbb",
                    "summary": "Done",
                },
            )
            self.assertEqual(done["waveStage"], "completed")
            self.assertIn("unverifiedCommitDelta", done)

            _, bad_rep = client.call_tool(
                "team_prepare_message",
                {
                    "runId": run_id,
                    "fromMemberId": "se-1",
                    "toRole": "product-owner",
                    "kind": "final-report",
                    "summary": "Done",
                },
            )
            self.assertFalse(bad_rep["allowed"])

            _, ok_rep = client.call_tool(
                "team_prepare_message",
                {
                    "runId": run_id,
                    "fromMemberId": "se-1",
                    "toRole": "product-owner",
                    "kind": "final-report",
                    "summary": "Done",
                    "details": "Full report body.",
                },
            )
            self.assertTrue(ok_rep["allowed"])
        finally:
            client.close()

    def test_team_retro_end_to_end_stdio(self) -> None:
        client = StdioMcpClient(self.db_path)
        try:
            client.request(
                "initialize",
                {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "retro-e2e"}},
            )
            _, init_data = client.call_tool(
                "team_init_run",
                {
                    "projectRoot": "/repo/retro-e2e",
                    "featureBranch": "feat/retro",
                    "goal": "Retro stdio e2e",
                    "constraints": [],
                    "nonGoals": [],
                    "verificationPlan": "L0",
                    "poThreadId": "t-po",
                },
            )
            run_id = init_data["runId"]
            client.call_tool(
                "team_register_member",
                {
                    "runId": run_id,
                    "actorMemberId": "po-1",
                    "role": "senior-engineer",
                    "threadId": "t-se",
                    "model": "codex/gpt-6.1-terra",
                    "memberId": "se-1",
                },
            )
            client.call_tool(
                "team_wave_transition",
                {"runId": run_id, "actorMemberId": "se-1", "action": "open-wave", "waveNumber": 1, "baseCommit": "1111111"},
            )
            client.call_tool(
                "team_wave_transition",
                {"runId": run_id, "actorMemberId": "se-1", "action": "start-review", "waveNumber": 1, "mergedCommit": "2222222"},
            )
            client.call_tool(
                "team_wave_transition",
                {"runId": run_id, "actorMemberId": "se-1", "action": "reset-wave", "waveNumber": 1, "endCommit": "2222222"},
            )

            # Register async wave 1 observer after reset-wave
            _, obs = client.call_tool(
                "team_register_member",
                {
                    "runId": run_id,
                    "actorMemberId": "se-1",
                    "role": "observer",
                    "waveNumber": 1,
                    "threadId": "t-obs1",
                    "model": "codex/gpt-6-luna",
                    "memberId": "observer-w1-1",
                },
            )
            self.assertEqual(obs["role"], "observer")

            _, logged = client.call_tool(
                "team_retro",
                {
                    "action": "log",
                    "runId": run_id,
                    "actorMemberId": "observer-w1-1",
                    "waveNumber": 1,
                    "subjectRole": "builder",
                    "subjectModel": "codex/gpt-6-luna",
                    "lens": "brief-gap",
                    "scope": "workflow",
                    "severity": "medium",
                    "ruleCoverage": "no-rule",
                    "summary": "Builder needed explicit test flag",
                    "evidence": ["b1"],
                    "suspectedSource": "roles.md#builder",
                },
            )
            event_id = logged["event"]["eventId"]

            client.call_tool(
                "team_wave_transition",
                {"runId": run_id, "actorMemberId": "se-1", "action": "complete-run", "summary": "Done"},
            )

            # PO registers synthesizer after complete-run
            _, syn = client.call_tool(
                "team_register_member",
                {
                    "runId": run_id,
                    "actorMemberId": "po-1",
                    "role": "synthesizer",
                    "threadId": "t-syn1",
                    "model": "codex/gpt-6.1-terra",
                    "memberId": "synthesizer-1",
                },
            )
            self.assertEqual(syn["role"], "synthesizer")

            _, hist = client.call_tool(
                "team_retro",
                {"action": "history", "runId": run_id, "includeRunMetrics": True},
            )
            self.assertEqual(len(hist["currentRunEvents"]), 1)
            self.assertEqual(hist["runMetrics"]["totalRuns"], 1)

            _, upd = client.call_tool(
                "team_retro",
                {
                    "action": "update",
                    "runId": run_id,
                    "actorMemberId": "synthesizer-1",
                    "eventId": event_id,
                    "status": "watching",
                },
            )
            self.assertEqual(upd["event"]["status"], "watching")
        finally:
            client.close()


if __name__ == "__main__":
    unittest.main()
