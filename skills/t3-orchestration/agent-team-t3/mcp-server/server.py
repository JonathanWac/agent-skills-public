#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

# Prevent creating __pycache__ inside the skill repository when T3 launches server.py directly.
sys.dont_write_bytecode = True

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from policy import TeamPolicy
from store import TeamBoardError, TeamStore, default_db_path

SERVER_NAME = "t3-team-board"
SERVER_VERSION = "1.0.0"
DEFAULT_PROTOCOL_VERSION = "2024-11-05"


def _require_str(args: dict[str, Any], key: str) -> str:
    val = args.get(key)
    if not isinstance(val, str) or not val.strip():
        raise TeamBoardError("invalid_argument", f"Missing or empty required string parameter '{key}'.")
    return val.strip()


def _optional_str(args: dict[str, Any], key: str) -> str | None:
    val = args.get(key)
    if val is None:
        return None
    if not isinstance(val, str):
        raise TeamBoardError("invalid_argument", f"Parameter '{key}' must be a string.")
    return val


def _optional_int(args: dict[str, Any], key: str) -> int | None:
    val = args.get(key)
    if val is None:
        return None
    if isinstance(val, bool) or not isinstance(val, int):
        raise TeamBoardError("invalid_argument", f"Parameter '{key}' must be an integer.")
    return val


def _optional_bool(args: dict[str, Any], key: str, default: bool) -> bool:
    val = args.get(key)
    if val is None:
        return default
    if not isinstance(val, bool):
        raise TeamBoardError("invalid_argument", f"Parameter '{key}' must be a boolean.")
    return val


def _require_list_str(args: dict[str, Any], key: str) -> list[str]:
    val = args.get(key)
    if not isinstance(val, list) or any(not isinstance(item, str) for item in val):
        raise TeamBoardError("invalid_argument", f"Parameter '{key}' must be an array of strings.")
    return list(val)


def _optional_list_str(args: dict[str, Any], key: str) -> list[str] | None:
    val = args.get(key)
    if val is None:
        return None
    if not isinstance(val, list) or any(not isinstance(item, str) for item in val):
        raise TeamBoardError("invalid_argument", f"Parameter '{key}' must be an array of strings.")
    return list(val)


TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "team_init_run",
        "description": (
            "Create a new agent-team-t3 run and auto-register product-owner (po-1). "
            "Contract: Only the Product Owner calls this once after launch confirmation."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "projectRoot": {"type": "string"},
                "featureBranch": {"type": "string"},
                "goal": {"type": "string"},
                "constraints": {"type": "array", "items": {"type": "string"}},
                "nonGoals": {"type": "array", "items": {"type": "string"}},
                "verificationPlan": {"type": "string"},
                "poThreadId": {"type": "string"},
                "maxPeerReviewRounds": {"type": "integer", "minimum": 1, "default": 2},
                "maxPeerContractRounds": {"type": "integer", "minimum": 1, "default": 3},
            },
            "required": [
                "projectRoot",
                "featureBranch",
                "goal",
                "constraints",
                "nonGoals",
                "verificationPlan",
                "poThreadId",
            ],
        },
    },
    {
        "name": "team_register_member",
        "description": (
            "Register a delegated agent onto the team roster (omit threadId to pre-register before delegate_task, "
            "then call again with memberId and threadId to bind it—role and model are optional when binding an existing memberId). "
            "Contract: product-owner may register ONLY senior-engineer (while open) or synthesizer (after complete-run, max 1 non-failed); "
            "only senior-engineer may register wave roles (including observer, whose waveNumber must be 0 or a completed prior wave < currentWave); "
            "during cleanup/verifying stages, omit waveNumber or pass 0 for post-wave builders/reviewers; "
            "reviewer passes are capped per wave/stage (excluding status='failed')."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "runId": {"type": "string"},
                "actorMemberId": {"type": "string"},
                "memberId": {"type": "string"},
                "role": {
                    "type": "string",
                    "enum": [
                        "senior-engineer",
                        "explorer",
                        "builder",
                        "integrator",
                        "reviewer",
                        "verifier",
                        "observer",
                        "synthesizer",
                    ],
                },
                "waveNumber": {"type": "integer", "minimum": 0},
                "threadId": {"type": "string"},
                "model": {"type": "string"},
                "branch": {"type": "string"},
                "ownedPaths": {"type": "array", "items": {"type": "string"}},
                "taskSummary": {"type": "string"},
            },
            "required": ["runId", "actorMemberId"],
        },
    },
    {
        "name": "team_roster",
        "description": (
            "Read a compact snapshot of the run (goal, constraints, active wave, members, pre-declared decisions, open backlog count, recent messages). "
            "recentMessages omits full details by default to keep snapshots compact (pass includeMessageDetails=true to inspect message details). "
            "Contract: Every builder/integrator/reviewer reads this on start to stay aligned with recorded contracts."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "runId": {"type": "string"},
                "includeRetired": {"type": "boolean", "default": False},
                "includeRecentMessages": {"type": "integer", "minimum": 0, "default": 10},
                "includeMessageDetails": {"type": "boolean", "default": False},
            },
            "required": ["runId"],
        },
    },
    {
        "name": "team_update_member",
        "description": (
            "Update your own member status, worktree branch, committed headSha, and concise handoffNote "
            "(or pass actorMemberId when PO marks SE/synthesizer failed or SE marks a wave member failed). "
            "Contract: Builders must commit changes and run scoped L0 before marking status='ready'; "
            "after complete-run, only synthesizer updates (self or PO) and late observer 'done'/'failed' updates are permitted; "
            "retired/failed members cannot update."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "runId": {"type": "string"},
                "actorMemberId": {"type": "string"},
                "memberId": {"type": "string"},
                "status": {"type": "string", "enum": ["active", "working", "ready", "blocked", "done", "failed"]},
                "branch": {"type": "string"},
                "headSha": {"type": "string"},
                "handoffNote": {"type": "string"},
            },
            "required": ["runId", "memberId", "status"],
        },
    },
    {
        "name": "team_record_decision",
        "description": (
            "Record an authoritative architectural or shared-interface contract visible to the whole team. "
            "Contract: Senior Engineer pre-declares wave contracts before launch; builders log mid-flight contract revisions here."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "runId": {"type": "string"},
                "authorMemberId": {"type": "string"},
                "waveNumber": {"type": "integer", "minimum": 0},
                "topic": {"type": "string"},
                "decision": {"type": "string"},
                "affectsPaths": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["runId", "authorMemberId", "topic", "decision"],
        },
    },
    {
        "name": "team_prepare_message",
        "description": (
            "Policy gatekeeper and audit logger before calling t3_thread_send. "
            "Contract: Enforces PO firewall (wave roles cannot message PO), forbids t3_thread_send to reviewers, "
            "routes all reviewer review-blocking findings to senior-engineer, allows observer -> senior-engineer "
            "tactical-tip ONLY (max 1 per observer), allows builder contract-update steer ONLY while target is working, "
            "requires non-empty details on final-report, and caps wave/post-wave review-blocking rounds at 2."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "runId": {"type": "string"},
                "fromMemberId": {"type": "string"},
                "toMemberId": {"type": "string"},
                "toRole": {"type": "string"},
                "kind": {"type": "string"},
                "summary": {"type": "string"},
                "details": {"type": "string"},
            },
            "required": ["runId", "fromMemberId", "kind", "summary"],
        },
    },
    {
        "name": "team_backlog",
        "description": (
            "Log, list, or resolve persistent non-blocking Cleanup Backlog issues (minor, edge-case, polish, tech-debt). "
            "Contract: Reviewers log non-failing findings here instead of blocking waves; Senior Engineer triages all open items before complete-run "
            "(accepted-risk/wontfix require a non-empty resolutionNote)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "runId": {"type": "string"},
                "action": {"type": "string", "enum": ["log", "list", "update"]},
                "actorMemberId": {"type": "string"},
                "waveNumber": {"type": "integer", "minimum": 0},
                "reportedBy": {"type": "string"},
                "severity": {"type": "string", "enum": ["minor", "edge-case", "polish", "tech-debt"]},
                "files": {"type": "array", "items": {"type": "string"}},
                "summary": {"type": "string"},
                "suggestedFix": {"type": "string"},
                "issueId": {"type": "string"},
                "status": {"type": "string", "enum": ["open", "fixed", "accepted-risk", "wontfix"]},
                "resolutionNote": {"type": "string"},
            },
            "required": ["runId", "action"],
        },
    },
    {
        "name": "team_wave_transition",
        "description": (
            "Control wave lifecycle transitions and atomic reset-wave member retirement. "
            "Contract: Only senior-engineer may open/integrate/review/reset/cleanup/verify/complete waves; product-owner may only call abort-run. "
            "complete-run rejects runs with open backlog items and warns when finalCommit differs from the latest verifier headSha."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "runId": {"type": "string"},
                "actorMemberId": {"type": "string"},
                "action": {
                    "type": "string",
                    "enum": [
                        "open-wave",
                        "start-integration",
                        "start-review",
                        "reset-wave",
                        "start-cleanup",
                        "start-verify",
                        "complete-run",
                        "abort-run",
                    ],
                },
                "waveNumber": {"type": "integer", "minimum": 0},
                "title": {"type": "string"},
                "baseCommit": {"type": "string"},
                "mergedCommit": {"type": "string"},
                "endCommit": {"type": "string"},
                "finalCommit": {"type": "string"},
                "summary": {"type": "string"},
            },
            "required": ["runId", "actorMemberId", "action"],
        },
    },
    {
        "name": "team_retro",
        "description": (
            "Log, list, query cross-run history, or triage structured retro friction events (and worked-well highlights). "
            "Contract: Non-retired/non-failed run members (primarily Observers, Synthesizers, SE, and PO) log events during open or completed runs (rejected on aborted); "
            "action='history' computes SQL Rule-of-Two recurrence (excluding dismissed by default, including global workflow/harness unless includeGlobal=false) "
            "and project-scoped runMetrics; action='update' requires non-empty resolutionNote for 'addressed'/'dismissed' "
            "(omitting actorMemberId is reserved for standalone /retro triage and bypasses live-run role checks)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["log", "list", "history", "update"]},
                "runId": {"type": "string"},
                "actorMemberId": {"type": "string"},
                "waveNumber": {"type": "integer", "minimum": 0},
                "subjectRole": {
                    "type": "string",
                    "enum": [
                        "explorer",
                        "builder",
                        "reviewer",
                        "integrator",
                        "verifier",
                        "senior-engineer",
                        "product-owner",
                        "orchestrator",
                    ],
                },
                "subjectModel": {"type": "string"},
                "lens": {"type": "string"},
                "scope": {"type": "string", "enum": ["repo", "workflow", "harness", "plan"]},
                "severity": {"type": "string", "enum": ["low", "medium", "high"]},
                "ruleCoverage": {
                    "type": "string",
                    "enum": [
                        "no-rule",
                        "rule-existed-did-not-prevent",
                        "rule-fired-correctly",
                        "rule-misfired",
                        "rule-ambiguous",
                    ],
                },
                "summary": {"type": "string"},
                "evidence": {"type": "array", "items": {"type": "string"}},
                "suspectedSource": {"type": "string"},
                "tacticalTip": {"type": "string"},
                "candidateFix": {"type": "string"},
                "eventId": {"type": "string"},
                "status": {"type": "string", "enum": ["open", "watching", "addressed", "dismissed"]},
                "resolutionNote": {"type": "string"},
                "projectRoot": {"type": "string"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 500, "default": 50},
                "includeRunMetrics": {"type": "boolean", "default": True},
                "includeGlobal": {"type": "boolean", "default": True},
            },
            "required": ["action"],
        },
    },
]

