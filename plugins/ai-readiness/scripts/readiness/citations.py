"""What a citation is, and whether its words stand in the source (design 7.2, 7.3, 5.3).

A citation is a source's ID and a short quote. The quote is looked for in the pages exactly as an agent saw them: after
the data marks were replaced and the text was put in one normal form, and without the prefix of a shown line. The same
run of characters has to be there, once or more; the first place is the one kept, as offsets and a digest. A quote that
stands only across a page's end is refused, because nobody was shown it whole. Nothing here opens a file.
"""

import hashlib
from collections import namedtuple

from readiness import cleantext, wrap
from readiness.refusal import Refusal

QUOTE_LIMIT = 200
SUPPORTS = "supports"
SAYS_ABSENT = "says_absent"
STANCES = (SUPPORTS, SAYS_ABSENT)

FILE = "file"
ANSWER = "answer"
IMPORTED = "imported"
KINDS = (FILE, ANSWER, IMPORTED)

# One source as a rule sees it. `kind` is one of KINDS; `nature` and `date` are what a person said of it, or None;
# `pages` are its texts in order, as `page_texts` makes them.
Source = namedtuple("Source", "id kind nature date pages")


def page_texts(text):
    """The pages of a source's text, as they are shown and as a quote is looked for."""
    return wrap.pages(text)


def digest(text):
    """The digest of a span's characters."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def find(pages, quote, page=None):
    """Where a quote stands first: (page from 1, start, end). With `page`, only that one is looked at."""
    cleantext.clean(quote, QUOTE_LIMIT)
    seen = [wrap.unwrapped_text(text) for text in pages]
    if page is not None and not 1 <= page <= len(seen):
        raise Refusal("page_not_in_source", pages=len(seen))
    for number, text in enumerate(seen, 1):
        start = text.find(quote) if page in (None, number) else -1
        if start >= 0:
            return number, start, start + len(quote)
    if quote in "".join(seen) and not any(quote in text for text in seen):
        raise Refusal("quote_spans_pages")
    raise Refusal("quote_not_found")


def resolve(proposed, sources):
    """A proposed citation `{source, quote, stance, part, page}` as it is stored, its quote included."""
    source = sources.get(proposed["source"])
    if source is None:
        raise Refusal("unknown_source")
    if proposed["stance"] not in STANCES:
        raise Refusal("unknown_stance", source=source.id)
    try:
        page, start, end = find(source.pages, proposed["quote"], proposed.get("page"))
    except Refusal as refusal:
        raise Refusal(refusal.code, **dict(refusal.detail, source=source.id))
    return {"source": source.id, "page": page, "quote": proposed["quote"], "start": start, "end": end,
            "span_sha256": digest(proposed["quote"]), "stance": proposed["stance"], "part": proposed.get("part")}


def for_store(citation, role_only):
    """A resolved citation as the store keeps it: without its quote in a role-only run."""
    return dict(citation, quote=None) if role_only else citation


def check_span(citation, pages):
    """The span a stored citation names, read again from the pages; refused when it is not what was cited."""
    if not 1 <= citation["page"] <= len(pages):
        raise Refusal("page_not_in_source", source=citation["source"], pages=len(pages))
    span = wrap.unwrapped_text(pages[citation["page"] - 1])[citation["start"]:citation["end"]]
    if digest(span) != citation["span_sha256"] or citation["quote"] not in (None, span):
        raise Refusal("span_changed", source=citation["source"], page=citation["page"])
    return span


def cited_pages(citations):
    """The (source, page) pairs these citations stand on, each once, in order."""
    return list(dict.fromkeys((citation["source"], citation["page"]) for citation in citations))


def unread_pages(citations, reads, token):
    """The cited pages this token has not read. `reads` are bodies of `read` events."""
    seen = {(read["source"], read["page"]) for read in reads if read["token"] == token}
    return [pair for pair in cited_pages(citations) if pair not in seen]


def check_examined(citations, reads, token, any_source=True):
    """Whether this token may say "examined, no challenge" of a finding with these citations (TM-3).

    Every cited page has to be read by it; and it has to have read something, unless the run has no source at all.
    """
    left = unread_pages(citations, reads, token)
    if left:
        raise Refusal("cited_page_not_read", source=left[0][0], page=left[0][1], count=len(left))
    if any_source and not any(read["token"] == token for read in reads):
        raise Refusal("nothing_read")
