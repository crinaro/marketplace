"""page_warning: is this LinkedIn page an ORDINARY one, and if not, which warning is it? (jobsearch 0.94.0, dev 1065; docs/design-role-first.md 19.6, WN1, WN2; review items 5, 6, 12; 0.95.2: dev 1090, 1084, 1082; 0.95.3: dev 1094; 0.95.4: dev 1103).

THE OWNER'S CONDITION (19.6). A warning, a sign-in or identity challenge, a CAPTCHA, an unusual-activity page or a commercial-use-limit page, on ANY LinkedIn page the run opens (a search, a
posting, a reply surface), ends that pass at once: no retry, no further LinkedIn page that run, the scheduled search off until the owner turns it on. **A page that cannot reliably be told from
an ordinary one counts as a warning: doubtful = warning.** No warning page has been seen, so no list of phrases can be what this rests on. IT RESTS ON A RULE: a page is ORDINARY only when it is
RECOGNIZED as that kind of page (positive evidence) AND NOTHING ON IT IS UNEXPLAINED. The phrase list is a second net, never the first.

AMENDED, jobsearch 0.95.4 (dev 1103; ADR-045 amendment to row 9): DOUBT IS AN UNREAD PAGE, NOT AN ACCOUNT WARNING. The owner's first real drains (2026-11-30) stopped on ordinary posting pages:
one shown `aria-live` element (`notice`), and a posting whose "About the job" block was not found (`no-about`); each turned the scheduled search off. Now a WARNING is only an ACCOUNT signal
(`SEVERITY`: a challenge frame, form or `/checkpoint` address; a password input or a sign-in address; a phrase of the list, by its kind), and it still stops everything as above. Every
other page that is not ordinary is `UNREAD reason=<word>`: THAT page could not be read. The journal step records it against that page, the run moves on, the scheduled search stays on, and
three unreadable pages in a row end the run's LinkedIn work for that run only (`journaling/search_state.UNREAD_STOP_AFTER`). The account evidence of a well-formed answer is judged BEFORE the
host and before the two reads are compared, so an off-LinkedIn page or a page that changed between its reads still stops when either read names a signal.

THREE KINDS, ONE SOURCE. `kind` is `results` (a job-search results page: `/jobs/`), `posting` (a LinkedIn posting page, the jd-reader's: `/jobs/view/`) or `reply` (the reply pass's pages: inbox and
requests `/messaging/`, invitations and connections `/mynetwork/`, `/notifications/`, `/feed/`). Each kind has a read-only script and the same strict verdict:

  `WARN_JS_FOR[kind]`  a read-only script, run once on a page that has loaded, on the pane's own executor. It reads the page TWICE, `GAP` apart (timers only, never a frame), and returns
                       `{first: <read>, second: <read>}`; a `<read>` is the facts below and never page text. Rendered from ONE template (`SCRIPT`), so the three differ only in the facts they add. Each is
                       fenced byte-equal in `agents/linkedin-runner.md` (`<!-- page-warning:begin -->`, `<!-- page-warning-posting:begin -->`, `<!-- page-warning-reply:begin -->`).
  `WARN_JS`            is `WARN_JS_FOR["results"]`, unchanged in name for every caller.
  `fingerprint(kind)`  the `fp` a read of the shipped script of `kind` carries (below).

THE FOURTH KIND, `panel` (jobsearch 0.96.0, dev 1124; OD-4; design 2F step 1). The logged-in search panel `/jobs/search-results/?currentJobId=<id>` is where a failed or removed job view is
retried (`browser_fallback/panel_retry.py`). Its script is the posting kind's with ONE more fact, `search: location.search`; no table inside `_consts()` changes and `FUNCTION` is untouched, so the
`results`, `posting` and `reply` scripts and fingerprints are byte-unchanged (`tests/test_sent_scripts_transport.py` pins all four). The panel is ORDINARY only when its `search` carries
`currentJobId=<digits>` equal to the id of the address the judge was GIVEN (`job=`): any other answer, including no address, is `UNREAD reason=wrong-job`, so a panel that shows another role is never
read as this one's. A panel LinkedIn shows as removed is `REMOVED` as a posting is. Its script is printed by `search_page.py print warning-panel` (it has no fence in the runner: the runner never opens a
panel). INFERRED, not seen on a live page (P-F1): that the panel's details pane carries the "About the job" block the `about` expression reads; a panel whose block is not found is `UNREAD reason=no-about`.

THE FIFTH KIND, `people` (jobsearch 0.96.1, dev 1128). A contact-path lookup (`linkedin-runner` §4) opens a people-search results page (`/search/results/people/`, `/search/results/all/`), a
company page and its People tab (`/company/`), a profile (`/in/`), the feed it starts from (`/feed/`) and (jobsearch 0.97.0, dev 1134) a posting's page when the lookup starts from its "Meet the hiring
team" block (`/jobs/view/`, `/comm/jobs/view/`: a posting layout is a people-kind START page; a posting READ is still `--kind posting`, and `WRONG_KIND` no longer sends a `/jobs/view/` page under `--kind
people` to `posting`). Before 0.96.1 no kind covered them: judged as `reply` they were `wrong-path`, so the
advertised lookup could not run. Its script IS the reply script (`_EXTRA["people"]` is `_EXTRA["reply"]`: same source, same fingerprint, no new fence), and its evidence is the reply kind's
(`main` holds `REPLY_MIN` characters). Every account signal is judged on it as on every kind, before any page rule. A page rule belongs to its kind (`KIND_REASONS`): `no-about` and `wrong-job`
are reached only for a posting or a panel, the card reasons only for a results page, and a kind with no rule of its own raises rather than borrowing another's.
  `verdict(raw, kind="results")`  STRICT, in Python, never the agent's reading: `ORDINARY cards=<n>` (results), `ORDINARY` (posting, reply, panel), `REMOVED` (posting and panel; the panel only for the job it was given), `WARNING <kind>` (an account
                       signal, `SEVERITY`), `UNREAD reason=<word>` (`REASONS`: this page could not be read; 0.95.4), `REFUSED reason=not-the-script` or `NO-PAGE`. Before 0.95.4 every `UNREAD` was
                       `WARNING unclear reason=<word>`; the judge no longer says that.
  `phrases_for(raw, kind)`  the phrases that decided a warning, with the in-region ones beside them: what the journal row records.

THE FACTS OF A READ (the only keys; an answer with another set of keys, or a value of another type, is `UNREAD reason=shape`):

  every kind   proto, host, path (`location`: a redirect to a sign-in or checkpoint address is seen) · ready (`readyState` complete) · password (password inputs) · challenge (challenge frames and
               forms that are RENDERED) · modal (open dialogs and modals that are RENDERED and hold text) · notice (RENDERED elements that SPEAK: `role` alert or status, `aria-live` other
               than off, a toast, global-alert, authwall or captcha class TOKEN, with text) · banner (blocks of prose, 5 words or more, outside every recognized region) · lang (the document's `lang`) ·
               kinds (the warning kinds with a phrase OUTSIDE the content regions) · phrases (every phrase of the list matched anywhere: `{kind, phrase, in_region}`, words of the list, never page text) ·
               fp (the script's own fingerprint)
  results      cards, text, dismiss: the job cards (counted by id: two elements of one card are one card, `ready_content`'s rule), how many have text, how many have their own dismiss control ·
               empty (jobsearch 0.98.0, dev 1149): the sentences of `EMPTY_PHRASES` the text of its main landmark or results list holds (`EMPTY_REGION`; LinkedIn's own "no results" wording) ·
               jobs: how many links to a job (`JOB_LINK`) the whole page holds
  posting      about: the characters of the "About the job" block (its heading's parent, or a pure wrapper above it; `ready_content`'s rule), 0 when there is none · removed: the sentences of
               `REMOVED_PHRASES` that sit outside the content regions
  reply        region: the characters of the page's `main` landmark

ORDINARY NEEDS ALL OF: a LinkedIn host; the kind's path; the page loaded; the two reads EQUAL; no password input; no challenge frame or form; no open modal with text; no speaking element with
text (`notice`); a document language that is English or not stated; no block of prose outside the recognized regions (`banner`); no phrase of the list OUTSIDE the content regions (below); and the
kind's own evidence: results, 1 or more cards EACH with text AND its own dismiss control; posting, an "About the job" block of `ABOUT_MIN` (400) characters or more; reply, a `main` landmark holding
`REPLY_MIN` characters or more. A page whose evidence names an account signal is a WARNING of the most severe kind it names (`SEVERITY`: challenge, unusual-activity, usage-limit, restricted,
sign-in), whatever else it shows. ANYTHING ELSE THAT LOADED IS `UNREAD`, ALWAYS with a `reason=` word that says which rule fired (0.95.4; before it, `WARNING unclear`).

THE RECOGNIZED REGIONS (what the `banner` rule does not read): a job card; an "About the job" block that holds no card and no navigation (a wrapper that holds either is the page, not a block);
`main` and `[role=main]`; `nav`, `header`, `footer`, `aside` and their roles. Prose elsewhere is a block with no block-level descendant and 5 words or more, whose text the page really shows
(hidden and script text is not read). THE CONTENT REGIONS (what the phrase scan does not read) are a different, narrower set, below.

RENDERED MEANS SHOWN (jobsearch 0.95.1; public 305 and 306, dev 1085 and 1087). `challenge`, `modal` and `notice` count an element only when `checkVisibility({checkOpacity, checkVisibilityCSS})`
says it is shown; a browser without that method counts every element, as before, so detection is never weakened. `innerText` of an element that is not rendered is its `textContent`, so
before this a hidden element with text counted: an ordinary feed with video posts read `modal` 4 and `notice` 40 (each Video.js player carries hidden dialogs and aria-live control text),
and a quiet inbox read `challenge` 1 (LinkedIn's invisible background reCAPTCHA frame). A `NOTICE` class match counts only as a whole class TOKEN or a BEM part of one (`TOKEN`): the
inbox's `<body>` (a feature-flag class containing "global-alert"), its header's layout class `global-alert-offset-top` and the empty toast container (`artdeco-toasts`, "0 notifications
total") read `notice` 6 before. A real pop-up, toast, alert banner, sign-in wall or a challenge frame that is drawn still counts.

WHAT A PHRASE MEANS (jobsearch 0.95.2; public 308, dev 1090; D1 and D2 of docs/groups/jobsearch-page-warning.md). **The phrase scan reads LinkedIn's words, never the employer's.** 0.94.0
matched the list in ALL the page's text and accepted the cost ("a job whose own text uses a phrase reads as a warning"); public 308 is the first measurement of it: an ordinary results page whose
job description said "third-party software" and "automated activity" turned the whole scheduled search off. So on every kind of page the scan reads only text OUTSIDE the content regions: a job
card; the "About the job" block itself (the heading's block, never climbed to its pane: adversarial review F2, a climb took a LinkedIn notice written as prose beside the job detail into the
region); a feed post (`feed-shared-update-v2`, the
class read on a live feed 2026-11-27). It WALKS THE TREE: the text of every subtree that holds no region, the OWN text (its text nodes) of an element that holds one, and the WHOLE text of every
shown dialog and every speaking notice wherever it sits (a warning LinkedIn draws as a pop-up or a toast is read even inside a card). Region text is never subtracted from a page string: a phrase
that appears both inside and outside a region defeats that. `main`, `header` and the other layout landmarks are NOT content regions here (a restriction drawn in `main` still warns); they
only excuse prose from the `banner` rule. Text that is not drawn (`checkVisibility` false) is not read.
TWO STRENGTHS (D2 as ruled after review F3: the regions alone left "About the company", a message preview, a notification and a pane under another heading able to stop the search).
A STRONG phrase, LinkedIn's sentence about the reader's account or session ("account has been restricted", "too many requests", "sign in to view"), is evidence anywhere outside the regions.
An ORDINARY-VOCABULARY phrase (`ORDINARY_PHRASES`: "third-party software", "automated activity", "rate limit", "welcome back", "weekly limit", "security check" ...), English anyone writes, is
evidence only in LOUD text (a shown dialog, a speaking notice, a banner element) or on an INTERSTITIAL (no content region and no `main`); anywhere else it is recorded with `in_region: true`, which
means NOT EVIDENCE (in a content region, or ordinary vocabulary in plain page text). That LinkedIn's restriction notice uses this vocabulary is UNVERIFIED (no maintainer has seen one); the notice
is still caught by its strong phrase, or by being a dialog or notice. What is not caught, stated: a LinkedIn warning drawn as plain short text (under the banner's 5 words, in `main`) that uses
only ordinary vocabulary. THE GUARD IS THE RECORD: a warning decided by a phrase writes the decisive phrases and the
in-region ones on its journal row (`phrases_for`), so the next false stop names its phrase and where it sat.

REMOVED (dev 1084, public 301, D3). A posting page that is loaded, on LinkedIn, at a posting path, English, with no password, challenge frame, shown dialog, speaking notice, banner or phrase outside
the regions, NO "About the job" block (`about` is 0) and one of LinkedIn's own removed-posting sentences (`REMOVED_PHRASES`) is `REMOVED`: not a warning, nothing recorded by the warning step, and the
reader records the role `read-failed --outcome dead-link`. **INFERRED, never seen by a maintainer:** the two sentences are the reporter's wording (public 301; "Unable to load the page" alone is any failed load, so it is not one: review F4). Any other evidence on the page wins
(the same page with a password input, a shown dialog, a phrase or an About block is not REMOVED), and doubt is an unread page (0.95.4). The results and reply kinds never return it.

EMPTY (jobsearch 0.98.0, dev 1149, public 339). A results page that is loaded, on LinkedIn, at a results path, English, with no password, challenge frame, shown dialog, speaking notice, banner or phrase
outside the regions, NO job card, NO link to a job anywhere on the page (`JOB_LINK`), and one of LinkedIn's own empty-search sentences (`EMPTY_PHRASES`) INSIDE its main landmark or results
list (`EMPTY_REGION`, never the whole body: review of 2026-12-08) is `EMPTY`: the search ran and found nothing. It is a READ page with zero cards, never
an unread one, so three honest empty searches never end a run's LinkedIn work, and its pair counts as searched. **INFERRED, never seen by a maintainer:** the sentences are the reporter's wording and
LinkedIn's widely seen one. Any other evidence wins (a warning, a dialog, a notice, a banner, another language, a page that changed between the reads); a page with ANY card is never EMPTY; a page
with no card and no such sentence in that region, or with any job link, stays `UNREAD reason=no-cards`: a page of jobs whose cards the selectors miss, beside a stray "No results found",
is never taken for an empty search. Only the results kind returns it.

ONLY THE PRINTED SCRIPT IS JUDGED (dev 1082, public 303, D4). Each script is one named async function expression, `pageWarning`, and each read carries `fp`: a fingerprint of the script's OWN source
(`pageWarning.toString()`, all white space removed, FNV-1a 32 bit over UTF-16 code units, lower-case hex). `fingerprint(kind)` computes the same over the shipped script and the judge requires
equality: a result whose `fp` differs or is absent (a trimmed copy, an edited copy, a hand-assembled JSON of the right shape) is `REFUSED reason=not-the-script`, judged BEFORE the shape. It says
nothing about the page, so the journal writes nothing and the scheduled search stays on. A white-space reflow of the shipped script still passes. It guards against an agent's copy, edit or
retyped result, never against someone who computes `fp` on purpose (the number is not a secret), and NOT against an edit that only changes white space inside a
string literal (adversarial review F5, accepted: white space is removed before hashing so a reflow passes). A PAGE can defeat it too (one that replaces `Function.prototype.toString`), so
the agents may run the script once more and, refused again, open no other LinkedIn page that run (F1).

THE TEXT SURVIVES THE TRANSPORT (jobsearch 0.95.3, dev 1094). The desktop app's Browser pane `javascript_tool` decodes `\\uXXXX` escapes in the code it is given into the literal
characters before the page runs it (the owner's measurement, 2026-11-29), so `toString()` there is the DECODED text. 0.95.2 wrote its apostrophe fold and its phrases with escapes
(`json.dumps`), and every page on the pane was `REFUSED reason=not-the-script`. So the script's text holds NO backslash and nothing outside printable ASCII: every constant is written by
`js_literal` (a character outside printable ASCII, a backslash or a clashing quote is built at run time by `String.fromCharCode`), the fold and JavaScript's white space (`FOLD`,
`JS_SPACE`) are `RegExp`s built from such strings, and no regex literal carries an escape. Any escape a transport rewrites (`\\u`, `\\x`, `\\"`, `\\s`) would refuse
every page, so none is left, not only the measured one. `tests/test_sent_scripts_transport.py` runs every script through the pane's decode (`pane_decode`, which the node harness now
applies to every run) and holds every OTHER script jobsearch sends (`READY_JS`, `PROBE_JS`, `LINKS_JS`) to no `\\u` or `\\x` escape and ASCII only.

WHAT IT COSTS, PLAINLY (0.95.4, dev 1103: MEASURED for two rules on the owner's drains of 2026-11-30, `notice` and `no-about`; every other figure is a consequence of a rule, not a count).
Before 0.95.4 every rule below turned the scheduled search off. Now each costs ONE PAGE: the page is not read (a results pair is held for the next search, a posting is a read failure of
that role, retried first next run, a reply surface waits for the next run), and three in a row end that run's LinkedIn work. Each rule leaves unread every ordinary page that shows what it
looks for:
  * `notice`: any shown element that speaks, with text. An ordinary page with a shown `aria-live` region that carries text (a result count announced to a screen reader, a badge) is
    unread. MEASURED on a posting page, 2026-11-30.
  * `modal`: a cookie or survey dialog that is open and shown.
  * `language`: an account whose LinkedIn language is not English leaves every page unread (three of them end each run's LinkedIn work); so does any page whose `lang` is not `en`.
  * `banner`: a block of 5 or more words that sits in none of the recognized regions (a layout that puts the results outside `main`, a promotion or a footer note outside `aside` and `footer`).
  * `no-cards`: a page with no card that is not `EMPTY` (one of LinkedIn's empty-search sentences, `EMPTY_PHRASES`, in its main landmark or results list, and no job link anywhere: dev 1149) is unread. `cards-without-text` and `no-dismiss` are a layout change or a
    page in another language (its dismiss controls are not labelled "Dismiss"). `no-about`: a posting whose block is under 400 characters (MEASURED, 2026-11-30: a posting whose block was not
    found at all). `no-main`: a reply page with no `main` landmark.
  * a phrase that counts is still a WARNING and still turns the search off: a strong phrase outside the content regions, or an ordinary one in a dialog, a notice or a banner, that happens
    to match (a shown notice that says "session expired" is one). An ordinary phrase anyone writes in a description, a card, a post, "About the company" or a message costs nothing.
WHAT THE SPLIT COSTS, STATED: a LinkedIn warning that names NO account signal the judge knows (no challenge frame, no password input, no sign-in or checkpoint address, no phrase of the list:
say, a restriction drawn as a dialog in words the list lacks) used to stop as `unclear` and is now an unread page; if LinkedIn shows it on every page, the run's LinkedIn work ends after three
pages, the scheduled search stays on, and the next run tries three pages again. That is the owner's trade (2026-11-30): three pages a run against a scheduled search that stopped on ordinary
pages. The phrase list is the place to close it: a warning seen is a phrase added.

WHAT IS STILL A HOLE (stated, not fixed): a warning that uses none of the phrases, no speaking element, no stated non-English language, and sits INSIDE a recognized region (a banner in `main`,
`header` or `aside`, text inside the "About the job" block, a card); a warning LinkedIn draws INSIDE a card, the job-detail block or a post is not read as a phrase either (no such page has been seen:
it is recorded in `phrases` with `in_region` true, and is never evidence); a warning drawn only as an image; a page with no `lang` whose banner is in a layout region; a reply page's evidence is weak
(the path and 20 characters of `main`): it is not the name check the runner makes on the feed, which a script without parameters cannot make; the phrase list is INFERRED and was never seen
on a real warning page; and `fp` is no defence against a result computed on purpose.

`NO-PAGE` is only a tool error (the caller passes it as `tool_error=True`, never as text; the journal's step reads a tool error as `UNREAD reason=tool-error`) or a page of the browser itself
(`about:`, `chrome-error:` ...): no LinkedIn page was shown, so nothing can be said about LinkedIn and no warning is recorded. An answer of any OTHER shape, including text that is not JSON,
is `UNREAD reason=shape`: junk is never `NO-PAGE`. A malformed read that still names an account signal (a positive `password` or `challenge`, a sign-in or checkpoint
`path`, a phrase kind in `kinds`) stays a WARNING, read tolerantly (`_loose_evidence`; review r1). `NO-PAGE` needs the two reads EQUAL and on a browser page (review F4).

READ-ONLY. The scripts click, scroll, type, request and navigate nothing, and reach only `location.protocol|hostname|pathname`, `document.readyState`, `document.querySelectorAll`,
`document.body`, `getAttribute`, `closest`, `parentElement`, `children`, `childNodes`, `nodeType`, `textContent`, `innerText`, `checkVisibility`, `matches`, `classList`, `setTimeout` and `Promise`,
and, for the fingerprint, their own `toString`, `charCodeAt`, `padStart` and `Math.imul`, and `String.fromCharCode` for the characters the text may not carry (`ALLOWED_CALLS`; `tests/browser_fallback/test_page_warning.py` runs every SHIPPED constant under node
against a Proxy that throws on anything else).

Pure. Python 3.9+, standard library only."""

