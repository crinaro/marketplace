"""human: which of the mail a sweep examined is a PERSON WRITING TO THE SEARCH, and where it belongs (jobsearch 0.97.0, dev 1135 and dev 1140;
docs/design-jobsearch-0.97.0.md 3.7 and 4.3).

`people_mail.py` reads each mailbox's examined window and hands every message to `decide`; this module answers with a `Decision`: the class
(`mailparts/_classes.classify`), whether the message is STORED, the join that placed it and the row's anchors. It reads no file and writes none:
the caller builds a `World` from the rows it loaded and owns the store write, so the four cells below are testable on plain dicts.

THE FOUR CELLS (design 3.7; dev 1140 and dev 1135 (A) are opposite errors of one classifier):

  sender's domain        automated acknowledgement                        a person writing
  a known relay          receipt, by the domain                           receipt, UNLESS it joins by thread to a stored outbound message AND
                                                                          the domain is the ONLY receipt signal: then human, `join: thread`,
                                                                          `sender_class: unverified`, stored
  not a known relay      receipt when a no-reply part, a status phrase    human; stored when it joins by address, by thread from the company's
                         or `Auto-Submitted` fires. None fires: human,    own domain, or by company domain. Joined only by thread from another
                         and a thread-only join from another domain is    domain: `unverified sender class`, counted, named, NOT stored
                         `unverified sender class`

JOINS, in this order, first to place the message wins (`JOINS` is a closed table, one row per join, so a later join is one more branch):
`address` (the From address is a stored person's `email`), `thread` (the subject, less its `Re:`s, is the subject of a stored outbound message to
a person: OURS, the store holds no Message-ID, so the subject is the thread key), `company-domain` (the sender's domain equals or is a subdomain of
a company's `domain` where that company has a live role). A consumer-mail domain and a relay domain are never a join key, a company with no
`domain` has no company-domain join (the unlinked line says so), and a company `domain` that two or more unrelated stored people write from is
refused as a key, once, in words. A human message that joins nothing is counted and named and never stored: the engine does not copy a person's
unrelated mail into the profile, EXCEPT cold job mail (design 14.1, dev #1143 (Q4)): the message of a stranger that is job-related (`_classes.is_job_related`: recruiter context only, a phrase
of `RECRUITER_PHRASES` or a link to a `JOB_HOSTS` host; no single word counts), carries no bulk signal and is not `unverified sender class` is STORED with `join: cold` and no person, and a question is asked about its sender once per address (unless that
address was ignored). The sender's own consumer-mail domain is allowed there (a recruiter writes from a personal address); `World.ignored` and `World.open_asked`,
read from the `asks` rows, decide whether a second message from the same sender is a new question or only more of the first.

Pure functions over dicts and strings. Capability module of people_mail.py and reconcile.py. Python 3.9+, standard library only."""

import re

import mail_connectors as MC
from mailparts import _classes as C
from reach import asks as RA

COUNT_KEYS = ("examined", "human", "stored", "unlinked", "unverified", "receipt", "alert", "meeting", "other")
BASES = ("imap-window", "connector-bundle")
STORED, UNLINKED, UNVERIFIED = "stored", "unlinked", "unverified"


class Decision(object):
    """What `decide` concluded about one message. `kind` is its class (`_classes.CLASSES`); `fate` is `stored`, `unlinked` or `unverified` for a
    human message and None for any other class; `join` and `sender_class` are the row fields (`_classes.JOINS`, `_classes.UNVERIFIED`);
    `person_id`, `opp_id` and `channel_id` are the row's anchors; `note` is a sentence a printed line may carry (why it did not store, or a
    refused key); `company` names the company a missing `domain` kept it from joining."""

    def __init__(self, kind, fate=None, join=None, sender_class=None, person_id=None, opp_id=None, channel_id=None, note=None, company=None):
        self.kind, self.fate, self.join, self.sender_class = kind, fate, join, sender_class
        self.person_id, self.opp_id, self.channel_id, self.note, self.company = person_id, opp_id, channel_id, note, company


def _sighted(opp):
    return max((str(s.get("seen_on") or "") for s in opp.get("sightings") or () if isinstance(s, dict)), default="")


def _norm(text):
    return re.sub(r"[^a-z0-9]+", "", str(text or "").lower())


