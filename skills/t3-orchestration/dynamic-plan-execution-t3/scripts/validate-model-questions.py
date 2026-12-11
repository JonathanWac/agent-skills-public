"""Validate streamlined T3 lock-form descriptors and submitted locks against config/models.json.

Validates:
- Fixed canonical family order from config familyOrder: Anthropic, Codex, Antigravity, Cursor, OpenCode (omitting only
  unavailable families, or families declared in overflowFamilies when the host shows fewer options than are live).
- Exact canonical strategy IDs and unique option IDs on every question.
- Separate builderFamily and reviewerFamily questions (reviewerFamily omitted on Simple).
- 4-option tierPreset (economy, workhorse-mid-review, balanced, high-assurance) for Standard/Checkpointed,
  or 3-option tierPreset (workhorse, mid, high) for Simple. No 'max' or 'custom' card options.
- Partial catalog availability: flags advertised family/tier pairs missing from availableRoutes unless
  explicitly listed in unavailableCombinations, and validates submitted selections resolve to live routes. A family
  with no configured route for a tier is reported as an unsupported tier gap and declared the same way.
- Verification question omitted on Simple; on Standard/Checkpointed requires verificationProposalShown is True,
  required Adjust/Skip options, named provider/model IDs on Approve options, and exact desktopRequired route
  (codex/gpt-6-luna) when surface is 'desktop'.
- Desktop verification ladder: 'desktop' (Level 3, the last verification level) requires non-empty desktopChecks [{id, reasonCategory, browserNotViableReason}]
  with a valid reasonCategory, and the desktop Approve label must say 'COMPUTER USE' and name every check ID.
- Modifiers omitted on Simple; 4 single-select options on Standard/Checkpointed.
- Optional trailing commitPolicy axis (after runMode, on Simple and non-Simple cards): canonical IDs
  (none, after-review, after-plan) with one (Recommended) option (defaulting to 'none' unless overridden).
"""
import argparse
import json
import sys
from pathlib import Path

CONFIG_PATH = Path(__file__).resolve().parents[1] / "config" / "models.json"
CONFIG = json.loads(CONFIG_PATH.read_text(encoding="utf-8-sig"))

FAMILY_ORDER = tuple(CONFIG["familyOrder"])
FAMILIES = CONFIG["families"]
TIERS = CONFIG["tiers"]
TIER_ORDER = ("workhorse", "mid", "high")
TIER_PRESET_ORDER = tuple(CONFIG["tierPresetOrder"])
TIER_PRESETS = CONFIG["tierPresets"]
RESOLUTION = CONFIG["resolution"]
DESKTOP_REQUIRED = CONFIG["verifierPolicy"]["desktopRequired"]
VALID_STRATEGIES = (
    "Simple",
    "Standard",
    "Checkpointed — risk boundaries",
    "Checkpointed — vertical slices",
)
STRATEGY_OPTION_IDS = ("simple", "standard", "checkpointed-risk", "checkpointed-slices")
MODIFIER_IDS = ("none", "recommended-set", "probe-first", "reproduce-first")
COMMIT_POLICY_IDS = ("none", "after-review", "after-plan")
DESKTOP_REASON_CATEGORIES = (
    "no-localhost-renderer",
    "os-level-ui",
    "native-shell-only",
    "external-auth-or-hardware",
)


def resolve_route(family: str, tier: str) -> dict:
    key = f"{family}/{tier}"
    if key not in RESOLUTION:
        raise KeyError(f"Unknown family/tier combination: {key}")
    entry = RESOLUTION[key]
    return {
        "providerInstanceId": entry["providerInstanceId"],
        "model": entry["model"],
        "displayName": entry["displayName"],
        "options": dict(entry.get("defaultOptions", {})),
    }


def resolve_selection(
    builder_family: str,
    reviewer_family: str | None,
    tier_preset_or_tier: str,
    strategy: str = "Standard",
) -> dict:
    """Resolve submitted card selections to exact provider/model/options routes."""
    if strategy == "Simple":
        return {
            "builder": resolve_route(builder_family, tier_preset_or_tier),
            "reviewer": None,
        }
    if tier_preset_or_tier not in TIER_PRESETS:
        raise KeyError(f"Unknown tierPreset: {tier_preset_or_tier}")
    if not reviewer_family:
        raise ValueError("reviewer_family is required for non-Simple strategies")
    preset = TIER_PRESETS[tier_preset_or_tier]
    return {
        "builder": resolve_route(builder_family, preset["builder"]),
        "reviewer": resolve_route(reviewer_family, preset["reviewer"]),
    }


