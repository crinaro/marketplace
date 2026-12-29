"""A problem report: the person's words, the few facts the plugin adds, and what must not be in it (design 4.5).

The facts come from closed lists only: the job, the step, a stop code and versions. A program's own error text is never added, because it can
hold paths and names. The words are refused, never cleaned: the person says it another way.
"""
import hashlib
import re
import unicodedata

from records.words import CODES, Stop

KEYS = ("title", "what", "expected", "job", "code")
JOBS = ("setup", "boards", "rhino", "revit", "report")
TITLE_MOST, TEXT_MOST = 120, 6000
OWN = re.compile(r"architecture-studio(?::[a-z]+)?|\b(?:setup|boards|rhino|revit|report)\.py\b", re.I)
SHAPES = (
    (re.compile(r"(?<![A-Za-z0-9])[A-Za-z]:[\\/]"), "a folder path"),
    (re.compile(r"\\\\[\w.$?]"), "a network path"),
    (re.compile(r"(?i)[\\/](?:users|home|volumes|onedrive[^\\/\s]*)[\\/]"), "a folder path"),
    (re.compile(r"(?<![\w~])~[\\/]|%userprofile%|\$env:|\$home", re.I), "a folder path"),
    (re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]+"), "an email address"),
    (re.compile(r"(?i)\b(?:https?|ftp)://|\bwww\."), "a web address"),
    (re.compile(r"(?<!\d)(?:\+?\d[\s().-]*){9,}(?!\d)"), "a long number"),
    (re.compile(r"(?<![A-Za-z0-9])(?:gh[pousr]_|github_pat_|sk-\w|xox[a-z]-|AKIA)|-----BEGIN"), "a key"),
)
WORD = re.compile(r"[^\W_]+")


def words(text):
    return [w.casefold() for w in WORD.findall(unicodedata.normalize("NFC", text))]


def draft(got):
    """The checked draft, or a Stop."""
    for key in ("title", "what"):
        if not isinstance(got.get(key), str) or not got[key].strip():
            raise Stop("request", "the report needs `%s`. Ask the person, and write it in their words." % key)
    if len(got["title"]) > TITLE_MOST or "\n" in got["title"]:
        raise Stop("request", "`title` must be one line of at most %d characters. Shorten it." % TITLE_MOST)
    if len(got["what"]) + len(got.get("expected") or "") > TEXT_MOST:
        raise Stop("request", "the report is too long. Keep what shows the problem.")
    if got.get("job") is not None and got["job"] not in JOBS:
        raise Stop("request", "`job` must be one of %s. Correct it, or leave it out." % ", ".join(JOBS))
    if got.get("code") is not None and got["code"] not in CODES:
        raise Stop("request", "`code` must be the word in brackets after STOPPED. Correct it, or leave it out.")
    return got


def held(got, names, ordinary):
    """[what must come out]: shapes in the words, and any of `names` ({name: where it is from}) that stands in them.

    A name whose every word is an ordinary one (`ordinary`: lower-case words of this plugin's own pages, such as `site plan`) names nobody
    and passes, unless it is marked as a person's."""
    said = [got["title"], got["what"], got.get("expected") or ""]
    out = []
    for text in said:
        for shape, what in SHAPES:
            m = shape.search(text)
            if m:
                out.append("%s (%r)" % (what, text[m.start():m.start() + 30].split("\n")[0]))
    clean = [" %s " % " ".join(words(OWN.sub(" ", text))) for text in said]
    for name, (where, person) in sorted(names.items()):
        parts = words(name)
        if not parts or sum(len(w) for w in parts) < 3 or (not person and all(w in ordinary or w.isdigit() for w in parts)):
            continue
        if any(" %s " % " ".join(parts) in text for text in clean):
            out.append("%s (%r)" % (where, name))
    return list(dict.fromkeys(out))


def build(got, facts):
    """(title, body) exactly as they would be filed. `facts` is [(label, value)] from the closed list."""
    body = ["## What happened", "", got["what"].strip(), ""]
    if (got.get("expected") or "").strip():
        body += ["## What I expected", "", got["expected"].strip(), ""]
    rows = [("Job", got.get("job") or "not said"), ("Stop code", got.get("code") or "none")] + list(facts)
    body += ["---", ""] + ["**%s:** %s  " % row for row in rows]
    body += ["", "_Filed by architecture-studio, after the person read this text and said yes._"]
    return "architecture-studio problem: " + got["title"].strip(), "\n".join(body) + "\n"


def digest(title, body):
    return hashlib.sha256(("%s\n%s" % (title, body)).encode("utf-8")).hexdigest()[:16]
