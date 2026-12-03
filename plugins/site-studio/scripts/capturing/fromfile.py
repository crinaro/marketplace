"""capturing/fromfile.py -- the capture paths that start from a file the person gave (0.12.0, design-site-studio-details-import-windows sections 4.2
and 4.3; dev #910 kinds 2 and 3). Python 3.9, standard library only. No browser is imported here: a caller that needs the resize step passes
the resizer in.

    is_video(url)                       True for an address that is a video (an official embed view, or a path that names a video)
    read_list(path)                     ([address], [video address], [note]) from a pasted list, or CaptureError before anything runs
    video_row_line(url)                 the line printed for a video address: a proposed `:::videos` row
    post_text_from_export(path, url)    the text of the one post an export file names at `url` (JSON or HTML); the file is only read
    capture_supplied(...)               one reference from a screenshot (and an export) the person supplied

THE EXPORT SHAPES ARE THIS PLUGIN'S READING OF A PLAIN POST STRUCTURE, UNVERIFIED against any platform's real export.
"""
import datetime
import html.parser
import json
import os
import re
import shutil
import urllib.parse

from capturing import carry, layout, platforms
from capturing.basics import CaptureError, checked, embed_url, slugify
from imaging import importer

SUPPLIED_SCHEMA = 12                 # the schema that first accepts a reference's `supplied` (configkeys.V12_REFERENCE_KEYS)
EXPORT_MAX = 50 * 1024 * 1024        # an export file larger than this is refused: it is a whole account, not a post
TEXT_LIMIT = 200000
POST_TEXT_KEYS = ("text", "content", "body", "message", "caption", "commentary", "full_text", "post")
POST_URL_KEYS = ("url", "link", "permalink", "href", "uri", "shareUrl")


def is_video(url):
    """True for an address that is a video, not a page: one with an official embed view (`embed_url`) or a path that names a video (a reel,
    a short, a watch page, a TikTok video: `platforms.guess(...).type`)."""
    return embed_url(url) is not None or platforms.guess(url).type == "Video"


def read_list(path):
    """([address], [video address], [note]) from a list file, or CaptureError before anything runs. One address per line; a blank line and a
    line beginning with `#` are skipped; any other line that is not an http(s) address refuses the whole list, naming each line."""
    try:
        with open(path, "rb") as fh:
            text = fh.read(EXPORT_MAX).decode("utf-8-sig")
    except (OSError, UnicodeDecodeError) as e:
        raise CaptureError("cannot read the list %s (%s); check the file name and that it is saved as UTF-8 text, then ask again" % (path, e))
    urls, videos, notes, bad, seen = [], [], [], [], set()
    for n, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if not re.match(r"^https?://\S+$", s, re.I):
            bad.append("line %d: %s" % (n, json.dumps(s if len(s) <= 60 else s[:57] + "...", ensure_ascii=False)))
            continue
        if s in seen:
            notes.append("line %d repeats an address above it, so it is captured once: %s" % (n, s))
            continue
        seen.add(s)
        (videos if is_video(s) else urls).append(s)
    if bad:
        raise CaptureError("the list holds %d line(s) that are not an http:// or https:// address, and nothing was captured: %s. Put one address on "
                           "each line, or start a note with #, then ask again" % (len(bad), "; ".join(bad[:5]) + ("; ..." if len(bad) > 5 else "")))
    if not urls and not videos:
        raise CaptureError("the list %s holds no address; put one http:// or https:// address on each line, then ask again" % path)
    return urls, videos, notes


def video_row_line(url):
    """The line printed for a video address a list holds: a proposed `:::videos` row, which the person places on a page they name."""
    return "NOT CAPTURED %s: a video is shown in a `:::videos` row, not captured as a card; proposed row for a page you name: TITLE | %s" % (url, url)


def norm_url(u):
    return re.sub(r"^https?://(www\.)?", "", (u or "").strip().split("#")[0], flags=re.I).rstrip("/").lower()


def objects(node):
    if isinstance(node, dict):
        yield node
        for v in node.values():
            for o in objects(v):
                yield o
    elif isinstance(node, list):
        for v in node:
            for o in objects(v):
                yield o


