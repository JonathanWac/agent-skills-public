"""Non-mutating unit/fix-delta diff packager for commit-none T3 executions.

Captures working-tree snapshots without running git commit or touching the real
.git/index, then emits a clean unified diff file + concise --stat JSON summary
so reviewers see exact milestone or fix-delta changes without polluting the
orchestrator's context window.
"""
import argparse
import difflib
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

IGNORE_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv"}


def _is_git_repo(repo: Path) -> bool:
    res = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "--is-inside-work-tree"],
        capture_output=True,
        text=True,
    )
    return res.returncode == 0 and res.stdout.strip() == "true"


def _git_capture_tree(repo: Path) -> str:
    """Capture current working tree (tracked + untracked, honoring .gitignore) into an object tree without mutating .git/index."""
    git_dir_res = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "--git-dir"],
        capture_output=True,
        text=True,
        check=True,
    )
    git_dir = Path(git_dir_res.stdout.strip())
    if not git_dir.is_absolute():
        git_dir = (repo / git_dir).resolve()

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_index = Path(tmpdir) / "index"
        real_index = git_dir / "index"
        if real_index.exists():
            shutil.copy2(real_index, tmp_index)
        env = dict(os.environ)
        env["GIT_INDEX_FILE"] = str(tmp_index)
        subprocess.run(["git", "-C", str(repo), "add", "-A"], env=env, check=True, capture_output=True)
        tree_res = subprocess.run(
            ["git", "-C", str(repo), "write-tree"],
            env=env,
            check=True,
            capture_output=True,
            text=True,
        )
        return tree_res.stdout.strip()


def _iter_workspace_files(repo: Path, exclude_root: Path | None) -> list[Path]:
    files: list[Path] = []
    exclude_resolved = exclude_root.resolve() if exclude_root else None
    for root, dirs, filenames in os.walk(repo):
        root_path = Path(root).resolve()
        dirs[:] = [
            d for d in sorted(dirs)
            if d not in IGNORE_DIRS
            and (exclude_resolved is None or (root_path / d).resolve() != exclude_resolved)
        ]
        for fname in sorted(filenames):
            fpath = root_path / fname
            if exclude_resolved is not None:
                try:
                    fpath.relative_to(exclude_resolved)
                    continue
                except ValueError:
                    pass
            files.append(fpath)
    return files


def _try_decode_utf8_text(data: bytes | None) -> tuple[bool, list[str]]:
    """Return (is_text, lines). Binary or invalid UTF-8 bytes return (False, [])."""
    if data is None:
        return True, []
    if b"\x00" in data:
        return False, []
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return False, []
    return True, text.splitlines(keepends=True)


def _format_unified_diff(rel: str, old_lines: list[str], new_lines: list[str], context_lines: int) -> str:
    """Emit well-formed unified diff lines, preserving missing-trailing-newline markers."""
    out: list[str] = []
    for idx, line in enumerate(
        difflib.unified_diff(
            old_lines, new_lines, fromfile=f"a/{rel}", tofile=f"b/{rel}", n=context_lines
        )
    ):
        is_header = idx < 2 or line.startswith("@@ ")
        if line.endswith("\n"):
            out.append(line)
        else:
            out.append(line + "\n")
            if not is_header:
                out.append("\\ No newline at end of file\n")
    return "".join(out)


def snapshot(repo: Path, evidence_dir: Path, label: str | list[str]) -> dict:
    labels = [label] if isinstance(label, str) else list(label)
    if not labels:
        raise ValueError("at least one snapshot label is required")
    diffs_dir = evidence_dir / "diffs"
    diffs_dir.mkdir(parents=True, exist_ok=True)
    if _is_git_repo(repo):
        tree = _git_capture_tree(repo)
        markers = []
        for lbl in labels:
            marker = diffs_dir / f"{lbl}.tree"
            marker.write_text(tree + "\n", encoding="utf-8")
            markers.append(str(marker))
        if len(labels) == 1:
            return {"mode": "git", "label": labels[0], "tree": tree, "marker": markers[0]}
        return {"mode": "git", "labels": labels, "tree": tree, "markers": markers}

    files = _iter_workspace_files(repo, evidence_dir)
    resolved_repo = repo.resolve()
    cached = [(fpath.relative_to(resolved_repo).as_posix(), fpath.read_bytes()) for fpath in files]
    manifest = {rel: hashlib.sha256(data).hexdigest() for rel, data in cached}
    manifest_json = json.dumps(manifest, indent=2)
    markers = []
    for lbl in labels:
        snap_dir = diffs_dir / f"{lbl}.snapshot"
        if snap_dir.exists():
            shutil.rmtree(snap_dir)
        snap_dir.mkdir(parents=True, exist_ok=True)
        for rel, data in cached:
            dest = snap_dir / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
        manifest_path = diffs_dir / f"{lbl}.manifest.json"
        manifest_path.write_text(manifest_json, encoding="utf-8")
        markers.append(str(manifest_path))
    if len(labels) == 1:
        return {"mode": "filesystem", "label": labels[0], "fileCount": len(manifest), "marker": markers[0]}
    return {"mode": "filesystem", "labels": labels, "fileCount": len(manifest), "markers": markers}


