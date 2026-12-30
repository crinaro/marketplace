"""The second report: where the scan found something shaped like a secret, and what to do about it (part 2 design 3.2).

It holds a kind, a place and a count. The scan keeps no value, so none can be printed here.
"""

import datetime
from collections import OrderedDict

from reach import advice, detect, secretscan
from reach.report import bullets, text, wrap
from reach.shownname import shown_path

MARK = "<!-- ai-readiness secrets report, made by the ai-readiness plugin: replaced on each run -->"
MOST_ROWS, MOST_PLACES, MOST_PATHS, WHOLE_NAME = 300, 5, 20, 200
KINDS = {
    "aws_key_id": "an AWS key's name (its secret half may be beside it)", "github_token": "a GitHub token", "github_fine_token": "a GitHub token",
    "gitlab_token": "a GitLab token", "slack_token": "a Slack token", "slack_hook": "a Slack web hook", "stripe_key": "a Stripe key",
    "google_key": "a Google API key", "google_client_secret": "a Google client secret", "model_provider_key": "an AI provider's key",
    "npm_token": "an npm token", "pypi_token": "a PyPI token", "sendgrid_key": "a SendGrid key", "hugging_face_token": "a Hugging Face token",
    "digital_ocean_token": "a DigitalOcean token", "shopify_token": "a Shopify token", "atlassian_token": "an Atlassian token",
    "private_key_block": "a private key (this cannot say whether a passphrase locks it)", "json_web_token": "a sign-in token (it may have expired)",
    "connection_string": "an address with a password in it", "docker_auth": "a Docker sign-in", "cluster_key": "a Kubernetes private key",
    "npm_auth": "an npm sign-in", "netrc": "a password for a web host", "named_variable": "a variable named like a secret",
    "assignment": "a value given to a password or key", "random_value": "a random-looking value beside a word such as token",
}
WHY = dict(advice.RESULTS, **{
    secretscan.MOVED: "not opened: CLAUDE_CONFIG_DIR names a folder this may not look in", secretscan.DATABASE: "not opened: a database or its like",
    secretscan.BINARY: "not opened: not text", "not_a_file": "not opened: a folder", "link": "not opened: a link to another place, or a file with two names",
    "other_volume": "not opened: on another disk"})
LEFT_OUT = (
    "Claude Code's copies of files before an edit (file-history), its backups and its debug logs.",
    "Conversations of Codex and Grok Build, and conversations kept only in your claude.ai account.",
    "The Keychain, documents, code, and any file not on the list above.",
)


def day(seconds):
    """A time as this Mac's own date and hour."""
    return datetime.datetime.fromtimestamp(seconds).strftime("%Y-%m-%d %H:%M")


def _place(place, home):
    where = "<code>%s</code>" % text(shown_path(place.path, home, WHOLE_NAME))
    if place.line is not None:
        return "%s, line %d" % (where, place.line)
    project = "<code>%s</code>, " % text(shown_path(place.project, home, WHOLE_NAME)) if place.project else ""
    return "a conversation: %s%s <span class=\"quiet\">(%s)</span>" % (project, text(day(place.when)), where)


def _rows(secrets, home):
    """One line for each secret: files a person edits first, then the newest conversation."""
    def order(one):
        held = list(one.places.values())
        return (all(place.line is None for place in held), -max(place.when or 0 for place in held))
    lines = []
    for one in sorted(secrets, key=order)[:MOST_ROWS]:
        held = sorted(one.places.values(), key=lambda place: (place.line is None, -(place.when or 0)))
        more = len(held) - MOST_PLACES
        lines.append("<strong>%s</strong>%s%s" % (
            text(KINDS[one.kind]), ", the same one in %d places" % len(held) if len(held) > 1 else "",
            bullets([_place(place, home) for place in held[:MOST_PLACES]] + (["and %d more" % more] if more > 0 else []))))
    if len(secrets) > MOST_ROWS:
        lines.append("and %d more" % (len(secrets) - MOST_ROWS))
    return bullets(lines)


def reached(result):
    """How far back the conversations were read, in words."""
    if secretscan.MOVED in result.unopened:
        return "Conversations: not opened, because CLAUDE_CONFIG_DIR names a folder this may not look in."
    if result.stopped and result.oldest is None:
        return "Conversations: none was read; the time was up."
    if not result.conversations:
        return "Conversations: none was found."
    if result.stopped:
        return "Conversations: %d of %d files, newest first, back to %s. The time was up." % (
            result.conversations_read, result.conversations, day(result.oldest)[:10])
    return "Conversations: %d of %d files, all there are." % (result.conversations_read, result.conversations)


