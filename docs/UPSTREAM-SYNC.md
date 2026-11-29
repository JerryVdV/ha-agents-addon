# Keeping up with upstream (robsonfelix/claudecode)

HA Agents is a fork. Upstream fixes Claude Code-specific problems we also want. The
`Upstream check` workflow opens an issue monthly when upstream has commits we have not
merged yet; then:

```bash
cd ha-agents-addon
git fetch upstream
git log --oneline HEAD..upstream/main -- claudecode/   # what changed in the add-on
git checkout -b upstream-sync-$(date +%Y%m)
git merge upstream/main          # upstream keeps claudecode/; ours is ha_agents/
```

Upstream files live in `claudecode/`, ours in `ha_agents/` (renamed in history, so git
usually maps the changes). Things to watch:

- **Dockerfile `CMD`**: upstream keeps its inline startup script; ours is
  `rootfs/usr/local/bin/addon-start`. Port relevant changes by hand, don't take theirs.
- **config.yaml**: keep our slug, image, version and the dropped privileges
  (`docker_api`, `full_access`, `auth_api`).
- **apparmor.txt**: keep `/usr/local` read-only and the `/data/npm-*` exec rules.
- **Paths**: upstream uses `/homeassistant/.claudecode`; ours is `/data/claude`.
- Other upstream add-ons (playwright-browser, auto-monocle, ...) are not part of this repo:
  `git rm -r` them in the merge.

Run `make test`, open a PR, then release as described in `CLAUDE.md`.
