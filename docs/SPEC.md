# Spec: HA Agents add-on (Claude Code + Gemini CLI)

Status: concept, ter review · 2026-11-29

## 1. Doel

Eén eigen Home Assistant-add-on waarin zowel **Claude Code** als **Gemini CLI** draaien, met dezelfde
toegang tot Home Assistant als de huidige Claude Code-add-on, dezelfde huisregels en een gedeelde
kennisbasis. De add-on vervangt `1016f397_claudecode` (robsonfelix) zodra hij bewezen werkt.

## 2. Uitgangspunt

- Fork van `robsonfelix/robsonfelix-hass-addons/claudecode` (MIT, versie 1.2.78). Die levert al:
  ttyd-webterminal in de zijbalk, tmux-sessies, `ha`-CLI, `ha-ws`, `hass-mcp`, Supervisor-token,
  persistente map `/homeassistant/.claudecode`, auto-update van Claude, Remote Control.
- Onze wijzigingen zijn **toevoegingen** (eigen bestanden, kleine diff op `Dockerfile`/`config.yaml`),
  zodat upstream-updates met weinig moeite over te nemen zijn.

## 3. Scope

### In scope
1. Gemini CLI (`@google/gemini-cli`, Node ≥ 20) in het image, met optionele auto-update bij start
   (zelfde patroon als Claude: registry-check, update, smoke test, rollback).
2. Authenticatie voor Gemini: inloggen met Google-account (headless: URL + code) **of** API-key als
   add-on-optie (`password`-type). Login/instellingen persistent in `/data/gemini`.
3. Home Assistant MCP voor Gemini: `hass-mcp` in Gemini's `settings.json`, token via omgevingsvariabele
   (`$HA_TOKEN`), **nooit** het token zelf in een bestand.
4. Gedeelde huisregels: één `AGENTS.md` (add-on-deel, automatisch bijgewerkt) + `AGENTS.user.md`
   (eigen regels). Claude leest ze via `CLAUDE.md` (import), Gemini via `context.fileName`.
5. Gedeelde kennis: Gemini mag de Claude-geheugenmap lezen (`/data/claude/projects/*/memory`);
   schrijven blijft per agent gescheiden (geen twee schrijvers op dezelfde bestanden).
6. Starten: optie `auto_launch` = `off | claude | gemini | beide`; aparte tmux-vensters `claude` en
   `gemini`; korte commando's `claude` en `gemini` werken in elke shell.
7. Instellingen voor Gemini: model, approval mode (standaard: vragen vóór schrijven/uitvoeren), auto-update aan/uit.
8. Eigen repository + add-on-store-koppeling, eigen slug, naast de oude add-on te installeren.
9. Smoke tests (build + start): beide CLI's starten, MCP-verbinding werkt, `ha`/`ha-ws` werken.
10. Documentatie: README (installatie, login, opties), CHANGELOG, migratiestappen.

### Buiten scope (later / apart)
- Antigravity draait niet in een add-on (desktop-IDE). Wel: een korte handleiding om Antigravity of
  Gemini CLI op de laptop te koppelen via de SSH-add-on + HA MCP-server, met dezelfde `AGENTS.md`.
- Remote Control voor Gemini (bestaat niet als zodanig).
- Andere agents (Codex, …): ontwerp laat het toe, niet nu bouwen.
- Wijzigingen aan Claude-functionaliteit buiten wat nodig is.

## 4. Ontwerp

### 4.1 Bestanden in de repo (nieuw t.o.v. upstream)
```
ha-agents/                      add-on-map (slug: ha_agents)
  config.yaml                   naam, slug, opties (zie 4.3); geen `image:` óf eigen ghcr-image
  Dockerfile                    + RUN install-gemini.sh
  install-gemini.sh             installeert/actualiseert Gemini CLI met smoke test
  AGENTS.addon.md               agent-neutrale huisregels (afgeleid van CLAUDE.addon.md)
  rootfs/usr/local/bin/
    agents-setup                startlogica Gemini (persist, settings, MCP, context) – aangeroepen uit CMD
    agent-launch                tmux-vensters claude/gemini volgens auto_launch
    gemini-login-url            haalt login-URL uit tmux (zoals claude-login-url)
  tests/                        smoke tests
docs/SPEC.md, docs/TICKETS.md
```

### 4.2 Persistente mappen (in `/homeassistant`, dus mee in HA-backups)
| Map | Inhoud | Opmerking |
|---|---|---|
| `/data/claude` | Claude login, settings, geheugen, transcripts | symlinks `/root/.claude`, `/root/.claude.json`; eenmalige migratie uit `/homeassistant/.claudecode` |
| `/data/gemini` | Gemini `settings.json`, OAuth-tokens, history | symlink `/root/.gemini` |
| `/data/agents` | `AGENTS.md` (add-on), `AGENTS.user.md` (eigen) | bron van huisregels voor beide |
| `/data/npm-global` | runtime-updates van de CLI's en `extra_npm_packages` | blijft bewaard tussen herstarts (geen 240 MB download per start) |

`/data` is privé voor deze add-on (niet zichtbaar via Samba/File Editor, niet schrijfbaar voor andere
add-ons of HA Core) en zit alleen in de back-up van de add-on zelf, niet in die van `/homeassistant`.
Reden: hardening na review (2026-11-29): agent-instellingen en logins horen niet in de gedeelde configmap.

