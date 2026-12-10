"""local_titles: `targets.local_titles`, titles that count only when the role is within commute (jobsearch 0.99.0; dev 1164, public 347).

    THE RULE    a title matches when it matches `targets.titles`, OR it matches a `targets.local_titles` entry AND the role's geography verdict
                is `commute` (`geo_screen.COMMUTE`, the plugin's one definition of "nearby"). Every other verdict (remote, affirmative,
                relocation-ok, outside-radius, out, unknown) never lets a local title match. Design: `plugins/jobsearch/docs/design-local-titles.md`.
    ONE READER  this module is the only code that reads the key (`entries`); `tests/test_local_titles_readers.py` (`TestInventory`) fails on
                any other access in the shipped scripts.
    UNSET       absent, null or [] is today's behaviour: `entries` is [], `keys` adds nothing to `profile.title_keys`, `lines` prints nothing.
    UNREADABLE  a value that is not a list of non-empty strings is a validation problem (`problems`), read as absent, and said (`notice`).
    INERT       local titles with no commute anchor can never match; `notice` says so wherever the titles are printed.

The matcher is `profile._matching_target` and the verdict comes from `admission/setting_candidates.verdict`, both passed in by the caller:
a package module imports no entry point (G5). Pure; Python 3.9+, standard library only."""

KEY = "local_titles"
COMMUTE = "commute"        # `geo_screen.COMMUTE`, held equal by tests/test_local_titles_readers.py
SETTINGS = ("remote", "hybrid", "onsite")


def _targets(profile):
    targets = profile.get("targets") if isinstance(profile, dict) else None
    return targets if isinstance(targets, dict) else {}


def _anchors(profile):
    geo = profile.get("geography") if isinstance(profile, dict) else None
    anchors = geo.get("commute_anchors") if isinstance(geo, dict) else None
    return anchors if isinstance(anchors, list) else []


def problems(targets):
    """The validation problems of a `targets` table's `local_titles` (`targets` None or not a mapping: none). Absent or null: none."""
    value = targets.get(KEY) if isinstance(targets, dict) else None
    if value is None:
        return []
    if not isinstance(value, list):
        return ["config.json targets.local_titles must be a list of titles, got %s" % type(value).__name__]
    bad = [i for i, t in enumerate(value) if not isinstance(t, str) or not t.strip()]
    return ["config.json targets.local_titles[%d] must be a non-empty title" % i for i in bad]


def entries(profile):
    """The stripped local titles of a loaded profile or config, in order; [] when unset or unreadable."""
    raw = _targets(profile).get(KEY)
    if not isinstance(raw, list) or problems({KEY: raw}):
        return []
    return [t.strip() for t in raw]


def match(title, profile, verdict, matcher):
    """The `targets.local_titles` entry `title` matches when `verdict` is commute, else None. `matcher(title, configured)` is
    `profile._matching_target`."""
    if verdict != COMMUTE:
        return None
    configured = entries(profile)
    return matcher(title, configured) if configured else None


def keys(profile):
    """What `profile.title_keys` adds to its hash: the entries and the commute anchors when local titles are set (moving an anchor then
    changes which roles match), else nothing, so an unset key leaves every stored hash as it was."""
    got = entries(profile)
    return {"local": got, "anchors": _anchors(profile)} if got else {}


def stored_geo(opp):
    """The geography verdict of a role's STORED screen (`screen.rules.geo`), or None."""
    sc = opp.get("screen") if isinstance(opp, dict) else None
    rules = sc.get("rules") if isinstance(sc, dict) else None
    return rules.get("geo") if isinstance(rules, dict) else None


def notice(profile):
    """One sentence when the key is set but cannot be used, else None: unreadable (the problem named) or inert (no commute anchor)."""
    bad = problems(_targets(profile))
    if bad:
        return "local titles: unreadable (%s), so none is used" % "; ".join(bad)
    if entries(profile) and not _anchors(profile):
        return "local titles: set, but there is no commute anchor (geography.commute_anchors), so they match nothing"
    return None


def lines(profile):
    """The summary lines `profile.py` prints under the titles (the sweepers read them): the local titles when set, and `notice`."""
    got, note = entries(profile), notice(profile)
    out = ["local titles: %s (only when the role is within commute)" % "; ".join(got)] if got else []
    return out + ([note] if note else [])


def work_type(setting):
    """A feed posting's `setting` slot as a `location.type`: `remote`, `hybrid` or `onsite` (any case; `on-site` and `On Site` included),
    else None (not stated: the geography rule infers it from the place, as the screen does for a card with no type)."""
    word = "".join(ch for ch in str(setting or "").lower() if ch.isalpha())
    return word if word in SETTINGS else None


def selects(posting, profile, verdict, matcher):
    """The local title a feed posting (`{"title", "location", "setting"}`) is selected for, else None: only when local titles are set, the
    title matches one, and `verdict(loc)` (`setting_candidates.verdict`, the screen's own path) judges the posting's place and stated
    setting `commute`, so the poller does not capture a role the screen then judges NO-MATCH (dev #751: selection and screen agree)."""
    configured = entries(profile)
    title = posting.get("title") or ""
    if not configured or not matcher(title, configured):
        return None
    loc = {"primary": posting.get("location") or ""}
    if work_type(posting.get("setting")):
        loc["type"] = work_type(posting.get("setting"))
    return match(title, profile, verdict(loc)[0], matcher)


def extra(titles, geos, local):
    """The local titles a search plan adds, crossed with the `local` geography only: those not already in `titles` (case and spacing folded,
    as `query_plan.pair_key` folds them), once each, in order; none when `local` is not one of `geos`. The LinkedIn plan, its coverage line,
    the connector queries and the board batch size all count these, so they agree on the number of pairs."""
    if "local" not in geos:
        return []
    fold = lambda t: " ".join(str(t or "").casefold().split())      # noqa: E731
    seen, out = {fold(t) for t in titles}, []
    for t in local or ():
        if fold(t) and fold(t) not in seen:
            seen.add(fold(t))
            out.append(t)
    return out

