"""repeats: is this new role one the person already decided on, under another title or another name of the employer? (jobsearch 0.106.0, public 361, S2)

    find(opps, companies, applications, asks, channels)   {id of an undecided row: Repeat}, for every row that MAY repeat a decided one
    capture_line(...)                                      what the capture pass prints for a sighting that may repeat one
    same_role(a_title, b_title)                            the title rule
    Employers(companies).related(company_id)               {company id: certain?} for the other rows that name the same employer

A FLAG, NEVER A MERGE. A flagged role stays its own undecided row, is listed apart from the new ones with the earlier decision and its date, and is counted
neither new nor ready. Nothing here folds, passes or drops it: the person says "same role" (`record.py link-sibling <new> --into <earlier>`) or "not a
repeat" (`record.py unlink-sibling <new> --to <earlier>`, which writes the row's `distinct_from`; a `sibling` ask resolved `distinct` counts too).
COMPUTED WHEN READ, never stored, so a decision taken back or an alias added takes effect at once.

THE EARLIER ROW is one the person passed on, applied to or is pursuing (`siblings.decided`). An expired row was never decided, so a re-post of it is new.

THE SAME EMPLOYER: the same company id, or another company row with the same name or `aliases` entry: certain. A row whose name is the other's plus more words
("Example" and "Example Health Plan") is POSSIBLY the same, and the words say so; a one-word name that many firms start with (`COMMON`) is no evidence. A
company of kind `aggregator` is no employer (`siblings` asks about its copies).

THE SAME ROLE (`same_role`), over the words of each title after `abbrev`'s expansion, all of:
    seniority   the same set of level words and numbers (`LEVELS`): a Director is not a Vice President, a level II is not a level III
    engagement  the same (`ENGAGEMENT`): an interim or fractional job is not the permanent one
    region      not two different ones: a place or region in both titles that differs keeps the two apart, as before
    function    what is left. The shared words are at least half of the larger title's (`PART`) when one holds all of the other's, else at least 0.7
                (`OVERLAP`). When the smaller title has ONE such word, the larger must state it on its own ("Technology and Product", "Engineering,
                Payments"), not inside a phrase ("Product Marketing" is not "Product")
Two rows at ONE company id with the same exact title are not looked at: the automatic matchers and the nearer-listing rule decide those, unchanged. The two
thresholds are OURS, UNDETERMINED until measured; `tests/capture_identity/test_repeats.py` holds the table of pairs they were chosen on.

Pure, but for `side_rows`: it reads what it is handed. Python 3.9+, standard library only."""

import collections
import functools
import json
import os
import re
from typing import NamedTuple, Optional

import _setting_words
from capture_identity import abbrev, siblings
from capture_identity.identity import COMPANY_STOP, SUBMITTED_APP_STATUS, title_core
from pursuits.ruled_out import is_excluded

PART, OVERLAP = 0.5, 0.7
LEVELS = frozenset({"chief", "president", "vice", "executive", "senior", "head", "managing", "director", "manager", "principal", "staff", "lead",
                    "supervisor", "associate", "assistant", "junior", "intern", "trainee"})
ENGAGEMENT = frozenset({"interim", "acting", "fractional", "temporary", "contract", "freelance"})
REGIONS = frozenset({"emea", "apac", "americas", "latam", "anz", "us", "usa", "uk", "eu", "europe", "asia", "pacific", "canada", "africa", "north", "south",
                     "east", "west", "northeast", "northwest", "southeast", "southwest", "midwest", "central", "northern", "southern", "eastern", "western"})
# words that say nothing about what the job does: filler, and the suffixes a re-listing adds ("Co-Founder", "Venture Studio")
SAYS_NOTHING = frozenset({"of", "the", "and", "for", "in", "at", "to", "a", "an", "with", "officer", "management", "role", "position", "opportunity",
                          "global", "region", "regional", "co", "cofounder", "founder", "founding", "venture", "ventures", "studio", "startup", "stealth",
                          "confidential", "remote", "hybrid", "onsite"})