class World(object):
    """The rows a decision reads, indexed once: stored people by address, companies and their live roles, the stored outbound messages by thread
    key. Build it with `build_world`."""

    def __init__(self, people, companies, opps, apps, involvements, messages, relay_domains, ended, asks=()):
        self.relay = list(relay_domains)
        self.open_asked, self.ignored = RA.asked_addresses(asks)
        self.by_email, self.people = {}, {}
        for p in people:
            if p.get("status") == "merged" or not p.get("id"):
                continue
            self.people[p["id"]] = p
            email = str(p.get("email") or "").strip().lower()
            if "@" in email:
                self.by_email.setdefault(email, []).append(p)
        apps_by_opp = {}
        for a in apps:
            apps_by_opp.setdefault(a.get("opp_id"), []).append(a)
        self.opps = {o["id"]: o for o in opps if o.get("id")}
        self.live = {oid: o for oid, o in self.opps.items() if not o.get("duplicate_of") and ended(o, apps_by_opp.get(oid, [])) is None}
        self.companies = {c["id"]: c for c in companies if c.get("id")}
        self.invs = list(involvements)
        self.outbound = {}
        for m in messages:
            if m.get("direction") == "outbound" and m.get("person_id") and m.get("subject"):
                self.outbound.setdefault(C.thread_key(m["subject"]), []).append(m)
        self._refused = {}

    def live_role(self, oid):
        return self.live.get(oid)

    def company_of_opp(self, oid):
        return self.companies.get((self.opps.get(oid) or {}).get("company_id"))

    def role_of_person(self, pid):
        """`(opp_id, channel_id)` of the person's newest live involvement, else the newest involvement's channel, else `(None, None)`."""
        mine = [i for i in self.invs if i.get("person_id") == pid]
        live = sorted((i for i in mine if i.get("opp_id") in self.live), key=lambda i: (_sighted(self.live[i["opp_id"]]), i["opp_id"]), reverse=True)
        if live:
            return live[0]["opp_id"], None
        chan = [i for i in mine if i.get("channel_id") and not i.get("opp_id")]
        return (None, chan[0]["channel_id"]) if chan else (None, None)

    def refused_key(self, company):
        """A sentence when `company`'s `domain` may not be a join key, else None: a consumer-mail domain, a relay domain, or a domain two or more
        stored people of OTHER companies write from (a platform, not an employer)."""
        dom = str(company.get("domain") or "").strip().lower()
        if not dom:
            return None
        if C.is_consumer_domain(dom):
            return "company domain %s is a consumer-mail domain, so it is not used to join mail to %s" % (dom, company.get("name") or company.get("id"))
        if any(C.covers(dom, r) or C.covers(r, dom) for r in self.relay):
            return "company domain %s is an application-system relay domain, so it is not used to join mail to %s" % (dom, company.get("name") or company.get("id"))
        if company["id"] not in self._refused:
            strangers = {p["id"] for p in self.people.values() if p.get("company_id") != company["id"] and C.covers(C.domain_of(p.get("email")), dom)}
            self._refused[company["id"]] = len(strangers) >= 2
        if self._refused[company["id"]]:
            return "company domain %s is used by two or more unrelated people on file, so it is not used to join mail to %s" % (
                dom, company.get("name") or company.get("id"))
        return None

    def needs_ask(self, addr):
        """True when a cold message from `addr` raises a new-contact ask: none is open for that address and none was resolved `ignored`."""
        return bool(addr) and addr not in self.open_asked and addr not in self.ignored

    def note_asked(self, addr):
        """Record that this run raised the ask for `addr`, so a second message from it in the same window raises none."""
        self.open_asked.add(addr)

    def thread_matches(self, subject, sent_day):
        """The stored outbound messages to a person on this subject's thread, dated on or before `sent_day`. An empty key joins nothing."""
        key = C.thread_key(subject)
        return [m for m in self.outbound.get(key, ()) if key and (not sent_day or str(m.get("sent_on") or "")[:10] <= sent_day)
                and m.get("person_id") in self.people]


def build_world(people, companies, opps, apps, involvements, messages, relay_domains, ended, asks=()):
    """A `World` over the loaded store rows (each a list of dicts) and the relay domains (configured and derived). `ended(opp, apps)` is
    `pursuits.app_endings.ended_because`, passed in so this module imports no other package: it returns None for a live role. `asks` are the `asks` rows
    (the new-contact ones say which senders were asked about and which were ignored)."""
    return World(people, companies, opps, apps, involvements, messages, relay_domains, ended, asks)


def _cold(world, msg, addr):
    """True when an unjoined human message is cold job mail (design 14.1; dev #1143 review item 2): job-related (recruiter context, a closed phrase or a link to a job host, in the subject or the first 2,000 characters; `_classes.is_job_related`; dev #1143 second review item 2), no bulk signal (`msg["bulk"]`,
    set by the reader from `List-Unsubscribe` and `Precedence`), and its sender not ignored."""
    return bool(addr) and addr not in world.ignored and not msg.get("bulk") and C.is_job_related(msg.get("subject"), msg.get("body"))


