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
- **Klaar als:** paneel opent, `claude` werkt met bestaande login/geheugen (gedeelde `.claudecode`),
  `ha core check` en `ha-ws` werken.

## Fase 1 – Gemini CLI

### T05 · Gemini CLI in het image
- `install-gemini.sh`: `npm install -g @google/gemini-cli@<versie>` + smoke test (`gemini --version`).
- Dockerfile: aanroepen in één laag, npm-cache opruimen (zoals Claude).
- **Klaar als:** `gemini --version` werkt in de container op aarch64 en amd64 (CI).

### T06 · Persistente Gemini-map
- `/homeassistant/.geminicli` aanmaken, `/root/.gemini` symlinken (zelfde patroon als `.claudecode`).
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
- Bij start → `/homeassistant/.agents/AGENTS.md`; `AGENTS.user.md` aanmaken als die ontbreekt.
- Claude: add-on-`CLAUDE.md` importeert `@/homeassistant/.agents/AGENTS.md` en `AGENTS.user.md`.
- Gemini: `context.fileName = ["AGENTS.md","GEMINI.md"]`, `includeDirectories` met `/homeassistant/.agents`.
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