LEGAL = COMPANY_STOP | {"co", "plc", "gmbh"}
COMMON = frozenset({"american", "united", "national", "general", "first", "global", "international", "new", "north", "south", "east", "west", "central",
                    "pacific", "atlantic", "digital", "health", "capital", "data", "smart", "open", "one", "city", "state", "university", "bank", "blue",
                    "red", "green", "advanced", "modern", "universal"})
_PIECES = re.compile(r"[,;:|/()\[\]&]|\s[-–—]\s|\band\b", re.IGNORECASE)
_WORD = re.compile(r"[^\W_]+")
SENT = SUBMITTED_APP_STATUS | {"withdrawn"}                       # an application the person sent, whatever came of it


class Title(NamedTuple):
    levels: frozenset
    engagement: frozenset
    regions: frozenset
    function: frozenset
    pieces: tuple                                 # the function words of each part of the title


class Repeat(NamedTuple):
    """`of` the earlier row's id, `title` its title, `company` its employer's name when that is another company row (else None), `certain` False when the
    employer is only possibly the same, `decision` `passed`, `applied`, `started` (an application not sent) or `pursuing`, `on` its ISO date or None."""
    of: str
    title: str
    company: Optional[str]
    certain: bool
    decision: str
    on: Optional[str]

    def done(self):
        """What the person did with the earlier row, and when."""
        words = {"passed": "you passed on it", "applied": "you applied to it", "started": "you started an application for it"}.get(
            self.decision, "you are pursuing it")
        return "%s %s %s" % (words, "since" if self.decision == "pursuing" else "on", self.on) if self.on else "%s, no date recorded" % words

    def where(self):
        """The earlier row's employer when it is another company row: " at <name>" with the doubt said, else ""."""
        return "" if not self.company else " at %s%s" % (self.company, "" if self.certain else ", which may be the same employer")

    def words(self):
        return "possible repeat of %s%s: %s" % (self.title, self.where(), self.done())

    def why(self, oid):
        """`words` with the two answers, for a session (never the page, which shows no command)."""
        return "%s. Same role: record.py link-sibling %s --into %s. Not a repeat: record.py unlink-sibling %s --to %s" % (self.words(), oid, self.of, oid, self.of)


# ---- the title -----------------------------------------------------------------------------------------------------

@functools.lru_cache(maxsize=8192)
def read_title(title):
    """The `Title` of `title`: its words sorted into level, engagement, region and function."""
    text = str(title or "")
    core = title_core(text)
    words = abbrev._expanded(core)
    dropped = {w for w in _WORD.findall(text[len(core):].casefold())} if text.startswith(core) else set()
    numbers = {w for w in words if abbrev.LEVEL.match(w)}

    def function(ws):
        left = [w for w in ws if w not in LEVELS and w not in ENGAGEMENT and w not in REGIONS and w not in numbers]
        return frozenset(w for w in left if w not in SAYS_NOTHING)

    return Title(frozenset(w for w in words if w in LEVELS) | numbers, frozenset(w for w in words if w in ENGAGEMENT),
                 frozenset(w for w in words if w in REGIONS) | frozenset(w for w in dropped if not _setting_words.leading(w) and w != "in"),
                 function(words), tuple(p for p in (function(abbrev._expanded(x)) for x in _PIECES.split(core)) if p))


def _same(a, b):
    if a == b:
        return bool(a.levels or a.function)
    if a.levels != b.levels or a.engagement != b.engagement or (a.regions and b.regions and a.regions != b.regions):
        return False
    small, big = sorted((a, b), key=lambda t: len(t.function))
    if not small.function:
        return False
    share = len(small.function & big.function) / float(len(small.function | big.function))
    if not small.function <= big.function:
        return share >= OVERLAP
    return share >= PART and (len(small.function) > 1 or small.function in big.pieces)


