"""Tests for streamlined validate-model-questions.py backed by config/models.json."""
import importlib.util
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "validate-model-questions.py"
spec = importlib.util.spec_from_file_location("validate_model_questions", SCRIPT)
mod = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = mod
spec.loader.exec_module(mod)
validate = mod.validate
resolve_selection = mod.resolve_selection
validate_submitted_selection = mod.validate_submitted_selection

ROUTES_ALL = {
    "claudeAgent/claude-haiku-5-5": {"providerInstanceId": "claudeAgent", "model": "claude-haiku-5-5"},
    "claudeAgent/claude-sonnet-5-5": {"providerInstanceId": "claudeAgent", "model": "claude-sonnet-5-5"},
    "claudeAgent/claude-opus-5-5": {"providerInstanceId": "claudeAgent", "model": "claude-opus-5-5"},
    "codex/gpt-6-luna": {"providerInstanceId": "codex", "model": "gpt-6-luna"},
    "codex/gpt-6.1-terra": {"providerInstanceId": "codex", "model": "gpt-6.1-terra"},
    "codex/gpt-6.1-sol": {"providerInstanceId": "codex", "model": "gpt-6.1-sol"},
    "antigravity/gemini-4-neon": {"providerInstanceId": "antigravity", "model": "gemini-4-neon"},
    "antigravity/claude-sonnet-5-5": {"providerInstanceId": "antigravity", "model": "claude-sonnet-5-5"},
    "antigravity/claude-opus-5-5": {"providerInstanceId": "antigravity", "model": "claude-opus-5-5"},
    "opencode/opencode-go/deepseek-v4.1-flash": {"providerInstanceId": "opencode", "model": "opencode-go/deepseek-v4.1-flash"},
    "opencode/opencode-go/kimi-k3.1-pro": {"providerInstanceId": "opencode", "model": "opencode-go/kimi-k3.1-pro"},
}

FAMILY_ORDER = ("anthropic", "codex", "antigravity")
FAMILY_LABELS = {
    "anthropic": "Anthropic",
    "codex": "Codex",
    "antigravity": "Antigravity",
    "opencode": "OpenCode",
}
ALL_FAMILIES = (*FAMILY_ORDER, "opencode")

PRESET_LABELS = {
    "economy": "Economy — Workhorse builder · Workhorse reviewer",
    "workhorse-mid-review": "Workhorse + Mid Review — Workhorse builder · Mid reviewer",
    "balanced": "Balanced — Mid builder · Mid reviewer",
    "high-assurance": "High-Assurance — Mid builder · High reviewer",
}


def _family_q(qid, recommended, families=FAMILY_ORDER):
    opts = [
        {"id": fid, "label": FAMILY_LABELS[fid] + (" (Recommended)" if fid == recommended else "")}
        for fid in families
    ]
    return {
        "id": qid,
        "title": f"{qid} — {FAMILY_LABELS[recommended]} (Recommended)",
        "options": opts,
    }


