"""generated.py -- the three places where a rule for hand-made files refuses what every ordinary generator writes and nobody can take out
(design-site-studio-handmade-sites section 8.3, dev 1274; measured on the two halves of stage C together, 2026-12-29). They hold on a site with
`prebuilt` alone, and the first two are PRINTED by every build, dry run and confirm (`rows`, through `building.declared`), so none is a quiet pass.

  loaded_by_name(rel)       -> True for a file of code or data. A script asks for one by a name it puts together while it runs (`'./' + id + '.js'`), so
                               that no text names it proves nothing. A page, a picture, a document or a font that nothing names stays a finding.
  development_address(text) -> the first development address of a generator's script, or None. A quoted `http://localhost` with no port and no path
                               is passed over: libraries read a relative address against it and never load it. `localhost:3000` or
                               `http://localhost/api` is refused as on a hand-made site.
  without_licence(css)      -> `css` without Tailwind's own first line, which it writes into every stylesheet and no setting removes. By its exact shape:
                               any other comment stays a finding.
  rows(cfg, texts, files)   -> [line] for what the first two let through; [] for a site with no `prebuilt`. `texts` is {output path: str} of every
                               output `refs.referenced` reads."""

import re

from configschema.prebuiltcheck import is_prebuilt
from sitechecks import refs

CODE_EXTS = (".js", ".mjs", ".cjs", ".css", ".json", ".txt", ".rsc", ".wasm", ".xml", ".webmanifest")
SCRIPT_EXTS = (".js", ".mjs")
DEVELOPMENT = re.compile(r"(?i)\b(?:https?://)?(localhost|127\.0\.0\.1|0\.0\.0\.0)(?::\d+)?|file://")
_STAND_IN = re.compile(r"([\"'`])https?://localhost/?\1")
_TAILWIND = re.compile(r"/\*\s*! tailwindcss v\d+(?:\.\d+)* \| MIT License \| https://tailwindcss\.com\s*\*/")


def loaded_by_name(rel):
    """See the module docstring."""
    return rel.lower().endswith(CODE_EXTS)


def development_address(text):
    """See the module docstring."""
    m = DEVELOPMENT.search(_STAND_IN.sub("", text))
    return m.group(0) if m else None


def without_licence(css):
    """See the module docstring."""
    return _TAILWIND.sub("", css, count=1)


def rows(cfg, texts, files):
    """See the module docstring."""
    if not is_prebuilt(cfg):
        return []
    used = refs.referenced(texts, files, cfg)
    unnamed = sorted(f for f in files if loaded_by_name(f) and f not in used and not refs.exempt(f, files, cfg))
    stand_ins = sorted(f for f in texts if f.lower().endswith(SCRIPT_EXTS) and _STAND_IN.search(texts[f]))
    out = []
    if unnamed:
        out.append("%d file(s) of code or data that no page, stylesheet or script names: %s. Is each one your generator's, and meant to be public?"
                   % (len(unnamed), _some(unnamed)))
    if stand_ins:
        out.append("%d script(s) hold the bare address http://localhost, which libraries use as a stand-in: %s" % (len(stand_ins), _some(stand_ins)))
    return out


def _some(paths, cap=10):
    return ", ".join(paths[:cap]) + (" and %d more" % (len(paths) - cap) if len(paths) > cap else "")