import json
import re

from browser_fallback.panel_retry import search_job
from browser_fallback.ready_content import ABOUT_MIN

GAP_MS = 2500                       # between the two reads (timers only; a chain of 3 timers at most, well under 4)
WAIT_POLLS = 2                      # at most this many extra waits for `readyState` to be complete before the first read
KINDS = ("results", "posting", "reply", "panel", "people")      # `panel`: jobsearch 0.96.0, dev 1124; `people`: 0.96.1, dev 1128
REPLY_MIN = 20                      # characters of the `main` landmark a reply page must hold
PROSE_WORDS = 5                     # words of a block of prose the `banner` rule reads
FN_NAME = "pageWarning"             # the name of the script's one async function expression (`fp` is a fingerprint of its own source)
POST_CLASS = "feed-shared-update-v2"  # the class token of a feed post, a content region (read on a live feed, 2026-11-27)

# INFERRED, never seen on a real warning page: lower-case phrases of the warning pages LinkedIn is reported to show, with straight apostrophes (the script folds curly ones and runs of
# white space before it matches). They are matched only OUTSIDE the content regions (a card, the job-detail block, a feed post). The rule does not rest on them: they are the second net.
PHRASES = {
    "challenge": ["security check", "security verification", "verify you are not a robot", "i'm not a robot", "complete the puzzle", "solve this puzzle", "let's do a quick",
                  "captcha", "verify your identity", "confirm your identity", "confirm it's you", "verify it's you", "prove you're human", "prove you are human",
                  "bestaetigen sie ihre identitaet", "bestätigen sie ihre identität", "verifica tu identidad", "vérifiez votre identité"],
    "unusual-activity": ["unusual activity", "suspicious activity", "unusual traffic", "detected activity", "unusual sign-in",
                         "ungewoehnliche aktivitaet", "ungewöhnliche aktivität", "actividad inusual", "activité inhabituelle", "atividade incomum"],
    "usage-limit": ["commercial use limit", "reached the limit", "search limit", "weekly limit", "monthly limit", "upgrade to see more", "too many requests", "rate limit",
                    "hit your limit", "too many searches"],
    "restricted": ["account has been restricted", "account is restricted", "temporarily restricted", "restricted your account", "prohibited software", "third-party software",
                   "automated activity", "limited your access", "temporarily limited", "access has been limited", "limit your access", "zugriff eingeschraenkt"],
    "sign-in": ["sign in to view", "sign in to continue", "sign in to see", "join now to see", "join linkedin to see", "welcome back", "session has expired", "session expired",
                "you've been signed out", "you have been signed out", "log in to continue", "please sign in"],
}
# THE TWO STRENGTHS (jobsearch 0.95.2, dev 1090; the coordinator's ruling on review finding F3). A STRONG phrase is a sentence of LinkedIn's own about the reader's account or session
# ("account has been restricted", "too many requests", "sign in to view"): it is evidence anywhere outside the content regions. An ORDINARY-VOCABULARY phrase is English an employer, a recruiter
# or a poster also writes ("third-party software", "automated activity", "rate limit", "welcome back", "security check"): it is evidence only in LOUD text (a shown dialog, a speaking
# notice, a banner element) or on an INTERSTITIAL (a page with no content region and no `main`). Anywhere else it is recorded in `phrases` with `in_region: true`, which means NOT EVIDENCE.
ORDINARY_PHRASES = ["security check", "security verification", "captcha", "verify your identity", "confirm your identity",
                    "unusual activity", "suspicious activity", "unusual traffic", "detected activity", "unusual sign-in",
                    "ungewoehnliche aktivitaet", "ungewöhnliche aktivität", "actividad inusual", "activité inhabituelle", "atividade incomum",
                    "reached the limit", "search limit", "weekly limit", "monthly limit", "rate limit", "hit your limit",
                    "prohibited software", "third-party software", "automated activity", "temporarily limited", "limit your access",
                    "welcome back", "session expired"]