def _domain_ok(world, domain, out_row):
    """True when `domain` belongs to the thread's counterpart: the company of the role the stored outbound message is on, or of its person, owns
    it, or the person's own address is on it."""
    person = world.people.get(out_row.get("person_id")) or {}
    for co in (world.company_of_opp(out_row.get("opp_id")), world.companies.get(person.get("company_id"))):
        if co and not world.refused_key(co) and C.covers(domain, co.get("domain")):
            return True
    return bool(domain) and domain == C.domain_of(person.get("email"))


def _address_join(world, addr):
    people = world.by_email.get(addr, [])
    if len(people) != 1:
        return None
    pid = people[0]["id"]
    opp, chan = world.role_of_person(pid)
    return Decision(C.HUMAN, STORED, "address", None, pid, opp, chan)


def _thread_join(world, msg, day, domain):
    """`(Decision, verified)` for a thread join, or None. `verified` says the sender's domain belongs to the thread's counterpart."""
    found = world.thread_matches(msg.get("subject"), day)
    if not found:
        return None
    out = sorted(found, key=lambda m: str(m.get("sent_on") or ""))[-1]
    ok = any(_domain_ok(world, domain, m) for m in found)
    return Decision(C.HUMAN, STORED if ok else UNVERIFIED, "thread", None, out.get("person_id"), out.get("opp_id"), out.get("channel_id")), ok


def _company_join(world, domain):
    """`(Decision, notes)`: the company-domain join for `domain` (its newest live role), and the refusals met on the way."""
    notes, hits = [], []
    for co in world.companies.values():
        if not co.get("domain") or not C.covers(domain, co["domain"]):
            continue
        why = world.refused_key(co)
        if why:
            notes.append(why)
            continue
        roles = [o for o in world.live.values() if o.get("company_id") == co["id"]]
        if roles:
            hits.append(sorted(roles, key=lambda o: (_sighted(o), o["id"]))[-1])
    if hits:
        best = sorted(hits, key=lambda o: (_sighted(o), o["id"]))[-1]
        return Decision(C.HUMAN, STORED, "company-domain", None, None, best["id"]), notes
    return None, notes


def _missing_domain(world, domain):
    """The name of a company with a live role and NO `domain` whose name the sender's domain looks like, else None (OURS: a first-label
    match). It makes the unlinked line say what to add."""
    label = _norm(domain.split(".")[0]) if domain else ""
    if len(label) < 4:
        return None
    for co in world.companies.values():
        if co.get("domain") or not any(o.get("company_id") == co["id"] for o in world.live.values()):
            continue
        name = _norm(co.get("name"))
        if name and (name.startswith(label) or label in name):
            return co.get("name") or co["id"]
    return None


def decide(msg, ctx, world, day=None):
    """The `Decision` for one message. `msg` carries `from`, `subject`, `body`, `auto_submitted` and `has_calendar` (`_classes.classify`);
    `day` is its date as `YYYY-MM-DD`, or None."""
    kind, sig = C.classify(msg, ctx)
    addr = C.address_of(msg.get("from"))
    domain = C.domain_of(addr)
    if kind == C.RECEIPT:
        if sig == frozenset((C.RELAY,)):
            tj = _thread_join(world, msg, day, domain)
            if tj is not None:                                    # cell B: a person writing through a relay, on a thread we started
                d = tj[0]
                d.fate, d.sender_class = STORED, C.UNVERIFIED
                return d
        return Decision(C.RECEIPT)
    if kind != C.HUMAN:
        return Decision(kind)
    hit = _address_join(world, addr)
    if hit is not None:
        return hit
    tj = _thread_join(world, msg, day, domain)
    if tj is not None and tj[1]:
        return tj[0]
    co, notes = _company_join(world, domain)
    if co is not None:
        co.note = "; ".join(notes) or None
        return co
    if tj is not None:                                            # cell C: a thread, from a domain that is not its counterpart's
        tj[0].note = "joined only by thread, from %s, which is not the domain of the company or person it is on" % domain
        return tj[0]
    if _cold(world, msg, addr):                                   # dev #1143 (Q4): job mail from a stranger is kept, with a question about the sender
        return Decision(C.HUMAN, STORED, C.COLD, note="; ".join(notes) or None)
    return Decision(C.HUMAN, UNLINKED, note="; ".join(notes) or None, company=_missing_domain(world, domain))


def tally(decisions):
    """The `counts` of `COUNT_KEYS` for `decisions` (one per examined message), without `basis`. `stored + unlinked + unverified == human`."""
    out = dict((k, 0) for k in COUNT_KEYS)
    for d in decisions:
        out["examined"] += 1
        if d.kind == C.HUMAN or d.fate:
            out["human"] += 1
            out[d.fate if d.fate else UNLINKED] += 1
            if d.fate == STORED and d.join == C.COLD:
                out["cold"] = out.get("cold", 0) + 1                   # optional, a subset of `stored`: present only when a cold message was stored
        else:
            out[d.kind] += 1
    return out


