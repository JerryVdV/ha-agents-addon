# Using Gemini CLI or Antigravity on your laptop with Home Assistant

The add-on runs the agents *inside* Home Assistant. You can also run an agent on your own
computer (Gemini CLI, Google Antigravity, or another MCP-capable tool) and connect it to
Home Assistant. It then misses the add-on's `ha` CLI and Supervisor token, so restarts,
add-on management and log access are more limited - but it works with the same rules.

## 1. Give the agent access to the configuration files

Pick one:

- **SSH**: install the *Terminal & SSH* (or *Advanced SSH & Web Terminal*) add-on, add your
  public key, and open `/homeassistant` over SSH. Editors that support remote SSH
  workspaces can open the folder directly; check whether your Antigravity version offers
  that before relying on it.
- **Samba**: install the *Samba share* add-on and mount the `config` share. The agent then
  edits files locally; run checks (`ha core check`) from the HA terminal.

## 2. Connect the agent to Home Assistant over MCP

1. In Home Assistant: **Settings → Devices & services → Add integration → Model Context
   Protocol Server**. Choose which entities are exposed (Assist exposure settings apply).
2. Create a **long-lived access token**: your profile → *Security* → *Long-lived access
   tokens*. Store it in an environment variable on your laptop, e.g. `HA_TOKEN`.
3. Gemini CLI (`~/.gemini/settings.json`):

   ```json
   {
     "mcpServers": {
       "homeassistant": {
         "httpUrl": "http://homeassistant.local:8123/api/mcp",
         "headers": { "Authorization": "Bearer $HA_TOKEN" }
       }
     }
   }
   ```

   `$HA_TOKEN` is resolved from your environment; never paste the token itself into the file.
   For Antigravity, add the same server in its MCP settings (URL + `Authorization` header).

## 3. Use the same house rules

Copy the add-on's rules so the laptop agent behaves like the ones in the add-on:

- `ha_agents/AGENTS.addon.md` from this repository, plus your own `AGENTS.user.md`
  (in the add-on: `/data/agents/AGENTS.user.md`; print it with `cat` in the add-on terminal).
- Gemini CLI: save the combination as `~/.gemini/AGENTS.md` and add
  `"context": {"fileName": ["AGENTS.md", "GEMINI.md"]}` to `settings.json`.
- Antigravity: put it in the workspace's agent rules / instructions file.

Remove the lines about `/data` and `ha-ws` from your copy if the agent has no shell on the
HA host - they only apply inside the add-on.

## Security notes

- The long-lived token has your user's rights. Create a separate HA user for the agent
  if you want to limit that, and revoke the token when you stop using it.
- An agent on your laptop sees whatever you expose through MCP; keep locks, alarms and
  similar entities unexposed unless you mean it.
