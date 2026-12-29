"""The laser check: plain arithmetic on lines read from a model, in millimetres (design 4.3).

An object is `{"id", "layer", "by_layer", "parts": [...]}`. A part is `{"line": [p, q]}`, `{"arc": [centre, radius, start, middle, end]}` or
`{"circle": [centre, radius]}`; a point is `[x, y, z]`. The rules name objects by id; `telling.py` turns the answer into words.

DUPLICATES. Straight parts that overlap by more than TOL, and arcs or circles that are the same in either direction. An object may be left out of the
cleaned copy only when every part of it lies on the parts of ONE object that stays, on the same layer. Anything less is `overlap`, for the
person to fix: a partial overlap has no safe half, and the same line on two layers may be meant.
"""
import math

TOL = 0.01
MOST = 20000
KINDS = ("duplicate", "overlap", "too_short", "not_flat", "open", "by_hand", "too_big")


def far(p, q):
    return math.sqrt(sum((a - b) ** 2 for a, b in zip(p, q)))


def ends(part):
    if "line" in part:
        return part["line"]
    return [part["arc"][2], part["arc"][4]] if "arc" in part else []


def points(part):
    """Points that bound the part: a circle's four sides, an arc's ends, middle and the sides it passes."""
    if "line" in part:
        return part["line"]
    centre, radius = (part.get("circle") or part["arc"])[:2]
    sides = [[centre[0] + dx * radius, centre[1] + dy * radius, centre[2]] for dx, dy in ((1, 0), (0, 1), (-1, 0), (0, -1))]
    if "circle" in part:
        return sides
    start, middle, end = part["arc"][2:]
    return [start, middle, end] + [s for s in sides if _passes(centre, start, middle, end, s)]


def _passes(centre, start, middle, end, side):
    """Does the arc from start through middle to end pass `side` (flat arcs)?"""
    def turn(p):
        return math.atan2(p[1] - centre[1], p[0] - centre[0])
    a = turn(start)
    m, e, s = ((turn(p) - a) % (2 * math.pi) for p in (middle, end, side))
    return s <= e if m <= e else s >= e


def length(part):
    if "line" in part:
        return far(*part["line"])
    if "circle" in part:
        return 2 * math.pi * part["circle"][1]
    centre, radius, start, middle, end = part["arc"]
    half = [2 * radius * math.asin(min(1.0, far(p, q) / (2 * radius))) if radius else 0.0 for p, q in ((start, middle), (middle, end))]
    return sum(half)


def overlap(a, b):
    """How `b` lies on `a`: "all", "some" or None."""
    if "line" in a and "line" in b:
        return _on_line(a["line"], b["line"])
    if "circle" in a and "circle" in b:
        (p, r), (q, s) = a["circle"], b["circle"]
        return "all" if far(p, q) <= TOL and abs(r - s) <= TOL else None
    if "arc" in a and "arc" in b:
        x, y = a["arc"], b["arc"]
        if far(x[0], y[0]) > TOL or abs(x[1] - y[1]) > TOL or far(x[3], y[3]) > TOL:
            return None
        same = far(x[2], y[2]) <= TOL and far(x[4], y[4]) <= TOL
        return "all" if same or (far(x[2], y[4]) <= TOL and far(x[4], y[2]) <= TOL) else None
    return None


def _on_line(a, b):
    size = far(*a)
    if size <= TOL or far(*b) <= TOL:
        return None
    along = [(q - p) / size for p, q in zip(*a)]
    spots = []
    for point in b:
        t = sum((x - p) * d for x, p, d in zip(point, a[0], along))
        if far(point, [p + t * d for p, d in zip(a[0], along)]) > TOL:
            return None if not _crosses_flat(a, b) else "some"
        spots.append(t)
    low, high = min(spots), max(spots)
    if min(high, size) - max(low, 0.0) <= TOL:
        return None
    return "all" if low >= -TOL and high <= size + TOL else "some"


def _crosses_flat(a, b):
    """A long `b` over a short `a`: measured the other way round, so a tiny angle on a long line is not called an overlap."""
    size = far(*b)
    if size <= far(*a):
        return False
    along = [(q - p) / size for p, q in zip(*b)]
    spots = []
    for point in a:
        t = sum((x - p) * d for x, p, d in zip(point, b[0], along))
        if far(point, [p + t * d for p, d in zip(b[0], along)]) > TOL:
            return False
        spots.append(t)
    return min(max(spots), size) - max(min(spots), 0.0) > TOL