def _standard_payload(
    strategy="Standard",
    builder_fam="anthropic",
    reviewer_fam="codex",
    tier_preset="balanced",
    verifier_surface="browser",
    routes=None,
    families=ALL_FAMILIES,
    proposal_shown=True,
    max_options=4,
):
    if verifier_surface == "desktop":
        v_opts = [
            {
                "id": "approve-codex",
                "label": "Approve — includes COMPUTER USE for V3 — Verifier: codex/gpt-6-luna (Recommended)",
                "providerInstanceId": "codex",
                "model": "gpt-6-luna",
            },
            {"id": "adjust", "label": "Adjust verification scope"},
            {"id": "skip", "label": "Skip live verification"},
        ]
    else:
        v_opts = [
            {
                "id": "approve-haiku",
                "label": "Approve — Verifier: claudeAgent/claude-haiku-5-5 (Recommended)",
                "providerInstanceId": "claudeAgent",
                "model": "claude-haiku-5-5",
            },
            {
                "id": "approve-luna",
                "label": "Approve — Verifier: codex/gpt-6-luna",
                "providerInstanceId": "codex",
                "model": "gpt-6-luna",
            },
            {"id": "adjust", "label": "Adjust verification scope"},
            {"id": "skip", "label": "Skip live verification"},
        ]

    questions = [
        {
            "id": "strategy",
            "title": "Execution strategy",
            "options": [
                {"id": "simple", "label": "Simple"},
                {"id": "standard", "label": "Standard — low uncertainty, low coupling (Recommended)"},
                {"id": "checkpointed-risk", "label": "Checkpointed — risk boundaries"},
                {"id": "checkpointed-slices", "label": "Checkpointed — vertical slices"},
            ],
        },
        _family_q("builderFamily", builder_fam, families=families),
        _family_q("reviewerFamily", reviewer_fam, families=families),
        {
            "id": "tierPreset",
            "title": f"Model tier — {PRESET_LABELS[tier_preset]} (Recommended)",
            "options": [
                {
                    "id": pid,
                    "label": PRESET_LABELS[pid] + (" (Recommended)" if pid == tier_preset else ""),
                }
                for pid in ("economy", "workhorse-mid-review", "balanced", "high-assurance")
            ],
        },
        {"id": "verification", "title": "Behavioral verification", "options": v_opts},
        {
            "id": "modifiers",
            "title": "Optional modifiers",
            "options": [
                {"id": "none", "label": "None"},
                {"id": "recommended-set", "label": "Recommended set (probe-first, arbiter: antigravity/gemini-4-neon) (Recommended)"},
                {"id": "probe-first", "label": "probe-first"},
                {"id": "reproduce-first", "label": "reproduce-first"},
            ],
        },
    ]
    questions.append(_run_mode_q())
    payload = {
        "strategy": strategy,
        "questions": questions,
        "recommendations": {
            "builderFamily": builder_fam,
            "reviewerFamily": reviewer_fam,
            "tierPreset": tier_preset,
        },
        "availableRoutes": ROUTES_ALL if routes is None else routes,
        "unavailableCombinations": ["opencode/high"],
        "lockedAxes": [],
        "pendingAxes": [],
        "verifierSurface": verifier_surface,
        "maxOptions": max_options,
    }
    if proposal_shown is not None:
        payload["verificationProposalShown"] = proposal_shown
    if verifier_surface == "desktop":
        payload["desktopChecks"] = [
            {
                "id": "V3",
                "reasonCategory": "os-level-ui",
                "browserNotViableReason": "Tray icon context menu is OS UI; not rendered in a browser tab.",
            }
        ]
    return payload


def _run_mode_q():
    return {
        "id": "runMode",
        "title": "How should the orchestrator handle issues during this run?",
        "options": [
            {"id": "observe", "label": "Observe — log issues and write a retro (Recommended)"},
            {"id": "off", "label": "Off — standard execution"},
            {"id": "guided", "label": "Guided — correct issues and write a retro"},
        ],
    }


def _commit_policy_q(recommended="none"):
    labels = {
        "none": "None — nobody commits",
        "after-review": "After review — orchestrator commits after each gate",
        "after-plan": "After plan — orchestrator commits once at end",
    }
    return {
        "id": "commitPolicy",
        "title": "Commit policy",
        "options": [
            {
                "id": cid,
                "label": labels[cid] + (" (Recommended)" if cid == recommended else ""),
            }
            for cid in ("none", "after-review", "after-plan")
        ],
    }


def _simple_payload():
    return {
        "strategy": "Simple",
        "questions": [
            {
                "id": "strategy",
                "title": "Execution strategy",
                "options": [
                    {"id": "simple", "label": "Simple — isolated edit (Recommended)"},
                    {"id": "standard", "label": "Standard"},
                    {"id": "checkpointed-risk", "label": "Checkpointed — risk boundaries"},
                    {"id": "checkpointed-slices", "label": "Checkpointed — vertical slices"},
                ],
            },
            _family_q("builderFamily", "anthropic", families=ALL_FAMILIES),
            {
                "id": "tierPreset",
                "title": "Builder tier — Workhorse (Recommended)",
                "options": [
                    {"id": "workhorse", "label": "Workhorse — Haiku / Luna / Gemini 4 Neon / DeepSeek Pro (Recommended)"},
                    {"id": "mid", "label": "Mid — Sonnet / Terra / Sonnet / Kimi"},
                    {"id": "high", "label": "High — Opus / Sol / Opus"},
                ],
            },
            _run_mode_q(),
        ],
        "recommendations": {"builderFamily": "anthropic", "tierPreset": "workhorse"},
        "availableRoutes": ROUTES_ALL,
        "unavailableCombinations": ["opencode/high"],
        "lockedAxes": [],
        "pendingAxes": [],
        "maxOptions": 4,
    }


