"""reportcause.problemtext -- a problem report in the person's own words: the draft, the text that would be filed, and the four refusals
(design-site-studio-opencode-versions section 4: R2 to R4).

Used by `adoption/problem_filing.py`, which `problem.py` (prints) and `adopt.py report --problem` (files) both call, so what is filed is
built and checked by the code that printed it. It imports no `report_issue` (which imports this package): the shapes check comes in as `scan`.
(Not `problem.py`: a package module never shares a name with a top-level script.)

THE DRAFT. UTF-8: `title: ...` on the first line, then `## What happened`, and, each optional, `## What I expected` and `## Command`.

THE FOUR REFUSALS (`findings`; each is enough alone and can be switched off, so a test proves the others do not hide it):
    shapes  over the whole text: `report_issue.scan`, every absolute, home or drive path, and the token prefixes in `SHAPES`
    names   over the person's words: identity names (any case), capitalised words of the site, titles and file names
    quotes  five words in a row that also stand in the site's text
    unread  a source that is there and could not be read

THE PLUGIN'S OWN NAMES (`site-studio`, `site.json`, its script names) are taken out of the words before the names check, so a repository
called `<name>-site` does not make `/site-studio:publish` unsayable. An ORDINARY WORD (one the plugin's README or skills write in lower case, such
as `site` or `portfolio`) that a repository's name or the domain is made of passes too: it names nobody, and refusing it would refuse most reports
from `<name>-site`. The whole name and its other words are still refused, and a person's, an owner's or an account's name has no exemption.

THE READERS (`read_sources`, `app_name`, `system_name`) take the git call, the environment and the user name, so a test feeds them.
"""
import getpass
import html
import json
import os
import platform
import re
import subprocess
import unicodedata
from collections import namedtuple

PLUGIN = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TITLE_PREFIX = "site-studio problem: "
TITLE_MAX, DRAFT_MAX, GIT_TIMEOUT = 120, 20000, 20
SECTIONS = ("What happened", "What I expected", "Command")
FOOTER = "_Filed by `site-studio` from an installed plugin, after the person read this text and said yes._"
QUOTE_WORDS = 5
SHAPE = "write the draft as `title: ...` on the first line, then `## What happened`, and if they help `## What I expected` and `## Command`"

Draft = namedtuple("Draft", "title happened expected command")
Sources = namedtuple("Sources", "names page_words titles texts compared absent unread schema")

_KNOWN = r"(?:users|home|volumes|private|tmp|var|mnt|media|root|etc|opt|srv)"
SHAPES = (
    (r"(?<![\w.~<*/])(?<!PLUGIN_ROOT\})/+(?!site-studio:[a-z-]+(?![\w/\\.]))[\w.@$]", "an absolute path"),
    (r"(?i)(?<![\w.])[/\\]+" + _KNOWN + r"(?=[/\\])", "an absolute path"),
    (r"(?i)[/\\]users[/\\]", "a path with a user's folder"),
    (r"(?<![\w~])~(?:[A-Za-z_][\w.-]*)?[/\\]", "a home folder path"),
    (r"(?i)(?:\$\{?home\}?|\$env:userprofile|%userprofile%)[/\\]", "a home folder path"),
    (r"(?<![A-Za-z0-9])[A-Za-z]:[/\\]", "a drive path"),
    (r"(?<![\w\\])\\\\[\w.$?]", "a network path"),
    (r"(?<![A-Za-z0-9])gh[pousr]_", "a GitHub token"),
    (r"(?<![A-Za-z0-9])github_pat_", "a GitHub token"),
    (r"(?<![A-Za-z0-9])sk-\w", "an API key"),
    (r"(?<![A-Za-z0-9])xox[a-z]", "a Slack token"),
    (r"(?<![A-Za-z0-9])AKIA", "an AWS key"),
    (r"-----BEGIN", "a private key"),
)

_WORD = re.compile(r"[^\W_]+")
_LETTERS = re.compile(r"[^\W\d_]{2,}")
_STOP = re.compile(r"[.!?:][\"'\u201d\u2019)\]*_`]*\s|\n[ \t]*\n|\n[ \t]*(?:[#>|*+-]|\d+[.)])")
_GITHUB_IO = re.compile(r"\.github\.io\Z", re.I)
_INLINE_TAG = re.compile(r"</?(?:a|abbr|b|code|em|i|small|span|strong)\b[^>]*>", re.I)
_THINGS = ("the repository's name", "the public repository's name", "the site's domain")     # named after what they are, often by ordinary words
_MASK = " pluginword "          # stands where a name of the plugin's own was: a word no site holds, so nothing joins across it


