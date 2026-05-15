#!/usr/bin/env python3
"""cachyos-state MCP server — System context for CachyOS + Hyprland.

Exposes tools that OpenCode can call to query system state, verify configs,
search packages, and inspect hardware. Designed to run on a CachyOS machine
with Hyprland 0.55+. Falls back gracefully when commands are unavailable."""

import json
import subprocess
import os
import sys
from typing import Any

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent

server = Server("cachyos-state")


def run_cmd(cmd: str, timeout: int = 10) -> dict[str, Any]:
    try:
        result = subprocess.run(
            cmd,
            shell=True,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return {
            "exit_code": result.returncode,
            "stdout": result.stdout.strip(),
            "stderr": result.stderr.strip(),
        }
    except subprocess.TimeoutExpired:
        return {"exit_code": -1, "stdout": "", "stderr": f"Command timed out after {timeout}s"}
    except Exception as e:
        return {"exit_code": -1, "stdout": "", "stderr": str(e)}


def run_json_cmd(cmd: str, timeout: int = 10) -> dict[str, Any]:
    r = run_cmd(cmd, timeout)
    if r["exit_code"] != 0:
        return {"error": r.get("stderr", "") or f"exit_code={r['exit_code']}"}
    try:
        return json.loads(r["stdout"])
    except json.JSONDecodeError:
        return {"raw": r["stdout"]}


def cmd_ok(cmd: str, timeout: int = 10) -> bool:
    return run_cmd(cmd, timeout)["exit_code"] == 0


# --------------------------------------------------------------------------- #
# Tool definitions
# --------------------------------------------------------------------------- #


@server.tool("hyprland_state")
def hyprland_state() -> list[TextContent]:
    """Get current Hyprland state: monitors, workspaces, clients, active window.
    Returns structured JSON. Fails gracefully if Hyprland is not running."""
    if not cmd_ok("which hyprctl"):
        return [TextContent(type="text", text=json.dumps({"error": "hyprctl not found. Is Hyprland running?"}))]

    monitors = run_json_cmd("hyprctl -j monitors")
    workspaces = run_json_cmd("hyprctl -j workspaces")
    clients = run_json_cmd("hyprctl -j clients")
    active = run_json_cmd("hyprctl -j activewindow")
    version = run_cmd("hyprctl version")

    state = {
        "hyprland_version": version.get("stdout", "").split("\n")[0] if version["exit_code"] == 0 else "unknown",
        "monitors": monitors if not isinstance(monitors, dict) or "error" not in monitors else [],
        "workspaces": workspaces if not isinstance(workspaces, dict) or "error" not in workspaces else [],
        "clients": clients if not isinstance(clients, dict) or "error" not in clients else [],
        "active_window": active if not isinstance(active, dict) or "error" not in active else {},
    }

    return [TextContent(type="text", text=json.dumps(state, indent=2))]


@server.tool("system_overview")
def system_overview() -> list[TextContent]:
    """Get system overview: kernel, GPU, RAM, disk, failed services, pending updates.
    Works on any Linux system. Some fields may be empty on non-CachyOS."""
    kernel = run_cmd("uname -r")
    hostname = run_cmd("hostname")
    user = run_cmd("whoami")
    os_info = run_cmd("cat /etc/os-release 2>/dev/null | grep ^NAME=")
    cpu = run_cmd("lscpu 2>/dev/null | grep -E 'Model name|Architecture' | head -2")
    mem = run_cmd("free -h | grep Mem")
    disk = run_cmd("df -h / | tail -1")
    gpu = run_cmd("lspci -nn 2>/dev/null | grep -iE 'vga|3d|display'")
    failed_svc = run_cmd("systemctl --failed 2>/dev/null | head -20")
    user_svc = run_cmd("systemctl --user --failed 2>/dev/null | head -20")
    updates = run_cmd("checkupdates 2>/dev/null | wc -l", timeout=30)
    aur_updates = run_cmd("paru -Qua 2>/dev/null | wc -l", timeout=30)
    hypr = cmd_ok("which hyprctl")

    overview = {
        "kernel": kernel.get("stdout", ""),
        "hostname": hostname.get("stdout", ""),
        "user": user.get("stdout", ""),
        "os": os_info.get("stdout", "").replace('NAME="', "").replace('"', ""),
        "cpu": cpu.get("stdout", ""),
        "memory": mem.get("stdout", ""),
        "disk_root": disk.get("stdout", ""),
        "gpu": gpu.get("stdout", ""),
        "failed_services": failed_svc.get("stdout", ""),
        "failed_user_services": user_svc.get("stdout", ""),
        "pending_updates": updates.get("stdout", "0"),
        "pending_aur_updates": aur_updates.get("stdout", "0"),
        "hyprland_running": hypr,
    }

    return [TextContent(type="text", text=json.dumps(overview, indent=2))]


@server.tool("package_search")
def package_search(query: str) -> list[TextContent]:
    """Search for packages in official repos and AUR.
    Args:
        query: Package name or search term.
    Returns structured list of matching packages."""
    repos = run_cmd(f"pacman -Ss {query} 2>/dev/null | head -40", timeout=15)
    aur = run_cmd(f"paru -Ss {query} 2>/dev/null | head -40", timeout=30)

    results = {
        "query": query,
        "official_repos": repos.get("stdout", "(empty or paru not available)"),
        "aur": aur.get("stdout", "(empty or paru not available)"),
    }

    return [TextContent(type="text", text=json.dumps(results, indent=2))]


@server.tool("config_validate")
def config_validate() -> list[TextContent]:
    """Validate Hyprland config by attempting a reload.
    Returns success/failure and any error messages from hyprctl reload."""
    if not cmd_ok("which hyprctl"):
        return [TextContent(type="text", text=json.dumps({"error": "hyprctl not found"}))]

    reload_result = run_cmd("hyprctl reload 2>&1", timeout=10)
    log_result = run_cmd("tail -10 ~/.local/share/hyprland/hyprland.log 2>/dev/null", timeout=5)

    validation = {
        "reload_exit_code": reload_result["exit_code"],
        "reload_output": reload_result.get("stdout", ""),
        "reload_errors": reload_result.get("stderr", ""),
        "recent_log": log_result.get("stdout", ""),
        "success": reload_result["exit_code"] == 0,
    }

    return [TextContent(type="text", text=json.dumps(validation, indent=2))]


@server.tool("gpu_info")
def gpu_info() -> list[TextContent]:
    """Get detailed GPU information: hardware, drivers, and NVIDIA-specific data."""
    gpu_hw = run_cmd("lspci -nn 2>/dev/null | grep -iE 'vga|3d|display'")
    nvidia = run_cmd("pacman -Q | grep -i nvidia 2>/dev/null")
    nvidia_smi = run_cmd("nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader 2>/dev/null", timeout=10)
    mesa = run_cmd("pacman -Q mesa 2>/dev/null")
    vulkan = run_cmd("pacman -Q vulkan-icd-loader 2>/dev/null")

    info = {
        "gpu_hardware": gpu_hw.get("stdout", ""),
        "nvidia_packages": nvidia.get("stdout", "").split("\n") if nvidia.get("stdout") else [],
        "nvidia_smi": nvidia_smi.get("stdout", "(nvidia-smi not available)"),
        "mesa": mesa.get("stdout", ""),
        "vulkan_icd": vulkan.get("stdout", ""),
    }

    return [TextContent(type="text", text=json.dumps(info, indent=2))]


@server.tool("service_status")
def service_status(name: str, user: bool = False) -> list[TextContent]:
    """Get detailed status of a systemd service.
    Args:
        name: Service name (e.g. 'hypridle', 'snapper-timeline.timer').
        user: Whether to check as user service (systemctl --user) instead of system.
    """
    flag = "--user" if user else ""
    status = run_cmd(f"systemctl {flag} status {name} 2>&1", timeout=10)
    is_enabled = run_cmd(f"systemctl {flag} is-enabled {name} 2>&1", timeout=5)

    result = {
        "service": name,
        "user_service": user,
        "status_output": status.get("stdout", "") + "\n" + status.get("stderr", ""),
        "is_enabled": is_enabled.get("stdout", "unknown"),
    }

    return [TextContent(type="text", text=json.dumps(result, indent=2))]


@server.tool("config_read")
def config_read(path: str) -> list[TextContent]:
    """Read a config file with metadata (exists, permissions, size, content).
    Args:
        path: Absolute path to the config file. Supports ~ expansion.
    """
    path = os.path.expanduser(path)

    exists = run_cmd(f"test -e {path} && echo yes || echo no")
    stat = run_cmd(f"stat -c '%a %U %G %s' {path} 2>/dev/null", timeout=5) if exists.get("stdout") == "yes" else {}
    content = run_cmd(f"cat {path} 2>/dev/null", timeout=10) if exists.get("stdout") == "yes" else {}

    result = {
        "path": path,
        "exists": exists.get("stdout") == "yes",
        "stat": stat.get("stdout", "") if stat else "",
        "content": content.get("stdout", "") if content else "",
    }

    return [TextContent(type="text", text=json.dumps(result, indent=2))]


@server.tool("disk_snapshot")
def disk_snapshot() -> list[TextContent]:
    """List BTRFS snapshots if available. Useful before risky system changes."""
    snapshots = run_cmd("sudo snapper list 2>/dev/null || echo 'snapper not available'", timeout=15)
    btrfs = run_cmd("btrfs subvolume list / 2>/dev/null | head -20", timeout=10)

    result = {
        "snapper_list": snapshots.get("stdout", ""),
        "btrfs_subvolumes": btrfs.get("stdout", ""),
    }

    return [TextContent(type="text", text=json.dumps(result, indent=2))]


@server.tool("installed_packages")
def installed_packages(query: str = "") -> list[TextContent]:
    """List installed packages, optionally filtered by query.
    Args:
        query: Optional filter string. If empty, lists all explicitly installed packages.
    """
    if query:
        result = run_cmd(f"pacman -Qe | grep -i {query} 2>/dev/null | head -30", timeout=10)
    else:
        result = run_cmd("pacman -Qe 2>/dev/null | wc -l", timeout=10)
        count = result.get("stdout", "?")
        sample = run_cmd("pacman -Qe 2>/dev/null | head -50", timeout=10)
        return [TextContent(type="text", text=json.dumps({
            "total_explicitly_installed": count,
            "sample": sample.get("stdout", ""),
        }, indent=2))]

    return [TextContent(type="text", text=json.dumps({
        "query": query,
        "results": result.get("stdout", ""),
    }, indent=2))]


# --------------------------------------------------------------------------- #
# Server entry point
# --------------------------------------------------------------------------- #


async def main():
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            server.create_initialization_options(),
        )


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())