def _route_present(provider: str, model: str, available_routes: dict) -> bool:
    qualified = f"{provider}/{model}"
    if qualified in available_routes:
        return True
    for key, val in available_routes.items():
        if isinstance(val, dict):
            vp = val.get("providerInstanceId") or val.get("provider")
            vm = val.get("model") or (key.split("/", 1)[1] if "/" in key else key)
            if vp == provider and vm == model:
                return True
        if key == model and isinstance(val, dict) and val.get("providerInstanceId") == provider:
            return True
    return False


def _live_families(available_routes: dict) -> list[str]:
    live = []
    for fid in FAMILY_ORDER:
        routes = [RESOLUTION[f"{fid}/{t}"] for t in TIER_ORDER if f"{fid}/{t}" in RESOLUTION]
        if any(_route_present(r["providerInstanceId"], r["model"], available_routes) for r in routes):
            live.append(fid)
    return live


def _displayed_families(
    live_fams: list[str],
    overflow,
    recommended: set,
    max_options: int,
    errors: list[str],
) -> list[str]:
    """Return the families a card must show, validating any declared capacity overflow."""
    if not isinstance(overflow, list):
        errors.append("overflowFamilies: must be a list of family IDs")
        return live_fams
    if len(live_fams) <= max_options:
        if overflow:
            errors.append(
                f"overflowFamilies: must be empty when maxOptions {max_options} fits all {len(live_fams)} live families"
            )
        return live_fams
    if not overflow:
        errors.append(
            f"maxOptions {max_options} too small for {len(live_fams)} live families (capacity): "
            "declare the non-recommended families left off the card in overflowFamilies"
        )
        return live_fams

    unknown = [f for f in overflow if f not in live_fams]
    if unknown:
        errors.append(f"overflowFamilies: {unknown} is not a live family")
    if len(set(map(str, overflow))) != len(overflow):
        errors.append(f"overflowFamilies: duplicate IDs are forbidden: {overflow}")
    hidden = [f for f in overflow if f in recommended]
    if hidden:
        errors.append(f"overflowFamilies: must not hide recommended family {hidden}")
    displayed = [f for f in live_fams if f not in overflow]
    if len(displayed) != max_options:
        errors.append(
            f"overflowFamilies: card must still show exactly {max_options} families, but {len(displayed)} remain"
        )
    return displayed


def _is_recommended(label: str) -> bool:
    return label.endswith(" (Recommended)") or label.startswith("(Recommended) ")


def _check_unique_option_ids(qid: str, opts: list[dict], errors: list[str]) -> list:
    ids = [o.get("id") for o in opts]
    if any(i is None or i == "" for i in ids):
        errors.append(f"{qid}: every option must define a non-empty 'id'")
    if len(set(ids)) != len(ids):
        errors.append(f"{qid}: duplicate option IDs are forbidden: {ids}")
    return ids


def _validate_family_question(
    q: dict,
    role: str,
    expected_family: str,
    shown_fams: list[str],
    max_options: int,
    errors: list[str],
) -> None:
    opts = q.get("options", [])
    if len(opts) > max_options:
        errors.append(f"{role}: option count {len(opts)} exceeds maxOptions {max_options}")

    ids = _check_unique_option_ids(role, opts, errors)
    if ids != shown_fams:
        errors.append(f"{role}: family options must preserve fixed canonical order {shown_fams}, got {ids}")

    if expected_family not in shown_fams:
        errors.append(f"{role}: recommended family '{expected_family}' is not live or not shown on the card")
        return

    tagged = [o for o in opts if _is_recommended(str(o.get("label", "")))]
    if len(tagged) != 1 or tagged[0].get("id") != expected_family:
        errors.append(f"{role}: exactly one family option must carry (Recommended) for '{expected_family}'")

    want_label = f"{FAMILIES[expected_family]['label']} (Recommended)"
    if want_label not in str(q.get("title", "")):
        errors.append(f"{role}: title must name '{want_label}'")

    for o in opts:
        fid = o.get("id")
        if fid not in FAMILIES:
            errors.append(f"{role}: unknown family id '{fid}'")
            continue
        expected_opt_label = FAMILIES[fid]["label"] + (" (Recommended)" if fid == expected_family else "")
        if o.get("label") != expected_opt_label:
            errors.append(f"{role}/{fid}: expected label '{expected_opt_label}', got '{o.get('label')}'")


