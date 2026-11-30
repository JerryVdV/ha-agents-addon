#!/usr/bin/env python3
"""Check that an add-on's options, schema and translations agree.

This exists because of a real case: PR #47 added three options translated for
English only, and fr.yaml had been missing four remote-control keys since
1.2.65. Nothing in the repository caught it -- the option simply rendered
without a name in the Home Assistant UI, in the user's language.

    python3 .github/scripts/check-addon-options.py ha_agents
"""
import sys
from pathlib import Path

import yaml

failed = False


def error(msg):
    global failed
    failed = True
    print(f"::error::{msg}")


def flatten(d, prefix=""):
    """{'claude': {'enabled': ...}} -> {'claude.enabled': ...}; sections are dicts."""
    out = {}
    for k, v in (d or {}).items():
        if isinstance(v, dict):
            out.update(flatten(v, f"{prefix}{k}."))
        else:
            out[f"{prefix}{k}"] = v
    return out


def translated(conf, prefix=""):
    """Translation keys; a section has name/description and its options under 'fields'."""
    keys = set()
    for k, v in (conf or {}).items():
        if isinstance(v, dict) and "fields" in v:
            keys |= translated(v["fields"], f"{prefix}{k}.")
            if not v.get("name"):
                error(f"section '{prefix}{k}' has no name")
        else:
            keys.add(f"{prefix}{k}")
    return keys


for addon in sys.argv[1:]:
    base = Path(addon)
    cfg = yaml.safe_load((base / "config.yaml").read_text(encoding="utf-8"))
    opt_flat = flatten(cfg.get("options"))
    sch_flat = flatten(cfg.get("schema"))
    options, schema = set(opt_flat), set(sch_flat)

    # every option needs a schema entry, and vice versa
    for k in sorted(options - schema):
        error(f"{addon}: '{k}' is in options but not in schema")
    for k in sorted(schema - options):
        # optional in the schema (? suffix) may have no default
        if not str(sch_flat.get(k, "")).endswith("?"):
            error(f"{addon}: '{k}' is in schema but has no default in options")

    traducoes = sorted((base / "translations").glob("*.yaml"))
    if not traducoes:
        error(f"{addon}: no translations found")
    for t in traducoes:
        dados = yaml.safe_load(t.read_text(encoding="utf-8")) or {}
        chaves = translated(dados.get("configuration"))
        faltando = sorted(schema - chaves)
        sobrando = sorted(chaves - schema)
        for k in faltando:
            error(f"{addon}/{t.name}: missing translation for '{k}'")
        for k in sobrando:
            error(f"{addon}/{t.name}: '{k}' translated but absent from schema")
        if not faltando and not sobrando:
            print(f"  {addon}/{t.name}: {len(chaves)}/{len(schema)} options OK")

    # the config version needs a changelog entry
    versao = str(cfg.get("version", ""))
    ch = (base / "CHANGELOG.md")
    if ch.exists() and f"[{versao}]" not in ch.read_text(encoding="utf-8"):
        error(f"{addon}: version {versao} has no CHANGELOG.md entry")

sys.exit(1 if failed else 0)