# INFERRED from public 301 (dev 1084), never seen by a maintainer: the sentences LinkedIn is reported to show in place of a removed posting. Lower-case, straight apostrophes, as `PHRASES`.
REMOVED_PHRASES = ["may not be valid or the posting has been removed", "this job is no longer available"]
# INFERRED from public 339 (dev 1149: a page whose text "read 'No results found'") and LinkedIn's widely seen empty-search wording, never seen by a maintainer on a live page: the sentences a
# results page with NO card shows when the search ran and found nothing. Lower-case, straight apostrophes, as `PHRASES`. A sentence of this list on a page that HAS cards changes nothing.
EMPTY_PHRASES = ["no matching jobs found", "no results found", "no jobs found", "we couldn't find a match", "we couldn't find any jobs"]
# Where such a sentence must sit to count (review 2026-12-08 of dev 1149): the main landmark or the results list, never anywhere on the body, so a stray "No results found" in a widget
# beside a page of jobs whose cards the selectors missed is not an empty search. The list's class names are INFERRED (LinkedIn's widely seen layout), the landmark is the standard one.
EMPTY_REGION = 'main, [role="main"], [class*="jobs-search-results-list"], [class*="scaffold-layout__list"]'
# A link to one job: a page that holds ANY is never empty, whatever its cards read (the selectors can miss cards; a job's own address cannot hide).
JOB_LINK = 'a[href*="/jobs/view/"]'
SEVERITY = ("challenge", "unusual-activity", "usage-limit", "restricted", "sign-in")      # the most severe kind the evidence names is the verdict's
PATH_KINDS = (("/checkpoint", "challenge"), ("/authwall", "sign-in"), ("/uas/", "sign-in"), ("/login", "sign-in"), ("/signup", "sign-in"))
KIND_PATHS = {"results": ("/jobs/",), "posting": ("/jobs/view/", "/comm/jobs/view/"), "reply": ("/messaging/", "/mynetwork/", "/notifications/", "/feed/", "/in/"), "panel": ("/jobs/search-results/",),
              "people": ("/search/results/people/", "/search/results/all/", "/company/", "/in/", "/feed/", "/jobs/view/", "/comm/jobs/view/")}      # `people`: a contact-path lookup (0.96.1, dev 1128); 0.97.0 (dev 1134): also the posting layout a lookup may START from (its "Meet the hiring team" block), judged by the same `main` evidence
