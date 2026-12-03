#!/usr/bin/env python3
"""capture.py -- capture the pages the person lists as references: one URL in, one reference folder
out (dev #835; design 5.1 and 5.3; named change M8). Python 3.9, standard library only; Chrome via
browser.py. It NEVER crawls: it loads exactly the URLs it is given and nothing they link to.

    python3 capture.py [--repo R | --out DIR] [--name NAME] [--role TEXT] [--project P] [--type T] [--channel C] [--force] URL [URL ...]
    python3 capture.py [--repo R | --out DIR] [--force] --from-list FILE
    python3 capture.py [--repo R | --out DIR] [--name NAME] [--role TEXT] [--project P] [--type T] [--channel C] [--force]
                       --supplied SCREENSHOT --url URL [--export FILE] [--title TEXT]

PER URL it writes, into <out>/<name>/ (default <repo>/content/references/<name>/):
    reference.json   {url, title, description, site, published, kind, captured}: the keys content.py
                     accepts, no others (the build refuses an unknown key); with --role, also
                     `role`, what the person did on that page (template-fidelity R1, dev 897), and with --project,
                     --type, --channel the person's own words for them (0.9.0, dev 1061)
    text.md          the page's visible text, raw material for the person's write-up; never published
    card.jpg         the first screen (1200 x 630) through images.import_media, so it is stripped of
                     metadata and gets size copies like any photo
and prints one line per URL, then (0.9.0) a block "suggested layout" for the page, then a JSON packet recording the Chrome version,
the platform and the capture date (named change M8, so a later Chrome change shows).

RULES (design 5.3, 5.1)
  * --ROLE TEXT stores the person's answer to "what did you do on this?" as `role`, which a reference
    card shows as its role line. It is a schema 4 key (siteconfig.V4_REFERENCE_KEYS), so it is REFUSED
    BEFORE ANY BROWSER STARTS, writing nothing, when the site's own site.json says a lower schema (the
    build would refuse the folder as an unknown key). Where no site.json can be read it is stored and the
    run prints NOT CHECKED. One URL, one line of text, never empty. With no --role nothing is assumed.
  * --PROJECT, --TYPE, --CHANNEL store the person's words for which piece the reference is for, what it is and where its audience saw
    it (schema 9, a portfolio site; capturing/layout.py), under the same rules as --role. The block "suggested layout" after each
    page is only a suggestion, from the address and the site's pieces: NOTHING in it is stored unless the person says yes and
    gives the words in a flag. A recapture of the same address keeps the three keys and `role` (capturing/carry.py).
  * LOGGED OUT, always. Every run launches a fresh temporary profile (browser.py): no cookies, no
    storage, never the person's browser and never the desktop app's pane. Two captures in a row
    share nothing.
  * Two platforms are captured from their OFFICIAL EMBED VIEWS, as the examples do: a YouTube URL
    from https://www.youtube-nocookie.com/embed/<id> and a Vimeo URL from
    https://player.vimeo.com/video/<id>, with an unlisted Vimeo link's code (`?h=`), so the player the
    person named loads. Everything else is captured from the page itself.
    reference.json keeps the URL the person gave.
  * 45 seconds per page (browser.LOAD_TIMEOUT); a page that does not load is reported.
  * "NOT PUBLICLY VIEWABLE" IS REPORTED, NEVER WORKED AROUND: an HTTP 401, 403, 404, 410 or 451, or a
    redirect to a sign-in page, writes NOTHING for that URL and prints why. There is no login flow,
    no cookie import, no alternate fetch.
  * An existing reference folder is not overwritten without --force. --force replaces the page's text, the card
    and the keys above and KEEPS the person's other keys (author, image, role, ...) when the url is the same, naming
    what it kept; a different url carries nothing and names each key not carried (0.8.0, dev #1037; capturing/carry.py).
  * SANDBOX. A capture of an arbitrary URL with Chrome's sandbox off happens ONLY in the disposable
    cloud case (CLAUDE_CODE_REMOTE=true as root), and this script prints that it did. In the CI case
    (GITHUB_ACTIONS=true, where only the local fixture is loaded) any URL that is not on 127.0.0.1
    is REFUSED before Chrome loads it. On a person's own machine --no-sandbox is never added
    (browser.py), so neither case arises.
  * Needs Chrome on every surface; with none the run refuses naming the install step (browser.py),
    and nothing is written.

A PASTED LIST (0.12.0, I2, dev #910 kind 2): `--from-list FILE`, one address per line (`#` starts a note). A line that is not an http(s) address
refuses the WHOLE list before any browser starts; a video address is proposed as a `:::videos` row, never captured; the rest run the per-URL path
above. A REFERENCE FROM A FILE THE PERSON SUPPLIED (I3, dev #910 kind 3): `--supplied SCREENSHOT --url URL [--export FILE] [--title TEXT]`, schema
12, stores `supplied` and never prints it. Both are in capturing/fromfile.py, which says what each does. Starting Chrome is refused on Windows in
0.12.0 with one line, before the list is read; `--supplied` runs there, and refuses only a picture that itself needs the resize step.

Exit: 0 when every URL was captured; 1 when any was not (each reason is printed); 2 usage.
"""
import argparse
import datetime
import json
import os
import re
import shutil
import sys
import tempfile
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _windows  # noqa: E402
import browser  # noqa: E402
from imaging import errors, importer   # noqa: E402
import resize   # noqa: E402
from capturing import carry, fromfile, layout  # noqa: E402
from capturing.basics import CaptureError, META_JS, checked, clean_role, embed_url, iso_date, kind_of, slugify  # noqa: E402,F401

