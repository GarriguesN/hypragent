# hypragent

Autonomous desktop management agent for **CachyOS + Hyprland 0.55+**. Powered by OpenCode with full system control.

## What it does

hypragent is an OpenCode configuration that gives an AI agent **direct control** over your CachyOS/Hyprland desktop. Instead of suggesting commands for you to run, it executes them itself.

**Example interactions:**

```
You: instala ncspot y ejecutalo
Agent: [installs ncspot, launches it, verifies window appears]
       ✓ ncspot instalado y ejecutándose

You: configura waybar con workspaces y reloj
Agent: [installs waybar, writes config, adds to autostart, launches]
       ✓ Waybar configurado y ejecutándose

You: QUE ventanas tengo abiertas?
Agent: [queries hyprland_state via MCP]
       Tienes 3 ventanas en 2 workspaces:
       - WS 1: kitty (activo), firefox
       - WS 2: VS Code
```

## Architecture

```
┌─────────────────────────────────────────────┐
│                  OpenCode                     │
│                                              │
│  ┌──────────┐  ┌─────────┐  ┌────────────┐ │
│  │  Agent    │  │  Skills │  │  MCP Server │ │
│  │ (prompt)  │──│ (knowledge)──│ (system ctx)│ │
│  └──────────┘  └─────────┘  └────────────┘ │
│       │                            │         │
│       └──── bash / edit / write ───┘         │
└─────────────────────────────────────────────┘
                    │
                    ▼
          CachyOS + Hyprland
```

| Layer | Component | Purpose |
|-------|-----------|---------|
| Agent | `.opencode/agents/hypragent.md` | Instructions: execute, don't suggest. Verify after changes. Backup before destroy. |
| Skills | `skills/` (git submodule) | Knowledge base: Hyprland Lua config, ecosystem tools, Wayland utilities, CachyOS system management |
| MCP | `mcp/cachyos-state/server.py` | Real-time system state: monitors, workspaces, packages, services, GPU info |
| Config | `opencode.json` | Model selection, `permission: "allow"`, MCP server registration, skills path |

## Setup

### Prerequisites

- CachyOS (Arch-based) with Hyprland 0.55+
- Python 3.10+ with pip
- OpenCode (`opencode`) installed

### Install

```bash
git clone https://github.com/<your-username>/hypragent.git
cd hypragent
git submodule update --init --recursive
bash scripts/setup.sh
```

### Run

```bash
cd hypragent
opencode
```

That's it. The agent starts with full permissions and MCP context.

## MCP Server Tools

The `cachyos-state` MCP server exposes these tools to the agent:

| Tool | Returns |
|------|---------|
| `hyprland_state` | Monitors, workspaces, clients, active window |
| `system_overview` | Kernel, GPU, RAM, disk, services, pending updates |
| `package_search` | Search repos + AUR for packages |
| `config_validate` | Validate hyprland.lua via `hyprctl reload` |
| `gpu_info` | GPU hardware, NVIDIA drivers, mesa info |
| `service_status` | Detailed systemd service status |
| `config_read` | Read any config file with metadata |
| `disk_snapshot` | BTRFS/snapper snapshot list |
| `installed_packages` | List installed packages, filter by name |

## Skills

Skills are loaded from the [opencode-skills-cachyos-hyprland](https://github.com/<your-username>/opencode-skills-cachyos-hyprland) submodule:

| Skill | Trigger |
|-------|---------|
| `cachyos-hyprland` | Any desktop task (routing hub) |
| `hyprland-config` | Editing `hyprland.lua`, binds, monitors, layouts |
| `hypr-ecosystem` | hyprlock, hypridle, hyprpaper, hyprcursor, etc. |
| `wayland-utilities` | waybar, wofi, mako, kitty, screenshots, clipboard |
| `cachyos-system` | pacman, paru, kernels, BTRFS, NVIDIA, gaming |

## Permissions

`opencode.json` sets `"permission": "allow"` — the agent has **full control**. It can:

- Run any command (`bash`)
- Edit any file (`edit`, `write`)
- Install/remove packages
- Start/stop services
- Modify Hyprland config and reload

The agent prompt includes safety patterns:

- **Always backup** before overwriting configs (`cp file file.bak`)
- **Always verify** after changes (`hyprctl reload` + log check)
- **Always restore** from backup if verification fails
- **Suggest BTRFS snapshots** before risky system changes

If you want to restrict permissions, change `opencode.json`:

```json
"permission": {
  "bash": { "sudo *": "ask", "*": "allow" },
  "edit": "allow"
}
```

## Project Structure

```
hypragent/
├── opencode.json                    # OpenCode config: model, permissions, MCP, skills
├── .opencode/
│   └── agents/
│       └── hypragent.md             # Agent prompt: autonomous behavior rules
├── mcp/
│   └── cachyos-state/
│       ├── server.py                # MCP server (Python)
│       └── requirements.txt         # Python deps (mcp SDK)
├── scripts/
│   └── setup.sh                     # One-command setup
├── skills/                          # Git submodule → opencode-skills-cachyos-hyprland
│   └── opencode-skills-cachyos-hyprland/
│       ├── cachyos-hyprland/
│       ├── hyprland-config/
│       ├── hypr-ecosystem/
│       ├── wayland-utilities/
│       └── cachyos-system/
├── .gitignore
└── README.md
```

## Adding the skills submodule

If you're setting up from scratch:

```bash
cd hypragent
git submodule add https://github.com/<your-username>/opencode-skills-cachyos-hyprland.git skills/opencode-skills-cachyos-hyprland
```

## Updating skills

```bash
cd skills/opencode-skills-cachyos-hyprland
git pull origin main
cd ../..
git add skills/
git commit -m "chore: update skills submodule"
```

## License

MIT