KNOWN_TOOL_NAMES = frozenset(t["name"] for t in TOOL_DEFINITIONS)


class TeamBoardMcpServer:
    def __init__(self, store: TeamStore | None = None) -> None:
        self.store = store if store is not None else TeamStore(default_db_path())
        self.policy = TeamPolicy(self.store)

    def dispatch_tool(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        if name == "team_init_run":
            max_rev = _optional_int(args, "maxPeerReviewRounds")
            max_con = _optional_int(args, "maxPeerContractRounds")
            return self.store.init_run(
                project_root=_require_str(args, "projectRoot"),
                feature_branch=_require_str(args, "featureBranch"),
                goal=_require_str(args, "goal"),
                constraints=_require_list_str(args, "constraints"),
                non_goals=_require_list_str(args, "nonGoals"),
                verification_plan=_require_str(args, "verificationPlan"),
                po_thread_id=_require_str(args, "poThreadId"),
                max_peer_review_rounds=max_rev if max_rev is not None else 2,
                max_peer_contract_rounds=max_con if max_con is not None else 3,
            )

        if name == "team_register_member":
            return self.policy.register_member(
                run_id=_require_str(args, "runId"),
                actor_member_id=_require_str(args, "actorMemberId"),
                role=_optional_str(args, "role"),
                thread_id=_optional_str(args, "threadId"),
                model=_optional_str(args, "model"),
                wave_number=_optional_int(args, "waveNumber"),
                member_id=_optional_str(args, "memberId"),
                branch=_optional_str(args, "branch"),
                owned_paths=_optional_list_str(args, "ownedPaths"),
                task_summary=_optional_str(args, "taskSummary"),
            )

        if name == "team_roster":
            recent = _optional_int(args, "includeRecentMessages")
            return self.store.get_roster_snapshot(
                _require_str(args, "runId"),
                include_retired=_optional_bool(args, "includeRetired", False),
                include_recent_messages=recent if recent is not None else 10,
                include_message_details=_optional_bool(args, "includeMessageDetails", False),
            )

        if name == "team_update_member":
            return self.policy.update_member(
                run_id=_require_str(args, "runId"),
                actor_member_id=_optional_str(args, "actorMemberId"),
                member_id=_require_str(args, "memberId"),
                status=_require_str(args, "status"),
                branch=_optional_str(args, "branch"),
                head_sha=_optional_str(args, "headSha"),
                handoff_note=_optional_str(args, "handoffNote"),
            )

        if name == "team_record_decision":
            return self.policy.record_decision(
                run_id=_require_str(args, "runId"),
                author_member_id=_require_str(args, "authorMemberId"),
                topic=_require_str(args, "topic"),
                decision=_require_str(args, "decision"),
                wave_number=_optional_int(args, "waveNumber"),
                affects_paths=_optional_list_str(args, "affectsPaths"),
            )

        if name == "team_prepare_message":
            return self.policy.prepare_message(
                run_id=_require_str(args, "runId"),
                from_member_id=_require_str(args, "fromMemberId"),
                to_member_id=_optional_str(args, "toMemberId"),
                to_role=_optional_str(args, "toRole"),
                kind=_require_str(args, "kind"),
                summary=_require_str(args, "summary"),
                details=_optional_str(args, "details"),
            )

        if name == "team_backlog":
            return self.policy.manage_backlog(
                run_id=_require_str(args, "runId"),
                action=_require_str(args, "action"),
                actor_member_id=_optional_str(args, "actorMemberId"),
                wave_number=_optional_int(args, "waveNumber"),
                reported_by=_optional_str(args, "reportedBy"),
                severity=_optional_str(args, "severity"),
                files=_optional_list_str(args, "files"),
                summary=_optional_str(args, "summary"),
                suggested_fix=_optional_str(args, "suggestedFix"),
                issue_id=_optional_str(args, "issueId"),
                status=_optional_str(args, "status"),
                resolution_note=_optional_str(args, "resolutionNote"),
            )

        if name == "team_wave_transition":
            return self.policy.wave_transition(
                run_id=_require_str(args, "runId"),
                actor_member_id=_require_str(args, "actorMemberId"),
                action=_require_str(args, "action"),
                wave_number=_optional_int(args, "waveNumber"),
                title=_optional_str(args, "title"),
                base_commit=_optional_str(args, "baseCommit"),
                merged_commit=_optional_str(args, "mergedCommit"),
                end_commit=_optional_str(args, "endCommit"),
                final_commit=_optional_str(args, "finalCommit"),
                summary=_optional_str(args, "summary"),
            )

        if name == "team_retro":
            return self.policy.manage_retro(
                action=_require_str(args, "action"),
                run_id=_optional_str(args, "runId"),
                actor_member_id=_optional_str(args, "actorMemberId"),
                wave_number=_optional_int(args, "waveNumber"),
                subject_role=_optional_str(args, "subjectRole"),
                subject_model=_optional_str(args, "subjectModel"),
                lens=_optional_str(args, "lens"),
                scope=_optional_str(args, "scope"),
                severity=_optional_str(args, "severity"),
                rule_coverage=_optional_str(args, "ruleCoverage"),
                summary=_optional_str(args, "summary"),
                evidence=_optional_list_str(args, "evidence"),
                suspected_source=_optional_str(args, "suspectedSource"),
                tactical_tip=_optional_str(args, "tacticalTip"),
                candidate_fix=_optional_str(args, "candidateFix"),
                event_id=_optional_str(args, "eventId"),
                status=_optional_str(args, "status"),
                resolution_note=_optional_str(args, "resolutionNote"),
                project_root=_optional_str(args, "projectRoot"),
                limit=_optional_int(args, "limit"),
                include_run_metrics=_optional_bool(args, "includeRunMetrics", True),
                include_global=_optional_bool(args, "includeGlobal", True),
            )

        raise KeyError(name)

    def handle_request(self, msg: dict[str, Any]) -> dict[str, Any] | None:
        method = msg.get("method")
        msg_id = msg.get("id")

        if method == "initialize":
            params = msg.get("params") if isinstance(msg.get("params"), dict) else {}
            proto = params.get("protocolVersion")
            version = proto if isinstance(proto, str) and proto else DEFAULT_PROTOCOL_VERSION
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "protocolVersion": version,
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
                },
            }

        if method in {"notifications/initialized", "notifications/cancelled"}:
            return None

        if method == "ping":
            return {"jsonrpc": "2.0", "id": msg_id, "result": {}}

        if method == "tools/list":
            return {"jsonrpc": "2.0", "id": msg_id, "result": {"tools": TOOL_DEFINITIONS}}

        if method == "tools/call":
            params = msg.get("params")
            if not isinstance(params, dict):
                return {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "error": {"code": -32602, "message": "tools/call requires an object 'params'."},
                }
            tool_name = params.get("name")
            if not isinstance(tool_name, str) or tool_name not in KNOWN_TOOL_NAMES:
                return {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "error": {"code": -32601, "message": f"Unknown tool: {tool_name!r}"},
                }
            arguments = params.get("arguments")
            if arguments is None:
                arguments = {}
            if not isinstance(arguments, dict):
                return {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "error": {"code": -32602, "message": "Tool 'arguments' must be a JSON object."},
                }
            try:
                payload = self.dispatch_tool(tool_name, arguments)
                return {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "result": {
                        "content": [{"type": "text", "text": json.dumps(payload)}],
                        "structuredContent": payload,
                    },
                }
            except TeamBoardError as exc:
                err_payload = {"error": {"code": exc.code, "message": exc.message}}
                return {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "result": {
                        "content": [{"type": "text", "text": json.dumps(err_payload)}],
                        "structuredContent": err_payload,
                        "isError": True,
                    },
                }
            except Exception as exc:
                err_payload = {"error": {"code": "internal_error", "message": str(exc)}}
                return {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "result": {
                        "content": [{"type": "text", "text": json.dumps(err_payload)}],
                        "structuredContent": err_payload,
                        "isError": True,
                    },
                }

        if msg_id is None:
            return None
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "error": {"code": -32601, "message": f"Unknown method: {method!r}"},
        }


def main() -> None:
    if hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    server = TeamBoardMcpServer()
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError as exc:
            resp = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": f"Parse error: {exc}"},
            }
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
            continue

        if not isinstance(msg, dict):
            resp = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32600, "message": "Invalid Request: expected JSON object."},
            }
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
            continue

        try:
            resp = server.handle_request(msg)
        except Exception as exc:
            sys.stderr.write(f"[t3-team-board] unhandled error: {exc}\n")
            sys.stderr.flush()
            resp = {
                "jsonrpc": "2.0",
                "id": msg.get("id"),
                "error": {"code": -32603, "message": f"Internal error: {exc}"},
            }

        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
