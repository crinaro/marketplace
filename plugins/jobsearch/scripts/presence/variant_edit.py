"""variant_edit: the ONE answer to "can this edit be applied to this variant text, and what does the text become"
(public #358, #359). `record.py presence-propose` (its dry run too) and `presence-apply` both ask here, so what apply
would refuse is refused when it is proposed, and the report asks the same question of a proposal already stored.

**An edit is stored as one shape: `before`, a slice of the file found exactly once, replaced by `value`.** An addition
(a claim on no variant) has no text to replace, so its hand-back names a place instead: `after`, a line of the file
that occurs exactly once, or `section`, a heading whose end it goes to. `insertion` turns that place into the stored
shape, the new lines written after the named line's whole block (its wrapped and nested lines) and `before` widened
upwards until it occurs once. No new stored key, so no migration, and a row an older engine reads applies the same.

`stale` names the open variant proposals no apply can take any more (no `before`, or a `before` the file no longer
holds exactly once): their gap reads `open` again and is redrafted.

Pure: every function takes what the caller read; `trial_profile` alone writes, into a temporary directory."""

import contextlib
import json
import os
import shutil
import tempfile

import _tree
from presence import changes
from presence.union_text import BULLET_RE, CLAIM_TAG_RE, HEADING_RE
from presence.variant_blocks import BULLET_INDENT_RE

NO_BEFORE = "has no `before` text to replace (a variant edit replaces exact text)"


class Unappliable(ValueError):
    """Why an edit cannot be applied, as the middle of a sentence."""


def occurrences(text, needle):
    """Every start of `needle` in `text`, overlapping ones included (so "aa" is found twice in "aaa")."""
    out, i = [], text.find(needle)
    while i != -1:
        out.append(i)
        i = text.find(needle, i + 1)
    return out


def _newline(text):
    return "\r\n" if "\r\n" in text else "\n"


def replaced(text, before, value, name):
    """`text` with `before`, found exactly once, replaced by `value` (its line ends made the file's own)."""
    if not (isinstance(before, str) and before) or not isinstance(value, str):
        raise Unappliable(NO_BEFORE)
    found = occurrences(text, before)
    if len(found) != 1:
        raise Unappliable("`before` text is found %d times in %s, not exactly once" % (len(found), name))
    if _newline(text) == "\r\n":
        value = value.replace("\r\n", "\n").replace("\n", "\r\n")
    return text[:found[0]] + value + text[found[0] + len(before):]


def _is_content(line):
    return bool(line.strip()) and not line.lstrip().startswith("<!--")


def _block_end(bodies, i):
    """The last line of the block that starts at line `i`: a bullet's or paragraph's wrapped and nested lines; under a
    heading, the blank lines before its first bullet, so an added bullet joins the list."""
    j = i
    if HEADING_RE.match(bodies[i]):
        k = i + 1
        while k < len(bodies) and not bodies[k].strip():
            k += 1
        return k - 1 if k < len(bodies) and BULLET_RE.match(bodies[k]) else i
    anchor = BULLET_INDENT_RE.match(bodies[i])
    while j + 1 < len(bodies) and _is_content(bodies[j + 1]) and not HEADING_RE.match(bodies[j + 1]):
        m = BULLET_INDENT_RE.match(bodies[j + 1])
        if m and not (anchor and len(m.group(1)) > len(anchor.group(1))):
            break
        j += 1
    return j


def _anchor_line(bodies, after, name):
    found = [i for i, b in enumerate(bodies) if b.rstrip() == after.rstrip()]
    if len(found) != 1:
        raise Unappliable("`after` is %d whole lines of %s, not exactly one" % (len(found), name))
    return found[0], _block_end(bodies, found[0])


def _section_end(bodies, section, name):
    want = " ".join(section.lstrip("# ").split()).casefold()
    heads = [(i, HEADING_RE.match(b)) for i, b in enumerate(bodies)]
    found = [(i, len(m.group(1))) for i, m in heads if m and " ".join(m.group(2).split()).casefold() == want]
    if len(found) != 1:
        raise Unappliable("`section` %r names %d headings of %s, not exactly one" % (section, len(found), name))
    start, level = found[0]
    end = next((i for i, m in heads if i > start and m and len(m.group(1)) <= level), len(bodies))
    last = max(i for i in range(start, end) if i == start or _is_content(bodies[i]))
    return (last, _block_end(bodies, last)) if last == start else (last, last)