def same_role(a_title, b_title):
    """True when two titles are close enough to ask whether they are one role (module docstring)."""
    return _same(read_title(a_title), read_title(b_title))


# ---- the employer --------------------------------------------------------------------------------------------------

def _name(text):
    return tuple(_WORD.findall(str(text or "").casefold()))


def _bare(words):
    return tuple(w for w in words if w not in LEGAL) or words


class Employers(object):
    """The company rows by the names they carry (`name` and `aliases`)."""

    def __init__(self, companies, channels=()):
        self.rows = siblings.with_kinds(companies, channels)
        self.exact, self.bare, self.starts = (collections.defaultdict(set) for _ in range(3))
        for cid in self.rows:
            for n in self._names(cid):
                self.exact[n].add(cid)
                self.bare[_bare(n)].add(cid)
        for key, ids in self.bare.items():
            for k in range(1, len(key)):
                self.starts[key[:k]] |= ids                      # every name that begins with these words

    def _names(self, cid):
        row = self.rows.get(cid) or {}
        al = row.get("aliases")
        return [n for n in map(_name, [row.get("name") or cid] + (list(al) if isinstance(al, list) else [])) if n]

    def is_aggregator(self, cid):
        return (self.rows.get(cid) or {}).get("kind") == siblings.AGGREGATOR

    def related(self, cid, names=()):
        """`{company id: certain}`: `cid` itself, every row that shares a whole name or alias (certain), and every row whose name is one of these names plus
        more words, or the other way round (not certain). `names` are more names the caller knows it by (a sighting's). An aggregator is related to nothing."""
        if self.is_aggregator(cid):
            return {}
        out = {cid: True} if cid else {}
        mine = self._names(cid) + [n for n in map(_name, names) if n]
        for n in mine:
            for other in self.exact.get(n, ()):
                out[other] = True
        for b in {_bare(n) for n in mine}:
            near = set(self.bare.get(b, ()))
            for k in range(1, len(b) + 1):
                if k > 1 or b[0] not in COMMON:
                    near |= self.bare.get(b[:k], set()) if k < len(b) else self.starts.get(b, set())
            for other in near:
                out.setdefault(other, False)
        return {c: sure for c, sure in out.items() if not self.is_aggregator(c)}

    def label(self, cid):
        return str((self.rows.get(cid) or {}).get("name") or cid or "?")


# ---- the earlier decision ------------------------------------------------------------------------------------------

def _day(value):
    text = str(value or "")[:10]
    return text if re.match(r"^\d{4}-\d{2}-\d{2}$", text) else None


def _decision(row, apps):
    """`(decision, date or None)` of a decided row: a sent application first, then the pass, then an application not sent, then the pursuit."""
    dec = row.get("decision") if isinstance(row.get("decision"), dict) else {}
    sent = sorted(_day(a.get("date")) or "" for a in apps if a.get("status") in SENT)
    if sent:
        return "applied", sent[-1] or None
    if is_excluded(row):
        return "passed", _day(dec.get("on"))
    if apps:
        return "started", max(_day(a.get("date")) or "" for a in apps) or None
    return "pursuing", _day(dec.get("on"))


def _apart(asks):
    """The pairs a resolved `sibling` ask calls distinct."""
    return siblings.asked_pairs([a for a in asks or () if isinstance(a, dict) and a.get("resolved_on") and a.get("resolution") == "distinct"])