def test_accepts_streamlined_standard_card_with_fixed_family_order():
    payload = _standard_payload(
        builder_fam="antigravity",
        reviewer_fam="codex",
        tier_preset="workhorse-mid-review",
    )
    assert validate(payload) == []


def test_rejects_reordered_family_options():
    payload = _standard_payload(builder_fam="codex")
    bq = payload["questions"][1]
    bq["options"] = [bq["options"][1], bq["options"][0], bq["options"][2], bq["options"][3]]
    errors = validate(payload)
    assert any("fixed canonical order" in e for e in errors)


def test_accepts_run_mode_as_last_axis_on_each_strategy():
    for strategy in ("Standard", "Checkpointed — risk boundaries", "Checkpointed — vertical slices"):
        payload = _standard_payload(strategy=strategy)
        assert validate(payload) == []


def test_rejects_missing_or_malformed_run_mode():
    payload = _standard_payload()
    run_mode = payload["questions"].pop()
    assert any("axis order mismatch" in e and "runMode" in e for e in validate(payload))
    payload["questions"].append(run_mode)
    options = payload["questions"][-1]["options"]
    options[0], options[1] = options[1], options[0]
    assert any("runMode: expected canonical option IDs" in e for e in validate(payload))
    options[0], options[1] = options[1], options[0]
    options[0]["label"] = "Observe — log issues and write a retro"
    options[1]["label"] = "Off — standard execution (Recommended)"
    assert any("runMode: only Observe" in e for e in validate(payload))
    options[0]["label"] = "Observe — log issues and write a retro (Recommended)"
    options[1]["label"] = "Off — standard execution"
    options[-1]["label"] += " (Recommended)"
    assert any("runMode: only Observe" in e for e in validate(payload))


def test_omits_already_locked_or_pending_run_mode():
    for state in ("lockedAxes", "pendingAxes"):
        payload = _standard_payload()
        run_mode = payload["questions"].pop()
        payload[state].append("runMode")
        assert validate(payload) == []
        payload["questions"].append(run_mode)
        assert any("runMode" in e for e in validate(payload))


def test_accepts_mode_only_after_the_other_axes_lock():
    payload = _standard_payload()
    run_mode = payload["questions"].pop()
    payload["lockedAxes"] = [question["id"] for question in payload["questions"]]
    payload["questions"] = [run_mode]
    assert validate(payload) == []


def test_accepts_simple_card_with_run_mode_and_no_review_axes():
    payload = {
        "strategy": "Simple",
        "questions": [
            {
                "id": "strategy",
                "title": "Execution strategy",
                "options": [
                    {"id": "simple", "label": "Simple — isolated edit (Recommended)"},
                    {"id": "standard", "label": "Standard"},
                    {"id": "checkpointed-risk", "label": "Checkpointed — risk boundaries"},
                    {"id": "checkpointed-slices", "label": "Checkpointed — vertical slices"},
                ],
            },
            _family_q("builderFamily", "anthropic", families=ALL_FAMILIES),
            {
                "id": "tierPreset",
                "title": "Builder tier — Workhorse (Recommended)",
                "options": [
                    {"id": "workhorse", "label": "Workhorse — Haiku / Luna / Gemini 4 Neon / DeepSeek Pro (Recommended)"},
                    {"id": "mid", "label": "Mid — Sonnet / Terra / Sonnet / Kimi"},
                    {"id": "high", "label": "High — Opus / Sol / Opus"},
                ],
            },
        ],
        "recommendations": {"builderFamily": "anthropic", "tierPreset": "workhorse"},
        "availableRoutes": ROUTES_ALL,
        "unavailableCombinations": ["opencode/high"],
        "lockedAxes": [],
        "pendingAxes": [],
        "maxOptions": 4,
    }
    payload["questions"].append(_run_mode_q())
    assert validate(payload) == []


