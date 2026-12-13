#!/usr/bin/env python3
"""opencode_models.py -- print the `opencode.jsonc` lines that run site-studio's agents on models you choose (OC-11, D9).

    python3 opencode_models.py [--model <level>=<provider/model>] [--model <agent-id>=<provider/model>] ...

On OpenCode every site-studio agent runs on the model of the session that calls it, unless the person maps it.
Each agent has a level in `opencode/registry.json`, read from its Claude model alias: fast (haiku), standard
(sonnet), deep (opus, fable). `--model deep=ollama/qwen3:32b` maps every deep agent; `--model
site-studio:visual-qa=lmstudio/qwen2.5-vl-7b` maps one agent, and an agent's own value wins over its level's,
whatever the order. The same key given twice keeps the last value. An agent with no level is mapped only by its ID.

It PRINTS an `"agents"` block to paste into `opencode.jsonc` (the project's, or the global one under
`~/.config/opencode/`) and never edits a file. OpenCode 2.5.1 applies `agents.<id>.model` over an agent this plugin
registers (TESTED 2026-12-13). With no `--model` it prints that nothing needs setting.

It refuses, exit 1 and nothing on stdout, each value that is not `provider/model` (OpenCode 2.5.1 skips the whole
`agents.<id>` entry of a model with no `/`, with only a log warning), each unknown level, and each agent ID the
registry does not hold (OpenCode would create a new, empty agent under that ID). Every refusal is printed, not only
the first. Exit 2 is a usage error. Standard library and the plugin's own `platform_check` only; the Claude Code agents' `model:` lines are untouched.
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import platform_check  # noqa: E402

PLUGIN_ROOT = os.path.dirname(HERE)
REGISTRY = os.path.join(PLUGIN_ROOT, "opencode", "registry.json")
LEVELS = ("fast", "standard", "deep")
# provider before the first `/`, a model id after it (which may hold more `/`, `:` and `.`); no whitespace anywhere.
# Stricter than 2.5.1, which accepts a space: no real provider or model ID holds one, so a space is a typo.
MODEL_RE = re.compile(r"^[^\s/]+/\S+$")
PREFIX = "opencode_models: "


class Refused(Exception):
    """One `--model` value that cannot be used; the message names it and why."""


def load_agents(path=REGISTRY):
    """`[(agent id, level or None)]` from the registry, in its order. ValueError names what is wrong with the file."""
    try:
        with open(path, encoding="utf-8") as fh:
            reg = json.load(fh)
    except (OSError, ValueError) as exc:
        raise ValueError("cannot read %s: %s; update or reinstall site-studio" % (path, exc))
    agents = reg.get("agents") if isinstance(reg, dict) else None
    if not isinstance(agents, list):
        raise ValueError("%s has no agents list; update or reinstall site-studio" % path)
    out = []
    for a in agents:
        level = a.get("level")
        if not isinstance(a.get("id"), str) or (level is not None and level not in LEVELS):
            raise ValueError("%s: agent %r has an ID or level this script does not read; update or reinstall site-studio"
                             % (path, a.get("id")))
        out.append((a["id"], level))
    return out


def parse_pair(text, agent_ids):
    """`<key>=<provider/model>` -> `(kind, key, model)`, kind "level" or "agent"; Refused otherwise."""
    key, sep, model = text.partition("=")
    key, model = key.strip(), model.strip()
    if not sep or not key:
        raise Refused("--model %s: expected <level>=<provider/model> or <agent-id>=<provider/model>" % text)
    if not MODEL_RE.match(model):
        raise Refused("--model %s: %r is not provider/model (for example ollama/qwen3:8b); OpenCode skips an agent's "
                      "whole entry over a model like that" % (text, model))
    if ":" in key:
        if key not in agent_ids:
            raise Refused("--model %s: unknown agent ID %r (agents: %s)" % (text, key, ", ".join(sorted(agent_ids))))
        return "agent", key, model
    if key not in LEVELS:
        raise Refused("--model %s: unknown level %r (levels: %s; or an agent ID such as %s)"
                      % (text, key, ", ".join(LEVELS), sorted(agent_ids)[0] if agent_ids else "site-studio:<agent>"))
    return "level", key, model


def resolve(agents, pairs):
    """`{agent id: model}` for every agent a level or an ID maps; an agent's own value wins over its level's."""
    by_level, by_agent = {}, {}
    for kind, key, model in pairs:
        (by_agent if kind == "agent" else by_level)[key] = model
    out = {}
    for ident, level in agents:
        model = by_agent.get(ident) or (by_level.get(level) if level else None)
        if model:
            out[ident] = model
    return out


def snippet(agents, mapped, levels_given):
    """The lines to print for a non-empty mapping: comments, then the `"agents"` member to paste."""
    lines = ['// site-studio agent models for OpenCode (printed by opencode_models.py). Paste into opencode.jsonc,',
             '// the project\'s or the global one; if the file already has an "agents" block, add these entries to it.',
             '// An agent not listed here runs on the model of the session that calls it.']
    for level in levels_given:
        if not any(lv == level for _, lv in agents):
            lines.append("// no site-studio agent is at level %s, so --model %s=... maps nothing" % (level, level))
    lines.append('"agents": {')
    rows = ['  %s: {"model": %s}' % (json.dumps(i), json.dumps(mapped[i])) for i, _ in agents if i in mapped]
    lines.extend(r + ("," if n < len(rows) - 1 else "") for n, r in enumerate(rows))
    lines.append("}")
    return lines


def nothing_to_set(agents):
    lines = [PREFIX + "no --model given, so nothing needs setting: every site-studio agent runs on the model of the "
             "OpenCode session that calls it. To choose one, map a level or an agent ID:"]
    for ident, level in agents:
        lines.append("  %-32s level %s" % (ident, level or "none (map it by its ID)"))
    return lines


def run(argv, registry=REGISTRY):
    """-> (exit code, stdout lines, stderr lines). Nothing is written anywhere."""
    parser = argparse.ArgumentParser(prog="opencode_models.py", allow_abbrev=False, description="Print opencode.jsonc lines that run "
                                     "site-studio's agents on models you choose. Edits no file.")
    parser.add_argument("--model", action="append", default=[], metavar="KEY=PROVIDER/MODEL",
                        help="a level (fast, standard, deep) or an agent ID, = a provider/model; repeatable")
    args = parser.parse_args(argv)
    try:
        agents = load_agents(registry)
    except ValueError as exc:
        return 1, [], [PREFIX + "REFUSED: %s" % exc]
    if not args.model:
        return 0, nothing_to_set(agents), []
    ids = {i for i, _ in agents}
    pairs, refused = [], []
    for text in args.model:
        try:
            pairs.append(parse_pair(text, ids))
        except Refused as exc:
            refused.append(PREFIX + "REFUSED " + str(exc))
    if refused:
        return 1, [], refused + [PREFIX + "%d value(s) refused; nothing printed" % len(refused)]
    mapped = resolve(agents, pairs)
    levels_given = [k for kind, k, _ in pairs if kind == "level"]
    return 0, snippet(agents, mapped, sorted(set(levels_given), key=LEVELS.index)), []


def main(argv=None):
    rc = platform_check.windows_refusal_rc("opencode_models.py")
    if rc is not None:
        return rc
    code, out, err = run(sys.argv[1:] if argv is None else argv)
    for line in out:
        print(line)
    for line in err:
        print(line, file=sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main())