def unverified_line(addr):
    """The line that names an unverified sender and both ways to settle it (design 3.7)."""
    return ("1 message not classed (unverified sender class): %s -- add its domain to ats.receipt_sender_domains if it is a relay, "
            "or record.py person add ... --email %s if it is a person" % (addr, addr))


def unlinked_line(names, missing):
    """The line for human mail that joined nothing: counted and named, never stored. `missing` is the company names whose `domain` is not on file."""
    out = ("%d message%s from people not linked to your search: %s; record.py person add ... links one"
           % (len(names), "" if len(names) == 1 else "s", ", ".join(names)))
    return out + "".join("; no mail domain on file for %s (/jobsearch:sourcing adds it)" % m for m in missing)


def new_contact_line(name, addr, message_id):
    """The line that names a cold sender and both ways to settle it (design 14.1): the commands are the dashboard's own words."""
    return ("1 new contact wrote about a job: %s <%s> -- /jobsearch:reply message:%s to reply, or /jobsearch:reply message:%s --ignore to ignore it"
            % (name, addr, message_id, message_id))


def _parts(counts):
    cold = counts.get("cold", 0)                                 # a subset of `stored`, said apart: `3 from people (1 stored, 1 new contact, 1 not linked)`
    s = ("%d from people (%d stored, %s%d not linked%s)" % (counts["human"], counts["stored"] - cold, ("%d new contact, " % cold) if cold else "",
                                                            counts["unlinked"], (", %d unverified" % counts["unverified"]) if counts["unverified"] else ""))
    rest = [("%d alert%s" % (counts["alert"], "" if counts["alert"] == 1 else "s")),
            ("%d meeting%s" % (counts["meeting"], "" if counts["meeting"] == 1 else "s")),
            ("%d receipt%s" % (counts["receipt"], "" if counts["receipt"] == 1 else "s"))]
    if counts["other"]:
        rest.append("%d other" % counts["other"])
    return s + ", " + ", ".join(rest)


def sweep_line(mailbox, frm, through, counts):
    """The `swept ok` line of one mailbox. `swept ok` is printed only for a window that was READ, so `counts` must hold `examined` and a `basis`:
    a connector bundle prints `swept ok (connector bundle, completeness as fetched)`, because its window is the bundle the model fetched and a
    truncated fetch can still be a consistent bundle; only an IMAP window prints the bare words. Raises ValueError for counts that do not say
    what was examined."""
    if not isinstance(counts, dict) or not isinstance(counts.get("examined"), int) or counts.get("basis") not in BASES:
        raise ValueError("a swept ok line needs counts with an examined count and a basis (one of %s)" % ", ".join(BASES))
    ok = "swept ok" if counts["basis"] == "imap-window" else "swept ok (connector bundle, completeness as fetched)"
    return "%s: %s, %s..%s · %d examined: %s" % (mailbox, ok, frm, through, counts["examined"], _parts(counts))


def not_swept_reason(mailbox, raw):
    """The reason a mailbox the run could not read prints. A personal Outlook mailbox (outlook.com, hotmail, live, msn) names BOTH possible causes, because
    a script cannot read the person's plan: the connector is not connected for it, or the plan is Team or Enterprise, where a personal account cannot
    connect (dev 801). Any other mailbox keeps the reason it was given. The domains and the words are `mail_connectors`' (the one table): this
    module holds no copy of either."""
    if MC.is_personal_outlook(mailbox):
        return MC.not_swept_reason("claude-m365", mailbox)
    return raw


def not_swept_line(mailbox, reason):
    """The line of a mailbox the run did NOT read: never `swept ok`, and it names the reason, so an unreachable mailbox is never silent."""
    return "%s: NOT SWEPT (%s)" % (mailbox, reason)


def harvest_direction(msg, ctx, own, person_email):
    """`reconcile.py --harvest`'s direction for one message found by a per-person search: `"inbound"`, `"outbound"` or None (not part of this
    conversation, or an automated message). Replaces the display-name surname test (dev 1140): a message is the person's only when it is `human`
    AND its From address is the person's own stored address; a message from the candidate's own address is outbound; every other sender, a
    receipt included, is None. The display name is never read."""
    kind, _sig = C.classify(msg, ctx)
    addr = C.address_of(msg.get("from"))
    if addr and addr in own:
        return "outbound"
    if kind == C.HUMAN and person_email and addr == str(person_email).strip().lower():
        return "inbound"
    return None