def test_rejects_dead_reviewer_or_verification_on_simple():
    payload = _standard_payload(strategy="Simple")
    errors = validate(payload)
    assert any("Simple strategy must omit 'reviewerFamily'" in e for e in errors)
    assert any("Simple strategy must omit 'verification'" in e for e in errors)


def test_rejects_max_or_custom_slot_in_tier_preset():
    payload = _standard_payload()
    tq = payload["questions"][3]
    tq["options"][-1] = {"id": "max", "label": "Max"}
    errors = validate(payload)
    assert any("max" in e for e in errors)


def test_desktop_verification_requires_exact_desktop_route_luna():
    payload = _standard_payload(verifier_surface="desktop")
    assert validate(payload) == []

    # Wrong model on codex (Sol instead of Luna) must fail
    payload_sol = _standard_payload(verifier_surface="desktop")
    payload_sol["questions"][4]["options"][0] = {
        "id": "approve-codex",
        "label": "Approve — Verifier: codex/gpt-6.1-sol (Recommended)",
        "providerInstanceId": "codex",
        "model": "gpt-6.1-sol",
    }
    errors_sol = validate(payload_sol)
    assert any("native desktop verification requires 'codex/gpt-6-luna'" in e for e in errors_sol)

    # Non-Codex option must fail
    payload_haiku = _standard_payload(verifier_surface="desktop")
    payload_haiku["questions"][4]["options"].insert(
        1,
        {
            "id": "approve-haiku",
            "label": "Approve — Verifier: claudeAgent/claude-haiku-5-5",
            "providerInstanceId": "claudeAgent",
            "model": "claude-haiku-5-5",
        },
    )
    errors_haiku = validate(payload_haiku)
    assert any("native desktop verification requires 'codex/gpt-6-luna'" in e for e in errors_haiku)


def test_desktop_surface_requires_browser_not_viable_reasons():
    missing = _standard_payload(verifier_surface="desktop")
    del missing["desktopChecks"]
    missing_errors = validate(missing)
    assert any("requires non-empty desktopChecks" in e for e in missing_errors)
    assert any("computer use is Level 3, the last verification level" in e for e in missing_errors)

    tooling = _standard_payload(verifier_surface="desktop")
    tooling["desktopChecks"][0]["reasonCategory"] = "tool-discovery"
    assert any("not a valid browser-not-viable reason" in e for e in validate(tooling))

    blank = _standard_payload(verifier_surface="desktop")
    blank["desktopChecks"][0]["browserNotViableReason"] = "  "
    assert any("browserNotViableReason must explain" in e for e in validate(blank))


def test_desktop_approve_label_must_say_computer_use_and_name_checks():
    no_cu = _standard_payload(verifier_surface="desktop")
    no_cu["questions"][4]["options"][0]["label"] = "Approve — V3 — Verifier: codex/gpt-6-luna (Recommended)"
    assert any("must contain 'COMPUTER USE'" in e for e in validate(no_cu))

    extra_check = _standard_payload(verifier_surface="desktop")
    extra_check["desktopChecks"].append(
        {"id": "V5", "reasonCategory": "native-shell-only", "browserNotViableReason": "Electron preload IPC."}
    )
    assert any("must name check IDs ['V5']" in e for e in validate(extra_check))


def test_browser_surface_needs_no_desktop_checks():
    assert validate(_standard_payload(verifier_surface="browser")) == []


def test_missing_or_false_verification_proposal_shown_fails():
    errors_false = validate(_standard_payload(proposal_shown=False))
    assert any("verificationProposalShown must be True" in e for e in errors_false)

    errors_missing = validate(_standard_payload(proposal_shown=None))
    assert any("verificationProposalShown must be True" in e for e in errors_missing)