RESULTS_PATH = KIND_PATHS["results"][0]
CARD_IDS = '[componentkey^="job-card-component-ref-"], [data-occludable-job-id], [data-job-id]'     # `ready_content.CARD_ID_SELECTOR`, held equal by a test
DISMISS = 'button[aria-label^="Dismiss"]'
CHALLENGE = ('iframe[src*="captcha"], iframe[src*="challenge"], iframe[src*="arkose"], iframe[src*="recaptcha"], '
             'form[action*="checkpoint"], form[action*="challenge"]')
MODAL = '[role="dialog"], [role="alertdialog"], [aria-modal="true"], dialog[open]'
PASSWORD = 'input[type="password"]'
NOTICE = '[role="alert"], [role="status"], [class*="toast"], [class*="authwall"], [class*="captcha"], [class*="global-alert"]'
# A NOTICE match is a notice only when it is one itself (public 306, dev 1087): role alert or status, or a class TOKEN that is `toast` or `global-alert` whole or as a BEM part
# (`artdeco-toast-item`, `global-alert--error`, `x__toast`) or that holds `authwall` or `captcha`. Never <body> or <html>, a layout class (`global-alert-offset-top`), a feature-flag
# class (`...-global-alert-lix-enabled-class`) or the empty toast container (`artdeco-toasts`).
ROLEISH = '[role="alert"], [role="status"]'
TOKEN = "authwall|captcha|(^|[-_])(toast|global-alert)($|--|__|-item)"
LIVE = '[aria-live]'                # counted unless its value is `off`
MAIN = 'main, [role="main"]'
LAYOUT = MAIN + ', nav, header, footer, aside, [role="navigation"], [role="banner"], [role="contentinfo"], [role="complementary"]'
BLOCKS = 'div, p, section, article, ul, ol, li, table, form, h1, h2, h3, h4, h5, h6, header, footer, nav, aside, main, dialog'
NOISE = 'script, style, noscript, template, code, svg'
BROWSER_PROTOS = ("", "about:", "chrome-error:", "chrome:", "edge:", "data:", "blob:")
COMMON_KEYS = ("proto", "host", "path", "ready", "password", "challenge", "modal", "notice", "banner", "lang", "kinds", "phrases", "fp")
KIND_KEYS = {"results": ("cards", "text", "dismiss", "empty", "jobs"), "posting": ("about", "removed"), "reply": ("region",), "panel": ("about", "removed", "search"), "people": ("region",)}
STR_KEYS = ("proto", "host", "path", "lang", "fp", "search")      # `search`: the panel kind's own key (a read holds only its kind's keys)
INT_KEYS = ("password", "challenge", "modal", "notice", "banner", "cards", "text", "dismiss", "about", "region", "jobs")
PHRASE_KEYS = ("kind", "phrase", "in_region")
READ_KEYS = {kind: COMMON_KEYS + KIND_KEYS[kind] for kind in KINDS}
# Every `reason=` word that can follow `UNREAD` (jobsearch 0.95.4, dev 1103; before it, `WARNING unclear`): this page could not be read as an ordinary page of its kind. Never an account warning.
REASONS = ("shape", "changing", "not-linkedin", "loading", "wrong-path", "language", "modal", "notice", "banner", "no-cards", "cards-without-text", "no-dismiss", "no-about", "no-main", "wrong-job")      # `wrong-job`: a panel whose `currentJobId` is not the address it was judged against (0.96.0, dev 1124)
POSTINGS = ("posting", "panel")      # the kinds that read an "About the job" block and may be `REMOVED`
REGION_KINDS = ("reply", "people")   # the kinds whose evidence is the `main` landmark (`no-main`)
# A page rule belongs to its kind (0.96.1, dev 1128; owner: a layout rule of one page kind never fires on another): these words are reached only for these kinds, held by a test.
KIND_REASONS = {"results": ("no-cards", "cards-without-text", "no-dismiss"), "posting": ("no-about",), "panel": ("no-about", "wrong-job"), "reply": ("no-main",), "people": ("no-main",)}
REFUSED_REASON = "not-the-script"   # `REFUSED reason=...`: the result did not come from the shipped script (its `fp` differs or is absent)

