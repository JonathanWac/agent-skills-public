"""Tests for non-mutating unit/fix-delta diff packager (package-unit-diff.py)."""
import importlib.util
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "package-unit-diff.py"
spec = importlib.util.spec_from_file_location("package_unit_diff", SCRIPT)
mod = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = mod
spec.loader.exec_module(mod)


def _git(repo: Path, *args: str) -> str:
    res = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True)
    return res.stdout.strip()


def test_git_multi_milestone_and_fix_delta_isolation_without_commits(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test")
    (repo / "app.py").write_text("x = 1\n", encoding="utf-8")
    _git(repo, "add", "app.py")
    _git(repo, "commit", "-m", "init")
    head_before = _git(repo, "rev-parse", "HEAD")

    evidence = repo / "docs" / "agent" / "execution" / "sample"

    # Run-start + Milestone 1 snapshot & edit (no commit!)
    mod.snapshot(repo, evidence, "run-start")
    mod.snapshot(repo, evidence, "m1-start")
    (repo / "app.py").write_text("x = 2\n", encoding="utf-8")
    (repo / "m1.py").write_text("a = 'milestone1'\n", encoding="utf-8")

    m1_diff = evidence / "diffs" / "m1-pass1.diff"
    m1_res = mod.build_diff(repo, evidence, "m1-start", m1_diff)
    assert m1_res["mode"] == "git"
    assert m1_res["changedFileCount"] == 2
    m1_text = m1_diff.read_text(encoding="utf-8")
    assert "x = 2" in m1_text
    assert "milestone1" in m1_text

    # Milestone 2 snapshot & edit (Milestone 1 remains uncommitted!)
    mod.snapshot(repo, evidence, "m2-start")
    (repo / "m2.py").write_text("b = 'milestone2'\n", encoding="utf-8")

    m2_diff = evidence / "diffs" / "m2-pass1.diff"
    m2_res = mod.build_diff(repo, evidence, "m2-start", m2_diff)
    assert m2_res["changedFileCount"] == 1
    m2_text = m2_diff.read_text(encoding="utf-8")
    assert "milestone2" in m2_text
    assert "milestone1" not in m2_text
    assert "app.py" not in m2_text

    # Cumulative diff from run-start includes all milestones
    full_diff = evidence / "diffs" / "final-integration.diff"
    full_res = mod.build_diff(repo, evidence, "run-start", full_diff)
    assert full_res["changedFileCount"] == 3

    # Pass 2 fix delta only
    mod.snapshot(repo, evidence, "m2-pass1")
    (repo / "m2.py").write_text("b = 'milestone2-fixed'\n", encoding="utf-8")
    fix_diff = evidence / "diffs" / "m2-pass2.diff"
    fix_res = mod.build_diff(repo, evidence, "m2-pass1", fix_diff)
    assert fix_res["changedFileCount"] == 1
    assert "milestone2-fixed" in fix_diff.read_text(encoding="utf-8")

    # Verify HEAD and staged index were never mutated
    assert _git(repo, "rev-parse", "HEAD") == head_before
    assert _git(repo, "diff", "--cached") == ""


def test_filesystem_fallback_handles_text_missing_newlines_and_binary_files(tmp_path: Path):
    ws = tmp_path / "plain"
    ws.mkdir()
    (ws / "no_nl.txt").write_bytes(b"old")
    (ws / "header_like.txt").write_bytes(b"-- old")
    (ws / "blob.bin").write_bytes(b"\x80")
    evidence = ws / "work" / "execution" / "plain-run"

    snap = mod.snapshot(ws, evidence, "unit1-start")
    assert snap["mode"] == "filesystem"

    (ws / "no_nl.txt").write_bytes(b"new")
    (ws / "header_like.txt").write_bytes(b"++ new")
    (ws / "blob.bin").write_bytes(b"\x81")

    out = evidence / "diffs" / "unit1.diff"
    res = mod.build_diff(ws, evidence, "unit1-start", out)
    assert res["mode"] == "filesystem"
    assert res["changedFileCount"] == 3
    text = out.read_text(encoding="utf-8")

    # Missing trailing newline must not concatenate '-old+new'
    assert "-old+new" not in text
    assert "-old\n\\ No newline at end of file\n+new\n\\ No newline at end of file\n" in text

    # Hunk lines resembling diff headers ('--- old' / '+++ new') must still emit missing-newline markers
    assert "--- old\n\\ No newline at end of file\n+++ new\n\\ No newline at end of file\n" in text

    # Non-UTF-8 binary change must emit explicit binary record with hashes
    assert "Binary files a/blob.bin and b/blob.bin differ" in text
    assert "before: sha256=" in text
    assert "after:  sha256=" in text


def test_multi_label_snapshot_cli_captures_once_for_all_labels(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test")
    (repo / "app.py").write_text("x = 1\n", encoding="utf-8")
    _git(repo, "add", "app.py")
    _git(repo, "commit", "-m", "init")
    evidence = repo / "docs" / "agent" / "execution" / "multi"

    res = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "snapshot",
            "--repo",
            str(repo),
            "--evidence-dir",
            str(evidence),
            "--label",
            "run-start",
            "--label",
            "m1-start",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    import json

    payload = json.loads(res.stdout)
    assert payload["mode"] == "git"
    assert payload["labels"] == ["run-start", "m1-start"]
    assert len(payload["markers"]) == 2
    assert (evidence / "diffs" / "run-start.tree").read_text("utf-8") == (
        evidence / "diffs" / "m1-start.tree"
    ).read_text("utf-8")
