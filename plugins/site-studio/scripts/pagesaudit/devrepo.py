"""devrepo.py -- the lines the Pages check reports about the person's PRIVATE dev repo (dev #1011, design
`docs/design-site-studio-details-import-windows.md` section 6). Python 3.9, standard library only.

REPORT-ONLY, by the Pages check's own rule: this module READS and says what it found. It never turns anything on,
never changes a setting and never starts a process: every read goes through the `get(path, paginate=False,
headers=False)` seam, which `pages_check.py` binds to `pagesaudit/ghget._get`, the one GET. It is NEVER run from a
hook (it is reached only from `pages_check.py`'s entry point, which `doctor.py --hook` never imports).

WHICH REPO. `origin_url(repo, git)` asks `git remote get-url origin` through a `git` callable the ENTRY POINT passes in
(`adoption.base.gitt`), so this package keeps its one process start (`_get`) and this module imports nothing that can
start one. `target()` turns the answer into the dev repo's `owner/name` through `github_url`, so the ssh and
`insteadOf` spellings of one repo are the same repo. `audit()` is the two together with the reads; `lines()` is what
prints and where.

WHAT IT REPORTS (item keys D0 to D8; the public repo's are C1 to C35):

  D0  the block could not name a dev repo: no `origin` is `info` (nothing on GitHub to audit); an `origin` that is
      not a plain github.com URL, a git that did not answer, or a dev repo the token cannot read is NOT CHECKED
  D1  `private` on the repo read: public is to resolve (the dev repo holds the person's source)
  D2  Pages answering 200 on the dev repo is to resolve, the same finding as the engine's `publish/serves-dev-repo`
  D3  a collaborator, D4 a team, D5 a deploy key, other than the person, that can write (D6: what could not be read)
  D7  the token's scopes (`X-OAuth-Scopes` on `GET user`), compared with `gh auth login`'s documented minimum
      (`repo`, `read:org`, `gist`) plus `workflow`. Only a scope OUTSIDE that set is a line (`info`), so a default
      `gh auth login` token prints nothing. No scope list at all (a fine-grained token sends none) is NOT CHECKED
  D8  secret scanning, from `security_and_analysis.secret_scanning.status` and `permissions.admin` of the SAME read:
      `enabled` or `disabled`; a missing field is `info` when the caller is an admin (INFERRED: an admin is shown the
      field where the plan has it) and NOT CHECKED otherwise, because the two cases cannot be told apart from here

NOT CHECKED is never a pass: it is amber, and the line says why. Nothing here is ever exit 1: the public repo's
read decides that.

SHAPE-ONLY: the answers this module reads are the documented shapes (`tests/pagesaudit/test_devrepo.py` copies each
from its REST page); the real answer from a real private repo is owed to probe P-2, owner-run.
"""

import github_url
from pagesaudit.values import GhError, Item, Resp, YOU


# `gh auth login --help` ("The minimum required scopes for the token are: repo, read:org, and gist", read 2026-12-01)
# plus `workflow`, which a push that touches `.github/workflows/` needs.
BASELINE_SCOPES = frozenset(("repo", "read:org", "gist", "workflow"))
SCOPES_HEADER = "x-oauth-scopes"
PUSHERS = ("push", "maintain", "admin")


def target(origin_url, public_repo):
    """(dev `owner/name` or None, [Item]): the repo this block audits, from `git remote get-url origin`'s output.
    `origin_url` is None when git could not be read, "" when there is no `origin` remote. The items say why no repo
    was named; an `info` item leaves the exit code alone and a `not_checked` one makes it amber."""
    if origin_url is None:
        return None, [Item("D0", "not_checked", "NOT CHECKED: your private dev repo (git did not say what this "
                           "folder's origin is). Run the check from the dev repo's folder.", YOU)]
    text = origin_url.strip()
    if not text:
        return None, [Item("D0", "info", "Your private dev repo was not read: this folder has no `origin` remote, so "
                           "there is nothing on GitHub to check yet (setup creates it).", "")]
    try:
        slug = github_url.slug(text)
    except github_url.GithubUrlError as e:
        return None, [Item("D0", "not_checked", "NOT CHECKED: your private dev repo (origin is not a plain github.com "
                           "URL: %s)." % e, YOU)]
    if public_repo and slug.lower() == public_repo.strip().lower():
        return None, [Item("D0", "info", "Your private dev repo was not read separately: this folder's origin is the "
                           "public repo %s, which is checked above." % slug, "")]
    return slug, []