class DraftError(ValueError):
    """The draft is not one this plugin can read; the message says what to change."""


def _clean(text):
    """NFC, one newline form, and no control or invisible format character: what is checked is what a reader sees."""
    text = unicodedata.normalize("NFC", text.replace("\r\n", "\n").replace("\r", "\n"))
    return "".join(c for c in text if c in "\n\t" or unicodedata.category(c) not in ("Cc", "Cf"))


# ------------------------------------------------------------------------------------------------- the draft and the text
def parse_draft(text):
    """The Draft in `text`, or DraftError. Strict: an unknown or repeated heading is refused, never dropped."""
    text = _clean(text)
    if len(text) > DRAFT_MAX:
        raise DraftError("the draft is longer than %d characters; use only what shows the problem" % DRAFT_MAX)
    first, _nl, rest = text.lstrip("\n").partition("\n")
    m = re.match(r"title:[ \t]*(.*\S)[ \t]*\Z", first, re.I)
    if not m:
        raise DraftError("the draft's first line is not `title: ...`; " + SHAPE)
    if len(m.group(1)) > TITLE_MAX:
        raise DraftError("the title is longer than %d characters; use one short line" % TITLE_MAX)
    parts = re.split(r"(?m)^##[ \t]+(.+?)[ \t]*$", rest)
    if parts[0].strip():
        raise DraftError("the draft holds text before its first heading; " + SHAPE)
    got = {}
    for head, body in zip(parts[1::2], parts[2::2]):
        name = next((s for s in SECTIONS if s.lower() == head.lower()), None)
        if name is None or name in got:
            raise DraftError("the draft's heading %r is %s; use each of `## What happened`, `## What I expected` and `## Command` once at most"
                             % (head[:60], "there twice" if name else "not one a report has"))
        got[name] = body.strip()
    if not got.get(SECTIONS[0]):
        raise DraftError("the draft does not say what happened; write it under `## What happened`")
    return Draft(m.group(1), *(got.get(s, "") for s in SECTIONS))


def read_draft(path):
    try:
        with open(path, "rb") as fh:
            data = fh.read(DRAFT_MAX * 4 + 4)
        return parse_draft(data.decode("utf-8-sig"))
    except OSError as e:
        raise DraftError("the draft could not be read (%s); check the --draft path" % (e.strerror or type(e).__name__))
    except UnicodeDecodeError:
        raise DraftError("the draft is not short UTF-8 text; write it again as UTF-8")


def build(draft, version, schema, python, system, app):
    """(title, body): the person's sections, then the fields this script fills."""
    lines = []
    for name, text in zip(SECTIONS, draft[1:]):
        if text:
            fenced = name == "Command" and "```" not in text
            lines += ["## " + name, ""] + (["```text", text, "```"] if fenced else [text]) + [""]
    lines += ["---", "", "**Plugin version:** `%s`" % version, "**site.json schema:** %s" % schema, "**Python version:** `%s`" % python,
              "**Operating system:** %s" % system, "**App:** %s" % app, "", FOOTER]
    return TITLE_PREFIX + draft.title, "\n".join(lines) + "\n"


def app_name(env):
    """The app that started this process, by the variable each sets in its shells (the same reading as `guarding.permit`)."""
    if env.get("CLAUDECODE"):
        return "Claude Code"
    return "OpenCode" if env.get("OPENCODE") == "1" else "unknown"


def system_name(system=None):
    system = platform.system() if system is None else system
    return {"Darwin": "macOS", "Windows": "Windows", "Linux": "Linux"}.get(system, "other")


# ------------------------------------------------------------------------------------------------- words
def words(text):
    return [w.casefold() for w in _WORD.findall(unicodedata.normalize("NFC", text))]


def inner_capitals(text):
    """The words of `text` that stand capitalised inside a sentence, as written."""
    out, end = set(), 0
    for m in _LETTERS.finditer(text):
        if m.group(0)[0].isupper():
            between = re.split(r"\w", text[end:m.start()])
            if (end or len(between) > 1) and not _STOP.search(between[-1]):
                out.add(m.group(0))
        end = m.end()
    return out


def _name_words(name):
    """The words of a title or file name without layout tokens and the numbers at its ends (`01-harbour-light-800w`), when two or more are left."""
    got = words(re.sub(r"\{\{[^}]*\}\}", " ", name))
    while got and re.search(r"\d", got[0]):
        got.pop(0)
    while got and re.search(r"\d", got[-1]):
        got.pop()
    return tuple(got) if len(got) > 1 else None