def make(result, home, version, made_at):
    """The report as text."""
    known, possible = result.group(detect.KNOWN), result.group(detect.POSSIBLE)
    parts = ["<h1>Secrets in files on this Mac</h1>",
             '<p class="quiet">Made %s by ai-readiness %s, on this Mac alone. No value, or part of one, is in this report or was sent anywhere.</p>'
             % (text(made_at), text(version)),
             "<p>This knows shapes. It misses a secret written as plain words, and will name some things that are not secrets.</p>"]
    if not result.opened:
        parts.append('<p class="note"><strong>No file could be opened, so this says nothing about secrets.</strong></p>')
    parts += ["<p>%s</p>" % text(reached(result)), "<h2>1. Shaped like a known key</h2>"]
    none = "<p>None of the shapes this knows, in the files it opened.</p>" if result.opened else "<p>Nothing was opened.</p>"
    parts.append(_rows(known, home) if known else none)
    parts += ["<h2>2. Possible secrets</h2>",
              "<p>A word such as password or key beside a value. Look before you act: example code reads the same.</p>",
              _rows(possible, home) if possible else none]
    if result.full:
        parts.append('<p class="note">There were more than this keeps count of.</p>')
    parts += ["<h2>3. What to do</h2>",
              "<ol><li><strong>Replace the key at the service that gave it.</strong> That is the step that counts: treat a key in a conversation as sent to "
              "the AI provider, and one in any file as read by whatever ran here.</li>"
              "<li><strong>In a file:</strong> after replacing it, keep the new one in a password manager and take the old one out.</li>"
              "<li><strong>In a conversation:</strong> delete that session in the app if it is listed there. In a terminal, <code>claude purge</code> shows, "
              "then deletes, what Claude Code keeps for one project. Other copies may remain.</li>"
              "<li><strong>For what must stay:</strong> the protections below.</li></ol>",
              "<h3>How far each protection goes, weakest first</h3>",
              "<ol>%s</ol>" % "".join("<li><strong>%s</strong> %s</li>" % (text(lead), text(rest)) for lead, rest in advice.PROTECTIONS),
              "<p>The Code tab keeps conversations of any age unless <code>desktopSessionCleanupPeriodDays</code> is set in your own settings file. Setting it "
              "deletes your history, so this only tells you of it.</p>"]
    if result.unjudged:
        lines = ["%s: <code>%s</code>" % (text(kind), text(shown_path(path, home, WHOLE_NAME))) for kind, path in result.unjudged]
        parts += ["<h2>4. Sign-in files this could not judge</h2>",
                  "<p>Each is where a sign-in is kept, and nothing in it had a shape this knows. It may still hold one.</p>", bullets(lines)]
    parts += ["<h2>%d. What was opened, and what was not</h2>" % (5 if result.unjudged else 4),
              "<p>Opened, %d in all: your shell's start files and histories, the settings files the check reads, the sign-in and .env files it found, and Claude's "
              "saved conversations with their large pastes and outputs.</p>" % result.opened]
    grouped = OrderedDict()
    for why, paths in result.unopened.items():
        grouped.setdefault(WHY.get(why, "not read"), []).extend(paths)
    lines = ["%s: %s%s" % (text(why), ", ".join("<code>%s</code>" % text(shown_path(path, home, WHOLE_NAME)) for path in paths[:MOST_PATHS]),
                           " and %d more" % (len(paths) - MOST_PATHS) if len(paths) > MOST_PATHS else "") for why, paths in grouped.items()]
    parts += [bullets(lines) if lines else "", "<p>Never looked in:</p>", bullets(text(line) for line in LEFT_OUT),
              "<p>To look through whole code folders, a scanner such as Betterleaks or gitleaks does more. Some can also test a key against its service, "
              "which sends it.</p>",
              "<p>This report is itself a list of where to look. It is in <code>~/ai-readiness-report</code>; move that folder to the Trash when done.</p>"]
    return wrap(MARK, "Secrets in files on this Mac", parts)


def counts(result):
    """What the conversation is told: how many, and never a kind, a name, a file or a line."""
    lines = []
    if not result.opened:
        lines.append("No file could be opened, so this says nothing about secrets.")
    for words, group in (("shaped like a known key", detect.KNOWN), ("possible secrets", detect.POSSIBLE)):
        held = result.group(group)
        files = {place.path for one in held for place in one.places.values()}
        lines.append("%s: %d different, in %d file%s" % (words, len(held), len(files), "" if len(files) == 1 else "s") if held
                     else "%s: none of the shapes this knows, in the files it opened" % words if result.opened else "%s: not known" % words)
    lines.append("files opened: %d" % result.opened)
    lines += ["files %s: %d" % (WHY.get(why, "not read"), count) for why, count in sorted(result.not_opened().items()) if why != secretscan.MOVED]
    lines.append(reached(result))
    return lines