# The only identifiers the scripts may reference: documentation the test's own failure points back to. The test derives what each constant really contains and holds it to this list.
# `toString`, `charCodeAt`, `padStart`, `imul` and `Set` are the fingerprint's and the region walk's; `childNodes` and `nodeType` read the own text of an element that holds a region.
ALLOWED_CALLS = ("location.protocol", "location.hostname", "location.pathname", "document.readyState", "document.querySelectorAll", "document.body",
                 "getAttribute", "closest", "parentElement", "children", "childNodes", "nodeType", "textContent", "innerText", "querySelectorAll", "setTimeout", "Promise",
                 "checkVisibility", "matches", "classList", "location.search", "toString", "charCodeAt", "padStart", "imul", "Set", "String.fromCharCode")

# The one template: a NAMED async function expression, so that `pageWarning.toString()` is its own source. `@@CONSTS@@` is the tables above, written by `js_literal` (one source: the test checks each is in
# the constant); `@@EXTRA@@` the facts a kind adds to a read. The shipped script is `(` + this + `)()`. Nothing else is a hole.
FUNCTION = r"""async function pageWarning() {
  const @@CONSTS@@;
  const lower = s => (s || '').toLowerCase();
  const WS = new RegExp('[' + SPACE + ']+', 'g'), FOLDS = new RegExp('[' + FOLD + ']', 'g');
  const norm = s => lower(s).replace(FOLDS, "'").replace(WS, ' ').trim();
  const text = e => (e.innerText || '').trim();
  const shown = e => (typeof e.checkVisibility === 'function') ? e.checkVisibility({checkOpacity: true, checkVisibilityCSS: true}) : true;
  const token = new RegExp(TOKEN);
  const sleep = () => new Promise(r => setTimeout(r, GAP));
  const fp = (() => {
    let h = 0x811c9dc5;
    const s = pageWarning.toString().replace(WS, '');
    for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 0x01000193) >>> 0;
    return h.toString(16).padStart(8, '0');
  })();
  const read = () => {
    const keyOf = e => e.getAttribute('componentkey') || e.getAttribute('data-occludable-job-id') || e.getAttribute('data-job-id');
    const dismissed = e => e.querySelectorAll(DISMISS).length > 0 || (!!e.closest('li') && e.closest('li').querySelectorAll(DISMISS).length > 0);
    const at = Object.create(null), cards = [], regions = [], content = [];
    for (const e of Array.from(document.querySelectorAll(IDS))) {
      const id = keyOf(e);
      if (!id) continue;
      if (at[id] === undefined) { at[id] = cards.length; cards.push({t: '', d: false}); }
      const c = cards[at[id]];
      if (text(e).length > c.t.length) c.t = text(e);
      c.d = c.d || dismissed(e);
      regions.push(e);
      content.push(e);
      if (e.closest('li')) { regions.push(e.closest('li')); content.push(e.closest('li')); }
    }
    if (cards.length === 0) {
      const seen = [];
      for (const b of Array.from(document.querySelectorAll(DISMISS))) {
        const c = b.closest('li') || b.parentElement;
        if (c && !seen.includes(c)) { seen.push(c); cards.push({t: text(c), d: true}); regions.push(c); content.push(c); }
      }
    }
    const page = norm(document.body ? text(document.body) : '');
    let about = 0;
    for (const h of Array.from(document.querySelectorAll('*'))) {
      if (h.children.length !== 0 || norm(h.textContent) !== 'about the job') continue;
      let b = h.parentElement;
      for (let i = 0; i < 2 && b && b !== document.body && b.children.length === 1; i++) b = b.parentElement;
      if (!b || b === document.body) continue;
      about = Math.max(about, text(b).length - text(h).length);
      if (b.querySelectorAll(IDS + ', ' + CHROME).length === 0) regions.push(b);
      if (!b.matches(LAYOUT) && b.querySelectorAll(IDS + ', ' + LAYOUT).length === 0) content.push(b);
    }
    for (const e of Array.from(document.querySelectorAll('[class*="' + POST + '"]'))) {
      if (Array.from(e.classList).includes(POST)) content.push(e);
    }
    const html = document.querySelectorAll('html')[0];
    const real = e => e !== document.body && e !== html && (e.matches(ROLEISH) || Array.from(e.classList).some(t => token.test(t)));
    const speaking = Array.from(document.querySelectorAll(NOTICE)).filter(real).concat(Array.from(document.querySelectorAll(LIVE)).filter(e => e.getAttribute('aria-live') !== 'off'));
    const dialogs = Array.from(document.querySelectorAll(MODAL)).filter(m => shown(m) && text(m).length > 0);
    const spoken = speaking.filter((e, i) => shown(e) && text(e).length > 0 && speaking.indexOf(e) === i);
    const inRegion = e => { for (let p = e; p; p = p.parentElement) { if (regions.includes(p)) return true; } return !!e.closest(LAYOUT); };
    let banner = 0;
    const loud = [];
    for (const e of Array.from(document.querySelectorAll('*'))) {
      if (e.querySelectorAll(BLOCKS).length !== 0 || e.closest(NOISE)) continue;
      const t = norm(e.innerText);
      if (t.split(' ').length >= PROSE && page.includes(t) && !inRegion(e)) { banner++; loud.push(t); }
    }
    const outside = [];
    for (const e of dialogs.concat(spoken)) { outside.push(norm(text(e))); loud.push(norm(text(e))); }
    const bare = content.length === 0 && document.querySelectorAll(MAIN).length === 0;
    const owned = new Set(content), holders = new Set();
    for (const r of content) { for (let p = r.parentElement; p; p = p.parentElement) holders.add(p); }
    const walk = e => {
      if (owned.has(e) || !shown(e)) return;
      if (!holders.has(e)) { outside.push(norm(text(e))); return; }
      for (const n of Array.from(e.childNodes)) { if (n.nodeType === 3) outside.push(norm(n.textContent)); }
      for (const c of Array.from(e.children)) walk(c);
    };
    if (document.body) walk(document.body);
    const inside = content.filter(shown).map(r => norm(text(r)));
    const phrases = [];
    for (const k of Object.keys(PHRASES)) {
      for (const p of PHRASES[k]) {
        const hit = (ORDINARY.includes(p) && !bare ? loud : outside).some(t => t.includes(p));
        if (hit) phrases.push({kind: k, phrase: p, in_region: false});
        if (inside.some(t => t.includes(p)) || (!hit && outside.some(t => t.includes(p)))) phrases.push({kind: k, phrase: p, in_region: true});
      }
    }
    return {proto: location.protocol, host: location.hostname, path: location.pathname, ready: document.readyState === 'complete',
            password: document.querySelectorAll(PASSWORD).length, challenge: Array.from(document.querySelectorAll(CHALLENGE)).filter(shown).length,
            modal: dialogs.length, notice: spoken.length, banner: banner, lang: html ? (html.getAttribute('lang') || '') : '',
            kinds: Object.keys(PHRASES).filter(k => phrases.some(x => x.kind === k && !x.in_region)), phrases: phrases, fp: fp, @@EXTRA@@};
  };
  for (let i = 0; i < WAIT && document.readyState !== 'complete'; i++) await sleep();
  const first = read();
  await sleep();
  return {first: first, second: read()};
}"""

