"""The project folder's own settings, and the course's rule about AI, which every job asks first.

Everything the plugin keeps is in `.architecture-studio/` in the project folder. The settings file is written only from a request file the
skill makes, and an unknown key or a value out of range is refused, never dropped.
"""
import os
import re

from records import store
from records.words import Stop

FOLDER = ".architecture-studio"
COURSE = ("allowed", "limited", "forbidden")
UNITS = ("in", "mm")
KEYS = ("schema", "course", "course_words", "units", "sheet", "bed", "indesign", "revit_graph")
SIZE = re.compile(r"^(\d+(?:\.\d+)?)\s*[xX]\s*(\d+(?:\.\d+)?)\s*(in|mm)$")
MM = {"in": 25.4, "mm": 1.0}


def path(root, *parts):
    return os.path.join(root, FOLDER, *parts)


def size_mm(text):
    """(width, height) in millimetres from `24x36in` or `600 x 900 mm`."""
    m = SIZE.match(text.strip()) if isinstance(text, str) else None
    if not m or not float(m.group(1)) or not float(m.group(2)):
        raise Stop("request", "a size is written like 24x36in or 600x900mm, not %r. Change it and run this again." % (text,))
    return float(m.group(1)) * MM[m.group(3)], float(m.group(2)) * MM[m.group(3)]


def check(settings):
    """`settings`, or a Stop that names the first value that is wrong."""
    for key in sorted(settings):
        if key not in KEYS:
            raise Stop("settings", "the settings hold %r, which this version does not know. Take it out." % key)
    if settings.get("course") not in (None,) + COURSE:
        raise Stop("settings", "`course` must be allowed, limited or forbidden. Correct it.")
    if settings.get("course") == "limited" and not str(settings.get("course_words") or "").strip():
        raise Stop("settings", "`limited` needs `course_words`: what the course allows, in the person's own words. Add it.")
    if settings.get("units") not in (None,) + UNITS:
        raise Stop("settings", "`units` must be in or mm. Correct it.")
    for key in ("sheet", "bed"):
        if settings.get(key) is not None:
            size_mm(settings[key])
    year = settings.get("indesign")
    if year is not None and not (isinstance(year, int) and not isinstance(year, bool) and 2020 <= year <= 2099):
        raise Stop("settings", "`indesign` must be the version's year, like 2026. Correct it.")
    return settings


def load(root):
    return check(store.read(path(root, "settings.json"), {}))


def save(root, changes):
    """Merge `changes` into the settings; a null takes a key out."""
    got = load(root)
    got.update(changes)
    got = check({k: v for k, v in got.items() if v is not None})
    got["schema"] = 1
    store.write(path(root, "settings.json"), got)
    return got


def permitted(root):
    """The settings, or a Stop: the course's rule comes before every job (design S7). No answer yet is a question, never a yes."""
    got = load(root)
    if got.get("course") is None:
        raise Stop("course", "ask first: does this course allow AI help with production work (allowed, limited or forbidden)? Save the answer "
                             "with /architecture-studio:setup, then run this again.")
    if got["course"] == "forbidden":
        raise Stop("course", "the course does not allow this, so nothing was run. If the rule changed, save the new answer with "
                             "/architecture-studio:setup.")
    return got