def _identity(value, is_host=False):
    """[(pattern, word)] for one identity name: the whole, whatever joins its words, and each word of four or more letters."""
    whole = words(value)
    if not whole:
        return []
    edge = r"(?<![^\W_])%s(?![^\W_])"
    out = [(edge % r"[\W_]*".join(map(re.escape, whole)), value)]
    parts = words(value.rpartition(".")[0]) if is_host else whole          # the last part of a host name is nobody's name
    if len(whole) > 1:
        out += [(edge % re.escape(w), w) for w in parts if sum(c.isalpha() for c in w) >= 4]
    return out


# ------------------------------------------------------------------------------------------------- the readers
def run_git(folder, *args):
    """(returncode, stdout text); 127 when there is no git."""
    try:
        p = subprocess.run(["git", "-C", folder] + list(args), stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=GIT_TIMEOUT)
    except FileNotFoundError:
        return 127, ""
    except (OSError, subprocess.SubprocessError):
        return 1000, ""
    return p.returncode, p.stdout.decode("utf-8", "surrogateescape")


def _climb(folder, *rel):
    """The nearest folder at or above `folder` that holds `rel`, or None."""
    d = os.path.abspath(folder)
    while not os.path.lexists(os.path.join(d, *rel)):
        parent = os.path.dirname(d)
        if parent == d:
            return None
        d = parent
    return d


def _slug(url):
    """(owner, name) of a repository address or an `owner/name`; `.github.io` is GitHub's word, not the person's."""
    m = re.search(r"([^/:\\]+)[/\\]([^/\\]+?)(?:\.git)?[/\\]?\Z", url.strip())
    return (m.group(1), _GITHUB_IO.sub("", m.group(2))) if m else None


def _email_names(email):
    """[(source, value)] of the parts of an email address that may name the person: GitHub's own no-reply host does not."""
    local, _at, host = email.partition("@")
    out = [("the git email", re.sub(r"\A\d+\+", "", local))]
    if host and not host.lower().endswith("github.com"):
        out.append(("the git email's domain", host))
    return out


def _read_text(path):
    """The text of one file, None when it is not there; raises OSError or ValueError when it is there and cannot be read."""
    if not os.path.isfile(path):
        return None
    with open(path, "rb") as fh:
        data = fh.read()
    if b"\0" in data:
        raise ValueError("not text; save it as UTF-8")
    try:
        return unicodedata.normalize("NFC", data.decode("utf-8-sig"))
    except UnicodeDecodeError:
        return unicodedata.normalize("NFC", data.decode("latin-1"))


def _page_titles(rel, text):
    """The titles one page gives itself: front matter `title:`, a first-level heading, `<title>` and `<h1>`."""
    if rel.lower().endswith(".md"):
        front = re.match(r"---\n(.*?)\n---", text, re.S)
        got = re.findall(r"(?m)^title:[ \t]*(.+)$", front.group(1)) if front else []
        return got + re.findall(r"(?m)^#[ \t]+(.+)$", text)
    return [html.unescape(re.sub(r"<[^>]*>", " ", t)) for t in re.findall(r"(?is)<(?:title|h1)\b[^>]*>(.*?)</(?:title|h1)", text)]


def _plain(rel, text):
    """The text a reader sees of an .html file (inline tags join, others part); Markdown as it is."""
    if rel.lower().endswith(".md"):
        return text
    text = re.sub(r"(?is)<(script|style)\b.*?</\1\s*>|<!--.*?-->", "\n\n", text)
    return html.unescape(re.sub(r"<[^>]*>", "\n\n", _INLINE_TAG.sub("", text)))


def _strings(value, key=""):
    """[(key, string)] of every string in parsed JSON."""
    if isinstance(value, str):
        return [(key, value)]
    if isinstance(value, dict):
        return [x for k, v in value.items() for x in _strings(v, str(k))]
    return [x for v in value for x in _strings(v, key)] if isinstance(value, list) else []


def _file_list(root, is_git, git):
    """Every file git knows or would add (else what is under content/ and site/), or None when git cannot say."""
    if is_git:
        rc, out = git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
        return sorted(set(p for p in out.split("\0") if p)) if rc == 0 else None
    out = []
    for top in ("content", "site"):
        for d, _dirs, files in os.walk(os.path.join(root, top)):
            out += [os.path.relpath(os.path.join(d, f), root).replace(os.sep, "/") for f in files]
    return sorted(out)