# The typographic apostrophes the script folds to a straight one (U+2018, U+2019, U+02BC). The script builds them at run time (`js_literal`): never an escape in its text (dev 1094).
FOLD = "\u2018\u2019\u02bc"
# JavaScript's `\s` (ECMAScript WhiteSpace and LineTerminator), written out: the script removes it before it hashes its own source and folds it in page text, with a `RegExp` built from this
# set at run time, so its text carries no `\s` (dev 1094). `tests/test_sent_scripts_transport.py` holds it equal to node's `\s`.
JS_SPACE = "\x09\x0a\x0b\x0c\x0d \xa0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000\ufeff"

_EXTRA = {
    "results": "cards: cards.length, text: cards.filter(c => c.t.length > 0).length, dismiss: cards.filter(c => c.d).length, "
               "empty: @@EMPTY@@.filter(p => Array.from(document.querySelectorAll(@@EMPTY_REGION@@)).some(r => norm(text(r)).includes(p))), jobs: document.querySelectorAll(@@JOB_LINK@@).length",
    "posting": "about: about, removed: REMOVED.filter(p => outside.some(t => t.includes(p)))",
    "reply": "region: Array.from(document.querySelectorAll(MAIN)).reduce((m, e) => Math.max(m, text(e).length), 0)",
    "panel": "about: about, removed: REMOVED.filter(p => outside.some(t => t.includes(p))), search: location.search",
}
_EXTRA["people"] = _EXTRA["reply"]      # 0.96.1, dev 1128: the people kind runs the reply script byte for byte (same fingerprint, no new fence); only the judge's paths differ


def _consts():
    """The script's `const` list: every table of this module, written by `js_literal` (no escape, pure ASCII), under the name the script uses."""
    pairs = (("SPACE", JS_SPACE), ("FOLD", FOLD), ("GAP", GAP_MS), ("WAIT", WAIT_POLLS), ("PHRASES", PHRASES), ("ORDINARY", ORDINARY_PHRASES), ("REMOVED", REMOVED_PHRASES), ("POST", POST_CLASS), ("IDS", CARD_IDS), ("DISMISS", DISMISS), ("CHALLENGE", CHALLENGE),
             ("MODAL", MODAL), ("PASSWORD", PASSWORD), ("NOTICE", NOTICE), ("ROLEISH", ROLEISH), ("TOKEN", TOKEN), ("LIVE", LIVE), ("MAIN", MAIN), ("CHROME", LAYOUT.replace(MAIN + ", ", "")),
             ("LAYOUT", LAYOUT), ("BLOCKS", BLOCKS), ("NOISE", NOISE), ("PROSE", PROSE_WORDS))
    return ", ".join("%s = %s" % (name, js_literal(value)) for name, value in pairs)


def _units(ch):
    """The UTF-16 code units of one character, as `String.fromCharCode` takes them."""
    o = ord(ch)
    if o < 0x10000:
        return [o]
    o -= 0x10000
    return [0xD800 + (o >> 10), 0xDC00 + (o & 0x3FF)]


def _js_string(s):
    """A JavaScript expression for the string `s` with no backslash and nothing outside printable ASCII (dev 1094): plain runs quoted (double quotes, or single when the text holds a double
    quote and no single one), every other character built at run time by `String.fromCharCode(...)`, the pieces joined with `+`."""
    q = '"' if '"' not in s else ("'" if "'" not in s else '"')
    pieces, run, units = [], [], []
    for ch in s:
        if " " <= ch <= "~" and ch not in (q, "\\"):
            if units:
                pieces.append("String.fromCharCode(%s)" % ", ".join(str(u) for u in units))
                units = []
            run.append(ch)
        else:
            if run:
                pieces.append(q + "".join(run) + q)
                run = []
            units.extend(_units(ch))
    if run:
        pieces.append(q + "".join(run) + q)
    if units:
        pieces.append("String.fromCharCode(%s)" % ", ".join(str(u) for u in units))
    return " + ".join(pieces) or q + q