def origin_url(repo, git):
    """What `git remote get-url origin` prints in `repo` ("" when there is no origin or no git repository), or None when
    git itself could not be run. `git(repo, *args, check=False, timeout=n)` is `adoption.base.gitt`, passed in; `get-url`
    has `insteadOf` applied, so every spelling of one repo agrees. Any failure to ask reads as None, which is NOT CHECKED:
    a missing or hung git must not stop the public report."""
    try:
        return git(repo, "remote", "get-url", "origin", check=False, timeout=15)
    except Exception:
        return None


def audit(origin, public_repo, get):
    """(dev `owner/name` or None, [Item]): `target`, then, when a repo was named, `check_dev` over `get`."""
    dev, items = target(origin, public_repo)
    if dev:
        items = check_dev(dev, get)
    return dev, items


def lines(dev, items, fmt):
    """(stdout lines, stderr lines) for the dev block, `fmt(item)` being the check's own line format. With a dev repo
    named: every non-ok item then ONE summary line, all on stdout. With none named: a NOT CHECKED reason is on stdout
    (it is amber, and stdout is where the report's amber lines are), and an `info` reason goes to stderr, so stdout stays
    exactly the public report on a folder that has nothing to audit (the contract of this command before the block)."""
    shown = [fmt(i) for i in items if i.state != "ok"]
    if dev:
        return shown + [summary_line(dev, items)], []
    return [fmt(i) for i in items if i.state not in ("ok", "info")], [fmt(i) for i in items if i.state == "info"]


def raw_headers(headers):
    """The response headers a `--raw` dump keeps: the scope lists only. A raw dump is committed as a fixture shape, so
    it carries nothing it does not need."""
    return dict((k, v) for k, v in headers.items() if "oauth-scopes" in k)


def summary_line(dev, items):
    n = lambda st: sum(1 for i in items if i.state == st)  # noqa: E731
    return "dev repo: %d to resolve, %d not checked on %s." % (n("resolve"), n("not_checked"), dev)


