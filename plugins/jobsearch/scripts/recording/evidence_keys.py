"""evidence_keys: the browser-fallback evidence key a writer still gives a `jd_read` attempt (`ready`), its vocabulary check, and the profile-pin guard that refuses it below the pin
(dev 858; design-browser-fallback.md 8.1, 8.2).

Capability module of record.py (an entry point over `recording/`).

  --ready READY|NOT-READY|READY-ERROR   `page_ready.py --verdict`'s word    (read-failed; via render)

jobsearch 0.103.0 retired the writers of the other three keys with the Desktop pane and the Chrome extension: `--browser pane|extension`, `--gate` (the pane's paint word) and
`--fallback-extension`, and `--probe` before them. An attempt an earlier release wrote keeps those keys, and `jd_read` still reads them.

THE WRITER REFUSES THE KEY WITHOUT THE PIN. A profile carries `jd_read` shapes the installed 0.86.0-0.89.x reader refuses, so a new
key is written only once `m_0_90_0_browser_fallback` has pinned the profile at 0.90.0 (`pin_scan`, the same tolerant read
`_network_gate` uses). Each value is checked against the vocabulary `jd_read` owns, and `jd_read.make_attempt` stays the
authority. """

import jd_read as _jd
from journaling.journal_file import pin_scan
from recording import profile_paths as _paths
from recording.common import _Refused, _Usage

_FLAG_OF = {"ready": "--ready"}


def new_keys_pin_refusal(keys):
    """`None` when none of `keys` is a new evidence key or the profile is pinned at `jd_read.NEW_KEYS_PIN` or later, else the
    refusal line (nothing written). A profile with no pin at all is below it: an unmigrated profile must not be given a key an
    older engine cannot read."""
    used = sorted(set(keys) & set(_jd.NEW_EVIDENCE_KEYS))
    if not used:
        return None
    need = tuple(int(x) for x in _jd.NEW_KEYS_PIN.split("."))
    pin = pin_scan(_paths.ROOT)
    have = tuple(int(x) for x in pin.split(".")) if pin else None
    if have is None or have < need:
        return ("this profile is not pinned to jobsearch %s (its pin is %s), so the evidence key(s) %s are refused: an older "
                "engine sharing the profile cannot read them. The pending migration is m_0_90_0_browser_fallback: run "
                "`~/.claude/jobsearch/run migrate.py`, read what it says, and re-issue this call. Nothing was written."
                % (_jd.NEW_KEYS_PIN, pin or "absent", ", ".join(used)))
    return None


def shape_pin_refusal(minimum, what, migration):
    """`None` when the profile's pin (`pin_scan`) is at or above `minimum` (a version tuple), else the refusal line naming the
    pending `migration` (nothing written). `what` names the shape refused. The general form of `new_keys_pin_refusal`, for a writer
    of a release's new stored shape (jobsearch 0.92.0, docs/design-decision-surface.md §M): an unpinned profile is below it."""
    pin = pin_scan(_paths.ROOT)
    have = tuple(int(x) for x in pin.split(".")) if pin else None
    if have is not None and have >= tuple(minimum):
        return None
    return ("this profile is not pinned to jobsearch %s (its pin is %s), so %s is refused: an older engine sharing the profile "
            "cannot read it. The pending migration is %s: run `~/.claude/jobsearch/run migrate.py`, read what it says, and "
            "re-issue this call. Nothing was written." % (".".join(str(x) for x in minimum), pin or "absent", what, migration))


def _given(args):
    """The keys the call gave, as a dict (empty when it gave none)."""
    given = {}
    if args.ready_arg is not None:
        given["ready"] = args.ready_arg
    return given


def new_evidence(args, op, via, usage):
    """The evidence keys the call gave, as the dict to merge into the attempt's evidence (empty when it gave none).
    Raises `_Usage` (exit 2, nothing written) for an unknown value, for a key on an attempt it does not belong to, or for a
    flag that belongs to another verb, and `_Refused` when the profile is below the pin. `usage` is the verb's usage text."""
    given = _given(args)
    if not given:
        return {}
    if via != "render":
        raise _Usage("%s describe a browser read, so they belong to --via render (got --via %s)\nusage: %s"
                     % (", ".join(_FLAG_OF[k] for k in given), via, usage))
    if op == "read-jd":
        raise _Usage("%s belongs to `read-failed` (it describes a page that was not read), not to read-jd\nusage: %s"
                     % (", ".join(_FLAG_OF[k] for k in sorted(given)), usage))
    if given["ready"] not in _jd.READY_WORDS:
        raise _Usage("--ready must be one of %s (got %r)\nusage: %s" % (", ".join(_jd.READY_WORDS), given["ready"], usage))
    refusal = new_keys_pin_refusal(given)
    if refusal:
        raise _Refused(refusal)
    return given
