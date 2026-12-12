#!/usr/bin/env python3
"""Cross-platform local port registry CLI for projects, desktop apps, and temporary leases.

Zero external dependencies (Python 3.10+ stdlib). Stores machine-local state outside git
(OS app-data directory, or PORT_REGISTRY_PATH / --registry).
"""

from __future__ import annotations

import argparse
import csv
import ctypes
import io
import json
import os
import platform
import re
import socket
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

SCHEMA_VERSION = 1

DEFAULT_RANGES: dict[str, list[int]] = {
    "project": [3100, 3999],
    "backend": [8100, 8999],
    "temp": [41000, 41999],
}

VALID_KINDS = ("project", "external", "temp")
DEFAULT_TEMP_TTL = "24h"
LOCK_TIMEOUT_SECONDS = 5.0
STALE_LOCK_SECONDS = 30.0

# Well-known OS/background processes hidden by default during `scan` unless --all is passed.
WINDOWS_SYSTEM_PROCESSES = {
    "system",
    "idle",
    "svchost.exe",
    "services.exe",
    "lsass.exe",
    "wininit.exe",
    "spoolsv.exe",
    "msdtc.exe",
    "searchindexer.exe",
    "iphlpsvc",
}

DURATION_RE = re.compile(r"^(?:(\d+)d)?(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?$", re.IGNORECASE)
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


class RegistryError(Exception):
    """Expected operational error returned cleanly to CLI callers."""


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def format_iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    normalized = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        dt = datetime.fromisoformat(normalized)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def parse_duration(spec: str) -> timedelta:
    text = spec.strip()
    if not text:
        raise RegistryError("Duration cannot be empty (examples: 30m, 2h, 24h, 7d).")
    if text.isdigit():
        seconds = int(text)
        if seconds <= 0:
            raise RegistryError("Duration must be greater than zero.")
        return timedelta(seconds=seconds)
    match = DURATION_RE.match(text)
    if not match or not any(match.groups()):
        raise RegistryError(f"Invalid duration '{spec}'. Use forms like 30m, 2h, 24h, 7d, or 1h30m.")
    days, hours, minutes, seconds = (int(g) if g else 0 for g in match.groups())
    delta = timedelta(days=days, hours=hours, minutes=minutes, seconds=seconds)
    if delta.total_seconds() <= 0:
        raise RegistryError("Duration must be greater than zero.")
    return delta


def validate_name(name: str) -> str:
    cleaned = name.strip()
    if not NAME_RE.match(cleaned):
        raise RegistryError(
            f"Invalid entry name '{name}'. Use 1-64 chars: letters, digits, '.', '_', '-' (starting with alphanumeric)."
        )
    return cleaned


def validate_port(port: int) -> int:
    if not (1 <= port <= 65535):
        raise RegistryError(f"Port {port} is out of range (1-65535).")
    return port


def parse_range_spec(spec: str, configured_ranges: dict[str, list[int]]) -> tuple[int, int]:
    if spec in configured_ranges:
        start, end = configured_ranges[spec]
        return int(start), int(end)
    if "-" in spec:
        parts = spec.split("-", 1)
        if parts[0].isdigit() and parts[1].isdigit():
            start, end = int(parts[0]), int(parts[1])
            validate_port(start)
            validate_port(end)
            if start > end:
                raise RegistryError(f"Invalid range '{spec}': start must be <= end.")
            return start, end
    available = ", ".join(sorted(configured_ranges.keys()))
    raise RegistryError(f"Unknown range '{spec}'. Use one of [{available}] or 'START-END'.")


def default_registry_path() -> Path:
    env_override = os.environ.get("PORT_REGISTRY_PATH")
    if env_override:
        return Path(env_override).expanduser()
    system = platform.system()
    if system == "Windows":
        local_app_data = os.environ.get("LOCALAPPDATA")
        base = Path(local_app_data) if local_app_data else Path.home() / "AppData" / "Local"
        return base / "port-registry" / "registry.json"
    if system == "Darwin":
        return Path.home() / "Library" / "Application Support" / "port-registry" / "registry.json"
    xdg_data = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg_data) if xdg_data else Path.home() / ".local" / "share"
    return base / "port-registry" / "registry.json"


def empty_registry() -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "ranges": {k: list(v) for k, v in DEFAULT_RANGES.items()},
        "entries": {},
    }


def normalize_registry(data: dict[str, Any]) -> dict[str, Any]:
    result = empty_registry()
    if isinstance(data.get("ranges"), dict):
        for key, bounds in data["ranges"].items():
            if (
                isinstance(key, str)
                and isinstance(bounds, list)
                and len(bounds) == 2
                and all(isinstance(x, int) for x in bounds)
                and 1 <= bounds[0] <= bounds[1] <= 65535
            ):
                result["ranges"][key] = [bounds[0], bounds[1]]
    if isinstance(data.get("entries"), dict):
        result["entries"] = dict(data["entries"])
    return result


