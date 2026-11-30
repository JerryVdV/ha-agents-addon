# HA Agents for Home Assistant

Run AI agents - [Claude Code](https://docs.anthropic.com/en/docs/claude-code) and
[Gemini CLI](https://github.com/google-gemini/gemini-cli) - in a web terminal in your Home
Assistant sidebar, with access to your configuration, the `ha` CLI and a Home Assistant
MCP server. Both agents follow the same house rules.

Fork of the [Claude Code add-on by Robson Felix](https://github.com/robsonfelix/robsonfelix-hass-addons)
with Gemini CLI, shared rules and security hardening.

## Quick Start

```bash
claude "List all my automations"
gemini "Why isn't my motion sensor automation working?"
```

## Requirements

- Home Assistant OS or Supervised installation (amd64 or aarch64)
- An Anthropic account for Claude Code and/or a Google account or Gemini API key for
  Gemini CLI (sign-in happens in the terminal)

## Features

- **Two agents**: Claude Code (`claude`, `c`, `cc`) and Gemini CLI (`gemini`, `g`)
- **Home Assistant MCP** for both (`hass-mcp`): query states, call services
- **Shared house rules** (`/data/agents/AGENTS.md` + your own `AGENTS.user.md`)
- **Private state**: logins, settings and memory live in the add-on's `/data`, not in your
  config folder or HA backups
- **Terminal only via ingress**: no open shell for other containers on the network
- **Session persistence** with tmux; updates install in the background and persist
- **Headless tasks** from automations (`hassio.addon_stdin`)

## Setup

### 1. Install the add-on

1. **Settings** → **Add-ons** → **Add-on Store** → **⋮** → **Repositories** → add
   `https://github.com/JerryVdV/ha-agents-addon`
2. Install **HA Agents** and start it
3. Open **HA Agents** from the sidebar

When you open HA Agents you get a **menu**: `1` Claude Code, `2` Claude (resume last
session), `3` Gemini CLI, `4` Gemini (resume last session), `5` shell.

**Switching between Claude and Gemini**: each agent opens in its own **tab** and keeps
running. The tab bar at the bottom shows `☰ Menu · Claude · Gemini · Shell`:

- **tap a tab** to switch (works on a phone, no keyboard shortcuts needed);
- on a keyboard: `Alt+0` menu, `Alt+1` Claude, `Alt+2` Gemini, `Alt+3` shell;
- choosing an agent in the menu again jumps to its tab instead of starting a second one.

Leaving an agent (`/exit`, Ctrl+D) closes its tab and brings you back to the menu; closing
the panel keeps everything running. Turn the menu off with `terminal.start_menu: false`;
`claude.auto_launch`/`gemini.auto_launch` take precedence when set. (With
`terminal.session_persistence: false` there is no tmux: the agent runs in the menu's place and you
return to the menu when it exits.)

### 2. Sign in

> **Google AI Pro/Ultra or a free Google account? Use Antigravity (menu 7), not Gemini CLI.**
> Since June 2026 Google only serves those accounts through Antigravity CLI (`agy`); Gemini
> CLI then fails after sign-in with *"This client is no longer supported for Gemini Code
> Assist for individuals"*. Gemini CLI still works with an API key (`gemini.auth: api_key`).
> Antigravity is downloaded from Google on first start (a minute, ~90 MB).

**Downloads on first start**: the agents are not part of the add-on image. Claude Code
(Anthropic), Antigravity (Google) and Gemini CLI are proprietary or large, so the add-on
downloads each one on your own machine when it is switched on (`claude.enabled`,
`antigravity.enabled`, `gemini.enabled`) and keeps it in `/data`. The first start after
installing therefore takes a few minutes; the terminal and the menu work meanwhile.

**On a phone**: sign-in links are long and the terminal cannot paste. Use:
- **🔑 Inloggen** (yellow, right in the tab bar) or menu option **6**: the link as one
  tappable line, then a field for the code that goes to the right agent.
- **⌨ Invoeren** (top right): a normal text field where long-press → *Paste* works; the
  text is typed into the active tab.
- **⇅ Toetsen** (top right): Esc, Tab, ⇧Tab, arrows, ⏎, Ctrl+C and Ctrl+O as buttons, to
  move through the agents' menus and permission prompts on a phone.
- The **Home Assistant notification** (bell) with the link stays until you are signed in.

- **Claude Code**: type `claude` and follow the prompts.
- **Gemini CLI**: type `gemini`, choose *Login with Google* and open the printed link, or
  set `gemini.auth: api_key` and `gemini.api_key` in the add-on options.

No keys are needed in the add-on configuration for Claude; credentials stay in `/data`.

**Sign-in links without copying**: long sign-in links wrap in the terminal and are hard
to click or copy. The add-on spots them (Claude, Gemini/Google, `gh auth login`) and shows
them as a **Home Assistant notification** with a clickable link (bell icon in the sidebar);
for GitHub the one-time code is in the notification too. Set `sign_in.push_to`
(e.g. `notify.mobile_app_my_phone`) to also get a push you can tap. Turn it off with `sign_in.notify_in_ha: false`.

**Pasting doesn't work?** (common in the HA app and mobile browsers) Send the text from
Home Assistant instead - it is typed into the terminal, followed by Enter:

- tap **Code invoeren** on the sign-in push (iOS text field) and paste the code there, or
- fire the event `ha_agents_type_text` with `{"text": "...", "enter": true}`, e.g. from a
  dashboard text field:

  ```yaml
  input_text:
    agents_input: {name: "Send to terminal", max: 255}
  automation:
    - triggers: [{trigger: state, entity_id: input_text.agents_input}]
      conditions: "{{ trigger.to_state.state not in ['', 'unknown', 'unavailable'] }}"
      actions:
        - event: ha_agents_type_text
          event_data: {text: "{{ trigger.to_state.state }}", enter: true}
        - action: input_text.set_value
          target: {entity_id: input_text.agents_input}
          data: {value: ""}
  ```

  Exclude that helper from the recorder so codes do not end up in the history.
Only one line of printable text (max 512 characters) is typed; control characters are
dropped. Option `sign_in.terminal_input` (default on) controls this.

### Moving from the Claude Code add-on

On its first start HA Agents copies `/homeassistant/.claudecode` (login, settings, memory,
`CLAUDE.user.md`, and `AGENTS.user.md` if present) once into `/data/claude`. The original is
left alone. Run both side by side, check that everything works, then stop the old add-on and
delete `/homeassistant/.claudecode` - it contains your login and is included in HA backups.

## Using Claude Code

### Basic Usage

Once authenticated, Claude Code is ready to help with:

- Editing Home Assistant YAML configurations
- Creating automations and scripts
- Debugging configuration issues
- Writing custom integrations

### Home Assistant Integration

With hass-mcp enabled, Claude can:

- Query entity states: "What's the temperature in the living room?"
- Control devices: "Turn off all lights in the bedroom"
- List services: "What services are available for climate control?"
- Debug automations: "Why didn't my morning routine trigger?"

`ha-ws` (in the terminal) sends commands to Home Assistant's WebSocket API, for the
changes the REST API cannot make and that must not be made by editing `.storage/`
while HA runs (HA rewrites those files from memory on shutdown): entity, device and
area registry updates, `lovelace/config/save`, `energy/save_prefs`, recorder
statistics. One command, a JSON file of commands, or `-` for stdin; one JSON reply per
line; `--keep-going` carries on after a failed command. For example:
`ha-ws '{"type": "config/entity_registry/update", "entity_id": "light.a", "new_entity_id": "light.b"}'`.

### Example Commands

```bash
# Start interactive session
claude

# One-off commands
claude "Add a new automation that turns on the porch light at sunset"
claude "Check my configuration.yaml for errors"
claude "List all unavailable entities"

# Continue previous conversation
claude --continue
```

### Keyboard Shortcuts

| Shortcut | Command |
|----------|---------|
| `c` | `claude` |
| `cc` | `claude --continue` |
| `ha-config` | Navigate to config directory |
| `ha-logs` | View Home Assistant logs |

## Headless Runs from Automations

**Off by default** (0.9.0): turn on `advanced.task_runner_enabled` first. Tasks run headless as
root, so only enable it when you use it.

Any Home Assistant automation can start a headless Claude Code session and
pass the entire task as data, using the built-in `hassio.addon_stdin`
service:

```yaml
- action: hassio.addon_stdin
  data:
    addon: XXXXXXXX_ha_agents   # your installed slug
    input:
      run_id: morning-report
      prompt: >-
        Read the temperatures of all climate entities and send a summary
        to notify.mobile_app_phone.
      model: sonnet
      allowed_tools:
        - mcp__homeassistant__*
        - Bash
```

- One of `prompt` (inline text) or `prompt_file` (a file under `/share` or
  `/homeassistant`, e.g. `/share/task.md`; other paths are refused) is required;
  everything else is optional. `run_id` is sanitized to `[A-Za-z0-9._-]`
  (max 64 characters) and events report the sanitized value.
- `model` and `allowed_tools` fall back to the `advanced.default_task_model` /
  `advanced.default_task_allowed_tools` add-on options. Headless runs cannot answer
  permission prompts, so the allow-list defines what the agent may do.
- Runs are serialized (one at a time) and stopped after
  `advanced.task_max_runtime_minutes` (SIGKILL 30 s later if needed; the finish event
  then carries `timed_out: true`).
- The add-on fires Home Assistant events your automations can react to:
  `claudecode_run_started` (`run_id`, `log_path`) and
  `claudecode_run_finished` (`run_id`, `success`, `exit_code`,
  `duration_seconds`, `aborted`, `timed_out`, `log_path`, `output_tail`).
- Transcripts are written to the add-on config directory
  (`task-logs/<run_id>-<timestamp>.log`).
- Authentication reuses the login you completed in the web terminal.
- Send `{"abort": true}` on the same channel to hard-kill the active
  run (finish event carries `aborted: true`); a task sent while another
  is running is rejected with a `claudecode_run_rejected` event.

### Give it a friendlier name

`hassio.addon_stdin` is generic plumbing. Wrap it once in a script with
typed fields and every automation gets a readable, first-class action:

```yaml
script:
  claude_agent:
    alias: Claude agent
    fields:
      prompt: {selector: {text: {multiline: true}}}
      run_id: {default: task, selector: {text: {}}}
      model: {selector: {text: {}}}
    sequence:
      - action: hassio.addon_stdin
        data:
          addon: XXXXXXXX_ha_agents
          input:
            run_id: "{{ run_id | default('task') }}"
            prompt: "{{ prompt | default('') }}"
            model: "{{ model | default('') }}"
```

Then: `action: script.claude_agent` with `prompt:` / `run_id:` data.

## Configuration Options

| Option | Description | Default |
|--------|-------------|---------|
| `advanced.enable_mcp` | Enable HA integration | true |
| `advanced.enable_playwright_mcp` | Enable browser automation via the Playwright Browser add-on | false |
| `advanced.playwright_cdp_host` | Override the Playwright Browser hostname (auto-detected when empty) | "" |

> **Playwright version coupling.** `@playwright/mcp` is pinned in the Dockerfile
> (`PLAYWRIGHT_MCP_VERSION`) and only moves when that is bumped, while the browser it
> drives comes from the Playwright Browser add-on and only moves when that
> add-on's base image is bumped. The two drift apart on their own. CDP tolerates
> a modest gap, but if browser automation starts failing with protocol errors,
> compare the two versions before looking anywhere else.
| `terminal.font_size` | Font size (10-24) | 14 |
| `terminal.theme` | dark or light | dark |
| `terminal.working_directory` | Start directory | /homeassistant |
| `terminal.session_persistence` | Use tmux for persistent sessions | true |
| `claude.auto_update` | Auto-update Claude Code on startup (rolls back automatically if the new release cannot run) | true |
| `claude.update_channel` | Which Claude Code release updates follow: `stable` (marked stable by Anthropic, a few days behind) or `latest`. Never installs an older version than you have | stable |
| `claude.enabled` | Claude Code. Downloaded from Anthropic into `/data` (~340 MB) on first start; off = not downloaded, an earlier copy is removed (sign-in and memory kept) | true |
| `antigravity.enabled` | Antigravity CLI (`agy`) for Google accounts and AI Pro/Ultra. Downloaded from Google into `/data` (~230 MB); off = not downloaded, an earlier copy is removed (sign-in kept) | true |
| `gemini.enabled` | Gemini CLI, **only with a Gemini API key** (`gemini.auth: api_key`). Installed into `/data` (~120 MB) when on; off = removed (sign-in kept) | false |
| `advanced.task_runner_enabled` | Accept tasks from automations via `hassio.addon_stdin` (see *Headless Runs*). Runs as root; off unless you use it | false |
| `claude.auto_launch` | Start Claude Code automatically when the terminal opens: `off` (plain shell), `new` (fresh session), or `continue` (resume the last session). Exiting Claude drops you into a shell | off |
| `gemini.auto_launch` | Open Gemini CLI in its own tab when the terminal starts (needs `gemini.enabled`) | false |
| `antigravity.auto_launch` | Open Antigravity in its own tab when the terminal starts (needs `antigravity.enabled`). On the first start the tab waits until it is downloaded | false |
| `antigravity.remote_control` | `session`: Antigravity tab resumes the last conversation with Remote Control on (continue it from antigravity.google.com on your phone). `server`: the remote-control daemon, kept running by the add-on, so the dashboard can start new sessions | off |
| `antigravity.instance_name` | Name of this box in the Antigravity Remote Control dashboard | HomeAssistant |
| `claude.remote_control` | View and steer the session from claude.ai/code or the Claude mobile app. See the security note below | false |
| `claude.remote_control_session_prefix` | Prefix for auto-generated Remote Control session names | HomeAssistant |
| `advanced.extra_npm_packages` | List of npm package specs, installed in the background into `/data/npm-extra` (private to the add-on, persistent) whenever the list changes. Bin dir is at the end of `PATH`. Use to add custom MCP servers without forking the Dockerfile. | `[]` |
| `claude.remote_control_server` | Run a Remote Control server at boot so you can start new sessions from claude.ai/code or the Claude mobile app. Requires `claude.remote_control` | false |
| `claude.remote_control_permission_mode` | Permission mode for sessions started through the server: `default`, `acceptEdits`, `auto`, `plan` or `dontAsk` | default |

### Remote Control

With `claude.remote_control`, sessions can be driven from `claude.ai/code` or the Claude mobile app (requires a Pro, Max, Team, or Enterprise subscription; API keys are not supported).

`claude.remote_control` on its own applies to sessions you start in the web terminal, so nothing is reachable until you open it and run `claude`. Turn on `claude.remote_control_server` as well to run `claude remote-control` in the background as soon as the add-on boots. It shows up in claude.ai/code and the mobile app, where you can start new sessions that run in `/homeassistant`. It runs in its own tmux session (`tmux attach -t rc` to view it) and restarts automatically if it exits. `claude.remote_control_permission_mode` sets the permission mode for those sessions. The machine appears under your Home Assistant host's name (for example `homeassistant`), not the add-on's container name, because the add-on shares the host's hostname (`host_uts`).

**Security note:** this add-on runs as root with full access to your Home Assistant host. Anyone who can sign in to the linked Claude account can control it, and with `claude.remote_control_server` on they can start new sessions on it at any time. Leave this off unless you need it.

### Custom MCP servers (`advanced.extra_npm_packages`)

Add-on updates rebuild the container and wipe anything you `npm install -g` manually. `advanced.extra_npm_packages` re-installs a list of packages on every container start, to a persistent path on the HA volume.

**Install:**

1. Add packages to the option in the add-on Configuration tab:
   ```yaml
   advanced.extra_npm_packages:
     - "@modelcontextprotocol/server-filesystem"
     - "some-other-mcp@1.4.2"
     - "@vendor/mcp"
   ```
2. Restart the add-on. Watch the log for `[INFO] Installing advanced.extra_npm_packages: ...`.
3. Open a terminal in Claude Code and register the MCP server:
   ```bash
   claude mcp add-json filesystem '{"command":"mcp-server-filesystem","args":["/homeassistant"]}' -s user
   ```
   The binary lives at `/data/npm-extra/bin/<bin-name>` and that directory is on `PATH`, so referencing it by name works.

The MCP registration itself is persistent (stored in `~/.claude/settings.json`, which is symlinked to `/data/claude`), so step 3 is one-time.

**Caveats:**
- Installed only when the list changes; pin versions (`name@1.2.3`) for reproducible installs. Entries starting with `-` are rejected.
- A bad package name logs `[WARN]` but doesn't stop the add-on.
- Don't know the binary name? Run `ls /data/npm-extra/bin/` after install.

## File Locations

| Path | Description | Access |
|------|-------------|--------|
| `/homeassistant` | HA configuration directory | read-write |
| `/share` | Shared folder | read-write |
| `/media` | Media folder | read-write |
| `/ssl` | SSL certificates | read-only |
| `/backup` | Backups | read-only |

## Gemini CLI

Gemini CLI is installed next to Claude Code. Type `gemini` (or `g`) in the terminal.

- **Sign in with Google** (`gemini.auth: google`, default): run `gemini`, choose
  *Login with Google*, open the printed link in your browser and paste the code back.
  The sign-in is stored in `/data/gemini` and survives restarts and updates.
- **API key** (`gemini.auth: api_key`): create a key in Google AI Studio and put it in
  the `gemini.api_key` option. It is only kept in the add-on options and given to
  Gemini itself as `GEMINI_API_KEY` (`agent-run gemini`; the other agents do not get it).
- Gemini uses the same Home Assistant MCP server as Claude (`/mcp` in Gemini lists it).
- `gemini.approval_mode`: `default` asks before each edit or command, `auto_edit`
  approves file edits, `plan` is read-only. YOLO mode is only available as a
  command-line flag, on purpose.

## House rules for all agents

Both agents read the same rules:

- `/data/agents/AGENTS.md` - the add-on's rules (paths, `ha`/`ha-ws`, the `.storage`
  rule, logs, safety). Replaced on every start; don't edit.
- `/data/agents/AGENTS.user.md` - **your** rules for every agent (language, conventions).
  Never overwritten. Claude picks up changes live; for Gemini run `agents-sync-rules`
  (and `/memory refresh` in a running session).

## Customizing Claude's Instructions

The add-on regenerates `~/.claude/CLAUDE.md` (Claude Code's persistent instructions file) on every start, so don't edit it directly. Put your own instructions in `/data/claude/CLAUDE.user.md` instead: the add-on creates it empty, never modifies it, and `CLAUDE.md` imports it — so anything you write there loads into every Claude Code session and survives restarts and add-on updates.

## Session Persistence

When `terminal.session_persistence` is enabled, the add-on uses tmux to maintain your terminal session. This means:

- Your session survives browser refreshes
- You can disconnect and reconnect without losing context
- Claude Code conversations are preserved

### tmux Commands

If you're new to tmux:

| Key | Action |
|-----|--------|
| `Ctrl+b d` | Detach from session (keeps it running) |
| `Ctrl+b [` | Enter scroll/copy mode (use arrow keys) |
| Mouse wheel | Scroll up/down (auto-enters copy mode) |
| `q` | Exit scroll/copy mode |

### Customizing tmux

Anything you put in `/data/claude/tmux.conf` is loaded last and overrides the defaults. It lives in the add-on's private data, so it survives restarts and updates:

```bash
echo 'set -g mouse off' > /data/claude/tmux.conf
```

Turning the mouse off restores native browser selection and copy/paste while keeping persistent sessions. Alternatively set `terminal.session_persistence: false` to drop tmux entirely.

### Copy and Paste in tmux

Since tmux captures mouse events, copy/paste works differently:

| Action | How to do it |
|--------|--------------|
| **Copy (tmux copy-mode)** | Scroll up (enters copy-mode), select, then copy — lands directly on your clipboard¹ |
| **Copy** | Hold `Ctrl+Shift` while selecting text with mouse |
| **Paste** | `Shift+Insert` or middle-click |
| **Alternative paste** | `Ctrl+Shift+V` (browser dependent) |

¹ OSC 52 needs **HTTPS or localhost** — on plain HTTP, use the modifier-key gesture instead. Bonus: copy-mode copies wrapped lines as one logical line, so long URLs come out intact.

**Note**: Regular right-click paste and simple mouse selection won't work because tmux intercepts these events for scrolling.

#### Authenticating Claude Code (first launch)

**Click the URL** — this works everywhere, including plain HTTP. It's a real hyperlink (OSC 8): even though it wraps, any row opens the complete URL in a new tab after a confirmation prompt.

Over **HTTPS** (or localhost), the CLI's **press `c` to copy** hint also works via OSC 52. On plain HTTP browsers block clipboard writes — use the click.

Don't drag-select the URL: its rows are separate lines and copy with line breaks. If you need it as text, **zoom out** (`Ctrl + -` / `Cmd + -`) until it fits on one line.

Then authenticate in the browser, copy the auth code, and paste it back with `Shift+Insert` or `Ctrl+Shift+V`.

If you would rather have the URL as plain text — to open it on another machine, or if your browser blocks the click — run `claude-login-url` in a second tmux window (`Ctrl+b c`). It reassembles the full URL from the scrollback even when wrapped and writes it to `/homeassistant/claude-login-url.txt` (mode 600). Delete that file when you are done: it lives in your config directory, which is included in HA backups. The helper needs `terminal.session_persistence: true`; without tmux, native browser copy works directly.

### Scrolling and Session Persistence Trade-offs

**With tmux (`terminal.session_persistence: true`):**
- ✅ Session survives browser refresh/disconnect
- ✅ Can detach and reattach to running sessions
- ✅ Long-running Claude tasks continue in background
- ✅ Mouse wheel scrolling works (enters copy mode automatically)
- ✅ 20,000 line scrollback buffer
- ✅ Copy-mode copies and `claude`'s "press `c` to copy" go straight to your clipboard (HTTPS/localhost only)
- ✅ OSC 8 hyperlinks (e.g. the `/login` URL) open complete with one click
- ⚠️ Use middle-click or Shift+Insert to paste (right-click paste may not work)

**Without tmux (`terminal.session_persistence: false`):**
- ✅ Native browser scrolling
- ✅ Simpler terminal behavior
- ✅ Standard copy/paste behavior
- ❌ Session lost on browser refresh
- ❌ Session lost if add-on restarts

**Recommendation:**
- Use `terminal.session_persistence: true` (default) if you run long tasks or need to survive disconnects
- Use `terminal.session_persistence: false` if you need standard copy/paste behavior

## Security

### Authentication
- **No API keys in add-on config**: Claude Code handles authentication itself
- Credentials are stored securely in Claude Code's own directory (`~/.claude/`)
- This is more secure than storing keys in Home Assistant's configuration

### Container Security
- The Supervisor token is passed in via the environment and is not written to disk. Versions before 1.2.65 persisted it into `settings.json` inside your config directory, which is included in Home Assistant backups; 1.2.65 scrubs it on startup
- Claude Code's credentials, settings, memory and transcripts live in `/data/claude` (private to this add-on: not visible over Samba/File Editor and only in this add-on's own backup). On first start, state from `/homeassistant/.claudecode` (older versions / the upstream add-on) is copied once; delete that folder after switching over
- The web terminal is only reachable through Home Assistant ingress: ttyd listens on a unix socket and the TCP port accepts only the Supervisor's ingress proxy
- File access is limited to mapped directories
- The add-on runs as root with the Supervisor API (`manager` role) and read-write access to your configuration. Anything that can drive the agents here can control your Home Assistant installation. It does not get Docker access or `full_access`, and the AppArmor profile keeps the image's own tools read-only

## Troubleshooting

### Authentication issues

Claude Code manages its own authentication. If you have issues:
1. Type `claude` to start the authentication flow
2. Follow the prompts to log in or enter your API key
3. Credentials are saved automatically for future sessions

**Can't copy the URL or paste the auth code?** The terminal uses tmux, which changes how copy/paste works, and the CLI's own "press `c` to copy" hint doesn't work in this browser terminal (see [Authenticating Claude Code](#authenticating-claude-code-first-launch) for the `claude-login-url` workaround). See [Copy and Paste in tmux](#copy-and-paste-in-tmux) for general copy/paste instructions.

### hass-mcp not working

1. Verify `advanced.enable_mcp` is true in configuration
2. Check add-on logs for connection errors
3. Restart the add-on after configuration changes

### Add-on won't start, or the log stops after "Checking for Claude Code updates"

Your CPU probably doesn't expose **AVX**. Since 2.1.113, Claude Code is a Bun-compiled native binary whose JavaScript engine requires it, and every `claude` command — even `claude --version` — hangs without it. That blocks startup before the terminal server binds its port, so Home Assistant reports the add-on as unhealthy.

This is common on virtual machines using a generic CPU model. Check from any terminal on the host:

```bash
grep -o -m1 avx2 /proc/cpuinfo   # no output means AVX2 is missing
```

Fix it at the hypervisor, not in the add-on:

- **Proxmox**: VM → Hardware → Processor → Type: `host` (or `x86-64-v3`)
- **libvirt / virt-manager**: CPU model → *Copy host CPU configuration*
- **ESXi / UnRAID**: enable host CPU passthrough

Then fully **stop and start** the VM — a reboot alone doesn't re-negotiate the CPU model.

Until you do, the add-on still works: the build automatically falls back to Claude Code 2.1.112, the last release that runs without AVX, and startup prints a warning explaining this.

### A simple question burned a whole usage block

The add-on does not change how Claude Code consumes tokens — it ships the stock
CLI. But it pre-authorizes `Read`, `Glob` and `Grep` over `/homeassistant/**`,
and Home Assistant's own log is frequently tens of thousands of lines. A single
`Read` of `home-assistant.log` can consume an enormous amount of context, which
is usually what is behind "I asked something trivial and ran out of credits".

What helps:

- Ask for targeted reads. `grep` for a pattern with a line limit beats reading a
  log whole: *"grep the last 50 lines mentioning zwave in home-assistant.log"*.
- Keep the log out of the question when it is not relevant. Claude reaches for
  it readily because it is pre-authorized.
- Watch the model. The CLI's default changed to Opus in late 2026, which costs
  noticeably more on equivalent work; `/model` switches it per session.
- For recurring tasks, consider the headless runs described above with a narrow
  `allowed_tools` list, rather than an interactive session with full file access.

### Terminal not loading

1. Check that the add-on is running (green indicator)
2. Try refreshing the page
3. Check browser console for errors
4. Review add-on logs for ttyd errors

### Session not persisting

1. Ensure `terminal.session_persistence` is set to true
2. The session is named "claude" - it will auto-attach on reconnect

### Configuration changes not applying

After changing configuration:
1. Save the configuration
2. Restart the add-on completely

## Support

- [GitHub Issues](https://github.com/JerryVdV/ha-agents-addon/issues)
- [Home Assistant Community](https://community.home-assistant.io/)