### 4.3 Nieuwe add-on-opties
```yaml
gemini_enabled: true
gemini_auth: google | api_key
gemini_api_key: password?          # alleen bij api_key
gemini_model: str?                 # leeg = standaard van de CLI
gemini_approval_mode: default | auto_edit   # geen 'yolo' via de UI
auto_update_gemini: true
auto_launch: off | claude | gemini | beide # vervangt auto_launch_claude (oude waarde wordt gemapt)
```

### 4.4 Gemini-configuratie (bij elke start opnieuw gezet, eigen wijzigingen blijven)
- `mcpServers.homeassistant = {command: "hass-mcp", env: {HA_URL: "$HA_URL", HA_TOKEN: "$HA_TOKEN"}}`
- `context.fileName = ["AGENTS.md", "GEMINI.md"]`, `/data/agents` als include-map
- vertrouwde map: `/homeassistant`
- uitvoeren via `jq`-merge, zodat eigen instellingen niet overschreven worden.

### 4.5 Build en distributie (besloten)
- Openbare GitHub-repo `JerryVdV/ha-agents-addon` (add-on-store-repo met `repository.yaml`).
- GitHub Actions bouwt `ghcr.io/jerryvdv/ha-agents-{amd64,aarch64}` bij een versietag; `config.yaml`
  verwijst met `image:` naar dat pakket. Het ghcr-pakket moet **openbaar** zijn, anders kan de
  Supervisor het niet ophalen.
- Upstream-workflows (`build.yml`, `lint.yml`, `tests.yml`) en tests (`claudecode/tests/`) worden
  hergebruikt en uitgebreid.
- Upstream bijhouden: maandelijks `git fetch upstream`, rebase onze commits, nieuwe versie taggen.

### 4.6 Veiligheid
- Rechten ingeperkt t.o.v. upstream: geen `docker_api`, `full_access`, `auth_api` (ongebruikt);
  `hassio_role: manager` blijft (add-on-beheer via `ha`). AppArmor zonder `net_admin`/`dac_*`,
  `/usr/local` alleen-lezen, exec alleen uit image-paden en `/data/npm-global`.
- Webterminal (ttyd) alleen bereikbaar via HA-ingress (unix-socket + allow-list voor de ingress-proxy).
- Opstartscript in een eigen bestand met per stap foutafhandeling: één mislukte stap mag de
  terminal nooit tegenhouden. Updates draaien na het starten van de terminal.
- Supervisor-token nooit op een opdrachtregel (niet zichtbaar in `ps`).
- CI: actions vastgepind op SHA, minimale `permissions`, versiecheck tag ↔ config.yaml, tests
  en lint vóór publiceren, native ARM-runners.
- Gemini krijgt dezelfde (ingeperkte) macht als Claude: standaard approval mode *default* (vragen).
- Geen secrets in repo, `settings.json` of logs; API-key alleen als add-on-optie (gemaskeerd).
- Persoonsgegevens (e-mail, namen) niet in de repo — `AGENTS.addon.md` blijft generiek;
  persoonlijke regels in `AGENTS.user.md` (staat niet in de repo).

## 5. Migratie
1. Nieuwe add-on installeren naast de oude; bij de eerste start kopieert hij login, instellingen en
   geheugen eenmalig uit `/homeassistant/.claudecode` naar `/data/claude`.
2. Beide testen (zie 6). Oude add-on stoppen, autostart uit.
3. Na een week zonder problemen: oude add-on verwijderen. Terugweg: oude weer starten.

## 6. Acceptatiecriteria
- [ ] Add-on bouwt en start op de HA Green (aarch64), healthcheck groen binnen 5 min.
- [ ] Zijbalkpaneel opent terminal; `claude` werkt met bestaande login en geheugen.
- [ ] `gemini` start, login (Google of API-key) blijft bewaard na herstart en na add-on-update.
- [ ] Gemini ziet HA via MCP (lijst entiteiten, één service-call na bevestiging).
- [ ] Gemini volgt de huisregels (test: vraag naar `/config` → gebruikt `/homeassistant`; wijzigt
      geen `.storage` met de hand).
- [ ] `ha core check` en `ha-ws` werken vanuit beide agents.
- [ ] Geen token of key in een bestand onder `/homeassistant` (grep-check in smoke test).
- [ ] Poort 7681 niet bereikbaar vanuit een andere container; ingress werkt.
- [ ] Kapotte `settings.json` → add-on start toch, met waarschuwing.
- [ ] Auto-update Gemini: kapotte versie → rollback naar vorige.
- [ ] README beschrijft installatie, login en opties.

## 7. Beslissingen (2026-11-29)
1. Repo: **openbaar**.
2. Gemini-login: **beide** (Google-account en API-key), te kiezen met optie `gemini_auth`.
3. Build: **GitHub Actions + ghcr** (openbaar pakket).
4. Naam/slug: **HA Agents** / `ha_agents`.

## 8. Geverifieerd
- Gemini CLI 0.71.1 (npm, Node ≥ 20; add-on heeft Node 22): kent `context.fileName`,
  `includeDirectories`, `$VAR` in settings (`resolveEnvVarsInObject`), approval mode `auto_edit`,
  headless login via `NO_BROWSER`.
- Upstream is MIT-gelicentieerd; CI en tests aanwezig.