@contextmanager
def registry_lock(registry_path: Path) -> Iterator[None]:
    registry_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = registry_path.with_name(registry_path.name + ".lock")
    deadline = time.monotonic() + LOCK_TIMEOUT_SECONDS
    acquired = False

    while not acquired:
        try:
            fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            try:
                os.write(fd, f"{os.getpid()}:{time.time()}\n".encode("ascii"))
            finally:
                os.close(fd)
            acquired = True
        except FileExistsError:
            try:
                age = time.time() - lock_path.stat().st_mtime
                if age > STALE_LOCK_SECONDS:
                    lock_path.unlink(missing_ok=True)
                    continue
            except FileNotFoundError:
                continue
            if time.monotonic() >= deadline:
                raise RegistryError(f"Timed out waiting for lock file: {lock_path}")
            time.sleep(0.05)

    try:
        yield
    finally:
        try:
            lock_path.unlink(missing_ok=True)
        except OSError:
            pass


def load_registry(registry_path: Path) -> dict[str, Any]:
    if not registry_path.exists():
        return empty_registry()
    try:
        raw = json.loads(registry_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise RegistryError(f"Registry file is corrupted JSON ({registry_path}): {exc}") from exc
    if not isinstance(raw, dict):
        raise RegistryError(f"Registry file root must be a JSON object ({registry_path}).")
    return normalize_registry(raw)


def save_registry(registry_path: Path, data: dict[str, Any]) -> None:
    registry_path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(data, indent=2, sort_keys=True) + "\n"
    fd, tmp_name = tempfile.mkstemp(prefix=".registry.", suffix=".tmp", dir=str(registry_path.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, registry_path)
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


def is_pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if platform.system() == "Windows":
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        STILL_ACTIVE = 259
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
        if not handle:
            err = ctypes.get_last_error()
            # Access denied means process exists under another privilege level.
            return err == 5
        try:
            exit_code = ctypes.c_ulong()
            if not kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
                return False
            return exit_code.value == STILL_ACTIVE
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False


def is_port_free(port: int) -> bool:
    """Probe whether TCP `port` can be bound on localhost and wildcard addresses.

    Intentionally avoids SO_REUSEADDR on Windows so dual-bind hijacking does not mask
    an active listener, and catches WSAEACCES (Windows Hyper-V excluded port ranges).
    """
    ipv4_targets = ("127.0.0.1", "0.0.0.0")
    for host in ipv4_targets:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            if platform.system() != "Windows":
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind((host, port))
        except OSError:
            return False
        finally:
            sock.close()

    if socket.has_ipv6:
        for host6 in ("::1", "::"):
            sock6 = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
            try:
                if platform.system() != "Windows":
                    sock6.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                if hasattr(socket, "IPV6_V6ONLY"):
                    try:
                        sock6.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
                    except OSError:
                        pass
                sock6.bind((host6, port))
            except OSError as exc:
                # Ignore IPv6 unavailable on host (EADDRNOTAVAIL / EAFNOSUPPORT); reject if in use/excluded.
                win_err = getattr(exc, "winerror", None)
                if win_err in (10049, 10047) or exc.errno in (99, 97, 49, 47):
                    continue
                return False
            finally:
                sock6.close()

    return True


def _windows_process_map() -> dict[int, str]:
    proc_map: dict[int, str] = {}
    try:
        completed = subprocess.run(
            ["tasklist", "/FO", "CSV", "/NH"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return proc_map
    if completed.returncode != 0:
        return proc_map
    reader = csv.reader(io.StringIO(completed.stdout))
    for row in reader:
        if len(row) >= 2 and row[1].strip().isdigit():
            proc_map[int(row[1].strip())] = row[0].strip()
    return proc_map


def _parse_addr_port(endpoint: str) -> tuple[str, int] | None:
    ep = endpoint.strip()
    if ep.startswith("["):
        match = re.match(r"^\[([^\]]+)\]:(\d+)$", ep)
        if match:
            return match.group(1), int(match.group(2))
        return None
    if ":" not in ep:
        return None
    host, port_str = ep.rsplit(":", 1)
    if not port_str.isdigit():
        return None
    return host, int(port_str)


def list_os_listeners() -> dict[int, list[dict[str, Any]]]:
    """Return active TCP listeners grouped by port: {port: [{address, pid, process}]}."""
    system = platform.system()
    if system == "Windows":
        return _list_listeners_windows()
    if system == "Darwin":
        return _list_listeners_lsof()
    listeners = _list_listeners_ss()
    if listeners is not None:
        return listeners
    return _list_listeners_lsof()


def _parse_netstat_windows_output(stdout: str, proc_map: dict[int, str]) -> dict[int, list[dict[str, Any]]]:
    result: dict[int, list[dict[str, Any]]] = {}
    seen: set[tuple[int, str, int | None]] = set()
    for line in stdout.splitlines():
        parts = line.split()
        if len(parts) < 5 or parts[0].upper() != "TCP" or parts[3].upper() != "LISTENING":
            continue
        parsed = _parse_addr_port(parts[1])
        if not parsed:
            continue
        addr, port = parsed
        pid = int(parts[4]) if parts[4].isdigit() else None
        key = (port, addr, pid)
        if key in seen:
            continue
        seen.add(key)
        result.setdefault(port, []).append(
            {
                "address": addr,
                "pid": pid,
                "process": proc_map.get(pid) if pid is not None else None,
            }
        )
    return result


def _list_listeners_windows() -> dict[int, list[dict[str, Any]]]:
    try:
        completed = subprocess.run(
            ["netstat", "-ano"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return {}
    if completed.returncode != 0:
        return {}

    proc_map = _windows_process_map()
    return _parse_netstat_windows_output(completed.stdout, proc_map)


def _list_listeners_ss() -> dict[int, list[dict[str, Any]]] | None:
    try:
        completed = subprocess.run(
            ["ss", "-tlnpH"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if completed.returncode != 0:
        return None
    result: dict[int, list[dict[str, Any]]] = {}
    for line in completed.stdout.splitlines():
        parts = line.split()
        if len(parts) < 4:
            continue
        parsed = _parse_addr_port(parts[3])
        if not parsed:
            continue
        addr, port = parsed
        pid = None
        proc = None
        rest = " ".join(parts[5:]) if len(parts) > 5 else ""
        proc_match = re.search(r'"([^"]+)"', rest)
        pid_match = re.search(r"pid=(\d+)", rest)
        if proc_match:
            proc = proc_match.group(1)
        if pid_match:
            pid = int(pid_match.group(1))
        result.setdefault(port, []).append({"address": addr, "pid": pid, "process": proc})
    return result


def _list_listeners_lsof() -> dict[int, list[dict[str, Any]]]:
    result: dict[int, list[dict[str, Any]]] = {}
    try:
        completed = subprocess.run(
            ["lsof", "-nP", "-iTCP", "-sTCP:LISTEN"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return result
    if completed.returncode != 0:
        return result
    lines = completed.stdout.splitlines()
    for line in lines[1:]:
        parts = line.split()
        if len(parts) < 9:
            continue
        proc = parts[0]
        pid = int(parts[1]) if parts[1].isdigit() else None
        endpoint = parts[-2] if parts[-1] == "(LISTEN)" else parts[-1]
        parsed = _parse_addr_port(endpoint)
        if not parsed:
            continue
        addr, port = parsed
        result.setdefault(port, []).append({"address": addr, "pid": pid, "process": proc})
    return result


def reap_expired_temp_entries(
    registry: dict[str, Any],
    *,
    now: datetime | None = None,
    pid_checker=is_pid_alive,
    dry_run: bool = False,
) -> list[dict[str, Any]]:
    """Remove expired or dead-PID temporary leases. Returns list of reaped items."""
    current = now or utc_now()
    reaped: list[dict[str, Any]] = []
    entries = registry["entries"]

    for port_key in list(entries.keys()):
        entry = entries[port_key]
        if entry.get("kind") != "temp":
            continue
        reason = None
        expires_at = parse_iso(entry.get("expires_at"))
        if expires_at is not None and expires_at <= current:
            reason = "expired"
        else:
            pid = entry.get("pid")
            if isinstance(pid, int) and not pid_checker(pid):
                reason = f"pid {pid} exited"
        if reason:
            reaped.append({"port": entry["port"], "name": entry["name"], "reason": reason})
            if not dry_run:
                del entries[port_key]
    return reaped


def find_entry_by_name(registry: dict[str, Any], name: str) -> dict[str, Any] | None:
    target = name.lower()
    for entry in registry["entries"].values():
        if str(entry.get("name", "")).lower() == target:
            return entry
    return None


def pick_free_port(
    registry: dict[str, Any],
    start: int,
    end: int,
    *,
    port_checker=is_port_free,
    reserved_ports: set[int] | None = None,
) -> int:
    taken = {int(k) for k in registry["entries"].keys()}
    if reserved_ports:
        taken |= reserved_ports
    for candidate in range(start, end + 1):
        if candidate in taken:
            continue
        if port_checker(candidate):
            return candidate
    raise RegistryError(f"No free port available in range {start}-{end}.")


def default_range_for(kind: str, role: str | None, ranges: dict[str, list[int]]) -> str:
    if kind == "temp":
        return "temp"
    if role and role.lower() in ("backend", "api", "server", "db", "worker") and "backend" in ranges:
        return "backend"
    return "project"


def allocate_entries(
    registry: dict[str, Any],
    *,
    name: str | None,
    kind: str,
    requested_port: int | None = None,
    range_spec: str | None = None,
    roles: list[str] | None = None,
    project_path: str | None = None,
    notes: str | None = None,
    ttl: str | None = None,
    pid: int | None = None,
    now: datetime | None = None,
    port_checker=is_port_free,
    pid_checker=is_pid_alive,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Core allocation logic (mutates `registry` in memory). Returns (allocated_results, reaped)."""
    if kind not in VALID_KINDS:
        raise RegistryError(f"Invalid kind '{kind}'. Expected one of: {', '.join(VALID_KINDS)}.")

    current = now or utc_now()
    reaped = reap_expired_temp_entries(registry, now=current, pid_checker=pid_checker)

    if roles:
        if not name:
            raise RegistryError("A base project name is required when using --roles.")
        if requested_port is not None:
            raise RegistryError("--port cannot be combined with --roles.")
        clean_base = validate_name(name)
        role_list = [validate_name(r) for r in roles]
        targets = [(f"{clean_base}.{role}", role) for role in role_list]
    else:
        if name:
            targets = [(validate_name(name), None)]
        elif kind == "temp":
            targets = [(None, None)]
        else:
            raise RegistryError(f"A name is required for kind '{kind}' (only --temp may omit a name).")

    ttl_delta = parse_duration(ttl or DEFAULT_TEMP_TTL) if kind == "temp" else None
    resolved_path = str(Path(project_path).expanduser().resolve()) if project_path else None

    results: list[dict[str, Any]] = []
    batch_ports: set[int] = set()
    pending_writes: list[tuple[str, dict[str, Any], str]] = []

    for target_name, role in targets:
        if target_name is not None:
            existing = find_entry_by_name(registry, target_name)
            if existing is not None:
                if requested_port is not None and existing["port"] != requested_port:
                    raise RegistryError(
                        f"'{target_name}' is already registered on port {existing['port']} "
                        f"(requested {requested_port}). Release it first to change ports."
                    )
                if existing.get("kind") != kind:
                    raise RegistryError(
                        f"'{target_name}' is already registered as kind '{existing['kind']}' on port {existing['port']}."
                    )
                updated = dict(existing)
                updated["updated_at"] = format_iso(current)
                if resolved_path is not None:
                    updated["project_path"] = resolved_path
                if notes is not None:
                    updated["notes"] = notes
                if kind == "temp":
                    updated["expires_at"] = format_iso(current + ttl_delta)  # type: ignore[operator]
                    if pid is not None:
                        updated["pid"] = pid
                pending_writes.append((str(updated["port"]), updated, "existing"))
                batch_ports.add(int(updated["port"]))
                continue

        if requested_port is not None:
            port = validate_port(requested_port)
            if str(port) in registry["entries"]:
                holder = registry["entries"][str(port)]
                raise RegistryError(
                    f"Port {port} is already registered to '{holder['name']}' ({holder['kind']})."
                )
            if not port_checker(port):
                raise RegistryError(
                    f"Port {port} is currently in use or blocked by the OS. "
                    f"Use `register` if you want to record an already-running app."
                )
        else:
            chosen_range_name = range_spec or default_range_for(kind, role, registry["ranges"])
            start, end = parse_range_spec(chosen_range_name, registry["ranges"])
            port = pick_free_port(
                registry,
                start,
                end,
                port_checker=port_checker,
                reserved_ports=batch_ports,
            )

        final_name = target_name or f"temp-{port}"
        entry: dict[str, Any] = {
            "port": port,
            "name": final_name,
            "kind": kind,
            "protocol": "tcp",
            "project_path": resolved_path,
            "notes": notes,
            "pid": pid if kind == "temp" else None,
            "created_at": format_iso(current),
            "updated_at": format_iso(current),
            "expires_at": format_iso(current + ttl_delta) if ttl_delta else None,
        }
        batch_ports.add(port)
        pending_writes.append((str(port), entry, "allocated"))

    for port_key, entry, status in pending_writes:
        registry["entries"][port_key] = entry
        results.append({"status": status, **entry})

    return results, reaped


def register_entry(
    registry: dict[str, Any],
    *,
    name: str,
    port: int,
    kind: str = "external",
    project_path: str | None = None,
    notes: str | None = None,
    replace: bool = False,
    now: datetime | None = None,
) -> dict[str, Any]:
    if kind not in ("external", "project"):
        raise RegistryError("`register` supports kind 'external' or 'project'. Use `alloc --temp` for temporary leases.")
    clean_name = validate_name(name)
    validate_port(port)
    current = now or utc_now()

    port_key = str(port)
    existing_port = registry["entries"].get(port_key)
    if existing_port and existing_port["name"].lower() != clean_name.lower() and not replace:
        raise RegistryError(
            f"Port {port} is already registered to '{existing_port['name']}' ({existing_port['kind']}). "
            "Pass --replace to overwrite."
        )

    existing_name = find_entry_by_name(registry, clean_name)
    if existing_name and existing_name["port"] != port:
        if not replace:
            raise RegistryError(
                f"'{clean_name}' is already registered on port {existing_name['port']}. Pass --replace to move it."
            )
        del registry["entries"][str(existing_name["port"])]

    resolved_path = str(Path(project_path).expanduser().resolve()) if project_path else None
    created_at = existing_port["created_at"] if (existing_port and existing_port["name"].lower() == clean_name.lower()) else format_iso(current)
    entry = {
        "port": port,
        "name": clean_name,
        "kind": kind,
        "protocol": "tcp",
        "project_path": resolved_path if resolved_path is not None else (existing_port.get("project_path") if existing_port else None),
        "notes": notes if notes is not None else (existing_port.get("notes") if existing_port else None),
        "pid": None,
        "created_at": created_at,
        "updated_at": format_iso(current),
        "expires_at": None,
    }
    registry["entries"][port_key] = entry
    return entry


def release_entries(
    registry: dict[str, Any],
    target: str,
    *,
    prefix: bool = False,
) -> list[dict[str, Any]]:
    removed: list[dict[str, Any]] = []
    entries = registry["entries"]

    if prefix:
        match_prefix = target.lower()
        for key in list(entries.keys()):
            name_lower = str(entries[key].get("name", "")).lower()
            if name_lower == match_prefix or name_lower.startswith(match_prefix + "."):
                removed.append(entries.pop(key))
        return removed

    if target.isdigit():
        entry = entries.pop(str(int(target)), None)
        if entry:
            removed.append(entry)
        return removed

    found = find_entry_by_name(registry, target)
    if found:
        removed.append(entries.pop(str(found["port"])))
    return removed


def build_audit_report(
    registry: dict[str, Any],
    *,
    listeners: dict[int, list[dict[str, Any]]],
    now: datetime | None = None,
    pid_checker=is_pid_alive,
    prune: bool = False,
    prune_missing_paths: bool = False,
) -> dict[str, Any]:
    reaped_temp = reap_expired_temp_entries(
        registry,
        now=now,
        pid_checker=pid_checker,
        dry_run=not prune,
    )

    missing_paths: list[dict[str, Any]] = []
    for key in list(registry["entries"].keys()):
        entry = registry["entries"][key]
        proj_path = entry.get("project_path")
        if proj_path and not Path(proj_path).exists():
            missing_paths.append({"port": entry["port"], "name": entry["name"], "project_path": proj_path})
            if prune and prune_missing_paths:
                del registry["entries"][key]

    registered_ports = {int(k) for k in registry["entries"].keys()}
    unregistered_listening: list[dict[str, Any]] = []
    for port in sorted(listeners.keys()):
        if port in registered_ports:
            continue
        procs = listeners[port]
        if _is_system_noise(port, procs):
            continue
        unregistered_listening.append({"port": port, "listeners": procs})

    return {
        "expired_or_dead_temp": reaped_temp,
        "missing_project_paths": missing_paths,
        "unregistered_listening": unregistered_listening,
        "pruned": prune,
    }


def _is_system_noise(port: int, procs: list[dict[str, Any]]) -> bool:
    if platform.system() != "Windows":
        return False
    if port >= 49152:
        names = {(p.get("process") or "").lower() for p in procs}
        if names and names.issubset(WINDOWS_SYSTEM_PROCESSES | {""}):
            return True
    if port in (135, 139, 445):
        return True
    return False


def _print_table(headers: list[str], rows: list[list[str]]) -> None:
    if not rows:
        print("(none)")
        return
    widths = [len(h) for h in headers]
    for row in rows:
        for idx, cell in enumerate(row):
            widths[idx] = max(widths[idx], len(cell))
    fmt = "  ".join(f"{{:<{w}}}" for w in widths)
    print(fmt.format(*headers))
    print("  ".join("-" * w for w in widths))
    for row in rows:
        print(fmt.format(*row))


def cmd_alloc(args: argparse.Namespace, reg_path: Path) -> int:
    kind = "temp" if args.temp else ("external" if args.external else args.kind)
    roles = [r.strip() for r in args.roles.split(",") if r.strip()] if args.roles else None

    with registry_lock(reg_path):
        registry = load_registry(reg_path)
        allocated, reaped = allocate_entries(
            registry,
            name=args.name,
            kind=kind,
            requested_port=args.port,
            range_spec=args.range,
            roles=roles,
            project_path=args.path,
            notes=args.notes,
            ttl=args.ttl,
            pid=args.pid,
        )
        save_registry(reg_path, registry)

    payload = {
        "registry": str(reg_path),
        "allocated": allocated,
        "reaped": reaped,
    }
    if args.json:
        print(json.dumps(payload, indent=2))
    elif args.port_only:
        for item in allocated:
            print(item["port"])
    else:
        for item in allocated:
            extra = f" (expires {item['expires_at']})" if item.get("expires_at") else ""
            print(f"{item['status'].upper():9s} {item['port']:5d}  {item['name']} [{item['kind']}]{extra}")
        if reaped:
            print(f"Reaped {len(reaped)} stale temp lease(s).")
    return 0


def cmd_register(args: argparse.Namespace, reg_path: Path) -> int:
    with registry_lock(reg_path):
        registry = load_registry(reg_path)
        entry = register_entry(
            registry,
            name=args.name,
            port=args.port,
            kind=args.kind,
            project_path=args.path,
            notes=args.notes,
            replace=args.replace,
        )
        save_registry(reg_path, registry)

    listeners = list_os_listeners().get(entry["port"], [])
    payload = {
        "registry": str(reg_path),
        "entry": entry,
        "listening": bool(listeners),
        "listeners": listeners,
    }
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        live = f" (currently listening: {', '.join(p.get('process') or str(p.get('pid')) for p in listeners)})" if listeners else " (not currently listening)"
        print(f"REGISTERED {entry['port']:5d}  {entry['name']} [{entry['kind']}]{live}")
    return 0


def cmd_release(args: argparse.Namespace, reg_path: Path) -> int:
    with registry_lock(reg_path):
        registry = load_registry(reg_path)
        removed = release_entries(registry, args.target, prefix=args.prefix)
        if removed:
            save_registry(reg_path, registry)

    if not removed:
        if args.json:
            print(json.dumps({"removed": [], "found": False}, indent=2))
        else:
            print(f"No matching entry found for '{args.target}'.", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps({"removed": removed, "found": True}, indent=2))
    else:
        for item in removed:
            print(f"RELEASED  {item['port']:5d}  {item['name']} [{item['kind']}]")
    return 0


def cmd_list(args: argparse.Namespace, reg_path: Path) -> int:
    reaped: list[dict[str, Any]] = []
    if args.no_reap:
        registry = load_registry(reg_path)
    else:
        with registry_lock(reg_path):
            registry = load_registry(reg_path)
            reaped = reap_expired_temp_entries(registry)
            if reaped:
                save_registry(reg_path, registry)

    listeners = list_os_listeners() if args.live else {}
    items = sorted(registry["entries"].values(), key=lambda e: int(e["port"]))
    if args.kind:
        items = [e for e in items if e.get("kind") == args.kind]
    if args.search:
        needle = args.search.lower()
        items = [
            e
            for e in items
            if needle in str(e.get("name", "")).lower()
            or needle in str(e.get("notes") or "").lower()
            or needle in str(e.get("project_path") or "").lower()
        ]

    enriched = []
    for entry in items:
        item = dict(entry)
        if args.live:
            port_listeners = listeners.get(int(entry["port"]), [])
            item["listening"] = bool(port_listeners)
            item["listeners"] = port_listeners
        enriched.append(item)

    if args.json:
        print(json.dumps({"registry": str(reg_path), "entries": enriched, "reaped": reaped}, indent=2))
        return 0

    headers = ["PORT", "NAME", "KIND"]
    if args.live:
        headers.append("LIVE")
    headers.extend(["EXPIRES", "NOTES / PATH"])
    rows: list[list[str]] = []
    for item in enriched:
        detail = item.get("notes") or item.get("project_path") or ""
        row = [str(item["port"]), str(item["name"]), str(item["kind"])]
        if args.live:
            procs = item.get("listeners", [])
            live_str = ", ".join(f"{p.get('process') or '?'}({p.get('pid')})" for p in procs) if procs else "idle"
            row.append(live_str)
        row.extend([str(item.get("expires_at") or "-"), detail])
        rows.append(row)
    _print_table(headers, rows)
    return 0


def cmd_check(args: argparse.Namespace, reg_path: Path) -> int:
    registry = load_registry(reg_path)
    listeners = list_os_listeners()

    entry = None
    port: int | None = None
    if args.target.isdigit():
        port = validate_port(int(args.target))
        entry = registry["entries"].get(str(port))
    else:
        entry = find_entry_by_name(registry, args.target)
        if entry:
            port = int(entry["port"])

    if port is None:
        payload = {"query": args.target, "registered": False, "entry": None, "listening": False, "free": None}
        if args.json:
            print(json.dumps(payload, indent=2))
        else:
            print(f"'{args.target}' is not registered.")
        return 1 if args.expect_registered else 0

    port_listeners = listeners.get(port, [])
    free = is_port_free(port)
    listening = bool(port_listeners) or not free
    payload = {
        "query": args.target,
        "port": port,
        "registered": entry is not None,
        "entry": entry,
        "listening": listening,
        "free": free,
        "listeners": port_listeners,
    }
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        reg_text = f"registered as '{entry['name']}' [{entry['kind']}]" if entry else "unregistered"
        if port_listeners:
            proc_desc = ", ".join(f"{p.get('process') or '?'} (pid {p.get('pid')})" for p in port_listeners)
            live_text = f"LISTENING ({proc_desc})"
        elif not free:
            live_text = "OCCUPIED / OS-EXCLUDED"
        else:
            live_text = "FREE"
        print(f"Port {port}: {reg_text}; OS status: {live_text}")

    if args.expect_free and (entry is not None or not free):
        return 1
    if args.expect_registered and entry is None:
        return 1
    return 0


def cmd_scan(args: argparse.Namespace, reg_path: Path) -> int:
    registry = load_registry(reg_path)
    listeners = list_os_listeners()

    results = []
    for port in sorted(listeners.keys()):
        procs = listeners[port]
        if not args.all and _is_system_noise(port, procs):
            continue
        entry = registry["entries"].get(str(port))
        if args.unregistered_only and entry is not None:
            continue
        results.append(
            {
                "port": port,
                "registered": entry is not None,
                "name": entry["name"] if entry else None,
                "kind": entry["kind"] if entry else None,
                "listeners": procs,
            }
        )

    if args.json:
        print(json.dumps({"registry": str(reg_path), "ports": results}, indent=2))
        return 0

    rows = []
    for item in results:
        procs = ", ".join(
            f"{p.get('process') or '?'} (pid {p.get('pid')}, {p.get('address')})" for p in item["listeners"]
        )
        reg_label = f"{item['name']} [{item['kind']}]" if item["registered"] else "UNREGISTERED"
        rows.append([str(item["port"]), reg_label, procs])
    _print_table(["PORT", "REGISTRY", "PROCESS / BIND"], rows)
    return 0


def cmd_audit(args: argparse.Namespace, reg_path: Path) -> int:
    listeners = list_os_listeners()
    if args.prune:
        with registry_lock(reg_path):
            registry = load_registry(reg_path)
            report = build_audit_report(
                registry,
                listeners=listeners,
                prune=True,
                prune_missing_paths=args.prune_missing_paths,
            )
            save_registry(reg_path, registry)
    else:
        registry = load_registry(reg_path)
        report = build_audit_report(registry, listeners=listeners, prune=False)

    if args.json:
        print(json.dumps({"registry": str(reg_path), **report}, indent=2))
        return 0

    print(f"Registry: {reg_path}")
    print(f"Expired/dead temp leases: {len(report['expired_or_dead_temp'])}")
    for item in report["expired_or_dead_temp"]:
        action = "PRUNED" if args.prune else "STALE"
        print(f"  - [{action}] {item['port']} {item['name']} ({item['reason']})")

    print(f"Missing project paths: {len(report['missing_project_paths'])}")
    for item in report["missing_project_paths"]:
        action = "PRUNED" if (args.prune and args.prune_missing_paths) else "MISSING"
        print(f"  - [{action}] {item['port']} {item['name']} -> {item['project_path']}")

    print(f"Unregistered active listeners: {len(report['unregistered_listening'])}")
    for item in report["unregistered_listening"]:
        procs = ", ".join(f"{p.get('process') or '?'}(pid {p.get('pid')})" for p in item["listeners"])
        print(f"  - {item['port']}: {procs}")
    return 0


def cmd_config(args: argparse.Namespace, reg_path: Path) -> int:
    if args.config_cmd == "path":
        if args.json:
            print(json.dumps({"registry": str(reg_path)}))
        else:
            print(reg_path)
        return 0

    if args.config_cmd == "show":
        registry = load_registry(reg_path)
        payload = {"registry": str(reg_path), "ranges": registry["ranges"]}
        if args.json:
            print(json.dumps(payload, indent=2))
        else:
            print(f"Registry: {reg_path}")
            for name, (start, end) in sorted(registry["ranges"].items()):
                print(f"  {name:10s} {start}-{end}")
        return 0

    if args.config_cmd == "set-range":
        range_name = validate_name(args.range_name)
        start, end = parse_range_spec(args.bounds, {})
        with registry_lock(reg_path):
            registry = load_registry(reg_path)
            registry["ranges"][range_name] = [start, end]
            save_registry(reg_path, registry)
        if args.json:
            print(json.dumps({"range": range_name, "bounds": [start, end]}, indent=2))
        else:
            print(f"Updated range '{range_name}' to {start}-{end}")
        return 0

    raise RegistryError("Unknown config subcommand.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="port_registry.py",
        description="Manage machine-local localhost port reservations (projects, external/desktop apps, and temp leases).",
    )
    parser.add_argument(
        "--registry",
        type=Path,
        default=None,
        help="Override registry JSON path (defaults to PORT_REGISTRY_PATH or OS app-data path).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # alloc
    p_alloc = sub.add_parser("alloc", help="Allocate or reuse a port reservation.")
    p_alloc.add_argument("name", nargs="?", default=None, help="Unique name (e.g., myapp or myapp.frontend). Optional with --temp.")
    p_alloc.add_argument("--kind", choices=VALID_KINDS, default="project", help="Entry kind (default: project).")
    kind_group = p_alloc.add_mutually_exclusive_group()
    kind_group.add_argument("--temp", action="store_true", help="Shorthand for --kind temp.")
    kind_group.add_argument("--external", action="store_true", help="Shorthand for --kind external.")
    p_alloc.add_argument("--port", type=int, default=None, help="Request a specific free port.")
    p_alloc.add_argument("--range", default=None, help="Named range (project, backend, temp) or START-END.")
    p_alloc.add_argument("--roles", default=None, help="Comma-separated roles to allocate atomically (e.g., frontend,backend).")
    p_alloc.add_argument("--path", default=None, help="Project directory path (checked by audit).")
    p_alloc.add_argument("--notes", default=None, help="Human-readable description.")
    p_alloc.add_argument("--ttl", default=None, help=f"Temp lease TTL (default {DEFAULT_TEMP_TTL}, e.g. 2h, 30m, 7d).")
    p_alloc.add_argument("--pid", type=int, default=None, help="Owning PID for temp lease auto-reap.")
    p_alloc.add_argument("--port-only", action="store_true", help="Print only the assigned port number(s).")
    p_alloc.add_argument("--json", action="store_true", help="Emit JSON output.")
    p_alloc.set_defaults(func=cmd_alloc)

    # register
    p_reg = sub.add_parser("register", help="Register an existing/fixed port (e.g., desktop app or running service).")
    p_reg.add_argument("name", help="Unique app/service name (e.g., comfyui, ollama, postgres).")
    p_reg.add_argument("--port", type=int, required=True, help="Port number to record.")
    p_reg.add_argument("--kind", choices=("external", "project"), default="external", help="Entry kind (default: external).")
    p_reg.add_argument("--path", default=None, help="Optional project or install directory.")
    p_reg.add_argument("--notes", default=None, help="Human-readable description.")
    p_reg.add_argument("--replace", action="store_true", help="Overwrite an existing entry on that port or move an existing name.")
    p_reg.add_argument("--json", action="store_true", help="Emit JSON output.")
    p_reg.set_defaults(func=cmd_register)

    # release
    p_rel = sub.add_parser("release", help="Remove a port reservation by name or port number.")
    p_rel.add_argument("target", help="Entry name or port number.")
    p_rel.add_argument("--prefix", action="store_true", help="Release name and all dotted roles (e.g. myapp + myapp.*).")
    p_rel.add_argument("--json", action="store_true", help="Emit JSON output.")
    p_rel.set_defaults(func=cmd_release)

    # list
    p_list = sub.add_parser("list", help="List registered ports.")
    p_list.add_argument("--kind", choices=VALID_KINDS, default=None, help="Filter by kind.")
    p_list.add_argument("--search", default=None, help="Substring filter on name, notes, or path.")
    p_list.add_argument("--live", action="store_true", help="Annotate with live OS listener status.")
    p_list.add_argument("--no-reap", action="store_true", help="Do not auto-reap expired temp leases before listing.")
    p_list.add_argument("--json", action="store_true", help="Emit JSON output.")
    p_list.set_defaults(func=cmd_list)

    # check
    p_check = sub.add_parser("check", help="Inspect a port number or registered name against registry and live OS.")
    p_check.add_argument("target", help="Port number or registered name.")
    p_check.add_argument("--expect-free", action="store_true", help="Exit 1 if registered or currently occupied.")
    p_check.add_argument("--expect-registered", action="store_true", help="Exit 1 if name is not registered.")
    p_check.add_argument("--json", action="store_true", help="Emit JSON output.")
    p_check.set_defaults(func=cmd_check)

    # scan
    p_scan = sub.add_parser("scan", help="Scan currently listening TCP ports on this machine.")
    p_scan.add_argument("--all", action="store_true", help="Include Windows system/ephemeral background listeners.")
    p_scan.add_argument("--unregistered-only", action="store_true", help="Show only listening ports not yet in the registry.")
    p_scan.add_argument("--json", action="store_true", help="Emit JSON output.")
    p_scan.set_defaults(func=cmd_scan)

    # audit
    p_audit = sub.add_parser("audit", help="Check for expired temp leases, missing project paths, and unregistered listeners.")
    p_audit.add_argument("--prune", action="store_true", help="Delete expired/dead temp leases.")
    p_audit.add_argument("--prune-missing-paths", action="store_true", help="With --prune, also delete entries whose project_path no longer exists.")
    p_audit.add_argument("--json", action="store_true", help="Emit JSON output.")
    p_audit.set_defaults(func=cmd_audit)

    # config
    p_cfg = sub.add_parser("config", help="Show or update registry path and port ranges.")
    cfg_sub = p_cfg.add_subparsers(dest="config_cmd", required=True)
    p_cfg_path = cfg_sub.add_parser("path", help="Print resolved registry JSON path.")
    p_cfg_path.add_argument("--json", action="store_true")
    p_cfg_show = cfg_sub.add_parser("show", help="Show configured port ranges.")
    p_cfg_show.add_argument("--json", action="store_true")
    p_cfg_set = cfg_sub.add_parser("set-range", help="Set a named port range (START-END).")
    p_cfg_set.add_argument("range_name", help="Range name (e.g., project, backend, temp, custom).")
    p_cfg_set.add_argument("bounds", help="Range bounds formatted as START-END (e.g., 42000-42999).")
    p_cfg_set.add_argument("--json", action="store_true")
    p_cfg.set_defaults(func=cmd_config)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    reg_path = args.registry.expanduser() if args.registry else default_registry_path()
    try:
        return args.func(args, reg_path)
    except RegistryError as exc:
        if getattr(args, "json", False):
            print(json.dumps({"error": str(exc)}, indent=2))
        else:
            print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