def validate_submitted_selection(
    builder_family: str,
    reviewer_family: str | None,
    tier_preset_or_tier: str,
    available_routes: dict,
    strategy: str = "Standard",
) -> list[str]:
    """Validate that a submitted card selection resolves exclusively to live routes."""
    errors: list[str] = []
    try:
        resolved = resolve_selection(builder_family, reviewer_family, tier_preset_or_tier, strategy)
    except (KeyError, ValueError) as exc:
        return [f"invalid selection: {exc}"]

    for rname in ("builder", "reviewer"):
        route = resolved.get(rname)
        if route is None:
            continue
        if not _route_present(route["providerInstanceId"], route["model"], available_routes):
            errors.append(
                f"submitted {rname} route {route['providerInstanceId']}/{route['model']} is unavailable in availableRoutes"
            )
    return errors


def _validate_desktop_checks(desktop_checks, approve_opts: list) -> list[str]:
    """Verification ladder: every Level 3 (computer use) check needs a valid reason, and the card must say COMPUTER USE."""
    errors: list[str] = []
    if not isinstance(desktop_checks, list) or not desktop_checks:
        return [
            "verification: desktop surface requires non-empty desktopChecks "
            "[{id, reasonCategory, browserNotViableReason}] (computer use is Level 3, the last verification level)"
        ]
    check_ids: list[str] = []
    for i, chk in enumerate(desktop_checks):
        if not isinstance(chk, dict):
            errors.append(f"desktopChecks[{i}]: must be an object")
            continue
        cid = str(chk.get("id", "")).strip()
        if not cid:
            errors.append(f"desktopChecks[{i}]: missing check id")
        else:
            check_ids.append(cid)
        category = chk.get("reasonCategory")
        if category not in DESKTOP_REASON_CATEGORIES:
            errors.append(
                f"desktopChecks[{i}]: reasonCategory '{category}' is not a valid browser-not-viable reason; "
                f"expected one of {list(DESKTOP_REASON_CATEGORIES)} (tool failures and missing servers never qualify)"
            )
        if not str(chk.get("browserNotViableReason", "")).strip():
            errors.append(f"desktopChecks[{i}]: browserNotViableReason must explain why the T3 browser/CLI cannot verify it")
    for ao in approve_opts:
        label = str(ao.get("label", ""))
        if "COMPUTER USE" not in label:
            errors.append(f"verification/{ao.get('id')}: desktop Approve label must contain 'COMPUTER USE'")
        missing = [cid for cid in check_ids if cid not in label]
        if missing:
            errors.append(f"verification/{ao.get('id')}: desktop Approve label must name check IDs {missing}")
    return errors