def build_diff(repo: Path, evidence_dir: Path, from_label: str, out_path: Path, context_lines: int = 8) -> dict:
    diffs_dir = evidence_dir / "diffs"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if _is_git_repo(repo):
        marker = diffs_dir / f"{from_label}.tree"
        if not marker.exists():
            raise FileNotFoundError(f"Snapshot marker not found: {marker}")
        from_tree = marker.read_text(encoding="utf-8").strip()
        to_tree = _git_capture_tree(repo)

        pathspec = ["--", "."]
        try:
            rel_ev = evidence_dir.resolve().relative_to(repo.resolve()).as_posix()
            pathspec.append(f":(exclude){rel_ev}")
        except ValueError:
            pass

        stat_res = subprocess.run(
            ["git", "-C", str(repo), "diff", "--stat", from_tree, to_tree, *pathspec],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=True,
        )
        names_res = subprocess.run(
            ["git", "-C", str(repo), "diff", "--name-status", from_tree, to_tree, *pathspec],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=True,
        )
        patch_res = subprocess.run(
            ["git", "-C", str(repo), "diff", f"-U{context_lines}", from_tree, to_tree, *pathspec],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=True,
        )
        changed = [line for line in names_res.stdout.splitlines() if line.strip()]
        content = (
            f"# Diff package: {from_label} -> current\n"
            f"# Trees: {from_tree}..{to_tree}\n\n"
            f"## Stat\n{stat_res.stdout or '(no changes)'}\n\n"
            f"## Name-Status\n{names_res.stdout or '(no changes)'}\n\n"
            f"## Unified Diff (-U{context_lines})\n{patch_res.stdout}"
        )
        out_path.write_text(content, encoding="utf-8")
        return {
            "mode": "git",
            "from": from_label,
            "fromTree": from_tree,
            "toTree": to_tree,
            "changedFileCount": len(changed),
            "stat": stat_res.stdout.strip(),
            "diffPath": str(out_path),
        }

    manifest_path = diffs_dir / f"{from_label}.manifest.json"
    snap_dir = diffs_dir / f"{from_label}.snapshot"
    if not manifest_path.exists():
        raise FileNotFoundError(f"Snapshot manifest not found: {manifest_path}")
    old_manifest: dict[str, str] = json.loads(manifest_path.read_text(encoding="utf-8"))
    cur_files = {
        f.relative_to(repo.resolve()).as_posix(): f
        for f in _iter_workspace_files(repo, evidence_dir)
    }
    all_paths = sorted(set(old_manifest) | set(cur_files))
    changed_lines: list[str] = []
    patches: list[str] = []
    for rel in all_paths:
        old_hash = old_manifest.get(rel)
        cur_path = cur_files.get(rel)
        cur_bytes = cur_path.read_bytes() if cur_path else None
        cur_hash = hashlib.sha256(cur_bytes).hexdigest() if cur_bytes is not None else None
        if old_hash == cur_hash:
            continue
        status = "A" if old_hash is None else ("D" if cur_hash is None else "M")
        changed_lines.append(f"{status}\t{rel}")
        old_path = (snap_dir / rel) if old_hash is not None else None
        old_bytes = old_path.read_bytes() if old_path is not None else None

        old_is_text, old_lines = _try_decode_utf8_text(old_bytes)
        cur_is_text, cur_lines = _try_decode_utf8_text(cur_bytes)
        if not old_is_text or not cur_is_text:
            old_size = len(old_bytes) if old_bytes is not None else 0
            cur_size = len(cur_bytes) if cur_bytes is not None else 0
            patches.append(
                f"Binary files a/{rel} and b/{rel} differ\n"
                f"  before: sha256={old_hash or 'none'} bytes={old_size} path={old_path or 'none'}\n"
                f"  after:  sha256={cur_hash or 'none'} bytes={cur_size} path={cur_path or 'none'}\n"
            )
            continue

        patches.append(_format_unified_diff(rel, old_lines, cur_lines, context_lines))

    stat_text = "\n".join(changed_lines) if changed_lines else "(no changes)"
    content = (
        f"# Diff package (filesystem): {from_label} -> current\n\n"
        f"## Name-Status\n{stat_text}\n\n"
        f"## Unified Diff (-U{context_lines})\n{''.join(patches)}"
    )
    out_path.write_text(content, encoding="utf-8")
    return {
        "mode": "filesystem",
        "from": from_label,
        "changedFileCount": len(changed_lines),
        "stat": stat_text,
        "diffPath": str(out_path),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Non-mutating diff packager for T3 plan execution.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_snap = sub.add_parser("snapshot", help="Capture working-tree snapshot without mutating git history")
    p_snap.add_argument("--repo", required=True)
    p_snap.add_argument("--evidence-dir", required=True)
    p_snap.add_argument("--label", action="append", required=True, help="Snapshot label (repeatable)")

    p_diff = sub.add_parser("diff", help="Emit unified diff from a prior snapshot to current working tree")
    p_diff.add_argument("--repo", required=True)
    p_diff.add_argument("--evidence-dir", required=True)
    p_diff.add_argument("--from", dest="from_label", required=True)
    p_diff.add_argument("--out", required=True)
    p_diff.add_argument("--context", type=int, default=8)

    args = parser.parse_args()
    try:
        if args.cmd == "snapshot":
            labels = args.label
            res = snapshot(Path(args.repo), Path(args.evidence_dir), labels[0] if len(labels) == 1 else labels)
        else:
            res = build_diff(Path(args.repo), Path(args.evidence_dir), args.from_label, Path(args.out), args.context)
        print(json.dumps(res, indent=2))
        return 0
    except Exception as exc:
        print(json.dumps({"error": str(exc)}, indent=2), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
