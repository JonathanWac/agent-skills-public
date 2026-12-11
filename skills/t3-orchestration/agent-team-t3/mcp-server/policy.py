from __future__ import annotations

from typing import Any

from store import TeamBoardError, TeamStore

WAVE_ROLES = frozenset({"explorer", "builder", "integrator", "reviewer", "verifier", "observer"})
WAVE_REQUIRED_ROLES = frozenset({"builder", "integrator", "reviewer"})
VALID_REGISTER_ROLES = frozenset({"senior-engineer", "synthesizer"}) | WAVE_ROLES
VALID_UPDATE_STATUSES = frozenset({"active", "working", "ready", "blocked", "done", "failed"})
VALID_ISSUE_SEVERITIES = frozenset({"minor", "edge-case", "polish", "tech-debt"})
VALID_ISSUE_STATUSES = frozenset({"open", "fixed", "accepted-risk", "wontfix"})
BACKLOG_TRIAGE_ROLES = frozenset({"senior-engineer", "integrator", "product-owner"})
VALID_RETRO_SUBJECT_ROLES = frozenset(
    {"explorer", "builder", "reviewer", "integrator", "verifier", "senior-engineer", "product-owner", "orchestrator"}
)
VALID_RETRO_SCOPES = frozenset({"repo", "workflow", "harness", "plan"})
VALID_RETRO_SEVERITIES = frozenset({"low", "medium", "high"})
VALID_RULE_COVERAGES = frozenset(
    {"no-rule", "rule-existed-did-not-prevent", "rule-fired-correctly", "rule-misfired", "rule-ambiguous"}
)
VALID_RETRO_STATUSES = frozenset({"open", "watching", "addressed", "dismissed"})
RETRO_TRIAGE_ROLES = frozenset({"product-owner", "senior-engineer", "synthesizer"})
POST_WAVE_STAGES = frozenset({"cleanup", "verifying"})
OPEN_STAGES = frozenset({"planning", "building", "integrating", "reviewing", "cleanup", "verifying"})
ROLE_ALLOWED_STAGES: dict[str, frozenset[str]] = {
    "senior-engineer": OPEN_STAGES,
    "explorer": OPEN_STAGES,
    "builder": frozenset({"building", "reviewing", "cleanup", "verifying"}),
    "integrator": frozenset({"integrating", "reviewing"}),
    "reviewer": frozenset({"reviewing", "cleanup", "verifying"}),
    "verifier": frozenset({"verifying"}),
    "observer": OPEN_STAGES,
    "synthesizer": frozenset({"completed"}),
}
VALID_WAVE_ACTIONS = frozenset(
    {
        "open-wave",
        "start-integration",
        "start-review",
        "reset-wave",
        "start-cleanup",
        "start-verify",
        "complete-run",
        "abort-run",
    }
)

PO_TO_SE_KINDS = frozenset({"handoff", "product-answer", "redirect"})
SE_TO_PO_KINDS = frozenset({"product-question", "wave-update", "final-report", "blocker"})
SE_TO_WORKER_KINDS = frozenset({"handoff", "tech-answer", "directive", "arbitration"})
WORKER_TO_SE_KINDS = frozenset({"tech-question", "handoff", "fix-ready", "dispute", "blocker", "tactical-tip"})
TERMINAL_STAGES = frozenset({"completed", "aborted"})


def _ensure_run_open(run: dict[str, Any]) -> None:
    if run["waveStage"] in TERMINAL_STAGES:
        raise TeamBoardError(
            "run_closed",
            f"Run '{run['runId']}' is already in terminal stage '{run['waveStage']}' and cannot be mutated.",
        )


def _commits_match(commit_a: str, commit_b: str) -> bool:
    a = commit_a.strip().lower()
    b = commit_b.strip().lower()
    if not a or not b:
        return False
    if a == b:
        return True
    return min(len(a), len(b)) >= 7 and (a.startswith(b) or b.startswith(a))