def test_rejects_invented_strategies_missing_adjust_skip_and_duplicate_options():
    payload = _standard_payload()
    payload["questions"][0]["options"][0]["id"] = "invented-strategy"
    payload["questions"][4]["options"] = [
        o for o in payload["questions"][4]["options"] if o["id"] not in ("adjust", "skip")
    ]
    payload["questions"][5]["options"].append({"id": "none", "label": "None"})
    errors = validate(payload)
    assert any("canonical option IDs" in e for e in errors)
    assert any("must include both 'adjust' and 'skip'" in e for e in errors)
    assert any("duplicate option IDs" in e for e in errors)


def test_partial_catalog_availability_requires_declaration_and_blocks_unavailable_lock():
    partial_routes = dict(ROUTES_ALL)
    del partial_routes["antigravity/claude-sonnet-5-5"]

    payload = _standard_payload(routes=partial_routes)
    errors = validate(payload)
    assert any("partial catalog gap" in e and "antigravity/mid" in e for e in errors)

    # Declaring the unavailable combination lets the card render with a notice
    payload["unavailableCombinations"] = ["opencode/high", "antigravity/mid"]
    assert validate(payload) == []

    # Submitting the unavailable combination still fails lock validation
    lock_errors = validate_submitted_selection("antigravity", "codex", "balanced", partial_routes)
    assert any("antigravity/claude-sonnet-5-5 is unavailable" in e for e in lock_errors)


def test_resolve_selection_handles_workhorse_mid_review_and_antigravity_disambiguation():
    res = resolve_selection("anthropic", "codex", "workhorse-mid-review")
    assert res["builder"]["providerInstanceId"] == "claudeAgent"
    assert res["builder"]["model"] == "claude-haiku-5-5"
    assert res["reviewer"]["providerInstanceId"] == "codex"
    assert res["reviewer"]["model"] == "gpt-6.1-terra"

    ui_ag = resolve_selection("antigravity", "codex", "balanced")
    assert ui_ag["builder"]["providerInstanceId"] == "antigravity"
    assert ui_ag["builder"]["model"] == "claude-sonnet-5-5"
    assert ui_ag["reviewer"]["model"] == "gpt-6.1-terra"


def test_omitting_commit_policy_preserves_existing_validation():
    assert validate(_standard_payload()) == []
    assert validate(_simple_payload()) == []


def test_accepts_optional_trailing_commit_policy_on_standard_and_simple():
    std = _standard_payload()
    std["questions"].append(_commit_policy_q())
    assert validate(std) == []

    simple = _simple_payload()
    simple["questions"].append(_commit_policy_q())
    assert validate(simple) == []

    # Explicit override of recommended commit policy
    std_override = _standard_payload()
    std_override["recommendations"]["commitPolicy"] = "after-review"
    std_override["questions"].append(_commit_policy_q(recommended="after-review"))
    assert validate(std_override) == []

    # Works when runMode is already locked
    std_locked_mode = _standard_payload()
    std_locked_mode["questions"].pop()
    std_locked_mode["lockedAxes"].append("runMode")
    std_locked_mode["questions"].append(_commit_policy_q())
    assert validate(std_locked_mode) == []

    # Omitted when locked or pending, rejected if still included
    for state in ("lockedAxes", "pendingAxes"):
        p = _standard_payload()
        p[state].append("commitPolicy")
        assert validate(p) == []
        p["questions"].append(_commit_policy_q())
        assert any("commitPolicy" in e for e in validate(p))


