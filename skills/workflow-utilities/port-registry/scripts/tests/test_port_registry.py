"""Unit and CLI tests for port_registry.py."""

from __future__ import annotations

import json
import socket
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import port_registry as pr  # noqa: E402


def _run_cli(reg_path: Path, *args: str, capsys) -> tuple[int, str, str]:
    code = pr.main(["--registry", str(reg_path), *args])
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def test_parse_duration_variants():
    assert pr.parse_duration("30m") == timedelta(minutes=30)
    assert pr.parse_duration("2h") == timedelta(hours=2)
    assert pr.parse_duration("1h30m") == timedelta(hours=1, minutes=30)
    assert pr.parse_duration("7d") == timedelta(days=7)
    assert pr.parse_duration("90") == timedelta(seconds=90)

    with pytest.raises(pr.RegistryError):
        pr.parse_duration("")
    with pytest.raises(pr.RegistryError):
        pr.parse_duration("0m")
    with pytest.raises(pr.RegistryError):
        pr.parse_duration("soon")


def test_alloc_project_idempotent_and_multi_role():
    reg = pr.empty_registry()
    now = datetime(2026, 6, 1, 12, 0, tzinfo=timezone.utc)

    allocated, reaped = pr.allocate_entries(
        reg,
        name="studio",
        kind="project",
        roles=["frontend", "backend"],
        notes="Local app pair",
        now=now,
        port_checker=lambda p: True,
    )
    assert reaped == []
    assert len(allocated) == 2
    by_name = {item["name"]: item for item in allocated}
    assert by_name["studio.frontend"]["port"] == 3100
    assert by_name["studio.backend"]["port"] == 8100
    assert by_name["studio.frontend"]["status"] == "allocated"
    assert by_name["studio.backend"]["status"] == "allocated"

    # Re-requesting the same roles is idempotent and returns existing ports.
    again, _ = pr.allocate_entries(
        reg,
        name="studio",
        kind="project",
        roles=["frontend", "backend"],
        now=now + timedelta(minutes=5),
        port_checker=lambda p: True,
    )
    assert [item["status"] for item in again] == ["existing", "existing"]
    assert [item["port"] for item in again] == [3100, 8100]


def test_alloc_skips_os_occupied_ports():
    reg = pr.empty_registry()
    occupied = {3100, 3101}
    allocated, _ = pr.allocate_entries(
        reg,
        name="webapp",
        kind="project",
        port_checker=lambda p: p not in occupied,
    )
    assert allocated[0]["port"] == 3102


def test_alloc_temp_unnamed_ttl_and_auto_reap():
    reg = pr.empty_registry()
    t0 = datetime(2026, 6, 1, 12, 0, tzinfo=timezone.utc)

    first, _ = pr.allocate_entries(
        reg,
        name=None,
        kind="temp",
        ttl="1h",
        pid=99999,
        now=t0,
        port_checker=lambda p: True,
        pid_checker=lambda pid: True,
    )
    assert first[0]["port"] == 41000
    assert first[0]["name"] == "temp-41000"
    assert first[0]["expires_at"] == "2026-06-01T13:00:00Z"

    # After TTL expires, next alloc reaps it and reuses 41000.
    second, reaped = pr.allocate_entries(
        reg,
        name="ui-mockup",
        kind="temp",
        ttl="2h",
        now=t0 + timedelta(hours=2),
        port_checker=lambda p: True,
        pid_checker=lambda pid: True,
    )
    assert len(reaped) == 1
    assert reaped[0]["port"] == 41000
    assert reaped[0]["reason"] == "expired"
    assert second[0]["port"] == 41000
    assert second[0]["name"] == "ui-mockup"


def test_reap_dead_pid_before_ttl():
    reg = pr.empty_registry()
    t0 = datetime(2026, 6, 1, 12, 0, tzinfo=timezone.utc)

    pr.allocate_entries(
        reg,
        name="scratch",
        kind="temp",
        ttl="24h",
        pid=424242,
        now=t0,
        port_checker=lambda p: True,
        pid_checker=lambda pid: True,
    )
    reaped = pr.reap_expired_temp_entries(
        reg,
        now=t0 + timedelta(minutes=5),
        pid_checker=lambda pid: False,
    )
    assert len(reaped) == 1
    assert "424242" in reaped[0]["reason"]
    assert reg["entries"] == {}


def test_register_external_and_conflict_rules():
    reg = pr.empty_registry()
    entry = pr.register_entry(reg, name="comfyui", port=8188, kind="external", notes="Local UI")
    assert entry["port"] == 8188
    assert entry["kind"] == "external"

    # Same name + same port updates notes without needing --replace.
    updated = pr.register_entry(reg, name="comfyui", port=8188, kind="external", notes="Updated")
    assert updated["notes"] == "Updated"

    # Different name on same port fails without --replace.
    with pytest.raises(pr.RegistryError):
        pr.register_entry(reg, name="other-app", port=8188, kind="external")

    # --replace overwrites cleanly.
    replaced = pr.register_entry(reg, name="other-app", port=8188, kind="external", replace=True)
    assert replaced["name"] == "other-app"
    assert len(reg["entries"]) == 1


def test_release_single_and_prefix():
    reg = pr.empty_registry()
    pr.allocate_entries(reg, name="alpha", kind="project", roles=["frontend", "backend"], port_checker=lambda p: True)
    pr.allocate_entries(reg, name="alpha2", kind="project", port_checker=lambda p: True)

    removed = pr.release_entries(reg, "alpha", prefix=True)
    assert {item["name"] for item in removed} == {"alpha.frontend", "alpha.backend"}
    # Prefix release must NOT match alpha2 (requires exact match or dotted suffix).
    assert list(reg["entries"].values())[0]["name"] == "alpha2"


