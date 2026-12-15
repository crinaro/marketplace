# Privacy and your data: ai-readiness

ai-readiness works from the files you choose and the answers you give, and writes findings and a report about one
customer request. This page says where that goes, where its files are and how to delete them. The limits of all this
are in the README under "What this does not cover"; read them as part of this page.

## What it opens

What it opens, reads, counts, keeps and names of your files, settings and answers, and when, is the README's "What it
opens, and when".

What the configuration scan shows is an interpretation of what those files allow, and may be wrong.

## What it sends, and where

<!-- begin generated block data: rendered from reference/fixedtext.json, do not edit by hand -->
The plugin's helper opens no network socket and the plugin sends nothing to Crinaro; the host application and its
model provider process what the model reads, under the arrangement of the account this session runs under, which may
be a personal account and not an organization's.
<!-- end generated block data -->

<!-- begin generated block network: rendered from reference/fixedtext.json, do not edit by hand -->
The system fetches each file the helper reads. Where the project is on a network drive or share, or its `.git` file or
link, or git's `commondir` file, points to a folder elsewhere, reading it can reach the network.
<!-- end generated block network -->

The plugin's helper starts no other program. There is no server of ours, no telemetry and no analytics. Before any
agent works on the files you copied, the plugin asks which account and service the session uses and whether that
account is approved for this material.

## Where its files are

Everything is in the folder `ai-readiness` inside your project folder, on the computer the session runs on: your copies
in `sources/` and `imports/`, and what the plugin writes in `evidence/` and `report/`.
[Its files, and deleting them](docs/user/your-files.md) lists each.

The folder is marked ignored for git. That does not stop a forced add, a git clean-up, a build, a backup or a sync program
from copying or deleting it; the README lists them. Where the system allows, the folder is set so that only you, and
whoever administers the computer, can open it. Any other session, tool or program that you run on the project can read
it.

**The files hold a map of where your organization is weak.** Handle them as such.

The app keeps its own transcript of the conversation and of the agents, and may keep large results in its own folders.
That is the app's, not the plugin's.

## How long the files stay

Until you delete it. The report proposes a deletion date, 90 days after it is made, and the plugin reminds you at the
end and when you next start after that date. It deletes nothing of yours unasked.

Type `/ai-readiness:delete-assessment` to delete what the plugin wrote: the evidence, the reports, the key and the lock,
then any of its folders left empty, and its `.gitignore` once nothing else is there. Files your system makes there by itself, and any other file someone put there, stay; which of them the result names is
in the README's "What it opens, and when". Your own
copies in `sources/` and `imports/` are not touched. Deleting does not reach what a sync program has copied, backups,
the app's transcripts, what the model provider keeps, or any copy that a build, a deploy or git took. Uninstalling the
plugin leaves the folder in place.

## Advisors

An advisor who runs this for a client keeps copies only as their agreement with the client allows. The plugin cannot
enforce that agreement.

## Who it is for

ai-readiness is not intended for anyone under 18.

## Contact

marketplace@crinaro.ai
