# The two file formats

This page describes the two kinds of file this plugin can write or read as data: the evidence file of one run, and the
short summary that the companion plugin for a shared environment will write. Each has a JSON Schema in this plugin:
`reference/schemas/store.json` and `reference/schemas/summary.json`. Both are made from the table the program itself
checks against, and a test fails when one differs from it. A few rules have no form in JSON Schema; there the schema
carries a description or a comment, and the program decides.

Both files list where work is weak. Treat either one as you would a list of unlocked doors.

## Rules both formats share

- **The first key is `marker`.** It reads `readiness-file/1` and then the id of the plugin that wrote the file. The same
  id must be in `plugin`.
- **`schema` and `version` come next.** A reader takes version 1 and nothing else. For any other number it stops and
  names both: the one it found and the ones it reads.
- **Keys are exact.** One key too many, one too few, a value of the wrong type or over its length: the file is refused,
  with a code that says which rule. A value that may be absent is written as `null`; its key stays.
- **Numbers are whole** and below 2 to the power 53. Dates are `2026-11-24`; instants are `2026-11-24T10:00:00Z`.
- **Text is clean.** It is in Unicode's composed form (NFC), and holds no control, formatting, private-use, surrogate,
  tag or line-separator character. Everything is one line except the answers to questions. A reader refuses other text
  and never mends it.
- **A label** (the name of a system, a team or a stage of the work) is at most 60 characters: letters, digits, spaces
  and `-.,&'()/+:#_`, no web address.
- **A short code**, such as a result or a phase, is lower-case letters, digits and underscores.

## The evidence file: `readiness-store`, version 1

`evidence/run-<n>.jsonl`, in UTF-8, one JSON value a line. The first line says what the file is. Each later line is one
event, and no line is ever changed: what is true now is worked out by reading the events in order.

**First line.** `marker`, `schema`, `version`, `plugin`, `plugin_version`; `grants_sha256`, the digest of the list of
which tool answers whom; `run`; `created`; `questions_version` and `questions_sha256`, which set of questions was asked;
and `project`, the project folder's name, path and identity on its disk, so that a copy can be told from the original.

**Every event** has `seq` (its number), `at` (when), `type`, `by`, `prev` and `body`. `prev` is the SHA-256 of the line
before it, which shows a torn or edited line and says nothing about who made the file. `by` says which caller the event
came from: `caller` (`main` for the conversation, `agent`, `helper` for the program itself, `unsigned` for a refused call
that carried no signature), then the agent's name, its own id, the id of its token, and the id of the tool call. Where a
person was asked to approve a call, that tool-call id is the prompt's. Several confirmations may come from one prompt.

| group | event types | what they hold |
|---|---|---|
| before anything is read | `consent`, `route`, `route_confirmed`, `scope`, `setting` | who agreed and to which files, by name, size and digest, in parts; which account the model runs under and whether it is approved; the request being looked at and its sponsor; role-only mode, the deletion date, a new run |
| sources | `source`, `source_refused`, `source_described`, `source_period`, `import` | what was read and how much of each file was not; what was refused and by which rule; what the person said each file is; the first and last day a file covers, when the person gave them; a file brought from the companion plugin |
| questions | `question`, `question_challenge`, `question_answer`, `answer`, `answer_refused`, `read_back`, `demonstration` | a question added for this run, its order or its pair; an objection and its reply; each answer with the role and the day, and for 1a the things a person named; the answers a person was shown back as recorded; what was shown when someone showed it. A refused answer's words are not kept |
| the path | `subject`, `crosscheck`, `subjects_confirmed`, `subject_late` | each stage, system or team with its label, its lasting id and its place; what a second reader pointed out; the list the person agreed to; one the person added after that, marked late |
| the configuration scan | `scan_chosen`, `scan_item` | whether the person chose the scan or skipped it; if chosen, the date, a digest of the counts the reader returned (its files and items, never the names), each of the six files with what happened to it, and each line as kind, scope, transport and counts, the names of the servers, plugins and hooks behind each line, and the account connectors the session listed (the first 40, and how many more; none for a skip), never a path or value; then each line confirmed or left out by the person, by its number, against that digest |
| the agents' work | `token`, `dispatch_closed`, `gave_up`, `given_up_role`, `read` | which job a token was for (its digest, never the token); how a job ended; what the person ended and what that leaves open; which pages were opened |
| findings | `finding`, `revision`, `challenge`, `challenge_answer`, `challenge_rejoin`, `check` | the sentence, its result, what it rests on, the cited pages, its parts; each change; each objection with what would change the result; each reply; what the last check said |
| the person | `confirmation`, `decision`, `group_confirmed`, `group_rejected`, `owner_acceptance`, `person_done` | one event for each finding confirmed or disputed, with the person's words; a settled dispute; who accepted owning something; the counts at the end |
| the report | `draft`, `review`, `moved`, `return`, `render` | the sentences offered for the report; what the reader of the draft would do with each finding; what went to the evidence file; the one return; each report with its digest, pages and words |
| notes | `instruction`, `refusal`, `refusal_count`, `key_replaced`, `folder`, `project_items`, `ignore_rewritten` | text in a source that told an agent what to do; refused calls and how many; a new signing key; a folder that moved; what the project itself had loaded, by name; a missing ignore file written again |

A citation keeps the page, the place on it, a digest of the words, and the words themselves unless role-only mode is on.
In role-only mode no quote and no owner's name is kept.

**Another plugin's evidence file.** The companion plugin writes the same format with its own kinds of finding. Of such a
file this plugin reads `source`, `answer` and `question` events only. The rest are counted and left alone.

## The summary: `readiness-summary`, version 1

One JSON object. It holds codes, counts and short labels and no sentences, so that a map of weak points carries as little
as it can.

| key | what |
|---|---|
| `marker`, `schema`, `version`, `plugin`, `plugin_version` | what wrote it, as above |
| `date` | the day it describes |
| `unit` | the part of the organization: a label of at most six words |
| `systems` | up to 100 labels, each of at most six words |
| `outcomes` | up to ten, each with `code` from 1 to 10, `result`, `basis`, and `owner`: `accepted`, `proposed` or `none` |
| `exposures` | up to 100, each with `class`, `route_kind` and `reason` as short codes, and `rank` |
| `counts` | `what` and `count`, up to 30 |
| `is_map_of_weaknesses` | always `true` |

`basis` is one of four words, and says what a result rests on, from weakest to strongest:

| `basis` | what it means |
|---|---|
| `none` | nothing is cited. A finding that cites something never carries it |
| `stated_by_role` | what is cited is an answer someone gave in a role, or an imported summary |
| `documented` | what is cited is a file the person called a document or policy, or one with no date given: it describes something and does not show it working |
| `shown_working` | the person said the cited file is a log extract, a test result, a configuration export or a record of the work, with its own date, or said what was shown with an answer, with the day |

A result of `achieved` or `partly_achieved` is accepted only on `shown_working`. An author may state a lower basis than
the citations allow and never a higher one. An imported summary is always `stated_by_role`.

**The six-word limit.** Every label in a summary (`unit` and each entry of `systems`) is at most 60 characters and at
most six words, and no other key holds free text. That keeps any run of eight words in a summary from being copied from
a source, so a map of weak points carries as little as it can.

`result` is one of `achieved`, `partly_achieved`, `described_not_shown`, `not_achieved`, `disputed`, `not_checked` and
`does_not_apply`.

A summary older than 90 days, dated in the future, or from another organization is not taken in. What is taken in is
never a finding here: it is something another file states.