def js_literal(value):
    """`value` (an int, a string, a list or a dict of them) as a JavaScript expression that holds no backslash and no character outside printable ASCII (dev 1094): what the script's
    constants are written in. `json.dumps` wrote `\\u` escapes (its `ensure_ascii`), and the desktop app's pane decodes those before it runs the code, so the script's `toString()` was
    never the text Python hashed. `TypeError` on anything else (a bool, a float, None): a constant of another type is a mistake here, never rendered."""
    if isinstance(value, bool) or not isinstance(value, (int, str, list, tuple, dict)):
        raise TypeError("no JavaScript literal for %r" % (value,))
    if isinstance(value, int):
        return str(value)
    if isinstance(value, str):
        return _js_string(value)
    if isinstance(value, dict):
        return "{" + ", ".join("%s: %s" % (_js_string(k), js_literal(v)) for k, v in value.items()) + "}"
    return "[" + ", ".join(js_literal(v) for v in value) + "]"


def function_source(kind):
    """The async function expression of page kind `kind`, from `async` to its closing brace: exactly what `pageWarning.toString()` returns in the browser. `ValueError` on a kind that is not one of `KINDS`:
    a typo is loud, never rendered."""
    if kind not in KINDS:
        raise ValueError("unknown page kind %r; the kinds are %s" % (kind, ", ".join(KINDS)))
    # `@@EMPTY@@` (dev 1149) is written into the results read alone, never into the shared `const` list, so the posting, reply, panel and people scripts stay byte-unchanged
    extra = _EXTRA[kind].replace("@@EMPTY@@", js_literal(EMPTY_PHRASES)).replace("@@EMPTY_REGION@@", js_literal(EMPTY_REGION)).replace("@@JOB_LINK@@", js_literal(JOB_LINK))
    return FUNCTION.replace("@@CONSTS@@", _consts()).replace("@@EXTRA@@", extra)


def render(kind):
    """The script of page kind `kind`: its function expression, called. `ValueError` on a kind that is not one of `KINDS`."""
    return "(" + function_source(kind) + ")()"




def fingerprint_of(source):
    """The fingerprint the script computes of its own source: all white space removed, FNV-1a 32 bit over the UTF-16 code units, eight lower-case hex digits."""
    squashed = re.sub("[" + re.escape(JS_SPACE) + "]+", "", source).encode("utf-16-le")        # JavaScript's `\\s`, not Python's
    h = 0x811C9DC5
    for i in range(0, len(squashed), 2):
        h = ((h ^ (squashed[i] | squashed[i + 1] << 8)) * 0x01000193) & 0xFFFFFFFF
    return "%08x" % h


_RENDERED = {}
_FINGERPRINTS = {}


def script(kind):
    """The script of page kind `kind`, rendered once (`render` is pure, so the same string every time). `ValueError` on an unknown kind."""
    if kind not in _RENDERED:
        _RENDERED[kind] = render(kind)
    return _RENDERED[kind]


def fingerprint(kind):
    """The `fp` a read of the shipped script of `kind` carries. `ValueError` on an unknown kind."""
    if kind not in _FINGERPRINTS:
        _FINGERPRINTS[kind] = fingerprint_of(function_source(kind))
    return _FINGERPRINTS[kind]


def __getattr__(name):
    """`WARN_JS_FOR` (kind -> script) and `WARN_JS` (the results script) are module attributes rendered on first use, never at import (the segmentation rule G3: no work at import)."""
    if name == "WARN_JS_FOR":
        return {kind: script(kind) for kind in KINDS}
    if name == "WARN_JS":
        return script("results")
    raise AttributeError("module %r has no attribute %r" % (__name__, name))


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool) and v >= 0


def _phrase_ok(p):
    """One entry of `phrases`: exactly `{kind, phrase, in_region}`, a word of `PHRASES[kind]` and a real boolean."""
    return (isinstance(p, dict) and set(p) == set(PHRASE_KEYS) and isinstance(p["kind"], str) and p["kind"] in PHRASES and isinstance(p["phrase"], str)
            and p["phrase"] in PHRASES[p["kind"]] and isinstance(p["in_region"], bool))


def _well_formed(read, kind):
    """True when `read` is exactly the shape the script of `kind` returns: its keys, the right types, `text` and `dismiss` no more than `cards`, `kinds` a list of known kinds, `phrases` a list of
    vocabulary words with a boolean `in_region`, `removed` a list of `REMOVED_PHRASES`."""
    if not isinstance(read, dict) or set(read) != set(READ_KEYS[kind]):
        return False
    if not all(isinstance(read[k], str) for k in STR_KEYS if k in read) or not isinstance(read["ready"], bool):
        return False
    if not all(_is_int(read[k]) for k in INT_KEYS if k in read):
        return False
    if kind == "results" and (read["text"] > read["cards"] or read["dismiss"] > read["cards"]):
        return False
    if kind in POSTINGS and not (isinstance(read["removed"], list) and all(isinstance(w, str) and w in REMOVED_PHRASES for w in read["removed"])):
        return False
    if kind == "results" and not (isinstance(read["empty"], list) and all(isinstance(w, str) and w in EMPTY_PHRASES for w in read["empty"])):
        return False
    if not (isinstance(read["phrases"], list) and all(_phrase_ok(p) for p in read["phrases"])):
        return False
    return isinstance(read["kinds"], list) and all(isinstance(k, str) and k in PHRASES for k in read["kinds"])


def _on_linkedin(host):
    return host == "linkedin.com" or host.endswith(".linkedin.com")


def _english(lang):
    lang = lang.strip().lower()
    return lang == "" or lang == "en" or lang.startswith(("en-", "en_"))


def _evidence(read):
    """The warning kinds one read names: from the address, a challenge frame or form, a password input and the phrases outside the content regions."""
    kinds = set(read["kinds"])
    path = read["path"]
    kinds.update(kind for prefix, kind in PATH_KINDS if path.startswith(prefix))
    if read["challenge"]:
        kinds.add("challenge")
    if read["password"]:
        kinds.add("sign-in")
    return kinds


def _loose_evidence(read):
    """The account-signal kinds a read that FAILED the shape check still names, read tolerantly (review r1 probe A: a malformed answer carrying a password input or a challenge frame was a
    stop as `unclear` before 0.95.4 and must not become a quiet unread page): a positive integer `password` or `challenge`, a `path` string under a sign-in or checkpoint address, and the
    known phrase kinds of a `kinds` list. Anything it cannot read names nothing."""
    if not isinstance(read, dict):
        return set()
    kinds = set()
    for key, kind in (("password", "sign-in"), ("challenge", "challenge")):
        v = read.get(key)
        if isinstance(v, int) and not isinstance(v, bool) and v > 0:
            kinds.add(kind)
    path = read.get("path")
    if isinstance(path, str):
        kinds.update(kind for prefix, kind in PATH_KINDS if path.startswith(prefix))
    found = read.get("kinds")
    if isinstance(found, list):
        kinds.update(k for k in found if isinstance(k, str) and k in PHRASES)
    return kinds


