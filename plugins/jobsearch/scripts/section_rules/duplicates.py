"""duplicates: open asks that repeat each other, ONE entry per cluster (dev #1248 / public #352).

Two asks repeat each other when their title keywords share at least `MIN_SHARED` words and `MIN_RATIO` of the shorter
set. A cluster is a connected component of that relation, so N same-titled asks are one entry with a count and not
N(N-1)/2 lines. Two rows the engine minted are never a pair: their producer already keys them apart (every
possible-duplicate-role ask has the same title on purpose). Capability module of `check_sections.py`.
Python 3.9+, standard library only."""

from section_rules.engine_ids import is_engine_ask

MIN_SHARED, MIN_RATIO = 2, 0.6
MAX_IDS, MAX_WORDS = 3, 8
KIND = "DUPLICATE ASKS"


def shared(left, right):
    """The keywords two sets share when that is enough to call them one subject, else an empty set."""
    if not left or not right:
        return set()
    overlap = left & right
    if len(overlap) >= MIN_SHARED and len(overlap) >= min(len(left), len(right)) * MIN_RATIO:
        return overlap
    return set()


def clusters(ask_keys):
    """`[(members, words)]` for `ask_keys`, a list of `(ask, keywords)`: each connected component of two or more, its
    members in file order, `words` every keyword a pair inside it shared."""
    engine = [is_engine_ask(a.get("id")) for a, _k in ask_keys]
    parent = list(range(len(ask_keys)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    pairs = []
    for i, (_ai, ki) in enumerate(ask_keys):
        for j in range(i + 1, len(ask_keys)):
            if engine[i] and engine[j]:
                continue
            words = shared(ki, ask_keys[j][1])
            if words:
                pairs.append((i, words))
                parent[root(j)] = root(i)
    members, found = {}, {}
    for i, (ask, _k) in enumerate(ask_keys):
        members.setdefault(root(i), []).append(ask)
    for i, words in pairs:
        found.setdefault(root(i), set()).update(words)
    return [(rows, found[r]) for r, rows in members.items() if r in found]


def problems(ask_keys):
    """`check_sections.py`'s problem tuples `(kind, where, title, why)`, one per cluster."""
    out = []
    for rows, words in clusters(ask_keys):
        ids = ["asks[%s]" % a.get("id", "?") for a in rows]
        if len(rows) == 2:
            where = " vs ".join(ids)
            title = "  ||  ".join(str(a.get("title") or "")[:44] for a in rows)
        else:
            more = len(rows) - MAX_IDS
            where = "%d asks: %s%s" % (len(rows), ", ".join(ids[:MAX_IDS]), " and %d more" % more if more > 0 else "")
            title = str(rows[0].get("title") or "")[:90]
        named = sorted(words)
        extra = " and %d more" % (len(named) - MAX_WORDS) if len(named) > MAX_WORDS else ""
        out.append((KIND, where, title, "One item, one row. Shared: " + ", ".join(named[:MAX_WORDS]) + extra))
    return out