def check_dev(dev, get):
    """The dev repo's items, [Item(key, state, line, who)]. `get(path, paginate=False, headers=False)` returns a Resp
    (a HeadedResp when `headers`); a `GhError` from it reads as one refused read, never as a crash. Makes at most
    five or six GETs: the repo, its Pages, `user`, the collaborators, the teams (organisation repos only), the keys."""
    base = "repos/%s" % dev
    items = []

    def add(key, state, line, who=""):
        items.append(Item(key, state, line, who))

    def rd(path, paginate=False, headers=False):
        try:
            return get(path, paginate, True) if headers else get(path, paginate)
        except GhError as e:
            return Resp(None, None, str(e))

    r1 = rd(base)
    if r1.status != 200 or not isinstance(r1.data, dict):
        add("D0", "not_checked", "NOT CHECKED: your private dev repo %s (it could not be read: %s)."
            % (dev, r1.message or ("HTTP %s" % r1.status)), YOU)
        return items
    repo = r1.data
    owner = repo.get("owner") if isinstance(repo.get("owner"), dict) else {}
    owner_login = owner.get("login") or dev.split("/", 1)[0]
    owner_is_org = owner.get("type") == "Organization"
    perms = repo.get("permissions") if isinstance(repo.get("permissions"), dict) else {}
    is_admin = bool(perms.get("admin"))

    # ---- D1: still private
    private = repo.get("private")
    if private is True:
        add("D1", "ok", "%s is private." % dev)
    elif private is False:
        add("D1", "resolve", "Your dev repo %s is public. It holds your source and everything you have not published, "
            "so anyone can read it. Make it private in Settings, then General, then Danger Zone, 'Change visibility'."
            % dev, YOU)
    else:
        add("D1", "not_checked", "NOT CHECKED: whether your dev repo %s is private (GitHub did not say)." % dev, YOU)

    # ---- D2: Pages on by mistake
    r2 = rd(base + "/pages")
    if r2.status == 200 and isinstance(r2.data, dict):
        add("D2", "resolve", "GitHub Pages is on for your dev repo %s, so it serves the repo that holds your source "
            "(the same finding as `publish/serves-dev-repo`). Turn it off in Settings, then Pages, and publish "
            "only from the public repo." % dev, YOU)
    elif r2.status == 404:
        add("D2", "ok", "GitHub Pages is off for %s." % dev)
    else:
        add("D2", "not_checked", "NOT CHECKED: whether your dev repo %s serves Pages (%s)."
            % (dev, r2.message or "no answer"), YOU)

    # ---- who is the person: `user` is also the read that carries the token's scopes
    ru = rd("user", headers=True)
    me = None
    if ru.status == 200 and isinstance(ru.data, dict) and ru.data.get("login"):
        me = ru.data["login"]

    # ---- D3 to D6: who else can write
    person = me if owner_is_org else owner_login
    refused = []
    seen = set()
    if owner_is_org and me is None:
        refused.append("which account is you")
    else:
        c = rd(base + "/collaborators?affiliation=all&per_page=100", True)
        if c.status == 200 and isinstance(c.data, list):
            for x in c.data:
                if not isinstance(x, dict) or not x.get("login"):
                    continue
                p = x.get("permissions") if isinstance(x.get("permissions"), dict) else {}
                if p.get("push") is True and x["login"].lower() != person.lower() and x["login"] not in seen:
                    seen.add(x["login"])
                    add("D3", "resolve", "%s can also push to your dev repo %s (%s). It holds your source, so if you "
                        "did not mean that, remove them in Settings, then Collaborators and teams."
                        % (x["login"], dev, x.get("role_name") or "write"), YOU)
        else:
            refused.append("collaborators")
    if owner_is_org:
        t = rd(base + "/teams", True)
        if t.status == 200 and isinstance(t.data, list):
            for x in t.data:
                if isinstance(x, dict) and x.get("permission") in PUSHERS:
                    add("D4", "resolve", "The team %s can push to your dev repo %s (%s). If you did not mean that, "
                        "remove it in Settings, then Collaborators and teams." % (x.get("slug"), dev, x["permission"]), YOU)
        else:
            refused.append("teams")
    k = rd(base + "/keys", True)
    if k.status == 200 and isinstance(k.data, list):
        for x in k.data:
            if isinstance(x, dict) and x.get("read_only") is False:
                add("D5", "resolve", "The deploy key '%s' can push to your dev repo %s. If you did not mean that, "
                    "remove it in Settings, then Deploy keys." % (x.get("title") or "untitled", dev), YOU)
    else:
        refused.append("deploy keys")
    if refused:
        add("D6", "not_checked", "NOT CHECKED: who else can push to your dev repo %s (needs admin access; could not "
            "read: %s)." % (dev, ", ".join(refused)), YOU)

    # ---- D7: the token's scopes
    hdr = getattr(ru, "headers", None) or {}
    if ru.status != 200:
        add("D7", "not_checked", "NOT CHECKED: the scopes of your gh token (%s)." % (ru.message or "no answer"), YOU)
    elif SCOPES_HEADER not in hdr:
        add("D7", "not_checked", "NOT CHECKED: the scopes of your gh token (no scope list came back; a fine-grained "
            "token sends none).", YOU)
    else:
        scopes = set(s.strip() for s in hdr[SCOPES_HEADER].split(",") if s.strip())
        extra = sorted(scopes - BASELINE_SCOPES)
        if extra:
            add("D7", "info", "Your gh token also carries %s, beyond what site-studio uses (%s). Nothing is wrong; "
                "a token with fewer scopes limits what any session that runs gh can do."
                % (", ".join(extra), ", ".join(sorted(BASELINE_SCOPES))), YOU)
        else:
            add("D7", "ok", "Your gh token's scopes are within what site-studio uses.")

    # ---- D8: secret scanning
    sa = repo.get("security_and_analysis")
    ss = sa.get("secret_scanning") if isinstance(sa, dict) else None
    status = ss.get("status") if isinstance(ss, dict) else None
    if status == "enabled":
        add("D8", "ok", "Secret scanning is enabled on %s." % dev)
    elif status == "disabled":
        add("D8", "info", "Secret scanning is disabled on your dev repo %s. If your plan offers it, turn it on in "
            "Settings, then Advanced Security." % dev, YOU)
    elif status is not None:
        add("D8", "not_checked", "NOT CHECKED: secret scanning on %s (GitHub answered %r, which this check does not "
            "know)." % (dev, status), YOU)
    elif is_admin:
        add("D8", "info", "Secret scanning is not available on this plan for %s (INFERRED: an admin is shown the "
            "field where the plan has it)." % dev)
    else:
        add("D8", "not_checked", "NOT CHECKED: secret scanning on %s (not visible to this token, or not available on "
            "this plan; cannot tell)." % dev, YOU)
    return items