def validate(data: dict) -> list[str]:
    errors: list[str] = []
    strategy = data.get("strategy", "Standard")
    is_simple = strategy == "Simple"
    questions = data.get("questions", [])
    available = data.get("availableRoutes", {})
    unavailable_combos = set(data.get("unavailableCombinations", []))
    recs = data.get("recommendations", {})
    locked = set(data.get("lockedAxes", []))
    pending = set(data.get("pendingAxes", []))
    max_options = int(data.get("maxOptions", 4))
    verifier_surface = data.get("verifierSurface", "browser")
    proposal_shown = data.get("verificationProposalShown", False) is True

    if strategy not in VALID_STRATEGIES:
        errors.append(f"invalid strategy '{strategy}'")

    by_id: dict[str, dict] = {}
    order: list[str] = []
    for q in questions:
        qid = q.get("id")
        if not qid:
            errors.append("question missing 'id'")
            continue
        if qid in by_id:
            errors.append(f"duplicate question id '{qid}'")
        if qid in locked:
            errors.append(f"question '{qid}' is already locked and should be omitted")
        if qid in pending:
            errors.append(f"question '{qid}' already has a pending request")
        by_id[qid] = q
        order.append(qid)

    live_fams = _live_families(available)
    if not live_fams:
        errors.append("no live families present in availableRoutes")
        return errors

    expected_order = (
        ["strategy", "builderFamily", "tierPreset", "runMode"]
        if is_simple
        else ["strategy", "builderFamily", "reviewerFamily", "tierPreset", "verification", "modifiers", "runMode"]
    )
    if "commitPolicy" in by_id and "commitPolicy" not in locked and "commitPolicy" not in pending:
        expected_order = [*expected_order, "commitPolicy"]
    expected_unlocked = [a for a in expected_order if a not in locked and a not in pending]

    if is_simple:
        for forbidden in ("reviewerFamily", "verification", "modifiers", "verifierFamily", "verifierIntelligence"):
            if forbidden in by_id:
                errors.append(f"Simple strategy must omit '{forbidden}'")

    for legacy in ("builderIntelligence", "reviewerIntelligence", "verifierFamily", "verifierIntelligence"):
        if legacy in by_id:
            errors.append(
                f"legacy axis '{legacy}' is replaced by streamlined card (builderFamily/reviewerFamily/tierPreset/verification)"
            )

    if order != expected_unlocked:
        errors.append(f"axis order mismatch: expected {expected_unlocked}, got {order}")

    if "runMode" in by_id:
        options = by_id["runMode"].get("options", [])
        option_ids = _check_unique_option_ids("runMode", options, errors)
        if len(options) > max_options:
            errors.append(f"runMode: option count {len(options)} exceeds maxOptions {max_options}")
        if option_ids != ["observe", "off", "guided"]:
            errors.append(f"runMode: expected canonical option IDs ['observe', 'off', 'guided'], got {option_ids}")
        recommended = [o.get("id") for o in options if _is_recommended(str(o.get("label", "")))]
        if recommended != ["observe"]:
            errors.append("runMode: only Observe must carry (Recommended)")

    # Validate strategy question
    if "strategy" in by_id:
        sq = by_id["strategy"]
        s_opts = sq.get("options", [])
        if len(s_opts) > max_options:
            errors.append(f"strategy: option count {len(s_opts)} exceeds maxOptions {max_options}")
        s_ids = _check_unique_option_ids("strategy", s_opts, errors)
        if tuple(s_ids) != STRATEGY_OPTION_IDS:
            errors.append(f"strategy: expected canonical option IDs {list(STRATEGY_OPTION_IDS)}, got {s_ids}")
        s_tagged = [o for o in s_opts if _is_recommended(str(o.get("label", "")))]
        if len(s_tagged) != 1:
            errors.append("strategy: exactly one option must carry (Recommended)")

    rec_builder_fam = recs.get("builderFamily")
    rec_reviewer_fam = recs.get("reviewerFamily")
    overflow = data.get("overflowFamilies", [])
    shown_fams = live_fams
    if overflow or "builderFamily" in by_id or "reviewerFamily" in by_id:
        recommended = {rec_builder_fam, None if is_simple else rec_reviewer_fam}
        shown_fams = _displayed_families(live_fams, overflow, recommended, max_options, errors)

    # Validate builderFamily
    if "builderFamily" in by_id:
        if not rec_builder_fam:
            errors.append("recommendations.builderFamily is required")
        else:
            _validate_family_question(by_id["builderFamily"], "builderFamily", rec_builder_fam, shown_fams, max_options, errors)

    # Validate reviewerFamily (non-Simple)
    if "reviewerFamily" in by_id:
        if not rec_reviewer_fam:
            errors.append("recommendations.reviewerFamily is required")
        else:
            _validate_family_question(by_id["reviewerFamily"], "reviewerFamily", rec_reviewer_fam, shown_fams, max_options, errors)

    # Validate partial catalog availability for advertised family x tier combinations
    required_tiers = TIER_ORDER if is_simple else sorted(
        {TIER_PRESETS[p]["builder"] for p in TIER_PRESET_ORDER}
        | {TIER_PRESETS[p]["reviewer"] for p in TIER_PRESET_ORDER}
    )
    for fid in live_fams:
        for tier in required_tiers:
            combo = f"{fid}/{tier}"
            route = RESOLUTION.get(combo)
            if route is None:
                if combo not in unavailable_combos:
                    errors.append(
                        f"unsupported tier gap: advertised '{combo}' has no configured route "
                        "and must be declared in unavailableCombinations"
                    )
                continue
            if not _route_present(route["providerInstanceId"], route["model"], available):
                if combo not in unavailable_combos:
                    errors.append(
                        f"partial catalog gap: advertised '{combo}' ({route['providerInstanceId']}/{route['model']}) "
                        "is unavailable and must be declared in unavailableCombinations"
                    )

    # Validate tierPreset
    if "tierPreset" in by_id:
        tq = by_id["tierPreset"]
        t_opts = tq.get("options", [])
        if len(t_opts) > max_options:
            errors.append(f"tierPreset: option count {len(t_opts)} exceeds maxOptions {max_options}")
        t_ids = _check_unique_option_ids("tierPreset", t_opts, errors)
        for banned in ("max", "custom"):
            if banned in t_ids:
                errors.append(f"tierPreset: option '{banned}' must not be a card slot (use built-in Other input)")

        if is_simple:
            if tuple(t_ids) != TIER_ORDER:
                errors.append(f"tierPreset (Simple): expected {list(TIER_ORDER)}, got {t_ids}")
            rec_tier = recs.get("tierPreset")
            if rec_tier not in TIER_ORDER:
                errors.append(f"recommendations.tierPreset '{rec_tier}' invalid for Simple")
            else:
                t_tagged = [o for o in t_opts if _is_recommended(str(o.get("label", "")))]
                if len(t_tagged) != 1 or t_tagged[0].get("id") != rec_tier:
                    errors.append(f"tierPreset (Simple): exactly one option must carry (Recommended) for '{rec_tier}'")
                if rec_builder_fam in live_fams:
                    if f"{rec_builder_fam}/{rec_tier}" not in RESOLUTION:
                        errors.append(f"recommended builder route '{rec_builder_fam}/{rec_tier}' has no configured route")
                    else:
                        res = resolve_route(rec_builder_fam, rec_tier)
                        if not _route_present(res["providerInstanceId"], res["model"], available):
                            errors.append(f"recommended builder route {res['providerInstanceId']}/{res['model']} not in availableRoutes")
        else:
            if tuple(t_ids) != TIER_PRESET_ORDER:
                errors.append(f"tierPreset: expected {list(TIER_PRESET_ORDER)}, got {t_ids}")
            rec_preset = recs.get("tierPreset")
            if rec_preset not in TIER_PRESETS:
                errors.append(f"recommendations.tierPreset '{rec_preset}' is not a valid preset")
            else:
                t_tagged = [o for o in t_opts if _is_recommended(str(o.get("label", "")))]
                if len(t_tagged) != 1 or t_tagged[0].get("id") != rec_preset:
                    errors.append(f"tierPreset: exactly one option must carry (Recommended) for '{rec_preset}'")
                want_preset_title = f"{TIER_PRESETS[rec_preset]['label']} (Recommended)"
                if want_preset_title not in str(tq.get("title", "")):
                    errors.append(f"tierPreset: title must name '{want_preset_title}'")
                for o in t_opts:
                    pid = o.get("id")
                    if pid in TIER_PRESETS:
                        want = TIER_PRESETS[pid]["label"] + (" (Recommended)" if pid == rec_preset else "")
                        if o.get("label") != want:
                            errors.append(f"tierPreset/{pid}: expected label '{want}', got '{o.get('label')}'")
                if rec_builder_fam in live_fams and rec_reviewer_fam in live_fams:
                    for rname, fam in (("builder", rec_builder_fam), ("reviewer", rec_reviewer_fam)):
                        tier = TIER_PRESETS[rec_preset][rname]
                        if f"{fam}/{tier}" not in RESOLUTION:
                            errors.append(f"recommended {rname} route '{fam}/{tier}' has no configured route")
                            continue
                        r = resolve_route(fam, tier)
                        if not _route_present(r["providerInstanceId"], r["model"], available):
                            errors.append(
                                f"recommended {rname} route {r['providerInstanceId']}/{r['model']} not in availableRoutes"
                            )

    # Validate verification question (non-Simple)
    if "verification" in by_id:
        if not proposal_shown:
            errors.append("verification: verificationProposalShown must be True before opening verification choices")
        vq = by_id["verification"]
        v_opts = vq.get("options", [])
        if len(v_opts) > max_options:
            errors.append(f"verification: option count {len(v_opts)} exceeds maxOptions {max_options}")
        v_ids = _check_unique_option_ids("verification", v_opts, errors)
        if "adjust" not in v_ids or "skip" not in v_ids:
            errors.append("verification: must include both 'adjust' and 'skip' options")

        approve_opts = [o for o in v_opts if str(o.get("id", "")).startswith("approve")]
        if not approve_opts:
            errors.append("verification: must include at least one Approve option naming exact verifier provider/model")

        for ao in approve_opts:
            label = str(ao.get("label", ""))
            provider = ao.get("providerInstanceId")
            model = ao.get("model")
            if not provider or not model:
                errors.append(f"verification/{ao.get('id')}: Approve option must include providerInstanceId and model")
                continue
            qualified = f"{provider}/{model}"
            if qualified not in label:
                errors.append(f"verification/{ao.get('id')}: label must explicitly name '{qualified}'")
            if not _route_present(provider, model, available):
                errors.append(f"verification/{ao.get('id')}: verifier route '{qualified}' not in availableRoutes")
            if verifier_surface == "desktop":
                req_p = DESKTOP_REQUIRED["providerInstanceId"]
                req_m = DESKTOP_REQUIRED["model"]
                if provider != req_p or model != req_m:
                    errors.append(
                        f"verification/{ao.get('id')}: native desktop verification requires '{req_p}/{req_m}', got '{qualified}'"
                    )
        if verifier_surface == "desktop" and len(approve_opts) != 1:
            errors.append("verification: desktop surface must offer exactly one Approve option for the desktopRequired route")
        if verifier_surface == "desktop":
            errors.extend(_validate_desktop_checks(data.get("desktopChecks"), approve_opts))

    # Validate modifiers (non-Simple)
    if "modifiers" in by_id:
        mq = by_id["modifiers"]
        m_opts = mq.get("options", [])
        if len(m_opts) > max_options:
            errors.append(f"modifiers: option count {len(m_opts)} exceeds maxOptions {max_options}")
        m_ids = _check_unique_option_ids("modifiers", m_opts, errors)
        if tuple(m_ids) != MODIFIER_IDS:
            errors.append(f"modifiers: expected {list(MODIFIER_IDS)}, got {m_ids}")

    # Validate optional commitPolicy (Simple & non-Simple)
    if "commitPolicy" in by_id:
        cq = by_id["commitPolicy"]
        c_opts = cq.get("options", [])
        if len(c_opts) > max_options:
            errors.append(f"commitPolicy: option count {len(c_opts)} exceeds maxOptions {max_options}")
        c_ids = _check_unique_option_ids("commitPolicy", c_opts, errors)
        if tuple(c_ids) != COMMIT_POLICY_IDS:
            errors.append(f"commitPolicy: expected canonical option IDs {list(COMMIT_POLICY_IDS)}, got {c_ids}")
        rec_commit = recs.get("commitPolicy", "none")
        if rec_commit not in COMMIT_POLICY_IDS:
            errors.append(
                f"recommendations.commitPolicy '{rec_commit}' is not a valid commit policy; "
                f"expected one of {list(COMMIT_POLICY_IDS)}"
            )
        else:
            c_tagged = [o for o in c_opts if _is_recommended(str(o.get("label", "")))]
            if len(c_tagged) != 1 or c_tagged[0].get("id") != rec_commit:
                errors.append(
                    f"commitPolicy: exactly one option must carry (Recommended) for '{rec_commit}'"
                )

    # Optional submitted-selection validation
    submitted = data.get("submittedSelection")
    if isinstance(submitted, dict):
        errors.extend(
            validate_submitted_selection(
                submitted.get("builderFamily", ""),
                submitted.get("reviewerFamily"),
                submitted.get("tierPreset", ""),
                available,
                submitted.get("strategy", strategy),
            )
        )

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate T3 lock-form descriptors or resolve a selection.")
    parser.add_argument("input_json", nargs="?", help="Path to lock-form check JSON")
    parser.add_argument(
        "--resolve",
        nargs=3,
        metavar=("BUILDER_FAM", "REVIEWER_FAM", "TIER_PRESET"),
        help="Resolve builder/reviewer routes from models.json",
    )
    parser.add_argument("--strategy", default="Standard", help="Strategy name for --resolve")
    args = parser.parse_args()

    if args.resolve:
        b_fam, r_fam, preset = args.resolve
        try:
            result = resolve_selection(b_fam, None if r_fam == "none" else r_fam, preset, args.strategy)
        except (KeyError, ValueError) as exc:
            print(json.dumps({"valid": False, "errors": [f"invalid selection: {exc}"]}, indent=2))
            return 1
        print(json.dumps(result, indent=2))
        return 0

    if not args.input_json:
        print(json.dumps({"valid": False, "errors": ["missing input_json path"]}, indent=2))
        return 1

    try:
        data = json.loads(Path(args.input_json).read_text(encoding="utf-8-sig"))
        errors = validate(data)
    except (KeyError, TypeError, ValueError, OSError) as exc:
        errors = [f"invalid validation input: {exc}"]
    print(json.dumps({"valid": not errors, "errors": errors}, indent=2))
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