NOT_PUBLIC = (401, 403, 404, 410, 451)
SIGN_IN = re.compile(r"/(log-?in|sign-?in|signin|sign_in|accounts?/login|sso|auth(enticate)?)(/|$|\?)", re.I)
TEXT_LIMIT = 200000
ROLE_SCHEMA = layout.ROLE_SCHEMA
role_schema_problem = layout.role_schema_problem     # moved to capturing/layout.py in 0.9.0, with the layout words' schema check


def capture_one(b, resizer, url, out_root, name=None, captured=None, force=False, log=print, role=None, words=None):
    """Capture one URL. Returns {"url", "status": "captured" | "not_public" | "error", ...}. `role` and `words` (the person's
    --project, --type, --channel, as {key: text}) are already clean and already checked against the site (`capture_urls`)."""
    res = {"url": url}
    if not re.match(r"^https?://", url):
        res.update(status="error", reason="not an http(s) URL")
        return res
    embed = embed_url(url)
    target = embed or url
    # The CI rule is about what Chrome LOADS with its sandbox off, so it tests `target` (the embed
    # view when there is one), not the URL the person gave (CI run 43477736354).
    if b.no_sandbox == "ci" and not browser.is_local_url(target):
        res.update(status="error", reason="refused: this run has Chrome's sandbox off (the CI case, where only "
                   "the local fixture may be loaded), so it will not load %s" % target)
        return res
    try:
        page = b.new_page(width=1200, height=630, scale=1)
        page.goto(target)
    except browser.BrowserError as e:
        res.update(status="error", reason=str(e))
        return res
    if page.status in NOT_PUBLIC:
        res.update(status="not_public", reason="not publicly viewable: %s answered HTTP %d (logged out); "
                   "nothing was captured, and no workaround is attempted" % (target, page.status))
        return res
    try:
        meta = page.evaluate(META_JS)
    except browser.BrowserError as e:
        res.update(status="error", reason=str(e))
        return res
    final = urllib.parse.urlsplit(meta.get("finalUrl") or target)
    if SIGN_IN.search(final.path or "") and not SIGN_IN.search(urllib.parse.urlsplit(target).path or ""):
        res.update(status="not_public", reason="not publicly viewable: %s redirected to a sign-in page (%s); "
                   "nothing was captured, and no workaround is attempted" % (target, final.path))
        return res
    title = (meta.get("title") or "").strip() or urllib.parse.urlsplit(url).hostname or url
    host = urllib.parse.urlsplit(url).hostname or ""
    name = name or slugify("%s-%s" % (re.sub(r"^www\.", "", host), title))
    folder = os.path.join(out_root, name)
    if os.path.exists(os.path.join(folder, "reference.json")) and not force:
        res.update(status="error", reason="%s already exists; not overwritten (use --force)" % folder)
        return res
    jpeg = page.screenshot(full=False, fmt="jpeg", quality=85)
    old, unread = carry.read_replaced(folder) if force else (None, None)
    was_supplied = old is not None and "supplied" in old     # a fetched card replaces a supplied one, so the key that said so goes (0.12.0)
    if was_supplied:
        old = dict((k, v) for k, v in old.items() if k != "supplied")
    os.makedirs(folder, exist_ok=True)
    card = None
    if not carry.keeps_image(old, url):      # a kept `image` names the card: a card.jpg beside it is a second one
        tmp = tempfile.mkdtemp(prefix="site-studio-card-")
        try:
            src = os.path.join(tmp, "card.jpg")
            with open(src, "wb") as fh:
                fh.write(jpeg)
            card = importer.import_media(src, os.path.join(folder, "card.jpg"), resizer, overwrite=force)
        except errors.ImageError as e:
            res.update(status="error", reason="the card image could not be imported: %s" % e)
            return res
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    ref = {"url": url, "title": title, "description": (meta.get("description") or "").strip(),
           "site": (meta.get("site") or "").strip() or re.sub(r"^www\.", "", host),
           "published": iso_date(meta.get("published")), "kind": kind_of(embed, meta.get("ogtype")),
           "captured": captured or datetime.datetime.utcnow().strftime("%Y-%m-%d")}
    if role is not None:
        ref["role"] = role
    ref.update(words or {})
    ref = {k: v for k, v in ref.items() if v != "" or k in ("url", "title")}
    notes = carry.merge(old, unread, ref, url, name)
    if was_supplied:
        notes.append("%s: the previous card was a file you supplied; this capture replaced it, so `supplied` is gone" % name)
    for n in notes:
        log(n)
    with open(os.path.join(folder, "reference.json"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(ref, indent=2, sort_keys=True, ensure_ascii=False) + "\n")
    text = (meta.get("text") or "")[:TEXT_LIMIT]
    with open(os.path.join(folder, "text.md"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("# %s\n\nSource: %s\nCaptured: %s\n\n%s\n" % (title, url, ref["captured"], text.strip()))
    res.update(status="captured", name=name, dir=folder, title=title, card=os.path.basename(card.path) if card else None,
               kind=ref["kind"], role=ref.get("role"), notes=notes, ref=ref)
    return res


def capture_urls(urls, out_root, name=None, captured=None, force=False, env=None, euid=None, log=print,
                 role=None, words=None):
    """Capture each URL in a fresh Chrome profile. Returns {"results": [...], "packet": {...}}. Every refusal
    that needs no page (`_checked`) raises CaptureError before Chrome starts, and nothing is written. `words` is {"project"|"type"|"channel": text}."""
    role, words, site = checked(len(urls), out_root, name, log, role, words)
    with browser.Browser(env=env, euid=euid) as b:
        packet = dict(b.packet())
        packet["captured"] = captured or datetime.datetime.utcnow().strftime("%Y-%m-%d")
        if b.no_sandbox == "cloud":
            log("note: Chrome ran WITHOUT its sandbox for this capture (a disposable cloud session, "
                "CLAUDE_CODE_REMOTE=true as root); it is never done on your own machine")
        packet["sandbox"] = "off-" + b.no_sandbox if b.no_sandbox else "on"
        results = []
        with resize.Resizer(b) as rz:
            for url in urls:
                r = capture_one(b, rz, url, out_root, name, captured, force, log, role, words)
                results.append(r)
                if r["status"] == "captured":
                    log("captured %s -> %s (%s; card %s%s)" % (url, r["dir"], r["kind"], r["card"] or "kept (image)",
                                                              "; role: %s" % r["role"] if r.get("role") else ""))
                    for line in layout.suggestion(r["name"], url, r["ref"], site):
                        log(line)
                else:
                    log("NOT CAPTURED %s: %s" % (url, r["reason"]))
    packet["urls"] = [r["url"] for r in results]
    return {"results": results, "packet": packet}


def build_parser():
    ap = argparse.ArgumentParser(prog="capture.py", allow_abbrev=False,
                                 description="Capture listed pages as references. Never crawls.")
    ap.add_argument("urls", nargs="*", metavar="URL")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--repo", help="the dev repo; writes into <repo>/content/references/ (default: the current directory)")
    g.add_argument("--out", help="the references folder to write into")
    ap.add_argument("--name", help="the reference folder name (one URL only; default: derived from the page)")
    ap.add_argument("--role", help="what you did on this page, one line (one URL only; stored as the "
                                   "reference's `role`, which needs a site at schema 4)")
    for key, what in (("project", "the piece this is for"), ("type", "what it is"), ("channel", "where its audience saw it")):
        ap.add_argument("--" + key, help="%s, in your words, one line (one URL only; schema 9, portfolio sites)" % what)
    ap.add_argument("--force", action="store_true", help="overwrite an existing reference folder, keeping the person's keys (author, image, role, ...) when the url is the same")
    ap.add_argument("--captured", help="the capture date, YYYY-MM-DD (default: today, UTC)")
    ap.add_argument("--from-list", metavar="FILE", help="capture every address in FILE, one per line (# starts a note): logged out, one page per URL, "
                                                       "never crawling; a video address is proposed as a :::videos row, not captured")
    ap.add_argument("--supplied", metavar="SCREENSHOT", help="make the reference from a screenshot file you supply (with --url); starts no browser "
                                                           "to read anything (schema 12)")
    ap.add_argument("--url", help="with --supplied: the address of the post the screenshot shows")
    ap.add_argument("--export", metavar="FILE", help="with --supplied: the platform's export file (.json or .html) that holds the post's text; read, never copied")
    ap.add_argument("--title", help="with --supplied: the reference's title, one line (default: the address's host)")
    return ap


def _browser_refusal(e):
    """Print why Chrome could not start and return 1: on Windows the one browser line on stderr, elsewhere the person's own message."""
    if _windows.is_windows():
        line = _windows.refusal_line("starting Chrome", "browser")
        _windows.mark_refused()
        print(line, file=sys.stderr)
    else:
        print("capture refused: %s" % e)
    return 1


def main(argv=None):
    ap = build_parser()
    args = ap.parse_args(argv)
    modes = [bool(args.urls), args.from_list is not None, args.supplied is not None]
    if sum(modes) != 1:
        ap.error("give a page address, or --from-list FILE, or --supplied SCREENSHOT --url URL, and only one of them")
    if args.supplied is None and (args.url or args.title):
        ap.error("--url and --title go with --supplied SCREENSHOT; add --supplied, or leave them off")
    if args.supplied is not None and not args.url:
        ap.error("--supplied needs --url: the address of the post the screenshot shows")
    words = dict((k, getattr(args, k)) for k in layout.FLAGS if getattr(args, k) is not None)
    if args.from_list is not None and (args.name or args.role is not None or words):
        ap.error("--name, --role, --project, --type and --channel are for one page: capture it alone to give them, or leave them off a list")
    out = args.out or os.path.join(os.path.abspath(args.repo or "."), "content", "references")
    try:
        if args.supplied is None and args.export:
            raise CaptureError("a reference card needs a picture: supply a screenshot too, as --supplied SCREENSHOT --url URL --export FILE")
        if args.supplied is None and _windows.is_windows():
            return _browser_refusal(None)
        videos = []
        if args.supplied is not None:
            done = fromfile.capture_supplied(args.supplied, args.url, out, args.export, args.title, args.name, args.captured, args.force,
                                              role=args.role, words=words, resizer=resize.make_sizes)
        else:
            urls = args.urls
            if args.from_list is not None:
                urls, videos, notes = fromfile.read_list(args.from_list)
                for n in notes:
                    print(n)
            for v in videos:
                print(fromfile.video_row_line(v))
            if not urls:
                print("nothing to capture: every address in the list is a video")
                return 0
            done = capture_urls(urls, out, args.name, args.captured, args.force, role=args.role, words=words)
    except browser.BrowserError as e:
        return _browser_refusal(e)
    except (CaptureError, errors.ImageError, OSError) as e:
        print("capture refused: %s" % e)
        return 1
    print("packet: %s" % json.dumps(done["packet"], sort_keys=True))
    return 0 if all(r["status"] == "captured" for r in done["results"]) else 1


if __name__ == "__main__":
    sys.exit(main())