def _touching(objects):
    """[(i, j, m, n)] pairs of parts of different objects whose boxes meet, by a sweep from left to right."""
    boxes = []
    for i, o in enumerate(objects):
        for m, part in enumerate(o["parts"]):
            got = points(part)
            low, high = [min(p[k] for p in got) - TOL for k in (0, 1)], [max(p[k] for p in got) + TOL for k in (0, 1)]
            boxes.append((low[0], high[0], low[1], high[1], i, m))
    boxes.sort()
    live, out = [], []
    for box in boxes:
        live = [b for b in live if b[1] >= box[0]]
        out += [(b[4], box[4], b[5], box[5]) for b in live if b[4] != box[4] and b[2] <= box[3] and box[2] <= b[3]]
        live.append(box)
    return out


def repeats(objects):
    """({ids to leave out}, {ids that overlap and stay}). `objects` keep their order: the earlier of two equals stays."""
    on = {}
    for i, j, m, n in _touching(objects):
        for a, b, x, y in ((i, j, m, n), (j, i, n, m)):
            how = overlap(objects[a]["parts"][x], objects[b]["parts"][y])
            if how:
                on.setdefault(b, {}).setdefault(a, {}).setdefault(how, set()).add(y)
    covered = {b: [a for a, how in hosts.items() if len(how.get("all", ())) == len(objects[b]["parts"]) and
                   objects[a]["layer"] == objects[b]["layer"]] for b, hosts in on.items()}
    out = set()
    for b in sorted(covered, key=lambda k: (sum(length(p) for p in objects[k]["parts"]), -k)):
        if any(a not in out for a in covered[b]):
            out.add(b)
    left = {b for b, hosts in on.items() if b not in out and any(a not in out for a in hosts)}
    return {objects[i]["id"] for i in out}, {objects[i]["id"] for i in left}


def loose(objects):
    """Ids of objects with an end that meets no other end within TOL."""
    spots = [(p, i) for i, o in enumerate(objects) for part in o["parts"] for p in ends(part) if length(part) > TOL]
    cells = {}
    for k, (p, _) in enumerate(spots):
        cells.setdefault(tuple(math.floor(c / (2 * TOL)) for c in p), []).append(k)
    out = set()
    for k, (p, i) in enumerate(spots):
        cell = tuple(math.floor(c / (2 * TOL)) for c in p)
        near = (n for dx in (-1, 0, 1) for dy in (-1, 0, 1) for dz in (-1, 0, 1)
                for n in cells.get((cell[0] + dx, cell[1] + dy, cell[2] + dz), ()))
        if not any(n != k and far(p, spots[n][0]) <= TOL for n in near):
            out.add(objects[i]["id"])
    return out


def extent(objects):
    """(width, height) of everything, or None."""
    got = [p for o in objects for part in o["parts"] for p in points(part)]
    return tuple(max(p[k] for p in got) - min(p[k] for p in got) for k in (0, 1)) if got else None


def fits(size, bed):
    """Either way round on the bed."""
    return any(size[0] <= w + TOL and size[1] <= h + TOL for w, h in (bed, bed[::-1]))


def check(objects, cut_layers, bed):
    """{rule: [ids]} plus `size` (of the cut layers) and `leave_out` (the ids the cleaned copy does without)."""
    short = {o["id"] for o in objects if all(length(p) < TOL for p in o["parts"])}
    rest = [o for o in objects if o["id"] not in short]
    twice, over = repeats(rest)
    cut = [o for o in rest if o["layer"] in cut_layers]
    size = extent(cut)
    found = {
        "duplicate": twice, "overlap": over, "too_short": short,
        "not_flat": {o["id"] for o in objects if any(abs(p[2]) > TOL for part in o["parts"] for p in points(part))},
        "open": loose([o for o in cut if o["id"] not in twice]),
        "by_hand": {o["id"] for o in objects if not o["by_layer"]},
        "too_big": {o["id"] for o in cut} if size and bed and not fits(size, bed) else set(),
    }
    order = [o["id"] for o in objects]
    got = {rule: [i for i in order if i in found[rule]] for rule in KINDS}
    got.update(size=size, leave_out=[i for i in order if i in twice or i in short])
    return got