def test_rejects_out_of_order_or_malformed_commit_policy():
    # Out of order (before runMode)
    out_of_order = _standard_payload()
    out_of_order["questions"].insert(-1, _commit_policy_q())
    errors = validate(out_of_order)
    assert any("axis order mismatch" in e and "commitPolicy" in e for e in errors)

    # Non-canonical option ID
    bad_ids = _standard_payload()
    cq = _commit_policy_q()
    cq["options"][2]["id"] = "at-end"
    bad_ids["questions"].append(cq)
    errors = validate(bad_ids)
    assert any("commitPolicy: expected canonical option IDs" in e for e in errors)

    # Duplicate option ID & exceeds maxOptions
    dup_and_over = _standard_payload(max_options=4)
    cq_dup = _commit_policy_q()
    cq_dup["options"].append({"id": "none", "label": "None extra"})
    cq_dup["options"].append({"id": "extra", "label": "Extra"})
    dup_and_over["questions"].append(cq_dup)
    errors = validate(dup_and_over)
    assert any("commitPolicy: option count" in e and "exceeds maxOptions" in e for e in errors)
    assert any("commitPolicy: duplicate option IDs" in e for e in errors)

    # Wrong default (Recommended) when recommendations.commitPolicy is omitted
    wrong_rec = _standard_payload()
    wrong_rec["questions"].append(_commit_policy_q(recommended="after-plan"))
    errors = validate(wrong_rec)
    assert any("commitPolicy: exactly one option must carry (Recommended) for 'none'" in e for e in errors)

    # Multiple (Recommended) tags
    multi_rec = _standard_payload()
    cq_multi = _commit_policy_q(recommended="none")
    cq_multi["options"][1]["label"] += " (Recommended)"
    multi_rec["questions"].append(cq_multi)
    errors = validate(multi_rec)
    assert any("commitPolicy: exactly one option must carry (Recommended) for 'none'" in e for e in errors)

    # Invalid recommendations.commitPolicy
    bad_rec = _standard_payload()
    bad_rec["recommendations"]["commitPolicy"] = "always"
    bad_rec["questions"].append(_commit_policy_q())
    errors = validate(bad_rec)
    assert any("recommendations.commitPolicy 'always' is not a valid commit policy" in e for e in errors)


def test_fallback_map_uses_ordered_valid_candidates_with_option_hygiene():
    fallback_map = mod.CONFIG["fallbackMap"]
    resolution_routes = {
        (entry["providerInstanceId"], entry["model"]): entry.get("defaultOptions", {})
        for entry in mod.CONFIG["resolution"].values()
    }
    expected_sources = {
        "claudeAgent/claude-haiku-5-5",
        "claudeAgent/claude-sonnet-5-5",
        "claudeAgent/claude-opus-5-5",
        "antigravity/claude-sonnet-5-5",
        "antigravity/claude-opus-5-5",
        "antigravity/gemini-4-neon",
        "codex/gpt-6-luna",
        "codex/gpt-6.1-terra",
        "opencode/opencode-go/deepseek-v4.1-flash",
        "opencode/opencode-go/kimi-k3.1-pro",
    }
    assert expected_sources.issubset(fallback_map.keys())

    # OpenCode-hosted same-model overflow routes (GPT-6 Luna / Haiku 5.5) are
    # fallback-only candidates, not tier resolutions; pin their exact options here.
    resolution_routes = {
        **resolution_routes,
        ("opencode", "opencode-go/gpt-6-luna"): {"variant": "t3:default"},
        ("opencode", "opencode-go/claude-haiku-5-5"): {"variant": "t3:default"},
    }

    for source, candidates in fallback_map.items():
        assert isinstance(candidates, list) and len(candidates) >= 2, f"{source}: expected ordered list"
        seen = set()
        for cand in candidates:
            provider = cand["providerInstanceId"]
            model = cand["model"]
            options = cand.get("options", {})
            assert (provider, model) in resolution_routes, f"{source} -> {provider}/{model} not in resolution"
            assert (provider, model) not in seen, f"{source}: duplicate candidate {provider}/{model}"
            seen.add((provider, model))
            assert "astra" not in model and "fable" not in model
            if provider == "opencode":
                assert set(options) <= {"variant"}, f"{source}: OpenCode accepts only 'variant', got {options}"
            assert options == resolution_routes[(provider, model)], (
                f"{source} -> {provider}/{model} options mismatch"
            )


def _five_family_world(monkeypatch):
    """Simulate a fifth live family ('aurora') so 4-slot capacity overflow stays exercised."""
    monkeypatch.setattr(mod, "FAMILY_ORDER", (*mod.FAMILY_ORDER, "aurora"), raising=False)
    monkeypatch.setattr(mod, "FAMILIES", {**mod.FAMILIES, "aurora": {"label": "Aurora"}}, raising=False)
    monkeypatch.setattr(
        mod,
        "RESOLUTION",
        {
            **mod.RESOLUTION,
            "aurora/workhorse": {
                "providerInstanceId": "aurora",
                "model": "aurora-x",
                "displayName": "Aurora X",
                "defaultOptions": {},
            },
        },
        raising=False,
    )
    FAMILY_LABELS["aurora"] = "Aurora"
    return {**ROUTES_ALL, "aurora/aurora-x": {"providerInstanceId": "aurora", "model": "aurora-x"}}