class _Decided(object):
    """The decided rows by company, and the applications that say what was decided."""

    def __init__(self, opps, applications, employers):
        self.apps = collections.defaultdict(list)
        for a in applications or ():
            if isinstance(a, dict) and a.get("opp_id"):
                self.apps[a["opp_id"]].append(a)
        self.by_company = collections.defaultdict(list)
        self.employers = employers
        for o in opps:
            if o.get("company_id") and not o.get("duplicate_of") and siblings.decided(o, self.apps):
                self.by_company[o["company_id"]].append(o)

    def best(self, company_id, title, skip, names=()):
        """The `Repeat` for a title at a company, or None. `skip(row)` leaves a row out. A certain employer comes first, then the latest decision."""
        if not self.by_company:
            return None
        hits, mine = [], read_title(title)
        for cid, certain in self.employers.related(company_id, names).items():
            for row in self.by_company.get(cid, ()):
                if _same(mine, read_title(row.get("title"))) and not skip(row):
                    what, on = _decision(row, self.apps.get(row.get("id"), ()))
                    hits.append((certain, on or "", str(row.get("id")),
                                 Repeat(row.get("id"), str(row.get("title") or ""), None if cid == company_id else self.employers.label(cid), certain, what, on)))
        return max(hits, key=lambda h: h[:3])[3] if hits else None


def _exact(a_company, a_title, b):
    """One company id and one exact title: the automatic matchers' own case, never looked at here."""
    return a_company == b.get("company_id") and abbrev.exact_form(a_title) == abbrev.exact_form(b.get("title"))


def side_rows(data_dir):
    """`{"asks": rows, "channels": rows}` for `find`, from a profile's data directory. A store that cannot be read gives []: it only takes flags away (an
    answer already given, a job board that is no employer), so the worst is one question too many, and the counts of roles must not stop on it. The
    surfaces that own the two stores say they are broken."""
    out = {}
    for name in ("asks", "channels"):
        try:
            with open(os.path.join(data_dir, name + ".jsonl"), encoding="utf-8") as fh:
                out[name] = [r for r in (json.loads(line) for line in fh if line.strip()) if isinstance(r, dict)]
        except (OSError, ValueError):
            out[name] = []
    return out


def find(opps, companies, applications=(), asks=(), channels=()):
    """`{id: Repeat}` for every undecided row that may repeat a decided one."""
    rows = [o for o in opps or () if isinstance(o, dict) and o.get("id")]
    old = _Decided(rows, applications, Employers(companies, channels))
    apart, out = _apart(asks), {}
    for a in rows if old.by_company else ():
        if not a.get("company_id") or not siblings.undecided(a, old.apps):
            continue

        def skip(b, a=a):
            return (siblings.pair_key(a["id"], b["id"]) in apart or b["id"] in (a.get("distinct_from") or ()) or a["id"] in (b.get("distinct_from") or ())
                    or _exact(a["company_id"], a.get("title"), b))
        hit = old.best(a["company_id"], a.get("title"), skip)
        if hit:
            out[a["id"]] = hit
    return out


def match_words(title, company_id, opps, companies, applications):
    """What `pipeline_index.py --match` says when no exact rule matched: the earlier row this role may repeat, or that it is new."""
    hit = _Decided(opps, applications, Employers(companies)).best(company_id, title, lambda row: False) if company_id and title else None
    if hit:
        return "NOT EXCLUDED — no already-passed opportunity matches exactly, but this role is a %s (%s). Ask before calling it new." % (hit.words(), hit.of)
    return "NOT EXCLUDED — no already-passed opportunity matches; this role is new."


def capture_line(canon, title, company, company_id, opps, companies, applications):
    """The line the capture pass prints for a sighting no exact rule matched: `POSSIBLE REPEAT` when it may be a role already decided on, `POSSIBLE SIBLING`
    when its title is near another row's at the company (the 0.70.0 near miss), else None. It queues the sighting either way: a print, never a filter."""
    hit = _Decided(opps, applications, Employers(companies)).best(company_id, title, lambda row: _exact(company_id, title, row),
                                                                           names=[company])
    if hit:
        return "POSSIBLE REPEAT %s ~ %s (%s)" % (canon, hit.of, hit.words())
    near = next((o for o in opps if company_id and o.get("company_id") == company_id and not o.get("duplicate_of")
                 and abbrev.shape(title, o.get("title"))), None)
    return "POSSIBLE SIBLING %s ~ %s" % (canon, near.get("id")) if near else None