def post_text(node):
    """The post's text of a JSON object: its first text key holding a string, or a nested post object's."""
    for key in POST_TEXT_KEYS:
        v = node.get(key)
        if isinstance(v, str) and v.strip():
            return v
        if isinstance(v, dict):
            inner = post_text(v)
            if inner:
                return inner
    return None


def json_post(data, url):
    want = norm_url(url)
    hits = [o for o in objects(data) if any(isinstance(o.get(k), str) and norm_url(o[k]) == want for k in POST_URL_KEYS)]
    texts = sorted(set(t for t in (post_text(o) for o in hits) if t))
    if len(texts) == 1:
        return texts[0]
    if len(texts) > 1:
        raise CaptureError("the export holds %s more than once with different text; give the export of that one post, then ask again" % url)
    if (not hits and isinstance(data, dict) and not any(k in data for k in POST_URL_KEYS)
            and not any(isinstance(v, list) for v in data.values()) and post_text(data)):
        return post_text(data)            # a file that is one post
    raise CaptureError("the export names no post at %s; check the address is the post's own, or give the export file that holds that post" % url)


class ArticleReader(html.parser.HTMLParser):
    """The text of each <article> of an HTML export, with the addresses it links, and of the whole <body>. The words of the link that
    names the post's own address (its date or permalink label) are not the post's words and are left out."""
    SKIP = ("script", "style", "head", "title", "template", "noscript")
    BREAK = ("p", "br", "div", "li", "blockquote", "h1", "h2", "h3", "h4", "h5", "h6", "tr")

    def __init__(self, own=""):
        html.parser.HTMLParser.__init__(self, convert_charrefs=True)
        self.articles, self.whole, self._open, self._skip, self._own, self._in_own = [], [], [], 0, own, False

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self._skip += 1
        elif tag == "article":
            self._open.append({"text": [], "links": []})
        elif tag == "a":
            href = dict(attrs).get("href")
            for a in self._open:
                a["links"].append(href or "")
            if self._own and norm_url(href) == self._own and not self._in_own:
                self._in_own = True
                self._skip += 1
        if tag in self.BREAK:
            self.handle_data("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self._skip:
            self._skip -= 1
        elif tag == "a" and self._in_own:
            self._in_own = False
            self._skip -= 1
        elif tag == "article" and self._open:
            self.articles.append(self._open.pop())
        if tag in self.BREAK:
            self.handle_data("\n")

    def handle_data(self, data):
        if not self._skip:
            self.whole.append(data)
            for a in self._open:
                a["text"].append(data)


def tidy(parts):
    lines = [re.sub(r"[ \t\r\f\v]+", " ", x).strip() for x in "".join(parts).split("\n")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def html_post(raw, url):
    want = norm_url(url)
    reader = ArticleReader(want)
    reader.feed(raw)
    reader.close()
    if reader.articles:
        named = [a for a in reader.articles if any(norm_url(h) == want for h in a["links"])]
        chosen = named if named else (reader.articles if len(reader.articles) == 1 else [])
        if len(chosen) == 1:
            return tidy(chosen[0]["text"])
        raise CaptureError("the export %s at %s; give the export file that holds that one post"
                           % ("holds that address in more than one post" if named else "names no post", url))
    return tidy(reader.whole)


def post_text_from_export(path, url):
    """The text of the one post an export file names at `url`: JSON (`.json`) or HTML (`.html`, `.htm`). The file is only read."""
    ext = os.path.splitext(path)[1].lower()
    if ext not in (".json", ".html", ".htm"):
        raise CaptureError("%s is not a JSON or HTML file; unzip the export and give the one .json or .html file that holds the post, then ask again" % path)
    try:
        with open(path, "rb") as fh:
            raw = fh.read(EXPORT_MAX + 1)
        if len(raw) > EXPORT_MAX:
            raise CaptureError("%s is over %d MiB, which is a whole account and not a post; give the export of that post alone" % (path, EXPORT_MAX // 1048576))
        raw = raw.decode("utf-8-sig")
    except (OSError, UnicodeDecodeError) as e:
        raise CaptureError("cannot read the export %s (%s); check the file name and that it is saved as UTF-8, then ask again" % (path, e))
    if ext == ".json":
        try:
            data = json.loads(raw)
        except ValueError as e:
            raise CaptureError("the export %s is not readable JSON (%s); give the file the platform produced, unedited, then ask again" % (path, e))
        text = json_post(data, url)
    else:
        text = html_post(raw, url)
    text = text.replace("\r\n", "\n").replace("\r", "\n").strip()[:TEXT_LIMIT]
    if not text:
        raise CaptureError("the export holds no text for the post at %s; give the export of a post that has words, or capture it from a screenshot alone" % url)
    return text


def one_line(text, flag):
    if not isinstance(text, str) or not text.strip() or len(text.strip().splitlines()) != 1:
        raise CaptureError("%s must be one line of text: say it in a few words, or leave %s off" % (flag, flag))
    return text.strip()


def capture_supplied(shot, url, out_root, export=None, title=None, name=None, captured=None, force=False, log=print, role=None,
                     words=None, resizer=None):
    """Save one reference from a screenshot the person supplied (and an export file for its text). Returns {"results": [res], "packet": {...}};
    a refusal that needs no write raises CaptureError first. `resizer` is what `import_media` calls, only for a picture that needs pixels (the entry point passes the Chrome one)."""
    if not re.match(r"^https?://\S+$", url or ""):
        raise CaptureError("--url must be an http:// or https:// address: give the address of the post the screenshot shows")
    role, words, site = checked(1, out_root, name, log, role, words)
    problem, note = layout.schema_problem(site, ("--supplied",), SUPPLIED_SCHEMA, ("the supplied key is", "it"))
    if problem:
        raise CaptureError(problem)
    if note:
        log(note)
    if site.kind not in (None, "portfolio"):
        raise CaptureError("--supplied is for a portfolio site: this site is a %s site, whose references are not loaded. Nothing was captured; "
                           "leave --supplied off" % site.kind)
    if not os.path.isfile(shot):
        raise CaptureError("%s is not a file; give the path of the screenshot, as a picture file, then ask again" % shot)
    title = one_line(title, "--title") if title is not None else None
    text = post_text_from_export(export, url) if export else None
    host = urllib.parse.urlsplit(url).hostname or ""
    title = title or host or url
    name = name or slugify("%s-%s" % (re.sub(r"^www\.", "", host), title))
    captured = captured or datetime.datetime.utcnow().strftime("%Y-%m-%d")
    res = {"url": url}
    folder = os.path.join(out_root, name)
    if os.path.exists(os.path.join(folder, "reference.json")) and not force:
        res.update(status="error", reason="%s already exists; not overwritten (use --force)" % folder)
        log("NOT CAPTURED %s: %s" % (url, res["reason"]))
        return {"results": [res], "packet": {"captured": captured, "browser": "none"}}
    old, unread = carry.read_replaced(folder) if force else (None, None)
    made = not os.path.exists(folder)
    os.makedirs(folder, exist_ok=True)
    card = None
    try:
        if not carry.keeps_image(old, url):
            card = importer.import_media(shot, os.path.join(folder, "card.jpg"), resizer, overwrite=force)
    except Exception:
        if made:
            shutil.rmtree(folder, ignore_errors=True)
        raise
    ref = {"url": url, "title": title, "site": re.sub(r"^www\.", "", host), "kind": "page", "captured": captured,
           "supplied": "export" if export else "screenshot"}
    if role is not None:
        ref["role"] = role
    ref.update(words or {})
    ref = dict((k, v) for k, v in ref.items() if v != "" or k in ("url", "title"))
    notes = carry.merge(old, unread, ref, url, name)
    for n in notes:
        log(n)
    with open(os.path.join(folder, "reference.json"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(ref, indent=2, sort_keys=True, ensure_ascii=False) + "\n")
    with open(os.path.join(folder, "text.md"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("# %s\n\nSource: %s\nCaptured: %s\n\n%s\n" % (title, url, captured, text or "(no text: only a screenshot was supplied)"))
    res.update(status="captured", name=name, dir=folder, title=title, card=os.path.basename(card.path) if card else None,
               kind="page", role=ref.get("role"), notes=notes, ref=ref)
    log("captured %s -> %s (from your %s; card %s%s)" % (url, folder, ref["supplied"], res["card"] or "kept (image)",
                                                       "; role: %s" % res["role"] if res.get("role") else ""))
    for line in layout.suggestion(name, url, ref, site):
        log(line)
    return {"results": [res], "packet": {"captured": captured, "browser": "none", "supplied": ref["supplied"]}}
