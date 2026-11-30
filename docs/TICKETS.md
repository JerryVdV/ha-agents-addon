# Tickets: HA Agents add-on

Volgorde = uitvoervolgorde. Elk ticket is klein genoeg voor één PR. "Klaar als" = acceptatie.
Spec: `docs/SPEC.md`.

## Fase 0 – Basis

### T01 · Repo opzetten als fork
- Nieuwe openbare repo `JerryVdV/ha-agents-addon`; upstream als remote `upstream`.
- Alleen `claudecode/` overnemen als `ha_agents/`; andere upstream-add-ons weg.
- `repository.yaml` met eigen naam/url; LICENSE (MIT, upstream-copyright behouden + eigen regel).
- `docs/SPEC.md` en `docs/TICKETS.md` in de repo.
- **Klaar als:** repo bestaat, `git log` toont upstream-geschiedenis, geen persoonlijke gegevens in de repo.
- *Nodig:* `gh auth login`.

### T02 · Hernoemen naar HA Agents
- `config.yaml`: name "HA Agents", slug `ha_agents`, eigen `url`, `image: ghcr.io/jerryvdv/ha-agents-{arch}`,
  versie `0.1.0`, paneltitel/-icoon.
- Labels in `build.yaml`/`Dockerfile` naar eigen repo.
- **Klaar als:** lint groen; geen verwijzingen meer naar robsonfelix behalve in LICENSE/README-credits.

### T03 · CI naar ghcr
- Upstream-workflows aanpassen: build bij tag `v*` → push naar `ghcr.io/jerryvdv/ha-agents-{amd64,aarch64}`.
- ghcr-pakket openbaar zetten.
- **Klaar als:** tag `v0.1.0` levert twee openbare images (nog zonder Gemini: puur de fork).

### T04 · Fork installeren naast de oude add-on
- Repo toevoegen aan de add-on-winkel, HA Agents 0.1.0 installeren (oude add-on blijft).
- **Klaar als:** paneel opent, `claude` werkt met bestaande login/geheugen (eenmalig gemigreerd naar `/data/claude`),
  `ha core check` en `ha-ws` werken.

## Fase S – Hardening en robuustheid (review 2026-11-29, vóór T04)

### S01 · Opstartscript naar eigen bestand met foutafhandeling
- Inline CMD → `rootfs/usr/local/bin/addon-start` (bash, `set -u`), stappen via `step naam cmd || warn`;
  geen stap mag ttyd tegenhouden. `settings.json` eerst valideren (kapot → back-up + `{}`), jq-edits
  atomair (mktemp in dezelfde map). `claude --version` één keer, MCP alleen wijzigen bij verschil.
- `working_directory` echt gebruiken (of verwijderen). Env-overrides (`OPTIONS_FILE`, `DATA_DIR`, …) voor tests.
- **Klaar als:** kapotte `settings.json` / mislukte MCP-registratie → terminal start toch met waarschuwing; tests dekken dit.

### S02 · Webterminal alleen via ingress
- ttyd op unix-socket; `socat TCP-LISTEN:7681,range=172.30.32.2/32 → socket`; `--check-origin`.
- **Klaar als:** ingress werkt; andere bronnen worden geweigerd.

### S03 · Persistente data naar /data + migratie
- `/data/claude` (← `/root/.claude`, `.claude.json`, `~/.config/claude-code`), `/data/gh` (← `~/.config/gh`),
  later `/data/gemini`. Eenmalige kopie uit `/homeassistant/.claudecode` (origineel blijft staan tot T17).
