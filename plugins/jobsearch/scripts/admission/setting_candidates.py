"""setting_candidates: a CONTESTED work setting is screened once per candidate setting (jobsearch 0.96.0, dev 1118;
docs/design-jobsearch-0.96.0.md 2D).

A posting whose own words name two settings ("Remote or hybrid") has `location.type: unresolved`, and `profile._screen_comp` used to
answer UNRESOLVED-SETTING without looking at the pay: ask the employer, whatever the band. That is right while ANY candidate
could pass. It is wrong when every one cannot: a band whose top is under the remote floor AND under the hybrid floor is below the
floor whichever setting the employer meant, and a role whose only affordable setting is one the person cannot reach is no better.
The candidates are the words the declared setting carries (`_setting_words.candidates`, the vocabulary `type_from_setting` reads),
and each is screened AS IF it were the stated type:

  * every candidate FAILS, on comp (`BELOW-FLOOR` under that setting's floor) or on location (the geography verdict `out` or
    `outside-radius` for that setting) -> `removal` returns the detail of a BELOW-FLOOR verdict, each candidate's reason in it;
  * at least one candidate passes, or is held (NEEDS-COMMUTE-CHECK, an `unknown` geography verdict, a pay nobody captured) ->
    `removal` returns None and the caller answers UNRESOLVED-SETTING as before: keep, ask the employer;
  * the declared text names fewer than two settings -> None: there is nothing to enumerate, and a guess is never made.

`geo` answers the same question for the geography rule (`screen_rules`): the best candidate decides, so a contested role is no
longer removed on geography when only ONE candidate failed (the triage's case B). Where several hubs are stored on
`location.primary` is UNDETERMINED: a place the table cannot read is a hold, never a fail.

Pure. It takes the screen and the geography module as arguments (`profile` and `geo_screen` import each other, and a package module
imports neither an entry point nor a cycle), so a test drives it with stand-ins."""

import _setting_words

UNRESOLVED_TEXT = ("the posting declares a contested work setting%s — the answer selects which comp "
                   "floor applies, so NO tier is picked. ASK THE EMPLOYER which setting governs, then "
                   "record the answer in location.type. This role needs an answer; it is NOT screened "
                   "and must not quietly drop out.")


def unresolved_detail(declared):
    """The UNRESOLVED-SETTING sentence (what `_screen_comp` has always said), naming the posting's own words when it has them."""
    return UNRESOLVED_TEXT % (" (verbatim: %r)" % declared if declared else "")


def removal(loc, geo, profile, table, comp_for, below, hold):
    """The BELOW-FLOOR detail when EVERY candidate setting of the contested `loc` fails, else None (module docstring).
    `comp_for(setting)` is `(verdict, detail)` of the comp screen with `location.type` set to `setting`; `below` is the BELOW-FLOOR
    verdict and `hold` NEEDS-COMMUTE-CHECK (the place is not known, so the candidate is a hold whatever the geography says); `geo` is
    `geo_screen` (its `screen`, `OUT` and `OUTSIDE_RADIUS`)."""
    cands = _setting_words.candidates(loc.get("declared"))
    if len(cands) < 2:
        return None
    reasons = []
    for setting in cands:
        verdict, detail = comp_for(setting)
        if verdict == hold:
            return None                       # the place is not known: nothing can be said of this candidate
        if verdict == below:
            reasons.append("%s %s" % (setting, detail))
            continue
        gverdict, gline, _d = geo.screen(loc.get("primary") or "", profile, work_type=setting, table=table, loc_obj=dict(loc, type=setting))
        if gverdict not in (geo.OUT, geo.OUTSIDE_RADIUS):
            return None                       # this candidate could pass, or it is a hold: the employer is asked
        reasons.append("%s %s" % (setting, gline))
    return "(every candidate setting fails: %s)" % "; ".join(reasons)


def geo(loc, profile, geo_mod, table):
    """`(verdict, line, detail)` of the geography rule for a contested `loc`, judged per candidate setting, or None when `loc` is not
    contested over two or more settings (the caller keeps today's single call). A candidate that passes decides (a hold, an `unknown`
    verdict, only when none passes); when every candidate fails the first one speaks. `geo_mod` is `geo_screen`."""
    cands = _setting_words.candidates(loc.get("declared")) if loc.get("type") == "unresolved" else ()
    if len(cands) < 2:
        return None
    got = [(s,) + tuple(geo_mod.screen(loc.get("primary") or "", profile, work_type=s, table=table, loc_obj=dict(loc, type=s))) for s in cands]
    live = [g for g in got if g[1] not in (geo_mod.OUT, geo_mod.OUTSIDE_RADIUS)]
    pick = next((g for g in live if g[1] != geo_mod.UNKNOWN), None) or (live[0] if live else got[0])
    how = "every candidate setting fails" if not live else "the best of the candidate settings"
    return pick[1], "%s -- screened as %s (%s: %s)" % (pick[2], pick[0], how, ", ".join(cands)), pick[3]


SETTINGS = ("remote", "hybrid", "onsite", "relocation", "unresolved")      # the `location.type` words `geo_screen.screen` takes as `work_type`


def verdict(loc, profile, geo_mod, table=None):
    """`(verdict, line, detail)` of the geography rule for one role's `location` object `loc`, by the screen's own path: `geo` for a contested
    setting, else one `geo_mod.screen` call with the stated type. `profile.screen_rules`, the first look, the feed poller and the dashboard
    card all call it (jobsearch 0.99.0, dev 1164: a `targets.local_titles` match depends on this verdict, so every reader must get the same one)."""
    ltype = loc.get("type")
    return geo(loc, profile, geo_mod, table) or geo_mod.screen(loc.get("primary") or "", profile, work_type=ltype if ltype in SETTINGS else None,
                                                               table=table, loc_obj=loc)

