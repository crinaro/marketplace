"""capturing/basics.py -- what the capture entry points share: the refusal, the page-reading script, the small name and date rules, and the
refusals that need no page (0.12.0; moved out of capture.py unchanged except `checked`, which was capture.py's `_checked`). Python 3.9, standard
library only.

    CaptureError, META_JS, embed_url, slugify, iso_date, kind_of, clean_role      as capture.py had them
    checked(n_urls, out_root, name, log, role, words)    (role, words, site) after every refusal that needs no page
"""
import re

from capturing import layout
from contentmodel import links


META_JS = """(function(){
  function meta(n){var e=document.querySelector('meta[property="'+n+'"],meta[name="'+n+'"]');
    return e ? (e.getAttribute('content')||'').trim() : '';}
  var published = meta('article:published_time') || meta('og:article:published_time') || meta('date') ||
    meta('datePublished') || meta('pubdate');
  if (!published) { var t = document.querySelector('time[datetime]'); if (t) published = t.getAttribute('datetime') || ''; }
  if (!published) {
    var ld = document.querySelectorAll('script[type="application/ld+json"]');
    for (var i = 0; i < ld.length && !published; i++) {
      var m = /"datePublished"\\s*:\\s*"([^"]+)"/.exec(ld[i].textContent || ''); if (m) published = m[1];
    }
  }
  return {title: meta('og:title') || document.title || '', description: meta('og:description') || meta('description'),
          site: meta('og:site_name'), published: published, ogtype: meta('og:type'),
          finalUrl: location.href, text: (document.body ? document.body.innerText : '')};
})()"""


class CaptureError(ValueError):
    pass


def embed_url(url):
    """The official embed view for a YouTube or Vimeo URL, else None (Drive is not a platform here)."""
    e = links.video_embed(url, keep_hash=True)    # capture loads the page the person named; it publishes nothing (design 2)
    if e and (e.startswith("https://www.youtube-nocookie.com/") or e.startswith("https://player.vimeo.com/")):
        return e
    return None


def slugify(text, limit=48):
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s[:limit].strip("-") or "reference"


def iso_date(s):
    m = re.match(r"^\s*(\d{4}-\d{2}-\d{2})", s or "")
    return m.group(1) if m else ""


def kind_of(embed, ogtype):
    if embed or (ogtype or "").startswith("video"):
        return "video"
    return "article" if (ogtype or "") == "article" else "page"


def clean_role(text):
    """The role the person gave, as the loader will read it: text, one line, not empty."""
    if not isinstance(text, str) or not text.strip():
        raise CaptureError("--role is empty: say what you did on the page in a few words, or leave --role off")
    if "\n" in text.strip() or "\r" in text:
        raise CaptureError("--role must be one line of text: put what you did on the page on one line")
    return text.strip()


def checked(n_urls, out_root, name, log, role, words):
    """(role, words, site) after every refusal that needs no page: `--name`, `--role` or a layout word with more than one URL, a value
    that is not one line, a site below the key's schema, a site.json a newer site-studio wrote. Raises CaptureError; nothing has been written."""
    site = layout.read_site(out_root)
    if site.newer:         # a newer site-studio last wrote this site: refused before any check, browser or write (dev 1185)
        raise CaptureError("%s. Nothing was captured: update site-studio where this session runs (Claude Code or OpenCode), then capture again" % site.newer)
    if name and n_urls != 1:
        raise CaptureError("--name needs exactly one URL")
    if role is not None:
        if n_urls != 1:
            raise CaptureError("--role needs exactly one URL: the role is what you did on that page")
        role = clean_role(role)
        problem, note = layout.role_schema_problem(out_root)
        if problem:
            raise CaptureError(problem)
        if note:
            log(note)
    try:
        words, note = layout.check_words(words or {}, site, n_urls)
    except layout.LayoutError as e:
        raise CaptureError(str(e))
    if note:
        log(note)
    return role, words, site