def test_audit_detects_missing_paths_stale_temp_and_unregistered(tmp_path: Path):
    existing_dir = tmp_path / "alive-app"
    existing_dir.mkdir()
    missing_dir = tmp_path / "deleted-app"

    reg = pr.empty_registry()
    t0 = datetime(2026, 6, 1, 12, 0, tzinfo=timezone.utc)
    pr.allocate_entries(reg, name="alive", kind="project", project_path=str(existing_dir), now=t0, port_checker=lambda p: True)
    pr.allocate_entries(reg, name="ghost", kind="project", project_path=str(missing_dir), now=t0, port_checker=lambda p: True)
    pr.allocate_entries(reg, name="old-mock", kind="temp", ttl="1h", now=t0, port_checker=lambda p: True)

    listeners = {
        3100: [{"address": "127.0.0.1", "pid": 100, "process": "node.exe"}],
        11434: [{"address": "127.0.0.1", "pid": 200, "process": "ollama.exe"}],
    }
    report = pr.build_audit_report(
        reg,
        listeners=listeners,
        now=t0 + timedelta(hours=3),
        prune=True,
        prune_missing_paths=True,
    )
    assert len(report["expired_or_dead_temp"]) == 1
    assert len(report["missing_project_paths"]) == 1
    assert report["missing_project_paths"][0]["name"] == "ghost"
    assert [u["port"] for u in report["unregistered_listening"]] == [11434]
    # Only `alive` remains after prune + prune_missing_paths.
    assert [e["name"] for e in reg["entries"].values()] == ["alive"]


def test_parse_netstat_windows_ipv4_and_ipv6():
    sample = """
Active Connections

  Proto  Local Address          Foreign Address        State           PID
  TCP    0.0.0.0:8188           0.0.0.0:0              LISTENING       1234
  TCP    127.0.0.1:5173         0.0.0.0:0              LISTENING       5678
  TCP    [::1]:5173             [::]:0                 LISTENING       5678
  TCP    [::]:3100              [::]:0                 LISTENING       9012
  TCP    127.0.0.1:5173         127.0.0.1:60000        ESTABLISHED     5678
  UDP    0.0.0.0:5353           *:*                                    4321
"""
    proc_map = {1234: "python.exe", 5678: "node.exe", 9012: "bun.exe"}
    parsed = pr._parse_netstat_windows_output(sample, proc_map)
    assert set(parsed.keys()) == {8188, 5173, 3100}
    assert parsed[8188][0]["process"] == "python.exe"
    assert len(parsed[5173]) == 2
    assert {entry["address"] for entry in parsed[5173]} == {"127.0.0.1", "::1"}
    assert parsed[3100][0]["address"] == "::"


def test_live_socket_probe_detects_bound_port():
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.bind(("127.0.0.1", 0))
        sock.listen(1)
        bound_port = sock.getsockname()[1]
        assert pr.is_port_free(bound_port) is False
    finally:
        sock.close()
    assert pr.is_port_free(bound_port) is True


def test_cli_end_to_end_roundtrip(tmp_path: Path, capsys):
    reg_path = tmp_path / "registry.json"

    # Register a desktop app
    code, out, _ = _run_cli(
        reg_path,
        "register",
        "ollama",
        "--port",
        "11434",
        "--notes",
        "Local LLM",
        "--json",
        capsys=capsys,
    )
    assert code == 0
    assert json.loads(out)["entry"]["port"] == 11434

    # Allocate a project pair
    code, out, _ = _run_cli(
        reg_path,
        "alloc",
        "demo",
        "--roles",
        "frontend,backend",
        "--path",
        str(tmp_path),
        "--json",
        capsys=capsys,
    )
    assert code == 0
    alloc_data = json.loads(out)
    assert len(alloc_data["allocated"]) == 2
    fe_port = alloc_data["allocated"][0]["port"]
    be_port = alloc_data["allocated"][1]["port"]
    assert 3100 <= fe_port <= 3999
    assert 8100 <= be_port <= 8999

    # Allocate a temp mockup lease
    code, out, _ = _run_cli(reg_path, "alloc", "--temp", "--ttl", "2h", "--json", capsys=capsys)
    assert code == 0
    temp_port = json.loads(out)["allocated"][0]["port"]
    assert 41000 <= temp_port <= 41999

    # List entries
    code, out, _ = _run_cli(reg_path, "list", "--json", capsys=capsys)
    assert code == 0
    assert len(json.loads(out)["entries"]) == 4

    # Check registered port with --expect-free fails
    code, _, _ = _run_cli(reg_path, "check", str(fe_port), "--expect-free", "--json", capsys=capsys)
    assert code == 1

    # Check unregistered numeric port with --expect-registered fails
    code, _, _ = _run_cli(reg_path, "check", "65432", "--expect-registered", "--json", capsys=capsys)
    assert code == 1

    # Update custom range via config
    code, out, _ = _run_cli(reg_path, "config", "set-range", "mockups", "42000-42099", "--json", capsys=capsys)
    assert code == 0
    assert json.loads(out)["bounds"] == [42000, 42099]

    # Release prefix
    code, out, _ = _run_cli(reg_path, "release", "demo", "--prefix", "--json", capsys=capsys)
    assert code == 0
    assert len(json.loads(out)["removed"]) == 2
