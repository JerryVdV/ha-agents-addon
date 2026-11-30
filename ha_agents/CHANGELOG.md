# Changelog

All notable changes to this project will be documented in this file.

## [0.16.2] - 2026-11-30

### Fixed
- **Codex "local database appears to be damaged" / "unable to open database file"**: SQLite
  prefers `/var/tmp` for temp files and the AppArmor profile did not allow it. The add-on
  sets `SQLITE_TMPDIR=/tmp` and the profile now allows `/var/tmp`. Reproduced and verified
  on a device.

## [0.16.1] - 2026-11-30

### Fixed
- **Local agent did not start** ("--profile `local` cannot be used while config.toml
  contains legacy `[profiles.local]`"): current Codex wants a profile in its own file. The
  add-on now writes `~/.codex/local.config.toml` (yours is kept once you remove its first
  line) and uses `approval_policy = "on-request"` (`untrusted` no longer exists). Verified
  on a device: `codex -p local` answers through LM Studio's Responses API and lists the
  Home Assistant MCP server.
- AppArmor: Codex may execute the helper links it creates in `~/.codex/tmp`.

### Changed
- **The terminal UI is English** (menu, tab bar, sign-in tab, ⇅ Keys / ⌨ Input buttons,
  notifications), like the options page; tabs are named `local` and `signin`.

## [0.16.0] - 2026-11-30

### Added
- **OpenAI Codex CLI** (`codex:` section, off by default): downloaded at runtime as a
  SHA-256 verified static musl binary into `/data/codex`, with persistent auth/sessions,
  shared `AGENTS.md`, automatic Home Assistant MCP registration, OpenAI device-auth
  detection in `login-link-watcher`, menu keys `9`/`0` and auto-launch support.
- **Local LLM agent (LM Studio / Ollama)** (`local:` section, off by default): reuses the
  Codex CLI binary via a managed `[model_providers.local]` and `[profiles.local]` in
  `~/.codex/config.toml` (with `homeassistant` MCP and `AGENTS.md`), menu keys `l`/`r`,
  own `local` tab and auto-launch support. The local profile asks before every command
  that is not read-only (`approval_policy = "untrusted"`).

### Changed
- **API keys are no longer exported to the whole terminal.** `agent-run` gives
  `GEMINI_API_KEY` only to Gemini, and `OPENAI_API_KEY` / `LOCAL_LLM_API_KEY` only to Codex,
  so the other agents do not find them in their environment (`gemini` and `codex` in the
  terminal are aliases for it). Not a wall - all agents run as root - but keys stay out of
  env dumps, logs and child processes of other vendors' agents.
- `@playwright/mcp` is pinned (0.0.86) like the other build-time tools.
- AppArmor: `/data/codex` (= `~/.codex`: sign-in, sessions) is writable, only
  `/data/codex/bin` may be executed from.

### Fixed (found in review before release)
- `~/.codex/config.toml` no longer grows by blank lines on every start; a damaged
  HA-AGENTS marker block no longer drops the owner's settings (backup + all lines kept);
  the owner's own `model`, `[mcp_servers.*]`, `[model_providers.local]` or `[profiles.local]`
  win instead of producing duplicate keys that Codex refuses; control characters are
  stripped from values written to TOML.
- `local.base_url` with `user:password@` is refused (it would be stored in config.toml);
  the check is input validation, not SSRF protection.

### Not yet verified on a device
- Codex sign-in, the Home Assistant MCP in Codex, Codex's own sandbox inside this container,
  and `wire_api = "responses"` against LM Studio / Ollama. CI only proves download +
  `codex --version` on Alpine for both architectures.

## [0.15.4] - 2026-11-30

### Changed
- **Refined app icon** (`icon.png` / `logo.png`): sleek glassmorphic smart-home AI house
  with luminous cyan circuit eyes and three AI sparkles above the roof (Claude, HA, Gemini).
- **Sidebar icon** changed to `mdi:creation` to match the AI sparkles theme.

## [0.15.3] - 2026-11-30

### Changed
- **Own icon** instead of the Claude logo inherited from the fork: a house (Home Assistant)
  with a terminal prompt and three dots for the agents, in the terminal's colours. Drawn by
  `tools/make_icon.py` (no image libraries needed). Sidebar icon `mdi:robot-outline`.

## [0.15.2] - 2026-11-30

### Fixed
- **`antigravity.remote_control: server` now also resumes the Antigravity tab with Remote
  Control on** (`agy --continue --remote-control`), like `session`. Before, `server` only
  ran the daemon and the tab started a fresh, local-only `agy`, so the conversation you were
  in was neither resumed nor reachable from the dashboard after a restart.

## [0.15.1] - 2026-11-30

### Fixed
- **Claude Code took ~680 MB in /data instead of ~340 MB**: its npm installer copies the
  native binary to `bin/claude.exe` and keeps the original in its platform package. After
  an install or update that runs, the duplicate is now removed (also on existing installs at
  the next update of Claude Code).

## [0.15.0] - 2026-11-30

### Changed
- **The options page is grouped in collapsible sections**: Terminal, Claude Code,
  Antigravity, Gemini CLI, Signing in on a phone, Advanced. Option names are now
  `section.option` (e.g. `claude.auto_launch`, `antigravity.remote_control`).
- **Your settings carry over**: on the first start of 0.15.0 the add-on reads your previous
  (flat) options from the Supervisor, moves them into the new sections and saves them once.
- Options added from now on are optional, so saving the options page before an update no
  longer fails with "Missing option" (as happened with `antigravity_remote_control`).

## [0.14.0] - 2026-11-30

### Added
- **`antigravity_remote_control`** (`off` | `session` | `server`), like Claude's Remote
  Control:
  - `session`: the Antigravity tab always opens and resumes the last conversation with
    Remote Control on (`agy --continue --remote-control`), so after a restart or update you
    continue it from the Antigravity dashboard on your phone (antigravity.google.com).
  - `server`: Antigravity's remote-control daemon, so the dashboard can start new sessions
    on this box. agy wants systemd for this, which the container does not have; the add-on
    starts it and a watchdog restarts it when it stops. Tested on a live install.
- `antigravity_instance_name`: the name shown in the dashboard (default *HomeAssistant*).

## [0.13.0] - 2026-11-30

### Added
- **⇅ Keys** button in the web terminal (next to ⌨ Input): a bar with the keys a
  phone keyboard lacks - Esc, Tab, ⇧Tab, ↑, ↓, ←, →, ⏎, Ctrl+C, Ctrl+O - sent to the
  active tab. Use it to pick options in the agents' menus and permission prompts, cancel
  with Esc, switch modes with ⇧Tab and expand details with Ctrl+O. Arrows follow the
  terminal's cursor-key mode like a real keyboard; the bar remembers whether it was open.

## [0.12.1] - 2026-11-30

### Fixed
- Antigravity sign-in survives restarts and updates completely: besides its token (already
  in `/data/gemini/antigravity-cli`), agy writes a credential-scope marker to
  `~/.config/antigravity`, which now also lives in `/data`.
- AppArmor allows the small launcher scripts agy writes to
  `/data/gemini/antigravity-cli/bin` (e.g. `agentapi`).

## [0.12.0] - 2026-11-30

### Fixed
- **Antigravity's sign-in link** is now picked up by the 🔑 / notification watcher.
  Antigravity breaks the long link over several rows itself (not a terminal soft wrap),
  so only the first row was seen - and tapping that row in the terminal gave Google's
  "Required parameter is missing: response_type". Such rows are now joined into the full
  link, and it is labelled *Antigravity (Google)*.

## [0.11.0] - 2026-11-30

### Added
- **`auto_launch_antigravity`**: open Antigravity in its own tab when the terminal starts,
  like `auto_launch_gemini` (both need their agent switched on).

### Changed
- Auto-launched agents that are still downloading on the first start now **wait** in their
  tab ("wordt nog gedownload") instead of being skipped; this includes Claude.
- Without `auto_launch_claude`, the first window is the agent menu (when `start_menu` is
  on) also when Gemini or Antigravity are auto-launched in their own tabs.

## [0.10.0] - 2026-11-30

### Changed
- **Claude Code is downloaded on first start instead of shipped in the image** (option
  `claude_enabled`, default on). Like Antigravity it is proprietary, so it is no longer
  redistributed in our public image, and the image is about 360 MB smaller. It installs
  into `/data/npm-cli` from the `claude_update_channel` dist-tag; on CPUs without AVX the
  existing fallback search runs once. Switched off = not downloaded, an earlier copy is
  removed (sign-in, settings and memory in `/data/claude` are kept).
- The terminal and menu are available while Claude downloads; the menu says when it is
  not ready yet, and the Remote Control server starts as soon as Claude is installed.
- CI installs Claude Code (stable) and Gemini CLI (pinned) at runtime in the add-on's
  Alpine base image, next to Antigravity, on both architectures.

## [0.9.0] - 2026-11-29

### Changed
- **An agent that is switched off takes no disk space.** Gemini CLI is no longer in the
  image (about 120 MB less for everyone); it is installed into `/data` only when
  `gemini_enabled` is on, and removed again when it is switched off. The same for
  Antigravity (`antigravity_enabled`). Sign-in and settings are kept either way.
- **Defaults:** Antigravity on, Gemini CLI **off** (since June 2026 it only works with a
  Gemini API key). Existing installs keep the values they have.
- **Claude Code updates follow the `stable` channel** (option `claude_update_channel`,
  `stable` or `latest`) and never go back to an older version than the one installed.
- **Tasks via `hassio.addon_stdin` are opt-in** (`task_runner_enabled`, default off): they
  run as root and most installs do not use them.
- **Graceful stop:** on stop, restart or update the agents get a hangup and a few seconds
  to save their session before the terminal goes (`timeout: 20` for the Supervisor).

### Fixed
- `claude-login-url` read only the active tab; it now reads all tabs (Claude, Gemini and
  Antigravity each have their own). Reported upstream by con-ant in
  robsonfelix/robsonfelix-hass-addons#59.

## [0.8.0] - 2026-11-29

### Added
- **Antigravity CLI (`agy`)**, Google's successor to Gemini CLI. Since June 2026 Gemini
  CLI no longer serves free, Google AI Pro and AI Ultra accounts ("This client is no longer
  supported for Gemini Code Assist for individuals"); Antigravity does, so you can sign in
  with your subscription. Menu options **7** (new) and **8** (resume), tab *Antigravity*,
  `Alt+4`. Option `antigravity_enabled` (default on).
- agy is proprietary, so it is **not** shipped in the image: `agy-install` downloads it from
  Google on first start (manifest for this platform - Alpine/musl, amd64 or arm64 - and a
  SHA-512 check before unpacking) into `/data/agy`, where it updates itself.
- Antigravity gets the Home Assistant MCP server (`~/.gemini/config/mcp_config.json`) and
  asks before running commands or editing files (`toolPermission: request-review`, unless
  you chose otherwise). It reads the shared `AGENTS.md` house rules.
- CI job `agy-smoke`: downloads and starts agy in the add-on's Alpine base image on both
  architectures.

## [0.7.0] - 2026-11-29

### Added
- **Switch between Claude and Gemini with tabs.** The menu opens each agent in its own
  tmux window (tab) instead of in its own place, so Claude and Gemini keep running side by
  side. A tab bar at the bottom (`☰ Menu · Claude · Gemini · Shell`) switches with a tap,
  also on a phone; `Alt+0..3` on a keyboard. Choosing a running agent again jumps to it.
- Window names stay fixed (`allow-rename off`), so agents setting the terminal title no
  longer rename the tab.

- **Signing in without copying long links** (Claude, Gemini/Google, `gh auth login`):
  when an agent waits for a sign-in, a yellow **🔑 Sign in** appears in the tab bar (and
  menu option **6**). It opens a sign-in tab with the link as one tappable line (OSC 8
  hyperlink) and a field for the code, which is typed into the agent's own tab.
- **⌨ Input** button in the web terminal: a normal text field where a phone can paste
  (the browser terminal has no paste menu); the text goes to the active tab.
- The sign-in notification in Home Assistant now stays until the link is gone from the
  agent's screen (signed in or tab closed) instead of 15 minutes, so a push that arrives
  at a bad moment can be ignored. Note: Google sign-in codes for Gemini expire after 5 min.

### Fixed
- **"Code invoeren" on the sign-in push now types into the agent that asked for it** (the
  tab where the link appeared), not into whichever tab happens to be active. Before,
  a Gemini code could end up in the Claude prompt. `ha_agents_type_text` takes an optional
  `target` (tab name: `claude`, `gemini`, `shell`).

## [0.6.0] - 2026-11-29

### Added
- **Agent menu** when you open the terminal (`start_menu`, default on): Claude Code,
  Claude (resume), Gemini CLI, Gemini (resume, `--resume latest`), shell - one key each,
  phone-keyboard friendly. Leaving an agent returns to the menu. Auto-launch options
  still take precedence. Alias `gr` = `gemini --resume latest`.

## [0.5.0] - 2026-11-29

### Added
- **Text input from Home Assistant** (`terminal_input`, default on), for when pasting into
  the web terminal does not work: the sign-in push now has a **Code invoeren** button
  (iOS text field), and the event `ha_agents_type_text` (`text`, `enter`) types text into
  the terminal - e.g. from a dashboard text field. One line of printable text, max 512
  characters.
- `ha-ws --follow`: keep printing subscribed events as JSON lines.

## [0.4.0] - 2026-11-29

### Added
- **Sign-in links as notifications**: when `claude`, `gemini` or `gh auth login` show a
  sign-in link in the terminal, the add-on creates a clickable Home Assistant
  notification (one at a time, removed after 15 minutes); GitHub's one-time code is
  included. Option `login_notify_service` also pushes it to a phone
  (`data.url`/`clickAction`, tap to open). Options `login_link_notify` (default on) and
  `login_notify_service`. Needs `session_persistence` (tmux).

## [0.3.1] - 2026-11-29

### Security
- `ha-ws` only honours `HA_WS_HOST`/`HA_WS_PORT` when `HA_WS_TEST=1` (the test-suite), so
  an environment variable can no longer redirect the Supervisor token to another host.
  Messages larger than 64 MB are refused.
- Headless task transcripts (`task-logs/`) are created private (`umask 077`, directory
  `700`) and pruned: older than 30 days or beyond the newest 200 are removed.
- `claude-login-url` creates its file with mode 600 from the start instead of
  `chmod`-ing it afterwards.
- `SECURITY.md`: report vulnerabilities privately via GitHub.

## [0.3.0] - 2026-11-29

### Added
- **Gemini CLI** (`gemini`, alias `g`), pinned in the image (0.71.1) and smoke-tested at
  build time. Settings, sign-in and history persist in `/data/gemini` (`~/.gemini`).
- Options `gemini_enabled`, `gemini_auth` (`google` sign-in or `api_key`),
  `gemini_api_key` (kept in the add-on options only, exported as `GEMINI_API_KEY`),
  `gemini_model`, `gemini_approval_mode` (`default`, `auto_edit`, `plan`; YOLO stays
  command-line only) and `auto_update_gemini`.
- Gemini gets the Home Assistant MCP server (`hass-mcp`); the token is referenced as
  `$HA_TOKEN` and resolved from the environment, never written to `settings.json`.
  `/homeassistant` and `/share` are trusted folders.
- **Shared house rules**: `/data/agents/AGENTS.md` (from the add-on, replaced on every
  start) and `/data/agents/AGENTS.user.md` (your own, never overwritten; seeded once
  from `/homeassistant/.claudecode/AGENTS.user.md` if present). Claude imports both via
  `CLAUDE.md`; Gemini reads them from a generated `~/.gemini/AGENTS.md`
  (`agents-sync-rules` regenerates it after you edit your rules). The rules tell other
  agents where Claude's memory notes are (read-only) and fix the old claim that
  `/config` does not exist (it is the add-on's own folder).
- Option `auto_launch_gemini`: opens Gemini CLI in its own tmux window (`gemini`, switch
  with Ctrl+b n) next to Claude. `agent-launch` replaces `claude-auto-launch` as the
  first window's program.
- Gemini updates run in the background into `/data/npm-cli` with a smoke test and
  rollback, like Claude Code's; Gemini's own updater is disabled.

## [0.2.0] - 2026-11-29

### Changed
- **Startup is a script** (`/usr/local/bin/addon-start`) instead of a 170-line inline
  `CMD` string. Every step logs a warning and carries on when it fails: an invalid
  `settings.json`/`.claude.json` (backed up and reset), a failed MCP registration or a
  dead CLI can no longer stop the terminal from starting.
- **Agent state lives in `/data/claude`** (private to the add-on) instead of
  `/homeassistant/.claudecode`, which other add-ons can read and which ends up in every
  HA backup. State from `/homeassistant/.claudecode` is copied once on first start; the
  original is left in place. `gh` login persists in `/data/gh`.
- **Web terminal only through ingress**: ttyd listens on a unix socket; the TCP port only
  accepts the Supervisor's ingress proxy.
- **Updates no longer delay startup**: Claude Code updates and `extra_npm_packages` run in
  the background after the terminal is up and install into `/data/npm-cli` /
  `/data/npm-extra`, so they persist instead of being downloaded again on every boot.
  Claude's own updater is disabled. On AVX-less CPUs the working fallback version is
  remembered instead of searched again on every boot.
- MCP servers are written directly into `~/.claude.json` (no CLI cold starts); stale
  `Glob`/`Grep`/`Read(/config/**)` allow rules are removed.
- **Fewer privileges**: `docker_api`, `full_access` and `auth_api` removed (unused), as
  are `docker-cli` and the AppArmor capabilities `net_admin`, `dac_override` and
  `dac_read_search`. `/usr/local` is read-only at runtime, `ptrace` is denied.
- **Build supply chain**: ttyd and the `ha` CLI are verified against SHA-256 checksums;
  hass-mcp, pymodbus, pyserial and mbpoll are pinned. The Claude Code layer is now the
  last install layer, so a release no longer rebuilds (and makes users re-download)
  the stable layers before it.
- `working_directory` is now honoured; `extra_npm_packages` entries starting with `-` are
  rejected and errors are actually reported.
### Security
- Headless tasks (`stdin-runner`): `run_id` is sanitized before it is used in the
  log path (`[A-Za-z0-9._-]`, no leading dot, max 64 characters, fallback `task`),
  so a value like `../../homeassistant/www/x` can no longer write outside
  `task-logs`. Events now report the sanitized `run_id`.
- `prompt_file` must resolve (symlinks followed) to a file under `/share/` or
  `/homeassistant/`; other paths are refused with "prompt_file not allowed", and a
  missing file is reported as "prompt_file not found" instead of "no prompt provided".
- The Supervisor token no longer appears on curl command lines (visible in `ps`) in
  `stdin-runner` and `playwright-mcp-launch`; the header is passed on stdin.

### Fixed
- The prompt is fed to `claude -p` on stdin, so prompts over ~128 KiB no longer fail
  with "Argument list too long".
- Runs over `task_max_runtime_minutes` are killed 30 s after SIGTERM if they ignore it
  (`timeout -k 30`), and `claudecode_run_finished` carries `timed_out: true`.
- An abort sent right after a task no longer misses the run: the runner waits up to
  5 s for the run's process group before killing it.
- `playwright-mcp-launch` uses `curl -f -m 10` and also matches `playwright_browser`
  slugs.
- Tests: the stdin-runner tests hand the runner the fake `claude` by absolute path
  (`STDIN_RUNNER_CLAUDE`) and skip when fakes cannot execute, so they can never reach
  the real Claude CLI.

## [0.1.0] - 2026-11-29

### Changed
- Forked from [robsonfelix/claudecode](https://github.com/robsonfelix/robsonfelix-hass-addons)
  1.2.78 (including its unreleased fixes below) as **HA Agents** (`ha_agents`).
  Functionally identical to upstream: same Claude Code setup, same persistent
  `/homeassistant/.claudecode` directory, so login and memory carry over.
- Images are published to `ghcr.io/jerryvdv/ha-agents-{arch}`.

## [Unreleased upstream, included in 0.1.0]

### Fixed
- An add-on update could ship a **stale Claude Code**. Nothing in the
  `install-claude.sh` layer changed on a version-only bump, and with
  `.dockerignore` the build context did not change either, so the layer cache
  served the previous build's CLI. `ARG BUILD_VERSION` is now referenced inside
  that `RUN`, which puts the add-on version in the layer's cache key. This
  matters more since `image:` was declared: the resolving build happens once in
  CI, so a stale layer would reach every user rather than one host.
  Reported by @epicfailing in #54
- `auto_update_claude` could **boot-loop the add-on**. The update runs before
  `ttyd` binds, and the Supervisor creates a new container on every start, so an
  `npm install -g` never persisted: each boot began from the baked version
  again. With a 10 s health grace and three 30 s checks, Home Assistant marked
  the add-on unhealthy after ~100 s and restarted it, and the cycle repeated
  without ever converging. Measured on a Home Assistant Green: installs of
  65-71 s, a restart about every 84 s, six in a row. `start-period` is now 300 s
  so the download fits, and the `ARG BUILD_VERSION` fix above makes the case
  rare rather than merely survivable -- a fresh release bakes the current CLI,
  so the startup update is usually a no-op the registry pre-check skips in
  seconds. Reported by @epicfailing in #54

### Added
- A test-suite (`make test`, `.github/workflows/tests.yml`): `claude-login-url`
  against a real tmux, `stdin-runner.sh` through a pipe with a fake `claude` and
  a fake Supervisor, `bash -n` on every shell script, and the Dockerfile's CMD
  parsed the way Docker reads it. `stdin-runner.sh` takes `STDIN_RUNNER_*`
  overrides for its paths and the Supervisor address so the tests can point it
  at a scratch directory; the defaults are unchanged
- `ha-ws`: a stdlib-only client for Home Assistant's WebSocket API, for the
  calls the REST API lacks and that must not be made by editing `.storage/`
  while HA runs (`ha-ws '{"type": "config/entity_registry/update", ...}'`, a
  JSON file, or `-` for stdin; one reply per line). Stops at the first failed
  command (`--keep-going` runs the rest); exit 1 = a command failed, 2 =
  usage/connection/auth error, reported in one line. Keeps bytes that arrive
  together with the handshake (HA's greeting can share a read with the HTTP 101
  through the Supervisor proxy); `--timeout` is a deadline per command (default
  300 s) that heartbeat pings and events do not extend; a close frame is
  reported with its code and reason. `HA_WS_HOST` / `HA_WS_PORT` overrides
  for the test, which runs it against a fake WebSocket server. With the
  AppArmor line Python's C extensions need (`/usr/local/lib/python3*/** mr`)

### Changed
- The container reports the Home Assistant host's hostname: `host_uts: true`
  shares the host's UTS namespace, so `hostname` inside the add-on, and the
  machine name Claude Code reports to claude.ai for Remote Control, is the HA
  host's name (e.g. `homeassistant`) instead of the add-on slug
  (`d7e97e69-claudecode`). Nothing the add-on runs depends on the container
  hostname; the AppArmor profile grants no `sys_admin`, so a process in the
  container cannot call `sethostname()`

### Changed
- `config.yaml` now declares `image: ghcr.io/robsonfelix/claudecode-{arch}`, so
  the Supervisor pulls the published image instead of compiling the add-on on
  every user's machine. A fresh install took around seven minutes of local build
  and now takes as long as a download. The images were already being published
  by CI on each release tag; nothing read them, because without `image:` the
  Supervisor ignores the registry entirely
- Startup re-runs `install-claude.sh` when the Claude Code baked into the image
  does not run on the host. This replaces what the local build used to do for
  free: the version is chosen by a smoke test, and with a prebuilt image that
  test runs on CI hardware, which always has AVX and so cannot speak for the
  user's CPU. On a host without AVX the baked CLI would hang, and the previous
  behaviour - skip the update, keep the baked version - would have left the
  add-on unusable. The search now happens once per add-on update, at startup,
  on the machine that actually has to run it

## [1.2.76] - 2026-11-01

### Fixed
- Translations added in 1.2.75 for `default_task_model`, `default_task_allowed_tools` and `task_max_runtime_minutes` (plus the four remote-control keys in `fr.yaml`) were appended to the end of each file, which placed them under the `network:` section instead of `configuration:`. The Supervisor reads option names from `configuration:`, so those options rendered untranslated. Caught by the new CI check on its first run

### Removed
- Dropped the `armv7`, `armhf` and `i386` architectures from `config.yaml` and `build.yaml`. Home Assistant stopped supporting them in 2025.12 (3 December 2025), so the add-on was declaring and building three targets that no supported installation can run. Flagged by the add-on linter that arrived with CI in this release

### Changed
- Removed four redundant keys from `config.yaml`, flagged by the add-on linter that landed with CI in this release. `startup: application`, `boot: auto` and `init: true` all restated the Supervisor's own defaults, and `uart: true` is implied by `full_access: true`. No behaviour change — the effective configuration is identical

## [1.2.75] - 2026-11-01

### Added
- Headless runs triggered from automations: send a JSON task (prompt or
  prompt_file, optional model/allowed_tools/run_id) via the built-in
  `hassio.addon_stdin` service; the add-on runs `claude -p` with the
  already-stored authentication, serializes runs, enforces
  `task_max_runtime_minutes`, logs transcripts to the add-on config dir,
  and fires `claudecode_run_started` / `claudecode_run_finished` events
  for automations to react to. New options: `default_task_model`,
  `default_task_allowed_tools`, `task_max_runtime_minutes`.

- Task runner now reads stdin concurrently with a running task:
  `{"abort": true}` hard-kills the active run (reported with
  `aborted: true` on `claudecode_run_finished`), and a task arriving
  while one is active is rejected with a `claudecode_run_rejected`
  event instead of silently queueing.

## [1.2.74] - 2026-11-01


### Added
- `remote_control_server` option (#26). `enable_remote_control` only affects sessions started in the web terminal, so nothing was reachable remotely until someone opened the terminal after each boot. With this option on (it also requires `enable_remote_control`), the add-on starts `claude remote-control` in a background tmux session (`rc`) at boot, so claude.ai/code and the Claude mobile app can start new sessions in `/homeassistant` without opening the terminal. It restarts after 30s if it exits, and is skipped with a warning when the startup health gate finds the CLI unresponsive
- `remote_control_permission_mode` option: permission mode for sessions started through the server (`default`, `acceptEdits`, `auto`, `plan`, `dontAsk`)

## [1.2.73] - 2026-11-01


### Added
- `claude-login-url` command: pulls the OAuth login URL out of the `claude` tmux session (via `tmux capture-pane -J`, which rejoins soft-wrapped lines) and saves it to `/homeassistant/claude-login-url.txt`. Works around two upstream limitations that otherwise block signing in: ttyd's bundled xterm.js does not implement OSC 52 clipboard writes, so the CLI's own "press `c` to copy" hint is a no-op here; and its link detector only scans one rendered terminal row at a time, so a login URL that wraps across lines never becomes a single clickable link either. Documented in the README's authentication section

## [1.2.72] - 2026-11-01


### Added
- `auto_launch_claude` option: start Claude Code automatically when the web terminal opens — `off` (plain shell, the default and previous behavior), `new` (fresh session), or `continue` (resume the most recent session via `claude --continue`). When Claude Code exits, the wrapper drops into a login shell so the terminal stays usable. Auto-launch is skipped (with the existing health-gate warning) when the `claude` CLI is not responding, and picks up `--remote-control` automatically when `enable_remote_control` is on — as do the `c`/`cc` aliases

## [1.2.71] - 2026-11-01

### Added
- `extra_npm_packages` option: list of npm package specs to install on every container start under `/homeassistant/.claudecode/npm-global` (persistent across add-on rebuilds). The bin directory is on `PATH`. Use it to add custom MCP servers without forking the Dockerfile; a failed install logs a `[WARN]` but never blocks startup

## [1.2.70] - 2026-11-01

### Fixed
- Playwright Browser hostname auto-detection never worked: startup read `.hostname` from the Supervisor `/addons` list endpoint, but that endpoint doesn't return `hostname` (it only exists on `/addons/{slug}/info`), so detection always fell through to the literal `playwright-browser` fallback — which never resolves on HA's network (real add-on hostnames look like `<repo-id>-playwright-browser`). The hostname is now derived from the add-on `.slug` (underscores → hyphens; HA add-on hostnames are deterministic) by a small launcher script that runs each time the MCP server starts — so it also works when Playwright Browser is installed or started *after* Claude Code, without restarting this add-on. The `playwright_cdp_host` override still takes precedence
- `@playwright/mcp` is now installed at build time under `/opt/playwright-mcp` (with a `playwright-mcp` symlink in `/usr/local/bin`) instead of relying on a pre-seeded npx cache. The `/opt` prefix avoids the `/usr/local/bin/mcp` binary-name collision with `hass-mcp`, the npm cache no longer ships in the image, and the MCP server no longer depends on npx cache state at runtime

## [1.2.69] - 2026-11-01

### Added
- `~/.claude/CLAUDE.user.md` — a user-managed instructions file, created empty and whose content the add-on never touches. It's imported by the add-on-managed `~/.claude/CLAUDE.md`, so anything you put there loads into every Claude Code session and survives restarts and add-on rebuilds. Created empty on purpose, and documented in the README rather than in the model-visible files: both `CLAUDE.md` and `CLAUDE.user.md` are fed to the model verbatim, so explanatory boilerplate in either would be injected into every session

### Changed
- The add-on-managed `~/.claude/CLAUDE.md` is now a static `CLAUDE.addon.md` file copied into the image, instead of a ~55-line escaped `printf` inside the Dockerfile `CMD`. Easier to maintain and review. Content is unchanged apart from the `CLAUDE.user.md` import added at the end — and the stray backslashes are gone: the printf's quoting wrote a literal `\` before every backtick into the generated file

## [1.2.68] - 2026-11-01

### Changed
- Image size: the Claude Code install now runs `npm cache clean --force` and removes `/root/.npm` and `/tmp` in the same `RUN` layer. The package pulls a ~240MB platform-native binary via optional dependencies, so ~100MB+ of npm cache was being baked into the image

### Added
- `.dockerignore` keeps the Docker build context to just the `Dockerfile`, `install-claude.sh`, and `rootfs/` (docs, images, translations, and add-on metadata are consumed by the HA Supervisor, not the image build)

## [1.2.67] - 2026-11-01

### Added
- **Working clipboard integration (OSC 52) in the web terminal.** The web
  client embedded in the ttyd 1.7.7 binary bundles xterm.js 5.4 without the
  clipboard addon, so OSC 52 writes were silently dropped — the Claude CLI's
  "press `c` to copy" hint did nothing, and tmux copies never reached the
  system clipboard. ttyd now serves a newer web client (xterm.js 5.5 +
  `@xterm/addon-clipboard`) via `--index`; the 1.7.7 binary is unchanged.
  The client is compiled in a Dockerfile build stage from a pinned ttyd main
  commit (2922cb8), with yarn honoring the upstream lockfile — the build is
  reproducible (byte-identical output across runs) and every input is
  pinned, so nothing drifts between builds.
  tmux is configured with `set-clipboard on` plus an `Ms` terminal-override
  pinned to the `c` selection (tmux fills `%p1` with `""` for its own copies
  and `c` for programs; the clipboard addon drops anything that isn't exactly
  `c`, so the override prints `%p1` with zero precision and hardcodes `c`).
  Verified with a headless Chromium against the shipped 1.7.7 binary,
  including end-to-end from a full amd64 image build: typing, resize, window
  title, program-initiated OSC 52 (the "press `c`" path), and tmux
  buffer/copy-mode copies all work. Because tmux stores wrapped output as
  one logical line, copy-mode copies of the wrapped login URL come out
  intact — the problem #38 works around, solved at the root.
  The newer client also helps plain-HTTP setups: its link detector follows
  URLs across soft-wrapped rows, so a wrapped login URL printed as flowing
  output is clickable as one complete link, and a `Ctrl+Shift`-drag
  selection over it copies as one unbroken line via `execCommand` — both
  verified with the async clipboard API unavailable, as it is on plain HTTP.
  Limitations, also verified: OSC 52 itself needs HTTPS or localhost —
  on plain HTTP the write is dropped harmlessly and the drag gestures
  remain the copy path; and rows painted by full-screen UIs carry no wrap
  metadata, so drag-selection there still sees one row at a time (the
  click covers the login URL — see below — with the browser zoom-out
  trick as the text-selection fallback). The main-branch client on a
  1.7.7 server is an unreleased pairing; the build stage and `--index`
  flag should be dropped when the next ttyd release ships. README updated
  (copy table, authentication flow, trade-offs list).
- **The wrapped `/login` URL is clickable — and opens as one complete
  link.** The login screen hard-wraps the OAuth URL into separate rows
  (real newlines, no wrap metadata), so the link detector, drag-selection,
  and click each saw only one row's fragment — and on plain HTTP, where
  the `c` (OSC 52) copy hint is blocked by the browser, that left no
  working path to log in. But the CLI prints every one of those rows
  wrapped in an OSC 8 hyperlink whose metadata carries the *complete*
  URL, and the xterm.js 5.5 client activates OSC 8 links out of the box.
  The missing piece was tmux: it re-emits pane hyperlinks only when the
  outer terminal declares the `hyperlinks` terminal-feature, which its
  default `xterm*` feature list lacks — so the links were silently
  stripped. A one-line `terminal-features` override in `.tmux.conf`
  fixes it (needs tmux ≥ 3.4; the Alpine 3.21 base ships 3.5a). Clicking
  any row of the wrapped URL now opens the complete OAuth URL in a new
  tab after the terminal's confirmation dialog — a navigation, not a
  clipboard write, so it works on plain HTTP too. Verified by replaying
  a captured real `/login` byte stream (Claude Code 2.1.233) through the
  shipped ttyd 1.7.7 binary plus the built web client in a headless
  Chromium: without the override a click opened only the truncated
  first-row fragment; with it, clicks on the first row and on a
  continuation row each opened the full URL, and tmux OSC 52 copies
  still landed on the clipboard.

## [1.2.66] - 2026-11-01

### Added
- `poppler-utils` is now installed, so Claude Code's `Read` tool can open PDF files (#45). `Read` renders PDF pages by shelling out to `pdftoppm`, which ships in that package and was missing from the image, so every PDF read failed with `pdftoppm is not installed. Install poppler-utils ... to enable PDF page rendering`

  This could not be worked around at runtime: `apk` returns `Permission denied` on exec inside the running add-on even as root, so the package has to be baked in at build time

  Verified present in Alpine 3.21 `main` as `poppler-utils 24.02.0-r2` for `x86_64`, `aarch64` and `armv7`. It costs roughly 20 MiB of image size, mostly `poppler`, `cairo`, `libx11` and `nss` — there is no lighter option, because `Read` invokes `pdftoppm` specifically rather than any PDF renderer

### Fixed
- `terminal_theme: light` had no effect (#49). ttyd's `-t key=value` splits on the first `=`, so `-t "theme=background=#eff1f5,foreground=..."` set `theme` to the bare string `background=#eff1f5,...`. The client merges preferences with `Object.assign({}, defaultDarkTheme, theme)`, and a string contributes no keys, so the built-in dark theme survived untouched — the setting appeared ignored rather than failing. `theme` is now passed as a JSON object

- The AVX check is now architecture-aware (#54, likely also #50). `grep -qw avx /proc/cpuinfo` was run unconditionally, but AVX is an x86 instruction set and the string can never appear on `aarch64`/`armv7`/`armhf`. Every ARM host therefore took the "missing AVX" branch on every boot and printed a warning telling the user to change a Proxmox VM CPU type that does not exist. The check now runs only on `x86_64`/`amd64`/`i[3-6]86`

- The startup log reported the build-time version instead of the installed one. `[INFO] Claude Code $BUILT_VERSION (verified at build time)` echoed `/etc/claude-code-version` regardless of what npm had actually installed, so the log and `claude --version` disagreed — reported as 2.1.263 against an installed 2.1.314. The log now reports the installed version, falling back to the build-time value only when the CLI cannot be queried

- `auto_update_claude: true` ran `npm update -g` on every boot even when the installed version was already current. With the 30s smoke test and the 300s rollback behind it, a boot could spend up to ~10 minutes before `ttyd` bound its port, and Home Assistant reported the add-on as unhealthy. Startup now asks the registry for the current version first and skips the install entirely when it matches — the common case, which costs seconds instead of minutes

- Rollback after a failed update reinstalled `$BUILT_VERSION` rather than the version that was running a moment earlier, silently downgrading hosts that had updated successfully in the past. It now rolls back to the previously installed version

- On a CPU that genuinely lacks AVX, `auto_update_claude: true` would install a release that cannot run, fail the smoke test and roll back on every boot. The update is now skipped on those hosts with an explicit message

## [1.2.65] - 2026-07-08

### Security
- The Supervisor token is no longer written to `settings.json`. `update_mcp_token()` in `.bashrc` wrote `$SUPERVISOR_TOKEN` into `/homeassistant/.claudecode/settings.json` on every `c`/`cc`, persisting a live credential into the HA config directory — which is included in every backup. The key was also dead: `hass-mcp` reads `HA_TOKEN` from the environment, which the add-on already exports, and never reads `HASS_TOKEN`. The function is removed and any previously persisted token is scrubbed once on startup
- The token was also interpolated unescaped into a `jq` filter string; removing the function eliminates that too
- AppArmor now grants write access only to `/usr/local/bin/**` and `/usr/local/lib/node_modules/**` — the two subtrees npm needs — instead of all of `/usr/local/**`

### Fixed
- Add-on failed to start on hosts whose CPU lacks AVX (#24). Claude Code 2.1.113 replaced the JavaScript entrypoint with a Bun-compiled native binary, and Bun's JavaScriptCore requires AVX. On a VM exposing the generic `kvm64` CPU model, every `claude` invocation hangs — including `claude --version` (see anthropics/claude-code#19981, #50270). The hang blocked the startup chain at `claude mcp remove`, so `ttyd` never bound port 7681 and the add-on stayed unhealthy with a near-empty log

  Fix this at the hypervisor: set the VM's CPU type to `host` (Proxmox) or enable host CPU passthrough, then stop and start the VM. Verify with `grep -o -m1 avx2 /proc/cpuinfo`. Versions <= 2.1.112 still run without AVX because they execute as JavaScript under Node.

- `auto_update_claude` never worked (#22). AppArmor granted `/usr/local/** ixr`, so npm's global prefix was not writable and `npm -g` failed with `EACCES` on rename even as root. The cause is AppArmor, not a read-only OverlayFS layer, and `2>/dev/null` hid the error on every boot
- Build failed with `dockerfile parse error: unknown instruction: set` (#19). The `.tmux.conf` and `.bashrc` heredocs (`RUN cat > file << 'EOF'`) need BuildKit plus a `# syntax=docker/dockerfile:1.4` directive; they are now plain `COPY` of files under `rootfs/`, which every builder supports
- Build aborted on a transient DNS failure while downloading the Home Assistant CLI, `curl` exit 6 (#23). The `ha` and `ttyd` downloads now retry (`--retry 5 --retry-delay 2 --retry-all-errors`)
- Build failed on armv7/armhf/i386 with a 404: the Home Assistant CLI publishes only `amd64` and `aarch64` binaries. Those arches now skip the CLI with a warning instead of failing the build
- `settings.json` is bootstrapped with `{}` when missing, so the pre-authorized tool list is actually applied on fresh installs instead of the `jq` merge failing silently
- Turning off `enable_mcp` or `session_persistence` had no effect. Both were read with `jq -r '.option // true'`, and jq's `//` falls back on `false` as well as `null`, so a disabled option resolved back to `true`. Both now use an explicit null check

### Added
- `install-claude.sh`: resolves the newest Claude Code release that passes a `claude --version` smoke test. Takes `latest` when `latest` works, binary-searches for the newest working release when it does not, and fails the build if none do. No version is hardcoded, so an AVX-less host still gets a working add-on (2.1.112) while an AVX host gets the current release
- Startup health gate: if the CLI does not respond within 30s, MCP setup is skipped and the terminal starts anyway, so a broken CLI no longer presents as "add-on won't start"
- Automatic rollback to the build-verified version when `auto_update_claude` installs a release that cannot run
- Startup warns when the CPU lacks AVX and explains the hypervisor fix
- Persistent tmux overrides (#25). `/root/.tmux.conf` now ends with `source-file -q /homeassistant/.claudecode/tmux.conf`, so anything you put in that file survives restarts, rebuilds and reinstalls and takes precedence over the shipped defaults. For example, `echo 'set -g mouse off' > /homeassistant/.claudecode/tmux.conf` to get native copy/paste while keeping tmux

### Changed
- The unpinned `npm install -g @anthropic-ai/claude-code` is replaced by the resolver above; a rebuild can no longer silently swap in a release that does not run
- Home Assistant CLI pinned to 5.2.0 instead of tracking `latest`
- `claude mcp` calls are wrapped in `timeout`; a hang can no longer block startup (`|| true` guards non-zero exits, not hangs)
- Startup no longer discards npm's stderr with `2>/dev/null`

## [1.2.64] - 2026-06-28

### Added
- New `enable_remote_control` option to automatically start Claude Code with Remote Control enabled for every session, allowing the session to be viewed and steered from claude.ai/code or the Claude mobile app
- New `remote_control_session_prefix` option to set the prefix for auto-generated Remote Control session names (via `CLAUDE_REMOTE_CONTROL_SESSION_NAME_PREFIX`), defaults to "HomeAssistant"
- French translation (fr) for Claude Code add-on configuration

## [1.2.63] - 2026-02-23

### Fixed
- Build failure due to `/usr/local/bin/mcp` conflict between hass-mcp (pip) and @playwright/mcp (npm)
- Switched from `npm install -g @playwright/mcp` to npx cache approach (pre-cache during build, `npx --no-install` at runtime)

### Changed
- Playwright Browser add-on: added aarch64 (ARM64) architecture support

## [1.2.62] - 2026-01-26

### Fixed
- MCP token now auto-updates when starting Claude via `c` or `cc` aliases
- Fixes "HTTP error: 500" when SUPERVISOR_TOKEN changes after addon restart

## [1.2.61] - 2026-01-16

### Added
- Full hardware access (`full_access: true`) for Docker socket mounting

## [1.2.60] - 2026-01-16

### Added
- Docker CLI (`docker` command) to use the Docker API

## [1.2.59] - 2026-01-16

### Added
- Docker API access (`docker_api: true`)

## [1.2.58] - 2026-01-16

### Added
- UART/serial port access (`uart: true`)

## [1.2.57] - 2026-01-16

### Added
- `socat` for bidirectional data transfer between channels

## [1.2.56] - 2026-01-16

### Added
- `pyserial` Python library for serial port communication

## [1.2.55] - 2026-01-16

### Fixed
- Removed `unrar` package (not available in Alpine 3.21)
- Use `7z x file.rar` instead for RAR extraction

## [1.2.54] - 2026-01-16

### Added
- Archive tools: `p7zip` for 7-Zip and RAR archives (use `7z` command)
- Modbus tools: `mbpoll` command line Modbus master, `pymodbus` Python library
- Useful for industrial automation and device communication tasks

## [1.2.53] - 2026-01-15

### Added
- Auto-detect Playwright Browser hostname using Supervisor API
- No need to manually configure `playwright_cdp_host` anymore
- Finds any add-on with slug ending in `playwright-browser`

## [1.2.52] - 2026-01-15

### Fixed
- Changed Playwright CDP endpoint from `ws://` to `http://` protocol
- Playwright auto-discovers the WebSocket path via `/json/version`
- Fixes 404 Not Found error when connecting to Chrome CDP

## [1.2.51] - 2026-01-15

### Added
- Configurable `playwright_cdp_host` option for custom Playwright Browser hostname
- Useful when default hostname doesn't resolve (e.g., use `1016f397-playwright-browser`)

## [1.2.50] - 2026-01-15

### Fixed
- Playwright MCP CDP endpoint hostname corrected to `playwright-browser` (was `local-playwright-browser`)
- Fixes "ENOTFOUND local-playwright-browser" connection error

## [1.2.49] - 2026-01-15

### Added
- GitHub CLI (`gh`) for GitHub operations (PRs, issues, repos, etc.)

## [1.2.48] - 2026-01-15

### Changed
- Playwright MCP now connects to external "Playwright Browser" add-on via CDP
- Removed Chromium from this add-on (keeps image small ~100MB vs ~2GB)
- Alpine + Chromium sandbox issues resolved by using separate Ubuntu-based add-on

### Note
- Requires "Playwright Browser" add-on to be installed and running for browser automation

## [1.2.47] - 2026-01-15

### Fixed
- Created `/usr/local/bin/chromium-wrapper` script that always passes `--no-sandbox`
- Playwright MCP config now points to wrapper script
- Should resolve EACCES and sandbox errors when running as root

## [1.2.46] - 2026-01-15

### Fixed
- Playwright MCP now uses config file with system Chromium
- Added `--no-sandbox` and `--disable-dev-shm-usage` flags for container compatibility
- Uses `/usr/bin/chromium-browser` instead of downloaded Chromium

## [1.2.45] - 2026-01-15

### Fixed
- MCP servers now configured at user scope (`-s user`) instead of project scope
- MCPs are now globally available regardless of working directory

## [1.2.44] - 2026-01-14

### Added
- Playwright MCP server for browser automation (opt-in via `enable_playwright_mcp`)
- Headless Chromium browser pre-installed
- Allows Claude to navigate web pages, fill forms, click elements, and take screenshots

## [1.2.43] - 2026-01-14

### Changed
- Upgraded `hassio_role` from `homeassistant` to `manager`
- Enables access to other add-ons' logs via `ha addons logs <slug>`

## [1.2.42] - 2026-01-14

### Added
- `hassio_role: homeassistant` permission for reading core logs
- Fixes 403 error when using `ha core logs`

## [1.2.41] - 2026-01-14

### Added
- Installed Home Assistant CLI (`ha` command) in the container
- `ha core logs`, `ha core restart`, etc. now available

## [1.2.40] - 2026-01-14

### Fixed
- Updated log commands in CLAUDE.md (`ha` CLI not available in add-on containers)
- Now uses `/homeassistant/home-assistant.log` and Supervisor API

## [1.2.39] - 2026-01-14

### Added
- CLAUDE.md now includes Home Assistant logging instructions
  - Log levels explanation (debug, info, warning, error)
  - Commands to read and filter logs
  - How to enable debug logging for integrations

## [1.2.38] - 2026-01-14

### Added
- Pre-authorized read-only hass-mcp tools (no confirmation needed):
  - `get_version`, `get_entity`, `list_entities`, `search_entities_tool`
  - `domain_summary_tool`, `list_automations`, `get_history`, `get_error_log`
- Pre-authorized file read operations:
  - `Read`, `Glob`, `Grep` for `/homeassistant/**`, `/config/**`, `/share/**`, `/media/**`
- Write operations still require confirmation: `entity_action`, `call_service_tool`, `restart_ha`

## [1.2.37] - 2026-01-14

### Added
- Auto-generated `~/.claude/CLAUDE.md` with path mapping instructions
- Claude Code now knows `/config` → `/homeassistant` translation

## [1.2.36] - 2026-01-14

### Fixed
- Restored config reading for font size, theme, and session persistence
- ttyd now applies terminal_font_size, terminal_theme, and session_persistence settings

## [1.2.35] - 2026-01-14

### Added
- Symlink `/config` → `/homeassistant` for HA path compatibility (reverted in 1.2.36)

## [1.2.34] - 2026-01-14

### Added
- Auto-update Claude Code option (`auto_update_claude`) - checks for updates on startup
- Keeps Claude Code current without requiring add-on version bumps

## [1.2.33] - 2026-01-14

### Added
- Brazilian Portuguese translation (pt-BR)
- Spanish translation (es)

## [1.2.32] - 2026-01-14

### Fixed
- Added .profile to source .bashrc (tmux login shells need this for aliases)

## [1.2.31] - 2026-01-14

### Fixed
- Version bump to force rebuild (1.2.30 may have been cached before alias fix)

## [1.2.30] - 2026-01-14

### Changed
- Reorganized documentation: DOCS.md renamed to README.md
- Simplified root README.md
- Added Quick Start and Requirements sections

### Fixed
- Added .bashrc with aliases (`c`, `cc`, `ha-config`, `ha-logs`) - they were documented but not working

### Removed
- Deleted unused run.sh (Dockerfile CMD has everything inline)

## [1.2.29] - 2026-01-14

### Fixed
- hass-mcp expects `HA_URL` not `HA_HOST`

## [1.2.28] - 2026-01-14

### Changed
- Export HA_TOKEN/HA_HOST as environment variables instead of baking into MCP config
- hass-mcp now reads token from inherited environment (cleaner approach)

## [1.2.27] - 2026-01-14

### Fixed
- hass-mcp expects `HA_TOKEN` and `HA_HOST` (not `HASS_TOKEN`/`HASS_HOST`)

## [1.2.26] - 2026-01-14

### Fixed
- MCP now configured using `claude mcp add-json` command (proper Claude Code API)
- Previous settings.json approach was not recognized by Claude Code

### Documentation
- Added detailed copy/paste instructions for tmux mode (Ctrl+Shift to select, Shift+Insert to paste)

## [1.2.25] - 2026-01-14

### Fixed
- MCP configuration was never created - hass-mcp integration now works
- Added MCP setup to Dockerfile CMD (run.sh was not being executed)
- `/mcp` command now shows Home Assistant MCP server when `enable_mcp: true`

## [1.2.24] - 2026-01-14

### Added
- Improved tmux mouse wheel scrolling support
- Disable alternate screen buffer for better scrollback (`smcup@:rmcup@`)
- Mouse wheel bindings for scrolling in tmux copy mode

### Note
- Mouse scrolling now enabled; use middle-click or Shift+Insert to paste

## [1.2.23] - 2026-01-14

### Added
- Configure tmux with 20,000 line scrollback buffer (`history-limit`)
- Use `Ctrl+b [` then arrow keys/Page Up/Down to scroll in tmux

## [1.2.22] - 2026-01-14

### Added
- Increased terminal scrollback buffer to 20,000 lines (xterm.js)

## [1.2.21] - 2026-01-14

### Reverted
- Removed tmux mouse mode (breaks paste functionality)

### Documentation
- Added section explaining scrolling and session persistence trade-offs

## [1.2.20] - 2026-01-14

### Fixed
- Persist /root/.claude.json file (stores theme/onboarding state)
- Enable tmux mouse support for scroll wheel (`set -g mouse on`)

## [1.2.19] - 2026-01-14

### Fixed
- Store Claude Code data in /homeassistant/.claudecode (truly persistent)
- Survives addon uninstall/reinstall/rebuild
- Symlink ~/.claude and ~/.config/claude-code to HA config directory

## [1.2.18] - 2026-01-14

### Changed
- Sidebar icon changed to mdi:brain

### Fixed
- Persist both ~/.claude and ~/.config/claude-code directories
- Ensures all Claude Code auth and config survives restarts

## [1.2.17] - 2026-01-14

### Fixed
- Persist Claude Code authentication across restarts
- Symlink /root/.claude to /data/claude for persistent storage
- Restored config reading for font size, theme, and session persistence

## [1.2.16] - 2026-01-14

### Fixed
- Restored config reading for font size, theme, and session persistence
- ttyd now applies terminal_font_size, terminal_theme, and session_persistence settings

## [1.2.15] - 2026-01-14

### Fixed
- Refined AppArmor profile with focused permissions for HA config access
- Added dac_read_search capability for directory listing
- Full access to /homeassistant, /share, /media, /config directories
- Read-only access to system files, SSL, backups

## [1.2.14] - 2026-01-14

### Fixed
- Add /etc/** read permissions to AppArmor profile
- Fixes "bash: /etc/profile: Permission denied" error

## [1.2.13] - 2026-01-14

### Fixed
- Add PTY permissions to AppArmor profile (sys_tty_config, /dev/ptmx, /dev/pts/*)
- Fixes "pty_spawn: Permission denied" error when spawning terminal

## [1.2.12] - 2026-01-14

### Fixed
- Use static ttyd binary from GitHub releases instead of Alpine package
- Fixes "failed to load evlib_uv" libwebsockets error

## [1.2.11] - 2026-01-14

### Changed
- Simplified startup: run ttyd directly in CMD without script file
- Minimal configuration for debugging startup issues

## [1.2.10] - 2026-01-14

### Fixed
- Create run.sh inline via heredoc to avoid file permission issues

## [1.2.9] - 2026-01-14

### Fixed
- Add .gitattributes to enforce LF line endings for shell scripts
- Force Docker cache bust for permission fixes

## [1.2.8] - 2026-01-14

### Changed
- Use Docker's tini init system (`init: true`) instead of s6-overlay
- Simplified entrypoint configuration

## [1.2.7] - 2026-01-14

### Fixed
- Use bash instead of bashio in s6-overlay run script
- Add chmod +x /init to fix permission issues

## [1.2.6] - 2026-01-14

### Changed
- Properly configure s6-overlay v3 service structure
- Add service files in /etc/s6-overlay/s6-rc.d/ttyd

## [1.2.5] - 2026-01-14

### Changed
- Attempted switch to pure Alpine base image (reverted due to HA format requirements)

## [1.2.4] - 2026-01-14

### Fixed
- Set `init: false` for s6-overlay v3 compatibility

## [1.2.3] - 2026-01-14

### Fixed
- Force bash entrypoint to bypass s6-overlay init issues

## [1.2.2] - 2026-01-14

### Fixed
- Remove s6-overlay dependency, use plain bash with jq
- Fixes "/init: Permission denied" startup error

## [1.2.1] - 2026-01-14

### Fixed
- Corrected hass-mcp package name (was homeassistant-mcp)
- Upgraded to Python 3.13 base image for hass-mcp compatibility

## [1.2.0] - 2026-01-14

### Changed
- **Security improvement**: Removed API key from add-on config - Claude Code now handles authentication itself
- Simplified Dockerfile - use Alpine's ttyd package instead of architecture-specific downloads
- Removed model selection from config (Claude Code manages this)

### Fixed
- Docker build failure due to BUILD_ARCH variable not being passed correctly

## [1.1.0] - 2026-01-14

### Added
- Model selection option (sonnet, opus, haiku)
- Terminal font size configuration (10-24px)
- Terminal theme selection (dark/light)
- Session persistence using tmux
- s6-overlay service definitions for better process management
- Shell aliases and shortcuts (c, cc, ha-config, ha-logs)
- Welcome banner with configuration info
- Health check for container monitoring

### Changed
- Upgraded to Python 3.12 Alpine base image
- Improved architecture-specific ttyd binary installation
- Enhanced run.sh with better configuration handling
- Better error messages and validation

### Fixed
- Proper ingress base path handling

## [1.0.0] - 2026-01-14

### Added
- Initial release
- Web terminal interface using ttyd
- Claude Code integration via npm package
- Home Assistant MCP server integration for entity/service access
- Read-write access to Home Assistant configuration
- Multi-architecture support (amd64, aarch64, armv7, armhf, i386)
- Ingress support for seamless sidebar integration