- `extra_npm_packages` en runtime-updates in `/data/npm-global` (achteraan PATH voor extra's), alleen
  opnieuw installeren als de lijst verandert, gequote, met timeout en echte foutmelding.
- **Klaar als:** na herstart en update blijven login/geheugen bewaard; niets van de agent in `/homeassistant`.

### S04 · Updates na het starten, persistent
- CLI-updates in de achtergrond na ttyd, in `/data/npm-global`, met smoke test + rollback; Claude's
  eigen updater uit (`DISABLE_AUTOUPDATER`). AVX-fallbackversie bewaren in `/data`.
- **Klaar als:** start tot terminal < 30 s ook als er een update is; update blijft na herstart.

### S05 · Rechten en AppArmor inperken
- Weg: `docker_api`, `full_access`, `auth_api`, `docker-cli`. AppArmor: geen `net_admin`/`dac_*`,
  `/usr/local/**` alleen-lezen + exec, exec voor `/data/npm-global/**`, `deny ptrace`.
- **Klaar als:** add-on werkt volledig (claude, ha, ha-ws, MCP, extra npm-pakket) met het nieuwe profiel.

### S06 · stdin-runner veiliger
- `run_id` saneren, `prompt_file` alleen onder `/share` en `/homeassistant`, `timeout -k`, prompt via
  stdin, token niet op de opdrachtregel (`curl -H @-`), ook in `playwright-mcp-launch` (+ `-f -m 10`).
- Test-isolatie: fake `claude` via absoluut pad (`STDIN_RUNNER_CLAUDE`), nooit de echte CLI.
- **Klaar als:** tests groen óók in deze container; traversal-test faalt veilig.

### S07 · CI en supply chain
- Actions op SHA, top-level `permissions: contents: read`, `ref_name` via env, versiecheck tag ↔
  config.yaml, tests+lint als voorwaarde voor publiceren, native ARM-runner, paths-filter + concurrency.
- Build: pip-versies vast, mbpoll op tag, sha256 voor ttyd en ha-CLI, lagen herordenen (CLI-installs als laatste).
- **Klaar als:** release-workflow alleen groen na tests; aarch64-build zonder QEMU.

### S08 · Bevindingen terugmelden aan upstream
- Relevante bevindingen vertrouwelijk delen met robsonfelix/robsonfelix-hass-addons.
- **Klaar als:** melding ingediend.

## Fase 1 – Gemini CLI

### T05 · Gemini CLI in het image
- `install-gemini.sh`: `npm install -g @google/gemini-cli@<versie>` + smoke test (`gemini --version`).
- Dockerfile: aanroepen in één laag, npm-cache opruimen (zoals Claude).
- **Klaar als:** `gemini --version` werkt in de container op aarch64 en amd64 (CI).

### T06 · Persistente Gemini-map
- `/data/gemini` aanmaken, `/root/.gemini` symlinken (zelfde patroon als `/data/claude`, zie S03).
- **Klaar als:** login en history overleven herstart én add-on-update.

### T07 · Opties en authenticatie
- Nieuwe opties: `gemini_enabled`, `gemini_auth (google|api_key)`, `gemini_api_key (password?)`,
  `gemini_model`, `gemini_approval_mode (default|auto_edit)`, `auto_update_gemini`.
- `api_key`: key alleen als omgevingsvariabele `GEMINI_API_KEY` in de sessie, nooit naar bestand.
- `google`: `NO_BROWSER=true`; `gemini-login-url` helper haalt URL uit tmux (zoals `claude-login-url`).
- Vertalingen (`translations/en.yaml`, `nl.yaml`).
- **Klaar als:** beide loginwijzen werken; grep op `/homeassistant` vindt de key niet.

### T08 · Auto-update Gemini met rollback
- Bij start: registry-check → update → smoke test → rollback bij falen (kopie van Claude-logica,
  maar als script `agents-setup` i.p.v. in de CMD-string).
- **Klaar als:** test met een niet-bestaande/kapotte versie rolt terug en de terminal start toch.

### T09 · Home Assistant MCP voor Gemini
- `agents-setup` merget met `jq` in `settings.json`: `mcpServers.homeassistant` (`hass-mcp`,
  env `$HA_URL`/`$HA_TOKEN`), trusted folder `/homeassistant`.
- Eigen instellingen van de gebruiker blijven staan.
- **Klaar als:** in Gemini werkt "lijst lampen" via MCP; `settings.json` bevat geen token.

## Fase 2 – Gedeelde regels en kennis

### T10 · AGENTS.md (gedeelde huisregels)
- `AGENTS.addon.md`: agent-neutrale versie van `CLAUDE.addon.md` (paden, `.storage`-regel, logs, `ha-ws`).
- Bij start → `/data/agents/AGENTS.md`; `AGENTS.user.md` aanmaken als die ontbreekt.
- Claude: add-on-`CLAUDE.md` importeert `@/data/agents/AGENTS.md` en `AGENTS.user.md`.
- Gemini: `context.fileName = ["AGENTS.md","GEMINI.md"]`, `includeDirectories` met `/data/agents`.
- **Klaar als:** beide agents antwoorden op "waar staat de config?" met `/homeassistant` en noemen de `.storage`-regel.

### T11 · Gedeelde kennis (alleen lezen voor Gemini)
- Gemini krijgt in `AGENTS.md` de verwijzing naar de Claude-geheugenmap + index (`MEMORY.md`), alleen lezen.
- Eigen Gemini-geheugen blijft in `.geminicli/GEMINI.md`.
- **Klaar als:** Gemini kan een onderwerp uit het Claude-geheugen samenvatten, zonder in Claude-bestanden te schrijven.

### T12 · Persoonlijke huisregels overzetten
- Inhoud van `CLAUDE.user.md` + relevante algemene regels → `AGENTS.user.md` (lokaal, niet in repo).
- **Klaar als:** Gemini respecteert de privacyregels (geen e-mailadres naar externe diensten).

## Fase 3 – Bediening

### T13 · Starten en tmux-vensters
- Optie `auto_launch: off|claude|gemini|beide` (oude `auto_launch_claude` wordt gemapt).
- `agent-launch`: tmux-sessie met vensters `claude` en/of `gemini`; statusregel toont vensters.
- **Klaar als:** elke optiewaarde geeft het verwachte venster; herladen van de pagina hervat de sessie.

### T14 · Smoke tests uitbreiden
- Tests voor `agents-setup` (settings-merge, geen secrets), `agent-launch`, shell-syntax, optie-schema.
- **Klaar als:** `tests.yml` groen in CI.

### T15 · Documentatie
- README (installatie, beide loginwijzen, opties, veiligheid, credits), CHANGELOG, migratiestappen.
- **Klaar als:** iemand anders kan de add-on installeren met alleen de README.

## Fase 4 – Overstap

### T16 · Release 1.0 en acceptatietest
- Alle acceptatiecriteria uit spec §6 aflopen op de Green; tag `v1.0.0`.

### T17 · Oude add-on uitfaseren
- Oude add-on stoppen + autostart uit; na een week zonder problemen verwijderen.
- Geheugen-notitie bijwerken (welke add-on, hoe updaten, upstream bijhouden).

## Later (buiten deze release)
- **T18** Handleiding Antigravity/Gemini CLI op de laptop via SSH-add-on + HA MCP, met dezelfde `AGENTS.md`.
- **T19** Maandelijkse upstream-sync als checklist of workflow.

## Fase 5 – Codex CLI en lokale modellen (LM Studio / Ollama)

### T36 · OpenAI Codex CLI (standaard uit)
- Runtime-installer `rootfs/usr/local/bin/codex-install` (gespiegeld aan `agy-install`):
  - Haalt de laatste release op via GitHub Releases API (`openai/codex`, statische `musl`-binaries `codex-{x86_64,aarch64}-unknown-linux-musl.tar.gz`).
  - Verifieert de SHA-256 `digest` uit de API, pakt uit naar `/data/codex/bin/codex`, smoke-test `codex --version`.
  - Ondersteunt `--dir`, `--force`, `--platform`, `--update`.
- Persistentie & rechten: `/data/codex` → symlink `/root/.codex`; AppArmor `/data/codex/** rwk,` + exec alleen in `/data/codex/bin/**`.
- Optiesectie `codex:` in `config.yaml` (alle nieuwe velden optioneel `?`, standaard `enabled: false`):
  `enabled`, `auth (chatgpt|api_key)`, `api_key (password?)`, `model`, `auto_update`, `auto_launch`.
  `api_key` alleen via env `OPENAI_API_KEY` voor Codex zelf (`agent-run`), nooit naar bestand.
- `addon-start`:
  - `configure_codex` beheert een eigen markerblok in `/data/codex/config.toml` (eigen instellingen blijven behouden) met `[mcp_servers.homeassistant]` (`hass-mcp`, `env_vars = ["HA_URL", "HA_TOKEN"]`) en optioneel Playwright MCP.
  - `sync_agent_rules` / `agents-sync-rules` schrijft ook `/data/codex/AGENTS.md` uit `/data/agents/AGENTS.md` + `AGENTS.user.md`.
  - `login-link-watcher`: herkent OpenAI device-auth / OAuth (`https://auth.openai.com/codex/device...`).
  - `agent-menu` (`9` Codex, `0` Codex – vorige sessie hervatten via `codex resume --last`) en `agent-launch` (tabblad `codex`).
- Vertalingen in alle vier taalbestanden (`en`, `es`, `fr`, `pt-BR`).
- **Klaar als:** unit-tests + `check-addon-options.py` + Alpine smoke-test (`amd64` + `aarch64`) groen; standaard uit (`enabled: false`), geen schijfruimte wanneer uit.

### T37 · Lokale agent (LM Studio / Ollama) via Codex-profiel (standaard uit)
- Optiesectie `local:` in `config.yaml` (alle velden optioneel `?`, standaard `enabled: false`):
  `enabled`, `provider (lmstudio|ollama|openai_compatible)`, `base_url`, `model`, `api_key (password?)`, `auto_launch`.
  `api_key` alleen via env `LOCAL_LLM_API_KEY`, nooit naar bestand.
- Hergebruikt dezelfde `codex`-binary: `addon-start` installeert `codex` wanneer `codex_enabled` óf `local_enabled` aan staat, en verwijdert de binary pas wanneer beide uit staan.
- `configure_codex` schrijft `[model_providers.local]` (`base_url`, `wire_api = "responses"`, optioneel `env_key = "LOCAL_LLM_API_KEY"`) en `[profiles.local]` (`model_provider = "local"`, `model`) in `/data/codex/config.toml`.
- `agent-menu` (`l` Lokale agent, `r` Lokale agent – vorige sessie hervatten via `codex -p local resume --last`) en `agent-launch` (tabblad `lokaal`).
- **Klaar als:** met `local.enabled: true` worden profiel + provider + MCP-servers zonder secrets geschreven; menu en auto-launch werken; standaard uit (`enabled: false`).