class TeamPolicy:
    def __init__(self, store: TeamStore) -> None:
        self.store = store

    def register_member(
        self,
        *,
        run_id: str,
        actor_member_id: str,
        role: str | None = None,
        model: str | None = None,
        thread_id: str | None = None,
        wave_number: int | None = None,
        member_id: str | None = None,
        branch: str | None = None,
        owned_paths: list[str] | None = None,
        task_summary: str | None = None,
    ) -> dict[str, Any]:
        clean_thread_id = (thread_id or "").strip()
        clean_role = role.strip() if isinstance(role, str) else None
        clean_model = model.strip() if isinstance(model, str) else None
        if model is not None and not clean_model:
            raise TeamBoardError("invalid_argument", "Parameter 'model' cannot be empty when provided.")
        if role is not None and not clean_role:
            raise TeamBoardError("invalid_argument", "Parameter 'role' cannot be empty when provided.")

        with self.store.transaction() as conn:
            run = self.store.get_run(run_id, conn=conn)
            if run["waveStage"] == "aborted":
                _ensure_run_open(run)
            existing = self.store.find_member(run_id, member_id, conn=conn) if member_id else None
            is_synthesizer_op = (
                (existing is not None and existing["role"] == "synthesizer")
                or (existing is None and clean_role == "synthesizer")
            )
            if run["waveStage"] == "completed" and not is_synthesizer_op:
                _ensure_run_open(run)
            actor = self.store.get_member(run_id, actor_member_id, conn=conn)
            if actor["status"] in {"retired", "failed"}:
                raise TeamBoardError(
                    "retired" if actor["status"] == "retired" else "forbidden",
                    f"Actor '{actor_member_id}' has status '{actor['status']}' and cannot register members.",
                )

            actor_role = actor["role"]
            if actor_role not in {"product-owner", "senior-engineer"}:
                raise TeamBoardError(
                    "forbidden",
                    f"Role '{actor_role}' is not authorized to register team members.",
                )

            # Bind threadId onto an already pre-registered member without double-counting caps
            if member_id and existing is not None:
                existing_role = existing["role"]
                if actor_role == "product-owner" and existing_role not in {"senior-engineer", "synthesizer"}:
                    raise TeamBoardError(
                        "forbidden",
                        f"product-owner may only bind 'senior-engineer' or 'synthesizer' "
                        f"(member '{member_id}' has role '{existing_role}').",
                    )
                if actor_role == "senior-engineer" and existing_role not in WAVE_ROLES:
                    raise TeamBoardError(
                        "forbidden",
                        f"senior-engineer may only bind wave/support roles (member '{member_id}' has role '{existing_role}').",
                    )
                if existing["status"] == "retired":
                    raise TeamBoardError(
                        "retired",
                        f"Member '{member_id}' is retired and cannot be updated.",
                    )
                if existing["status"] == "failed":
                    raise TeamBoardError(
                        "conflict",
                        f"Member '{member_id}' has status 'failed' and cannot be bound; register a new memberId.",
                    )
                if clean_role is not None and existing_role != clean_role:
                    raise TeamBoardError(
                        "conflict",
                        f"Member '{member_id}' already exists with role '{existing_role}' (attempted '{clean_role}').",
                    )
                if wave_number is not None and existing["waveNumber"] != int(wave_number):
                    raise TeamBoardError(
                        "conflict",
                        f"Member '{member_id}' belongs to wave {existing['waveNumber']} (attempted wave {wave_number}).",
                    )
                if (existing["threadId"] or "").strip():
                    raise TeamBoardError(
                        "conflict",
                        f"Member '{member_id}' already exists in run '{run_id}'.",
                    )
                if not clean_thread_id:
                    raise TeamBoardError(
                        "conflict",
                        f"Member '{member_id}' is already pre-registered in run '{run_id}'; provide a non-empty threadId to bind it.",
                    )
                return self.store.bind_member_thread(
                    run_id=run_id,
                    member_id=member_id,
                    thread_id=clean_thread_id,
                    model=clean_model,
                    branch=branch,
                    owned_paths=owned_paths,
                    task_summary=task_summary,
                    conn=conn,
                )

            if not clean_role or clean_role not in VALID_REGISTER_ROLES:
                raise TeamBoardError(
                    "invalid_argument",
                    f"Role '{role}' is not valid for registration. Valid roles: {sorted(VALID_REGISTER_ROLES)}.",
                )
            if not clean_model:
                raise TeamBoardError(
                    "invalid_argument",
                    "Missing required parameter 'model' for new member registration.",
                )

            if actor_role == "product-owner":
                if clean_role not in {"senior-engineer", "synthesizer"}:
                    raise TeamBoardError(
                        "forbidden",
                        f"product-owner may only register 'senior-engineer' or 'synthesizer' (attempted '{clean_role}'). "
                        "Wave roles must be registered by senior-engineer.",
                    )
            else:
                if clean_role not in WAVE_ROLES:
                    raise TeamBoardError(
                        "forbidden",
                        f"senior-engineer may only register wave/support roles (attempted '{clean_role}').",
                    )

            stage = run["waveStage"]
            allowed_stages = ROLE_ALLOWED_STAGES[clean_role]
            if stage not in allowed_stages:
                raise TeamBoardError(
                    "invalid_transition",
                    f"Cannot register role '{clean_role}' during stage '{stage}' "
                    f"(allowed stages: {sorted(allowed_stages)}). Transition the run stage first.",
                )

            effective_wave_number: int | None
            if clean_role in {"builder", "reviewer"} and stage in POST_WAVE_STAGES:
                if wave_number is not None and int(wave_number) != 0:
                    raise TeamBoardError(
                        "invalid_argument",
                        f"During stage '{stage}', omit waveNumber or pass waveNumber=0 for role '{clean_role}' "
                        "(do not invent phantom wave numbers).",
                    )
                effective_wave_number = 0
            elif clean_role in WAVE_REQUIRED_ROLES:
                if wave_number is None or int(wave_number) < 1:
                    raise TeamBoardError(
                        "invalid_argument",
                        f"Role '{clean_role}' requires a positive waveNumber (>= 1) during stage '{stage}'.",
                    )
                if int(wave_number) != int(run["currentWave"]):
                    raise TeamBoardError(
                        "invalid_transition",
                        f"Role '{clean_role}' waveNumber={wave_number} does not match active currentWave={run['currentWave']}.",
                    )
                effective_wave_number = int(wave_number)
            elif clean_role == "observer":
                if wave_number is not None:
                    obs_wave = int(wave_number)
                    if obs_wave < 0:
                        raise TeamBoardError(
                            "invalid_argument",
                            f"Observer waveNumber must be >= 0 (got {obs_wave}).",
                        )
                    if obs_wave > 0 and obs_wave >= int(run["currentWave"]):
                        raise TeamBoardError(
                            "invalid_transition",
                            f"Observer waveNumber={obs_wave} must target a completed prior wave (< currentWave={run['currentWave']}) "
                            "or 0 so it is not retired by the next reset-wave.",
                        )
                    effective_wave_number = obs_wave
                else:
                    effective_wave_number = None
            else:
                effective_wave_number = int(wave_number) if wave_number is not None else None

            if actor_role == "product-owner" and clean_role == "senior-engineer":
                existing_se = self.store.find_active_member_by_role(run_id, "senior-engineer", conn=conn)
                if existing_se is not None:
                    raise TeamBoardError(
                        "conflict",
                        f"Run '{run_id}' already has an active senior-engineer ('{existing_se['memberId']}'). "
                        "Only one persistent senior-engineer is allowed.",
                    )
            if actor_role == "product-owner" and clean_role == "synthesizer":
                existing_syn = self.store.find_active_member_by_role(run_id, "synthesizer", conn=conn)
                if existing_syn is not None:
                    raise TeamBoardError(
                        "conflict",
                        f"Run '{run_id}' already has a non-failed synthesizer ('{existing_syn['memberId']}'). "
                        "Mark it 'failed' first if registering a replacement.",
                    )

            if clean_role == "reviewer":
                assert effective_wave_number is not None
                existing_reviewers = [
                    m
                    for m in self.store.list_members(
                        run_id,
                        include_retired=True,
                        wave_number=effective_wave_number,
                        conn=conn,
                    )
                    if m["role"] == "reviewer" and m["status"] != "failed"
                ]
                max_passes = int(run["maxPeerReviewRounds"]) + 1
                if len(existing_reviewers) >= max_passes:
                    scope_label = (
                        f"Wave {effective_wave_number}"
                        if effective_wave_number >= 1
                        else "Post-wave cleanup/verify (wave 0)"
                    )
                    raise TeamBoardError(
                        "round_cap_exceeded",
                        f"{scope_label} already registered {len(existing_reviewers)} reviewer pass(es) "
                        f"(cap {max_passes} for maxPeerReviewRounds={run['maxPeerReviewRounds']}). "
                        "escalateTo: senior-engineer.",
                    )

            initial_status = "working" if clean_role == "builder" else "active"
            return self.store.register_member(
                run_id=run_id,
                role=clean_role,
                thread_id=clean_thread_id,
                model=clean_model,
                wave_number=effective_wave_number,
                member_id=member_id,
                branch=branch,
                owned_paths=owned_paths,
                task_summary=task_summary,
                status=initial_status,
                conn=conn,
            )

    def update_member(
        self,
        *,
        run_id: str,
        member_id: str,
        status: str,
        actor_member_id: str | None = None,
        branch: str | None = None,
        head_sha: str | None = None,
        handoff_note: str | None = None,
    ) -> dict[str, Any]:
        if status not in VALID_UPDATE_STATUSES:
            raise TeamBoardError(
                "invalid_argument",
                f"Invalid status '{status}'. Valid statuses: {sorted(VALID_UPDATE_STATUSES)}.",
            )
        with self.store.transaction() as conn:
            run = self.store.get_run(run_id, conn=conn)
            member = self.store.get_member(run_id, member_id, conn=conn)
            if run["waveStage"] == "aborted":
                _ensure_run_open(run)
            if run["waveStage"] == "completed":
                allow_post_complete_update = member["role"] == "synthesizer" or (
                    member["role"] == "observer" and status in {"done", "failed"}
                )
                if not allow_post_complete_update:
                    _ensure_run_open(run)
            if actor_member_id is not None and actor_member_id != member_id:
                actor = self.store.get_member(run_id, actor_member_id, conn=conn)
                if actor["status"] == "retired":
                    raise TeamBoardError(
                        "retired",
                        f"Actor '{actor_member_id}' is retired and cannot update members.",
                    )
                if actor["status"] == "failed":
                    raise TeamBoardError(
                        "forbidden",
                        f"Actor '{actor_member_id}' has status 'failed' and cannot update members.",
                    )
                can_update = (
                    (actor["role"] == "product-owner" and member["role"] in {"senior-engineer", "synthesizer"})
                    or (actor["role"] == "senior-engineer" and member["role"] in WAVE_ROLES)
                )
                if not can_update:
                    raise TeamBoardError(
                        "forbidden",
                        f"Actor '{actor_member_id}' ({actor['role']}) is not authorized to update "
                        f"member '{member_id}' ({member['role']}).",
                    )
            if member["status"] == "retired":
                raise TeamBoardError(
                    "retired",
                    f"Member '{member_id}' is retired (wave was reset) and cannot be updated.",
                )
            if member["status"] == "failed":
                raise TeamBoardError(
                    "conflict",
                    f"Member '{member_id}' has status 'failed' and cannot be updated.",
                )
            return self.store.update_member(
                run_id=run_id,
                member_id=member_id,
                status=status,
                branch=branch,
                head_sha=head_sha,
                handoff_note=handoff_note,
                conn=conn,
            )

    def record_decision(
        self,
        *,
        run_id: str,
        author_member_id: str,
        topic: str,
        decision: str,
        wave_number: int | None = None,
        affects_paths: list[str] | None = None,
    ) -> dict[str, Any]:
        with self.store.transaction() as conn:
            run = self.store.get_run(run_id, conn=conn)
            _ensure_run_open(run)
            author = self.store.get_member(run_id, author_member_id, conn=conn)
            if author["status"] == "retired":
                raise TeamBoardError(
                    "retired",
                    f"Member '{author_member_id}' is retired and cannot record decisions.",
                )
            if author["status"] == "failed":
                raise TeamBoardError(
                    "forbidden",
                    f"Member '{author_member_id}' has status 'failed' and cannot record decisions.",
                )
            effective_wave = wave_number if wave_number is not None else author["waveNumber"]
            return self.store.record_decision(
                run_id=run_id,
                author_member_id=author_member_id,
                topic=topic,
                decision=decision,
                wave_number=effective_wave,
                affects_paths=affects_paths,
                conn=conn,
            )

    def prepare_message(
        self,
        *,
        run_id: str,
        from_member_id: str,
        kind: str,
        summary: str,
        to_member_id: str | None = None,
        to_role: str | None = None,
        details: str | None = None,
    ) -> dict[str, Any]:
        if not to_member_id and not to_role:
            raise TeamBoardError(
                "invalid_argument",
                "Either toMemberId or toRole must be specified.",
            )

        with self.store.transaction() as conn:
            run = self.store.get_run(run_id, conn=conn)
            sender = self.store.get_member(run_id, from_member_id, conn=conn)
            wave_num = sender["waveNumber"] if sender["waveNumber"] is not None else run["currentWave"]

            def reject(reason: str, target_id: str | None = None) -> dict[str, Any]:
                msg = self.store.log_message(
                    run_id=run_id,
                    wave_number=wave_num,
                    from_member_id=from_member_id,
                    to_member_id=target_id,
                    kind=kind,
                    summary=summary,
                    details=details,
                    allowed=False,
                    rejection_reason=reason,
                    conn=conn,
                )
                return {
                    "allowed": False,
                    "messageId": msg["messageId"],
                    "escalateTo": "senior-engineer",
                    "reason": reason,
                }

            if run["waveStage"] in TERMINAL_STAGES:
                allow_post_complete_final_report = (
                    run["waveStage"] == "completed"
                    and sender["role"] == "senior-engineer"
                    and kind == "final-report"
                    and (to_role == "product-owner" or (to_member_id is not None and not to_role))
                )
                if not allow_post_complete_final_report:
                    return reject(
                        f"Run '{run_id}' is already in terminal stage '{run['waveStage']}' and no longer accepts messages."
                    )

            if sender["status"] == "retired":
                return reject(
                    f"Sender '{from_member_id}' is retired (wave was reset) and cannot send messages."
                )
            if sender["status"] == "failed":
                return reject(
                    f"Sender '{from_member_id}' has status 'failed' and cannot send messages."
                )

            if to_role == "reviewer" and not to_member_id:
                return reject(
                    "Direct t3_thread_send to a reviewer is forbidden; re-checks must be dispatched "
                    "as a fresh reviewer-passN via delegate_task by senior-engineer."
                )

            if to_member_id:
                target = self.store.get_member(run_id, to_member_id, conn=conn)
            else:
                assert to_role is not None
                if to_role in {"product-owner", "senior-engineer"}:
                    target = self.store.find_active_member_by_role(run_id, to_role, conn=conn)
                else:
                    target = self.store.find_active_member_by_role(
                        run_id,
                        to_role,
                        wave_number=wave_num if wave_num and wave_num > 0 else None,
                        conn=conn,
                    )
                    if target is None:
                        target = self.store.find_active_member_by_role(run_id, to_role, conn=conn)
                if target is None:
                    return reject(f"No active team member found with role '{to_role}'.")

            target_id = target["memberId"]
            sender_role = sender["role"]
            target_role = target["role"]

            if run["waveStage"] == "completed" and not (
                sender_role == "senior-engineer" and target_role == "product-owner" and kind == "final-report"
            ):
                return reject(
                    f"Run '{run_id}' is already in terminal stage 'completed' and no longer accepts messages.",
                    target_id=target_id,
                )

            if target["status"] == "retired":
                return reject(
                    f"Target member '{target_id}' is retired (wave was reset).",
                    target_id=target_id,
                )
            if target["status"] == "failed":
                return reject(
                    f"Target member '{target_id}' has status 'failed' and cannot receive messages.",
                    target_id=target_id,
                )
            if not (target["threadId"] or "").strip():
                return reject(
                    f"Target member '{target_id}' is pre-registered without a bound threadId yet; "
                    "bind threadId via team_register_member before messaging.",
                    target_id=target_id,
                )

            if target_role == "reviewer":
                return reject(
                    "Direct t3_thread_send to a reviewer is forbidden; re-checks must be dispatched "
                    "as a fresh reviewer-passN via delegate_task by senior-engineer.",
                    target_id=target_id,
                )

            if sender_role in WAVE_ROLES and target_role == "product-owner":
                return reject(
                    f"PO firewall: wave role '{sender_role}' cannot message product-owner directly. "
                    "Escalate technical or product questions to senior-engineer.",
                    target_id=target_id,
                )

            recommended_mode: str | None = None
            round_count: int | None = None
            remaining_rounds: int | None = None

            if sender_role == "product-owner" and target_role == "senior-engineer":
                if kind not in PO_TO_SE_KINDS:
                    return reject(
                        f"product-owner -> senior-engineer only allows kinds {sorted(PO_TO_SE_KINDS)} (got '{kind}').",
                        target_id=target_id,
                    )
                recommended_mode = "queue"

            elif sender_role == "senior-engineer" and target_role == "product-owner":
                if kind not in SE_TO_PO_KINDS:
                    return reject(
                        f"senior-engineer -> product-owner only allows kinds {sorted(SE_TO_PO_KINDS)} (got '{kind}').",
                        target_id=target_id,
                    )
                if kind == "final-report" and (details is None or not details.strip()):
                    return reject(
                        "kind='final-report' requires non-empty 'details' containing the full report body "
                        "so it is persisted on the board and sent verbatim via formattedEnvelope.",
                        target_id=target_id,
                    )
                recommended_mode = "queue"

            elif sender_role == "senior-engineer" and target_role in WAVE_ROLES:
                if kind not in SE_TO_WORKER_KINDS:
                    return reject(
                        f"senior-engineer -> {target_role} only allows kinds {sorted(SE_TO_WORKER_KINDS)} (got '{kind}').",
                        target_id=target_id,
                    )
                recommended_mode = "steer" if target["status"] == "working" else "queue"

            elif sender_role in WAVE_ROLES and target_role == "senior-engineer":
                if sender_role == "reviewer" and kind == "review-blocking":
                    if sender["waveNumber"] is None:
                        return reject(
                            "reviewer -> senior-engineer review-blocking requires a wave-scoped or stage-scoped (wave 0) reviewer.",
                            target_id=target_id,
                        )
                    review_wave = int(sender["waveNumber"])
                    cap = int(run["maxPeerReviewRounds"])
                    used = self.store.count_allowed_messages(
                        run_id=run_id,
                        wave_number=review_wave,
                        kind="review-blocking",
                        conn=conn,
                    )
                    if used >= cap:
                        scope_label = f"Wave {review_wave}" if review_wave >= 1 else "Post-wave cleanup/verify (wave 0)"
                        return reject(
                            f"{scope_label} reached review-blocking cap ({cap} fix+recheck rounds). "
                            "Escalate unresolved blocking issues to senior-engineer with kind='blocker'.",
                            target_id=target_id,
                        )
                    recommended_mode = "queue"
                    round_count = used + 1
                    remaining_rounds = cap - round_count
                    if review_wave >= 1:
                        self.store.upsert_wave(
                            run_id=run_id,
                            wave_number=review_wave,
                            review_rounds_used=round_count,
                            conn=conn,
                        )
                elif sender_role == "observer":
                    if kind != "tactical-tip":
                        return reject(
                            f"Role 'observer' may only send kind='tactical-tip' to senior-engineer (got '{kind}'); "
                            "record other findings via team_retro instead.",
                            target_id=target_id,
                        )
                    used_tips = self.store.count_allowed_messages(
                        run_id=run_id,
                        kind="tactical-tip",
                        from_member_id=from_member_id,
                        conn=conn,
                    )
                    if used_tips >= 1:
                        return reject(
                            f"Observer '{from_member_id}' reached tactical-tip cap (1 per observer). "
                            "Record additional findings via team_retro instead.",
                            target_id=target_id,
                        )
                    recommended_mode = "queue"
                    round_count = used_tips + 1
                    remaining_rounds = 0
                elif kind == "tactical-tip":
                    return reject(
                        f"Only role 'observer' may send kind='tactical-tip' to senior-engineer (got '{sender_role}').",
                        target_id=target_id,
                    )
                elif kind not in WORKER_TO_SE_KINDS:
                    return reject(
                        f"{sender_role} -> senior-engineer only allows kinds {sorted(WORKER_TO_SE_KINDS)} (got '{kind}').",
                        target_id=target_id,
                    )
                else:
                    recommended_mode = "queue"

            elif sender_role == "builder" and target_role == "builder":
                if from_member_id == target_id:
                    return reject("A builder cannot send a contract-update to itself.", target_id=target_id)
                if kind != "contract-update":
                    return reject(
                        f"builder -> builder only allows kind 'contract-update' (got '{kind}').",
                        target_id=target_id,
                    )
                if sender["waveNumber"] is None or sender["waveNumber"] != target["waveNumber"]:
                    return reject(
                        "builder -> builder contract-update is only allowed within the same wave.",
                        target_id=target_id,
                    )
                if target["status"] != "working":
                    return reject(
                        f"Sibling builder '{target_id}' already has status '{target['status']}' (not working). "
                        "Do not wake finished builders; keep the updated contract recorded on the Team Board "
                        "for the Wave Integrator to reconcile at merge.",
                        target_id=target_id,
                    )
                cap = int(run["maxPeerContractRounds"])
                used = self.store.count_allowed_messages(
                    run_id=run_id,
                    wave_number=int(sender["waveNumber"]),
                    kind="contract-update",
                    pair_unordered=(from_member_id, target_id),
                    conn=conn,
                )
                if used >= cap:
                    return reject(
                        f"Builder pair ({from_member_id}, {target_id}) reached contract-update cap ({cap}) in Wave {sender['waveNumber']}. "
                        "Escalate contract alignment to senior-engineer.",
                        target_id=target_id,
                    )
                recommended_mode = "steer"
                round_count = used + 1
                remaining_rounds = cap - round_count

            elif sender_role == "reviewer" and target_role == "integrator":
                return reject(
                    "Direct reviewer -> integrator messaging is disabled to avoid wakeup races; "
                    "send 'review-blocking' to role='senior-engineer' instead so SE can apply trivial fixes "
                    "directly or dispatch a directive to the integrator.",
                    target_id=target_id,
                )

            else:
                return reject(
                    f"Message edge {sender_role} -> {target_role} (kind='{kind}') is not permitted by Team Board policy.",
                    target_id=target_id,
                )

            msg = self.store.log_message(
                run_id=run_id,
                wave_number=wave_num,
                from_member_id=from_member_id,
                to_member_id=target_id,
                kind=kind,
                summary=summary,
                details=details,
                allowed=True,
                conn=conn,
            )
            wave_label = str(wave_num) if wave_num is not None else "0"
            envelope_lines = [
                f"[Team Board · {run_id} · Wave {wave_label} · {kind}] from {from_member_id} ({sender_role}) | msg={msg['messageId']}",
                f"Summary: {summary}",
            ]
            if details:
                envelope_lines.append(details)

            result: dict[str, Any] = {
                "allowed": True,
                "messageId": msg["messageId"],
                "targetMemberId": target_id,
                "targetThreadId": target["threadId"],
                "recommendedMode": recommended_mode,
                "formattedEnvelope": "\n".join(envelope_lines),
            }
            if round_count is not None:
                result["roundCount"] = round_count
                result["remainingRounds"] = remaining_rounds
            return result

    def manage_backlog(
        self,
        *,
        run_id: str,
        action: str,
        actor_member_id: str | None = None,
        wave_number: int | None = None,
        reported_by: str | None = None,
        severity: str | None = None,
        files: list[str] | None = None,
        summary: str | None = None,
        suggested_fix: str | None = None,
        issue_id: str | None = None,
        status: str | None = None,
        resolution_note: str | None = None,
    ) -> dict[str, Any]:
        if action == "log":
            if severity not in VALID_ISSUE_SEVERITIES:
                raise TeamBoardError(
                    "invalid_argument",
                    f"Invalid severity '{severity}'. Valid severities: {sorted(VALID_ISSUE_SEVERITIES)}.",
                )
            if wave_number is None or not reported_by or not summary:
                raise TeamBoardError(
                    "invalid_argument",
                    "action='log' requires waveNumber, reportedBy, and summary.",
                )
            with self.store.transaction() as conn:
                run = self.store.get_run(run_id, conn=conn)
                _ensure_run_open(run)
                reporter = self.store.get_member(run_id, reported_by, conn=conn)
                if reporter["status"] == "retired":
                    raise TeamBoardError(
                        "retired",
                        f"Member '{reported_by}' is retired and cannot log backlog issues.",
                    )
                if reporter["status"] == "failed":
                    raise TeamBoardError(
                        "forbidden",
                        f"Member '{reported_by}' has status 'failed' and cannot log backlog issues.",
                    )
                issue = self.store.log_issue(
                    run_id=run_id,
                    wave_number=int(wave_number),
                    reported_by=reported_by,
                    severity=severity,
                    files=list(files or []),
                    summary=summary,
                    suggested_fix=suggested_fix,
                    conn=conn,
                )
            return {"action": "log", "issue": issue}

        if action == "list":
            if status is not None and status not in VALID_ISSUE_STATUSES:
                raise TeamBoardError(
                    "invalid_argument",
                    f"Invalid status filter '{status}'. Valid statuses: {sorted(VALID_ISSUE_STATUSES)}.",
                )
            issues = self.store.list_issues(run_id, status=status)
            return {"action": "list", "issues": issues}

        if action == "update":
            if not issue_id or not status:
                raise TeamBoardError(
                    "invalid_argument",
                    "action='update' requires issueId and status.",
                )
            if status not in VALID_ISSUE_STATUSES:
                raise TeamBoardError(
                    "invalid_argument",
                    f"Invalid issue status '{status}'. Valid statuses: {sorted(VALID_ISSUE_STATUSES)}.",
                )
            if status in {"accepted-risk", "wontfix"} and (resolution_note is None or not resolution_note.strip()):
                raise TeamBoardError(
                    "invalid_argument",
                    f"Status '{status}' requires a non-empty resolutionNote explaining the rationale.",
                )
            with self.store.transaction() as conn:
                run = self.store.get_run(run_id, conn=conn)
                _ensure_run_open(run)
                if actor_member_id is not None:
                    actor = self.store.get_member(run_id, actor_member_id, conn=conn)
                    if actor["status"] == "retired":
                        raise TeamBoardError(
                            "retired",
                            f"Actor '{actor_member_id}' is retired and cannot update backlog issues.",
                        )
                    if actor["status"] == "failed":
                        raise TeamBoardError(
                            "forbidden",
                            f"Actor '{actor_member_id}' has status 'failed' and cannot update backlog issues.",
                        )
                    if actor["role"] not in BACKLOG_TRIAGE_ROLES:
                        raise TeamBoardError(
                            "forbidden",
                            f"Role '{actor['role']}' is not authorized to update backlog issues "
                            f"(allowed: {sorted(BACKLOG_TRIAGE_ROLES)}).",
                        )
                issue = self.store.update_issue(
                    run_id=run_id,
                    issue_id=issue_id,
                    status=status,
                    resolution_note=resolution_note,
                    conn=conn,
                )
            return {"action": "update", "issue": issue}

        raise TeamBoardError(
            "invalid_argument",
            f"Unknown backlog action '{action}'. Valid actions: 'log', 'list', 'update'.",
        )

    def manage_retro(
        self,
        *,
        action: str,
        run_id: str | None = None,
        actor_member_id: str | None = None,
        wave_number: int | None = None,
        subject_role: str | None = None,
        subject_model: str | None = None,
        lens: str | None = None,
        scope: str | None = None,
        severity: str | None = None,
        rule_coverage: str | None = None,
        summary: str | None = None,
        evidence: list[str] | None = None,
        suspected_source: str | None = None,
        tactical_tip: str | None = None,
        candidate_fix: str | None = None,
        event_id: str | None = None,
        status: str | None = None,
        resolution_note: str | None = None,
        project_root: str | None = None,
        limit: int | None = None,
        include_run_metrics: bool = True,
        include_global: bool = True,
    ) -> dict[str, Any]:
        if action == "log":
            if not run_id or not actor_member_id or not lens or not lens.strip() or not summary or not summary.strip():
                raise TeamBoardError(
                    "invalid_argument",
                    "action='log' requires runId, actorMemberId, lens, and summary.",
                )
            if subject_role not in VALID_RETRO_SUBJECT_ROLES:
                raise TeamBoardError(
                    "invalid_argument",
                    f"Invalid subjectRole '{subject_role}'. Valid subject roles: {sorted(VALID_RETRO_SUBJECT_ROLES)}.",
                )
            if scope not in VALID_RETRO_SCOPES:
                raise TeamBoardError(
                    "invalid_argument",
                    f"Invalid scope '{scope}'. Valid scopes: {sorted(VALID_RETRO_SCOPES)}.",
                )
            if severity not in VALID_RETRO_SEVERITIES:
                raise TeamBoardError(
                    "invalid_argument",
                    f"Invalid severity '{severity}'. Valid severities: {sorted(VALID_RETRO_SEVERITIES)}.",
                )
            if rule_coverage not in VALID_RULE_COVERAGES:
                raise TeamBoardError(
                    "invalid_argument",
                    f"Invalid ruleCoverage '{rule_coverage}'. Valid values: {sorted(VALID_RULE_COVERAGES)}.",
                )
            with self.store.transaction() as conn:
                run = self.store.get_run(run_id, conn=conn)
                if run["waveStage"] == "aborted":
                    _ensure_run_open(run)
                actor = self.store.get_member(run_id, actor_member_id, conn=conn)
                if actor["status"] == "retired":
                    raise TeamBoardError(
                        "retired",
                        f"Member '{actor_member_id}' is retired and cannot log retro events.",
                    )
                if actor["status"] == "failed":
                    raise TeamBoardError(
                        "forbidden",
                        f"Member '{actor_member_id}' has status 'failed' and cannot log retro events.",
                    )
                event = self.store.log_friction_event(
                    run_id=run_id,
                    reporter_member_id=actor_member_id,
                    subject_role=subject_role,
                    lens=lens.strip().lower(),
                    scope=scope,
                    severity=severity,
                    rule_coverage=rule_coverage,
                    summary=summary.strip(),
                    wave_number=wave_number,
                    subject_model=subject_model.strip() if isinstance(subject_model, str) and subject_model.strip() else None,
                    evidence=list(evidence or []),
                    suspected_source=suspected_source.strip() if isinstance(suspected_source, str) and suspected_source.strip() else None,
                    tactical_tip=tactical_tip.strip() if isinstance(tactical_tip, str) and tactical_tip.strip() else None,
                    candidate_fix=candidate_fix.strip() if isinstance(candidate_fix, str) and candidate_fix.strip() else None,
                    conn=conn,
                )
            return {"action": "log", "event": event}

        if action == "list":
            if not run_id:
                raise TeamBoardError("invalid_argument", "action='list' requires runId.")
            if scope is not None and scope not in VALID_RETRO_SCOPES:
                raise TeamBoardError(
                    "invalid_argument",
                    f"Invalid scope filter '{scope}'. Valid scopes: {sorted(VALID_RETRO_SCOPES)}.",
                )
            if severity is not None and severity not in VALID_RETRO_SEVERITIES:
                raise TeamBoardError(
                    "invalid_argument",
                    f"Invalid severity filter '{severity}'. Valid severities: {sorted(VALID_RETRO_SEVERITIES)}.",
                )
            if status is not None and status not in VALID_RETRO_STATUSES:
                raise TeamBoardError(
                    "invalid_argument",
                    f"Invalid status filter '{status}'. Valid statuses: {sorted(VALID_RETRO_STATUSES)}.",
                )
            events = self.store.list_friction_events(
                run_id,
                wave_number=wave_number,
                scope=scope,
                severity=severity,
                status=status,
                lens=lens,
            )
            return {"action": "list", "events": events}

        if action == "history":
            if scope is not None and scope not in VALID_RETRO_SCOPES:
                raise TeamBoardError(
                    "invalid_argument",
                    f"Invalid scope filter '{scope}'. Valid scopes: {sorted(VALID_RETRO_SCOPES)}.",
                )
            if status is not None and status not in VALID_RETRO_STATUSES:
                raise TeamBoardError(
                    "invalid_argument",
                    f"Invalid status filter '{status}'. Valid statuses: {sorted(VALID_RETRO_STATUSES)}.",
                )
            history = self.store.query_friction_history(
                run_id=run_id,
                project_root=project_root,
                scope=scope,
                lens=lens,
                status=status,
                limit=limit if limit is not None else 50,
                include_run_metrics=include_run_metrics,
                include_global=include_global,
            )
            return {"action": "history", **history}

        if action == "update":
            if not event_id or not status:
                raise TeamBoardError(
                    "invalid_argument",
                    "action='update' requires eventId and status.",
                )
            if status not in VALID_RETRO_STATUSES:
                raise TeamBoardError(
                    "invalid_argument",
                    f"Invalid retro status '{status}'. Valid statuses: {sorted(VALID_RETRO_STATUSES)}.",
                )
            if status in {"addressed", "dismissed"} and (resolution_note is None or not resolution_note.strip()):
                raise TeamBoardError(
                    "invalid_argument",
                    f"Status '{status}' requires a non-empty resolutionNote explaining the disposition.",
                )
            with self.store.transaction() as conn:
                existing = self.store.get_friction_event(event_id, conn=conn)
                if run_id is not None and run_id != existing["runId"]:
                    raise TeamBoardError(
                        "forbidden",
                        f"Friction event '{event_id}' belongs to run '{existing['runId']}', not '{run_id}'.",
                    )
                if actor_member_id is not None:
                    target_run_id = existing["runId"]
                    run = self.store.get_run(target_run_id, conn=conn)
                    if run["waveStage"] == "aborted":
                        _ensure_run_open(run)
                    actor = self.store.get_member(target_run_id, actor_member_id, conn=conn)
                    if actor["status"] == "retired":
                        raise TeamBoardError(
                            "retired",
                            f"Actor '{actor_member_id}' is retired and cannot update retro events.",
                        )
                    if actor["status"] == "failed":
                        raise TeamBoardError(
                            "forbidden",
                            f"Actor '{actor_member_id}' has status 'failed' and cannot update retro events.",
                        )
                    if actor["role"] not in RETRO_TRIAGE_ROLES:
                        raise TeamBoardError(
                            "forbidden",
                            f"Role '{actor['role']}' is not authorized to update retro events "
                            f"(allowed: {sorted(RETRO_TRIAGE_ROLES)}).",
                        )
                updated = self.store.update_friction_event(
                    event_id=event_id,
                    status=status,
                    resolution_note=resolution_note.strip() if isinstance(resolution_note, str) else None,
                    conn=conn,
                )
            return {"action": "update", "event": updated}

        raise TeamBoardError(
            "invalid_argument",
            f"Unknown retro action '{action}'. Valid actions: 'log', 'list', 'history', 'update'.",
        )

    def wave_transition(
        self,
        *,
        run_id: str,
        actor_member_id: str,
        action: str,
        wave_number: int | None = None,
        title: str | None = None,
        base_commit: str | None = None,
        merged_commit: str | None = None,
        end_commit: str | None = None,
        final_commit: str | None = None,
        summary: str | None = None,
    ) -> dict[str, Any]:
        if action not in VALID_WAVE_ACTIONS:
            raise TeamBoardError(
                "invalid_argument",
                f"Unknown wave action '{action}'. Valid actions: {sorted(VALID_WAVE_ACTIONS)}.",
            )

        with self.store.transaction() as conn:
            run = self.store.get_run(run_id, conn=conn)
            actor = self.store.get_member(run_id, actor_member_id, conn=conn)
            if actor["status"] == "retired":
                raise TeamBoardError("retired", f"Actor '{actor_member_id}' is retired.")
            if actor["status"] == "failed":
                raise TeamBoardError(
                    "forbidden",
                    f"Actor '{actor_member_id}' has status 'failed' and cannot transition waves.",
                )

            if action == "abort-run":
                if actor["role"] not in {"senior-engineer", "product-owner"}:
                    raise TeamBoardError(
                        "forbidden",
                        "Only senior-engineer or product-owner may abort a run.",
                    )
            else:
                if actor["role"] != "senior-engineer":
                    raise TeamBoardError(
                        "forbidden",
                        f"Only senior-engineer may call wave action '{action}' (actor role: '{actor['role']}').",
                    )

            stage = run["waveStage"]
            current_wave = int(run["currentWave"])

            if action == "abort-run":
                if stage in {"completed", "aborted"}:
                    raise TeamBoardError(
                        "invalid_transition",
                        f"Cannot abort run already in terminal stage '{stage}'.",
                    )
                self.store.close_run_members(run_id, target_status="retired", conn=conn)
                updated = self.store.update_run_state(run_id=run_id, wave_stage="aborted", conn=conn)
                return {
                    "action": action,
                    "waveStage": updated["waveStage"],
                    "currentWave": updated["currentWave"],
                    "summary": summary,
                }

            if action == "open-wave":
                if stage != "planning":
                    raise TeamBoardError(
                        "invalid_transition",
                        f"Cannot open-wave from stage '{stage}' (must be 'planning').",
                    )
                expected_wave = current_wave if current_wave >= 1 else 1
                target_wave = int(wave_number) if wave_number is not None else expected_wave
                if target_wave != expected_wave:
                    raise TeamBoardError(
                        "invalid_transition",
                        f"open-wave waveNumber={target_wave} does not match expected next wave {expected_wave}.",
                    )
                wave = self.store.upsert_wave(
                    run_id=run_id,
                    wave_number=target_wave,
                    title=title,
                    base_commit=base_commit,
                    status="open",
                    conn=conn,
                )
                updated = self.store.update_run_state(
                    run_id=run_id,
                    current_wave=target_wave,
                    wave_stage="building",
                    conn=conn,
                )
                return {
                    "action": action,
                    "waveNumber": target_wave,
                    "waveStage": updated["waveStage"],
                    "wave": wave,
                }

            if action == "start-integration":
                if stage != "building":
                    raise TeamBoardError(
                        "invalid_transition",
                        f"Cannot start-integration from stage '{stage}' (must be 'building').",
                    )
                target_wave = int(wave_number) if wave_number is not None else current_wave
                if target_wave != current_wave:
                    raise TeamBoardError(
                        "invalid_transition",
                        f"start-integration waveNumber={target_wave} does not match active currentWave={current_wave}.",
                    )
                wave = self.store.upsert_wave(
                    run_id=run_id,
                    wave_number=target_wave,
                    status="integrating",
                    conn=conn,
                )
                updated = self.store.update_run_state(
                    run_id=run_id,
                    wave_stage="integrating",
                    conn=conn,
                )
                return {
                    "action": action,
                    "waveNumber": target_wave,
                    "waveStage": updated["waveStage"],
                    "wave": wave,
                }

            if action == "start-review":
                if stage not in {"integrating", "building"}:
                    raise TeamBoardError(
                        "invalid_transition",
                        f"Cannot start-review from stage '{stage}' (must be 'integrating' or 'building').",
                    )
                target_wave = int(wave_number) if wave_number is not None else current_wave
                if target_wave != current_wave:
                    raise TeamBoardError(
                        "invalid_transition",
                        f"start-review waveNumber={target_wave} does not match active currentWave={current_wave}.",
                    )
                wave = self.store.upsert_wave(
                    run_id=run_id,
                    wave_number=target_wave,
                    merged_commit=merged_commit,
                    status="reviewing",
                    conn=conn,
                )
                updated = self.store.update_run_state(
                    run_id=run_id,
                    wave_stage="reviewing",
                    conn=conn,
                )
                return {
                    "action": action,
                    "waveNumber": target_wave,
                    "waveStage": updated["waveStage"],
                    "wave": wave,
                }

            if action == "reset-wave":
                if stage != "reviewing":
                    raise TeamBoardError(
                        "invalid_transition",
                        f"Cannot reset-wave from stage '{stage}' (must be 'reviewing').",
                    )
                target_wave = int(wave_number) if wave_number is not None else current_wave
                if target_wave != current_wave:
                    raise TeamBoardError(
                        "invalid_transition",
                        f"reset-wave waveNumber={target_wave} does not match active currentWave={current_wave}.",
                    )
                retired_ids = self.store.retire_wave_members(run_id, target_wave, conn=conn)
                wave = self.store.upsert_wave(
                    run_id=run_id,
                    wave_number=target_wave,
                    end_commit=end_commit,
                    status="reset",
                    conn=conn,
                )
                updated = self.store.update_run_state(
                    run_id=run_id,
                    current_wave=target_wave + 1,
                    wave_stage="planning",
                    conn=conn,
                )
                return {
                    "action": action,
                    "waveNumber": target_wave,
                    "nextWave": updated["currentWave"],
                    "waveStage": updated["waveStage"],
                    "retiredMemberIds": retired_ids,
                    "endCommit": wave["endCommit"],
                    "summary": summary,
                }

            if action == "start-cleanup":
                if stage != "planning":
                    raise TeamBoardError(
                        "invalid_transition",
                        f"Cannot start-cleanup from stage '{stage}' (must be 'planning').",
                    )
                updated = self.store.update_run_state(run_id=run_id, wave_stage="cleanup", conn=conn)
                return {"action": action, "waveStage": updated["waveStage"], "summary": summary}

            if action == "start-verify":
                if stage not in {"cleanup", "planning"}:
                    raise TeamBoardError(
                        "invalid_transition",
                        f"Cannot start-verify from stage '{stage}' (must be 'cleanup' or 'planning').",
                    )
                updated = self.store.update_run_state(run_id=run_id, wave_stage="verifying", conn=conn)
                return {"action": action, "waveStage": updated["waveStage"], "summary": summary}

            if action == "complete-run":
                if stage not in {"verifying", "cleanup"} and not (stage == "planning" and current_wave >= 2):
                    raise TeamBoardError(
                        "invalid_transition",
                        f"Cannot complete-run from stage '{stage}' (must be 'verifying', 'cleanup', or 'planning' after a completed wave).",
                    )
                open_issues = self.store.list_issues(run_id, status="open", conn=conn)
                if open_issues:
                    open_ids = ", ".join(issue["issueId"] for issue in open_issues)
                    raise TeamBoardError(
                        "open_backlog",
                        f"Cannot complete-run with {len(open_issues)} open backlog issue(s) ({open_ids}). "
                        "Triage every open issue via team_backlog(action='update') to 'fixed', 'accepted-risk', "
                        "or 'wontfix' (with resolutionNote) before completing the run.",
                    )
                unverified_delta: dict[str, Any] | None = None
                clean_final_commit = final_commit.strip() if isinstance(final_commit, str) and final_commit.strip() else None
                if clean_final_commit:
                    latest_verifier = self.store.find_latest_verifier_with_sha(run_id, conn=conn)
                    if latest_verifier is not None and not _commits_match(
                        clean_final_commit,
                        str(latest_verifier["headSha"]),
                    ):
                        unverified_delta = {
                            "finalCommit": clean_final_commit,
                            "latestVerifierMemberId": latest_verifier["memberId"],
                            "latestVerifierHeadSha": latest_verifier["headSha"],
                            "warning": (
                                f"finalCommit '{clean_final_commit}' differs from latest verifier "
                                f"'{latest_verifier['memberId']}' headSha '{latest_verifier['headSha']}'. "
                                "Disclose post-verification commits in final-report (and re-verify if behavior changed)."
                            ),
                        }
                self.store.close_run_members(run_id, target_status="done", conn=conn)
                updated = self.store.update_run_state(run_id=run_id, wave_stage="completed", conn=conn)
                result: dict[str, Any] = {
                    "action": action,
                    "waveStage": updated["waveStage"],
                    "summary": summary,
                }
                if clean_final_commit:
                    result["finalCommit"] = clean_final_commit
                if unverified_delta is not None:
                    result["unverifiedCommitDelta"] = unverified_delta
                return result

            raise TeamBoardError("invalid_argument", f"Unhandled wave action '{action}'.")