def _names_in(paths):
    """{words: where} of every file and folder name of two or more words. The plugin's own records are not the person's names."""
    out = {}
    for rel in paths:
        if rel.startswith(".site-studio/"):
            continue
        segs = re.sub(r"(?i)\.pdf\.json\Z", ".pdf", rel).split("/")          # `resume.pdf.json`, the proof the plugin writes beside a PDF
        for seg in segs[:-1] + [os.path.splitext(segs[-1])[0]]:
            got = _name_words(seg)
            if got:
                out.setdefault(got, "a file or folder name (%s)" % rel)
    return out


def _starter_names():
    """The titles and file names site-studio's own starter gives every site: they are not the person's."""
    top = os.path.join(PLUGIN, "templates", "starter")
    paths = [os.path.relpath(os.path.join(d, f), top).replace(os.sep, "/") for d, _dirs, files in os.walk(top) for f in files]
    out = set(_names_in(paths))
    for rel in paths:
        if rel.endswith((".md", ".html")):
            out.update(filter(None, map(_name_words, _page_titles(rel, _read_text(os.path.join(top, *rel.split("/"))) or ""))))
    return out


def _read_identity(folder, is_git, git, user, into):
    """The names git and this computer hold, added to the Sources `into`."""
    for args, label in ((("config", "--get-regexp", r"^remote\..*url$"), "the repository's owner and name"),
                        (("config", "--get", "user.name"), "the git user name"), (("config", "--get", "user.email"), "the git email")):
        rc, out = git(folder, *args)
        rows = [r.strip() for r in out.split("\n") if r.strip()] if rc == 0 else []
        if rc not in (0, 1) and (rc != 127 or is_git):
            into.unread.append(label)
        else:
            (into.compared if rows else into.absent).append(label)
        for row in rows:
            if "email" in label:
                into.names.extend(_email_names(row))
            elif "owner" in label:
                into.names.extend(zip(("the repository's owner", _THINGS[0]), _slug(row.partition(" ")[2]) or ()))
            else:
                into.names.append((label, row))
    label = "this computer's user name"
    try:
        who = getpass.getuser() if user is None else user
    except (KeyError, ImportError, OSError):
        who = ""
    (into.compared if who else into.absent).append(label)
    if who:
        into.names.append((label, who))


def _read_config(root, into):
    """site/site.json: its names, titles and text added to `into`; returns the schema as the report prints it."""
    try:
        text = _read_text(os.path.join(root, "site", "site.json"))
        data = {} if text is None else json.loads(text)
        if not isinstance(data, dict):
            raise ValueError("not an object; write it as {...}")
    except (OSError, ValueError):
        into.unread.append("site/site.json (it is not readable JSON: fix it first)")
        return "unknown"
    (into.absent if text is None else into.compared).append("site.json (domain, public repository, titles and text)")
    if text is None:
        return "none"
    if isinstance(data.get("domain"), str):
        into.names.append((_THINGS[2], _GITHUB_IO.sub("", data["domain"])))
    if isinstance(data.get("publicRepo"), str):
        into.names.extend(zip(("the public repository's owner", _THINGS[1]), _slug(data["publicRepo"]) or ()))
    for key, value in _strings(data):
        value = unicodedata.normalize("NFC", value)
        into.texts.append(words(value))
        into.page_words.update(inner_capitals(value))
        if key.lower().endswith(("title", "name", "label")) and _name_words(value):
            into.titles.setdefault(_name_words(value), "a title in site.json")
    n = data.get("schema")
    return "`%d`" % n if isinstance(n, int) and not isinstance(n, bool) else "unknown"


def _read_pages(root, paths, into):
    """The text and titles of every .md and .html file of `paths`; returns how many were read."""
    pages = 0
    for rel in [p for p in paths if p.lower().endswith((".md", ".html", ".htm"))]:
        try:
            text = _read_text(os.path.join(root, *rel.split("/")))
        except (OSError, ValueError):
            into.unread.append(rel)
            continue
        if text is None:                 # git still lists a file deleted from the folder
            continue
        pages += 1
        for t in _page_titles(rel, text):
            if _name_words(t):
                into.titles.setdefault(_name_words(t), "a page title (%s)" % rel)
        plain = _plain(rel, text)
        into.texts.append(words(plain))
        into.page_words.update(inner_capitals(plain))
    return pages


