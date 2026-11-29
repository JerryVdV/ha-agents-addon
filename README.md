# HA Agents – Home Assistant add-on

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

A Home Assistant add-on that runs AI coding agents – **Claude Code** and (soon) **Gemini CLI** – in a
web terminal inside Home Assistant, with access to your configuration, the `ha` CLI, the
Supervisor API and a Home Assistant MCP server.

| Add-on | Description |
|--------|-------------|
| [HA Agents](ha_agents/) | Claude Code + Gemini CLI for automations, debugging and smart home management |

Status: work in progress. See [docs/SPEC.md](docs/SPEC.md) and [docs/TICKETS.md](docs/TICKETS.md).

## Installation

[![Add Repository](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2FJerryVdV%2Fha-agents-addon)

Or manually: **Settings** → **Add-ons** → **Add-on Store** → **⋮** → **Repositories** → add
`https://github.com/JerryVdV/ha-agents-addon`.

## Credits

Forked from the excellent [Claude Code add-on by Robson Felix](https://github.com/robsonfelix/robsonfelix-hass-addons)
(MIT). Upstream history is preserved in this repository.

## License

MIT License – see [LICENSE](LICENSE).