def _overflow_payload(routes, overflow=("aurora",), displayed=("anthropic", "codex", "antigravity", "opencode")):
    payload = _standard_payload(routes=routes, families=displayed, max_options=4)
    payload["unavailableCombinations"] = [*payload["unavailableCombinations"], "aurora/mid", "aurora/high"]
    if overflow is not None:
        payload["overflowFamilies"] = list(overflow)
    return payload


def test_accepts_four_live_families_when_unmapped_opencode_high_is_declared():
    assert validate(_standard_payload(builder_fam="opencode", reviewer_fam="codex", tier_preset="workhorse-mid-review")) == []


def test_undeclared_unmapped_tier_fails_cleanly():
    payload = _standard_payload()
    del payload["unavailableCombinations"]
    errors = validate(payload)
    assert any("unsupported tier gap" in e and "opencode/high" in e for e in errors)

    # A recommendation that lands on the unmapped tier reports an error instead of raising
    recommended_gap = _standard_payload(reviewer_fam="opencode", tier_preset="high-assurance")
    errors = validate(recommended_gap)
    assert any("opencode/high" in e and "recommended" in e for e in errors)


def test_submitted_opencode_high_tier_is_rejected_without_substitution():
    # Positive control: supported OpenCode tiers lock
    assert validate_submitted_selection("anthropic", "opencode", "balanced", ROUTES_ALL) == []

    reviewer_errors = validate_submitted_selection("anthropic", "opencode", "high-assurance", ROUTES_ALL)
    assert any("opencode/high" in e for e in reviewer_errors)
    builder_errors = validate_submitted_selection("opencode", None, "high", ROUTES_ALL, strategy="Simple")
    assert any("opencode/high" in e for e in builder_errors)


def test_opencode_presets_resolve_to_configured_routes_and_variants():
    flash = ("opencode", "opencode-go/deepseek-v4.1-flash", {"variant": "t3:default"})
    kimi = ("opencode", "opencode-go/kimi-k3.1-pro", {"variant": "high"})

    def _triple(route):
        return (route["providerInstanceId"], route["model"], route["options"])

    review = resolve_selection("opencode", "opencode", "workhorse-mid-review")
    assert (_triple(review["builder"]), _triple(review["reviewer"])) == (flash, kimi)
    balanced = resolve_selection("opencode", "opencode", "balanced")
    assert (_triple(balanced["builder"]), _triple(balanced["reviewer"])) == (kimi, kimi)


def test_five_family_world_requires_declared_overflow_for_four_slot_hosts(monkeypatch):
    routes = _five_family_world(monkeypatch)
    undeclared = validate(_overflow_payload(routes, overflow=None))
    assert any("capacity" in e and "overflowFamilies" in e for e in undeclared)

    assert validate(_overflow_payload(routes)) == []

    # Remaining families keep canonical order
    reordered = _overflow_payload(
        routes, overflow=("antigravity",), displayed=("aurora", "anthropic", "codex", "opencode")
    )
    assert any("fixed canonical order" in e for e in validate(reordered))


def test_rejects_hidden_recommended_unknown_over_dropped_or_needless_overflow(monkeypatch):
    routes = _five_family_world(monkeypatch)
    hidden = _overflow_payload(routes, overflow=("codex",), displayed=("anthropic", "antigravity", "opencode", "aurora"))
    assert any("must not hide recommended" in e for e in validate(hidden))

    unknown = _overflow_payload(routes, overflow=("aurora", "nope"))
    assert any("not a live family" in e for e in validate(unknown))

    over_dropped = _overflow_payload(
        routes, overflow=("aurora", "antigravity"), displayed=("anthropic", "codex", "opencode")
    )
    assert any("exactly 4" in e for e in validate(over_dropped))

    needless = _standard_payload(families=(*ALL_FAMILIES, "aurora"), max_options=5)
    needless["overflowFamilies"] = ["aurora"]
    assert any("must be empty" in e for e in validate(needless))