def read_sources(folder, git=run_git, user=None):
    """Everything a report is compared with, read from `folder`'s checkout, git's settings and this computer."""
    into = Sources([], set(), {}, [], [], [], [], "")
    rc, out = git(folder, "rev-parse", "--show-toplevel")
    root = out.strip() if rc == 0 else ""
    is_git = bool(root)
    if not is_git and _climb(folder, ".git"):
        is_git = True
        into.unread.append("the git checkout this folder is in")
    root = root or _climb(folder, "site", "site.json") or os.path.abspath(folder)
    _read_identity(folder, is_git, git, user, into)
    schema = _read_config(root, into)
    paths = _file_list(root, is_git, git)
    if paths is None:
        into.unread.append("the list of the repository's files")
        paths = []
    pages = _read_pages(root, paths, into)
    for got, where in _names_in(paths).items():
        into.titles.setdefault(got, where)
    for got in _starter_names():
        into.titles.pop(got, None)
    (into.compared if paths else into.absent).append("the names of %d files" % len(paths) if paths else "files")
    (into.compared if pages else into.absent).append("the text of %d pages" % pages if pages else "page text")
    return into._replace(schema=schema)


def plugin_words():
    """The words site-studio's own README and skills use, as written: a report may always say them."""
    skills = os.path.join(PLUGIN, "skills")
    paths = [os.path.join(PLUGIN, "README.md")]
    paths += [os.path.join(skills, d, "SKILL.md") for d in (sorted(os.listdir(skills)) if os.path.isdir(skills) else ())]
    return set(w for p in paths for w in _LETTERS.findall(_read_text(p) or ""))


def _without_plugin_names(text):
    scripts = sorted(f for f in os.listdir(os.path.join(PLUGIN, "scripts")) if f.endswith(".py"))
    text = re.sub(r"(?i)(?<![\w-])/?site-studio(?::[a-z-]+)?(?![\w-])", _MASK, text)
    return re.sub(r"(?<![\w-])(?:%s)(?![\w-])" % "|".join(map(re.escape, scripts + ["site.json"])), _MASK, text)


# ------------------------------------------------------------------------------------------------- the four refusals
def _shape_findings(title, body, scan):
    out = [("shapes", why, found) for _field, why, found in scan(title, "title") + scan(body, "body")]
    for pattern, why in SHAPES:
        for text in (title, body):
            m = re.search(pattern, text)
            if m:
                out.append(("shapes", why, text[m.start():].split()[0][:60] if why.endswith("path") else m.group(0)))
    return out


def _name_findings(said, sources, allowed):
    out = []
    masked = [_without_plugin_names(t) for t in said]
    ordinary = set(w for w in allowed if w.islower())
    for source, value in sources.names:
        for pattern, word in _identity(value, "domain" in source and "." in value):
            if source in _THINGS and word.casefold() in ordinary:
                continue
            if any(re.search(pattern, unicodedata.normalize("NFC", t.casefold())) for t in masked):
                out.append(("names", source, word))
    lengths = sorted(set(map(len, sources.titles)))
    for text in masked:
        out += [("names", "a capitalised word of the site's pages", w) for w in sorted((inner_capitals(text) & sources.page_words) - allowed)]
        got = words(text)
        for n in lengths:
            for run in zip(*(got[k:] for k in range(n))):
                if run in sources.titles:
                    out.append(("names", sources.titles[run], " ".join(run)))
    return out


def _runs(got):
    return zip(*(got[k:] for k in range(QUOTE_WORDS)))


def _quote_findings(said, texts):
    said_runs = dict.fromkeys(run for text in said for run in _runs(words(text)))
    hits = set(run for page in texts for run in _runs(page) if run in said_runs) if said_runs else ()
    return [("quotes", "five words in a row from the site's text", " ".join(run)) for run in said_runs if run in hits]


def findings(draft, title, body, sources, scan, shapes=True, names=True, quotes=True, unread=True, allowed=None):
    """[(layer, why, found)] of the four refusals; empty is clean. `scan` is `report_issue.scan`."""
    said = [t for t in draft if t]
    out = _shape_findings(title, body, scan) if shapes else []
    if names:
        out += _name_findings(said, sources, plugin_words() if allowed is None else allowed)
    if quotes:
        out += _quote_findings(said, sources.texts)
    if unread:
        out += [("unread", "NOT CHECKED: it is there and could not be read", u) for u in sources.unread]
    return list(dict.fromkeys(out))