def _unclear_reason(read, kind, job=None):
    """The word of the first rule an equal, LinkedIn, kind-less-of-evidence read breaks, or None when the page is recognized as an ordinary page of `kind` with nothing unexplained on it. For a posting
    whose block is absent and which holds one of LinkedIn's removed-posting sentences it is `"removed"`, which is not a reason word and not a warning."""
    if not read["ready"]:
        return "loading"
    if not read["path"].startswith(KIND_PATHS[kind]):
        return "wrong-path"
    if kind == "panel" and (not job or search_job(read["search"]) != job):
        return "wrong-job"
    if not _english(read["lang"]):
        return "language"
    for key, word in (("modal", "modal"), ("notice", "notice"), ("banner", "banner")):
        if read[key]:
            return word
    if kind == "results":
        if read["cards"] < 1:
            return "empty" if read["empty"] and read["jobs"] == 0 else "no-cards"      # dev 1149 (public 339): a page that SAYS, in its results region, the search found nothing, with no job link anywhere
        if read["text"] != read["cards"]:
            return "cards-without-text"
        return "no-dismiss" if read["dismiss"] != read["cards"] else None
    if kind in POSTINGS:
        if read["about"] >= ABOUT_MIN:
            return None
        return "removed" if read["about"] == 0 and read["removed"] else "no-about"
    if kind in REGION_KINDS:
        return "no-main" if read["region"] < REPLY_MIN else None
    raise ValueError("no page rule for kind %r" % (kind,))      # a kind added to KINDS without its own rule is loud, never another kind's rule


def kinds_of_path(path):
    """The page kinds whose paths `path` is under, in `KINDS` order (0.96.1, dev 1128): what a caller that judged a page as the wrong kind is told to use. `()` for a path of no kind."""
    path = path if isinstance(path, str) else ""
    return tuple(k for k in KINDS if path.startswith(KIND_PATHS[k]))


def _decisive(read, warn):
    """The phrases a warning of kind `warn` was decided by (outside the content regions, of that kind) followed by the in-region ones, or `[]` when no phrase decided it."""
    decisive = [dict(p) for p in read["phrases"] if not p["in_region"] and p["kind"] == warn]
    return decisive + [dict(p) for p in read["phrases"] if p["in_region"]] if decisive else []


def _judge(raw, tool_error, kind, job=None):
    """`(word, warning kind, cards, reason, phrases)`: the five-part answer behind `judge_reason` and `phrases_for` (see `judge_reason`; `word` is also `removed`, `empty`, `refused` or `unread`).
    jobsearch 0.95.4 (dev 1103): the account evidence of a well-formed answer is judged BEFORE the host and before the two reads are compared, so a page off LinkedIn, or one that changed
    between the reads, still stops when either read names a challenge, a sign-in or a phrase kind; every other page that is not ordinary is `unread`, never a warning."""
    if kind not in KINDS:
        raise ValueError("unknown page kind %r; the kinds are %s" % (kind, ", ".join(KINDS)))
    if tool_error:
        return "no-page", None, None, None, []
    value = raw
    if isinstance(raw, (str, bytes, bytearray)):
        try:
            value = json.loads(raw)
        except (TypeError, ValueError):
            return "unread", None, None, "shape", []
    if not isinstance(value, dict) or set(value) != {"first", "second"} or not (isinstance(value["first"], dict) and isinstance(value["second"], dict)):
        return "unread", None, None, "shape", []
    first, second = value["first"], value["second"]
    want = fingerprint(kind)
    if first.get("fp") != want or second.get("fp") != want:
        return "refused", None, None, REFUSED_REASON, []      # not the shipped script's own answer: nothing is said about the page
    if not (_well_formed(first, kind) and _well_formed(second, kind)):
        loose = _loose_evidence(first) | _loose_evidence(second)
        if loose:                                             # a malformed answer that still names an account signal stays a stop (no warning lost)
            return "warning", next(k for k in SEVERITY if k in loose), None, None, []
        return "unread", None, None, "shape", []
    if first == second and first["proto"] in BROWSER_PROTOS:
        return "no-page", None, None, None, []                # a page of the browser itself, read twice the same: no LinkedIn page was shown
    kinds = _evidence(first) | _evidence(second)              # an account signal on either read stops, wherever the page is and however it changed (review F4, F5)
    if kinds:
        warn = next(k for k in SEVERITY if k in kinds)        # the most severe across BOTH reads
        return "warning", warn, None, None, _decisive(first if warn in _evidence(first) else second, warn)
    if first != second:
        return "unread", None, None, "changing", []           # the page was still changing between the two reads
    if not _on_linkedin(first["host"]):
        return "unread", None, None, "not-linkedin", []
    reason = _unclear_reason(first, kind, job)
    if reason == "removed":
        return "removed", None, None, None, []
    if reason == "empty":
        return "empty", None, 0, None, []
    if reason:
        return "unread", None, None, reason, []
    return "ordinary", None, (first["cards"] if kind == "results" else None), None, []


def judge_reason(raw, tool_error=False, kind="results", job=None):
    """`(word, warning kind, cards, reason)`: `("ordinary", None, cards or None, None)`, `("warning", kind, None, None)` (an account signal: `SEVERITY`), `("unread", None, None, reason)` (the
    page could not be read as an ordinary page of `kind`: `REASONS`), `("no-page", None, None, None)`, and two words only the script's own answer can reach: `("removed", None, None, None)` (a
    posting LinkedIn shows as removed), `("empty", None, 0, None)` (a results page LinkedIn says holds no result: dev 1149) and `("refused", None, None, "not-the-script")` (the answer did not come from the shipped script) for what the script of `kind` returned (`raw`: its result
    as text, or an already-parsed value). `tool_error=True` says the tool call itself failed and gives `no-page` here; the journal's step makes it `unread reason=tool-error`. Text that is not
    JSON is `unread reason=shape`. `job` is the LinkedIn job id (digits) the page must show: a `panel` is ordinary only when its `search` names it (else `unread reason=wrong-job`); other kinds
    ignore it. `ValueError` on a `kind` that is not one of `KINDS`."""
    return _judge(raw, tool_error, kind, job)[:4]


def judge(raw, tool_error=False, kind="results", job=None):
    """`judge_reason` without the reason: `("ordinary", None, cards)`, `("warning", kind, None)`, `("unread", None, None)` or `("no-page", None, None)` (and `removed`, `refused`)."""
    word, warn, cards, _ = judge_reason(raw, tool_error, kind, job)
    return word, warn, cards


def phrases_for(raw, kind="results", tool_error=False):
    """The `phrases` a warning's journal row records: `[{kind, phrase, in_region}]`, the phrases that decided it (outside the content regions, of the verdict's kind) and the in-region ones, or `[]` when
    no phrase decided the verdict (a verdict of another word, or a warning from a rule that names none). Words of `PHRASES` only, never page text."""
    return _judge(raw, tool_error, kind)[4]


def verdict(raw, kind="results", tool_error=False, job=None):
    """`ORDINARY cards=<n>` (results) or `ORDINARY` (posting, reply, panel), `REMOVED` (posting, panel), `EMPTY` (results), `WARNING <kind>` (an account signal), `UNREAD reason=<word>` (this page could not be read: never an
    account warning, dev 1103), `REFUSED reason=not-the-script` or `NO-PAGE`: the one line the steps act on (see `judge_reason`)."""
    word, warn, cards, reason = judge_reason(raw, tool_error, kind, job)
    if word == "ordinary":
        return "ORDINARY cards=%d" % cards if kind == "results" else "ORDINARY"
    if word == "removed":
        return "REMOVED"
    if word == "empty":
        return "EMPTY"
    if word == "refused":
        return "REFUSED reason=%s" % reason
    if word == "unread":
        return "UNREAD reason=%s" % reason
    if word == "warning":
        return "WARNING %s" % warn
    return "NO-PAGE"