def _added_lines(value, field):
    """The lines to add; for a bullet they start with one, and a union tag (never printed) is dropped."""
    lines = value.strip("\r\n").splitlines() if isinstance(value, str) else []
    if not any(l.strip() for l in lines):
        raise Unappliable("has no `value` text to add")
    if field == "bullet" and not BULLET_RE.match(lines[0]):
        raise Unappliable("`value` must be a bullet line starting \"- \" (field bullet)")
    out = []
    for line in lines:
        m = BULLET_INDENT_RE.match(line)
        tag = CLAIM_TAG_RE.match(m.group(2)) if m else None
        out.append(line[:m.start(2)] + tag.group(2) if tag else line)
    return out


def insertion(text, value, field, name, after=None, section=None):
    """`(before, value)` adding `value` after the line `after`'s block, or at the end of the section `section`."""
    lines = text.splitlines(True)
    bodies = [(l.splitlines() or [""])[0] for l in lines]
    for key, place in (("after", after), ("section", section)):
        if place is not None and not (isinstance(place, str) and place.strip()):
            raise Unappliable("`%s` must be a non-empty string" % key)
    added = _added_lines(value, field)
    i, j = _anchor_line(bodies, after, name) if after is not None else _section_end(bodies, section, name)
    nl = _newline(text)
    offsets = [sum(len(l) for l in lines[:n]) for n in range(len(lines))]
    end = offsets[j] + len(bodies[j])
    start = i
    while len(occurrences(text, text[offsets[start]:end])) != 1:
        if start == 0:
            raise Unappliable("the place named in %s cannot be told from another one" % name)
        start -= 1
    before = text[offsets[start]:end]
    new = nl.join(added)
    if not BULLET_RE.match(added[0]) and _is_content(bodies[j]) and not HEADING_RE.match(bodies[j]):
        new = nl + new                                      # a plain line would join the block above it
    below = bodies[j + 1] if j + 1 < len(bodies) else ""
    if _is_content(below) and not HEADING_RE.match(below) and not BULLET_RE.match(below):
        new += nl                                           # and the line below would join the added one
    return before, before + nl + new


def _places(obj):
    return [k for k in ("before", "after", "section") if obj.get(k) not in (None, "")]


def pasted(obj):
    """A LinkedIn line names no place in a file: the candidate pastes it."""
    if _places(obj) not in ([], ["before"]):
        raise Unappliable("`after` and `section` add to a variant file only; a linkedin proposal is pasted by the candidate")


def tried(obj, row, rec, path, text, root, check):
    """The `(before, value)` to store for a variant proposal, once apply would take it: the edit holds in `text` and
    `check` (the variant check) is green on a throwaway copy of the result."""
    places = _places(obj)
    if len(places) != 1:
        raise Unappliable("a variant proposal names exactly one of `before` (text to replace), `after` (a line to add "
                          "under) or `section` (a heading to add at the end of); got %s" % (", ".join(places) or "none"))
    before, value, name = row["before"], row["value"], rec["file"]
    if places != ["before"]:
        before, value = insertion(text, value, row["field"], name, obj.get("after"), obj.get("section"))
    new = replaced(text, before, value, name).encode("utf-8")
    root = os.path.realpath(root)
    with trial_profile(root, rec, os.path.relpath(path, root), new) as trial:
        green, detail = check(trial)
    if not green:
        raise Unappliable("resume_variants.py --check would not be green after this edit (%s)" % detail)
    return before, value


def stale(rows, variants):
    """The ids of the open variant proposals that can no longer be applied; `variants` `[{id, text}]` as read. A
    variant that was not read judges only the missing `before`."""
    texts = {v.get("id"): v.get("text") for v in variants}
    out = set()
    for p in changes.open_proposals(rows):
        if p.get("target") != "variant":
            continue
        before, text = p.get("before"), texts.get(p.get("variant_id"))
        if not (isinstance(before, str) and before) or (text is not None and len(occurrences(text, before)) != 1):
            out.add(p.get("id"))
    return out


@contextlib.contextmanager
def trial_profile(root, rec, rel, data):
    """A throwaway profile holding the claim union, the ONE variant row `rec` and its file at `rel` with bytes `data`,
    so the variant check can judge an edit without the file being written."""
    tmp = tempfile.mkdtemp(prefix="variant-trial-")
    try:
        union = _tree.path(root, "claims")
        files = {os.path.join("data", "resume_variants.jsonl"): (json.dumps(dict(rec, file=rel)) + "\n").encode("utf-8"),
                 rel: data}
        if os.path.isfile(union):
            with open(union, "rb") as fh:
                files[os.path.relpath(union, root)] = fh.read()
        for name, content in files.items():
            path = os.path.join(tmp, name)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as fh:
                fh.write(content)
        yield tmp
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
