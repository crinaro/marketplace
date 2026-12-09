"""The agents' tools as the host lists them, eighteen of the twenty-three (design 5.1; the report's five have a module of their own).

`TOOLS` is the table a `session.Session` takes: for each tool its arguments, the function behind it, a short description and
its side. Arguments are text, whole numbers, yes or no, and flat lists, since the hook signs nothing else; a record that has
parts is given as lists that run along each other. The limits here are the store's.
"""

from airpath import agentfindings, agentreads, agentwrites, kinds, questions, subjects
from readiness import citations, rules, schema

AGENT = "agent"
ID_LENGTH = 20
WORD_LENGTH = 60
RESULTS = kinds.ALL_RESULTS
PART_STATES = (rules.ANSWERED, rules.NOBODY, rules.NOT_CHECKED)
ADDED_KINDS = ("text", "outcome", "role", "date", "yes_no_not_known")

TOKEN = {"type": "string", "maxLength": 64, "description": "The token of your brief."}
PAGE = {"type": "integer", "minimum": 1, "maximum": 9999, "description": "Which page; the first when left out."}
CITED_PAGE = {"type": "integer", "minimum": 1, "maximum": 9999, "description": "The page it stands on."}
ID = {"type": "string", "maxLength": ID_LENGTH}
WORD = {"type": "string", "maxLength": WORD_LENGTH}
LABEL = {"type": "string", "maxLength": 60}
SOURCE = {"type": "string", "maxLength": ID_LENGTH, "description": "The ID of a source or an answer."}
FINDING = {"type": "string", "maxLength": ID_LENGTH, "description": "The finding's ID."}
REASON = {"type": "string", "maxLength": schema.REASON.limit, "description": "One sentence."}
MISSING = {"type": "string", "maxLength": schema.QUOTE.limit, "description": "Or the source that is missing."}
LAST = {"type": "boolean", "description": "Yes on the one that comes last: it closes the register."}

CONTENT = {
    "statement": {"type": "string", "maxLength": schema.STATEMENT.limit, "description": "One line."},
    "result": {"type": "string", "enum": RESULTS, "maxLength": WORD_LENGTH, "description": "Left out where a kind has none."},
    "basis": {"type": "string", "enum": rules.BASES, "maxLength": WORD_LENGTH,
              "description": "The kind of evidence behind it; none when nothing is cited."},
    "reason": {"type": "string", "maxLength": schema.REASON.limit,
               "description": "For not_checked: nobody_looked or nobody_knows. For does_not_apply: one sentence."},
    "sources": {"type": "array", "items": ID, "maxItems": 20, "description": "The source of each citation."},
    "pages": {"type": "array", "items": CITED_PAGE, "maxItems": 20, "description": "Along with sources: the page of each."},
    "quotes": {"type": "array", "items": {"type": "string", "maxLength": schema.QUOTE.limit}, "maxItems": 20,
               "description": "Along with sources: the words, exactly as they stand on the page."},
    "stances": {"type": "array", "items": {"type": "string", "enum": citations.STANCES, "maxLength": WORD_LENGTH},
                "maxItems": 20, "description": "Along with sources: says it is there, or says it is absent; there if empty."},
    "cited_for": {"type": "array", "items": WORD, "maxItems": 20,
                  "description": "Along with sources: the part it is for; empty for none."},
    "parts": {"type": "array", "items": WORD, "maxItems": 12, "description": "The parts of the kind, all of them, in order."},
    "part_states": {"type": "array", "items": {"type": "string", "enum": PART_STATES, "maxLength": WORD_LENGTH},
                    "maxItems": 12, "description": "Along with parts."},
    "part_texts": {"type": "array", "items": {"type": "string", "maxLength": schema.QUOTE.limit}, "maxItems": 12,
                   "description": "Along with parts; empty where the state is not answered."},
}

PAGED = {"type": "object", "additionalProperties": False, "required": ["token"], "properties": {"token": TOKEN, "page": PAGE}}
READ = {"type": "object", "additionalProperties": False, "required": ["token", "source"],
        "properties": {"token": TOKEN, "source": SOURCE, "page": PAGE}}
SUBJECT = {"type": "object", "additionalProperties": False, "required": ["token", "act"], "properties": {
    "token": TOKEN, "act": {"type": "string", "enum": ("propose", "change", "withdraw"), "maxLength": WORD_LENGTH},
    "subject": {"type": "string", "maxLength": ID_LENGTH, "description": "The one to change or withdraw."},
    "kind": {"type": "string", "enum": subjects.GROUPS, "maxLength": WORD_LENGTH},
    "label": LABEL, "order": {"type": "integer", "minimum": 1, "maximum": 99, "description": "Its place; last if left out."},
    "answers": {"type": "string", "maxLength": ID_LENGTH, "description": "The cross-check point it answers."}, "last": LAST}}
CROSSCHECK = {"type": "object", "additionalProperties": False, "required": ["token"], "properties": {
    "token": TOKEN,
    "texts": {"type": "array", "items": {"type": "string", "maxLength": schema.REASON.limit}, "maxItems": 30,
              "description": "One sentence for each point; none when there is nothing to raise."},
    "subjects": {"type": "array", "items": ID, "maxItems": 30, "description": "Along with texts: whom it is about, or empty."},
    "sources": {"type": "array", "items": ID, "maxItems": 30, "description": "Along with texts: the source, or empty."},
    "missing": {"type": "array", "items": {"type": "string", "maxLength": schema.QUOTE.limit}, "maxItems": 30,
                "description": "Along with texts: the source that is missing, where none is named."}}}
QUESTION = {"type": "object", "additionalProperties": False, "required": ["token", "act"], "properties": {
    "token": TOKEN, "act": {"type": "string", "enum": ("add", "pair", "order"), "maxLength": WORD_LENGTH},
    "text": {"type": "string", "maxLength": questions.ADDED_LENGTH, "description": "The question added."},
    "topic": {"type": "string", "maxLength": WORD_LENGTH, "description": "One of the topics questions_read shows."},
    "per": {"type": "string", "enum": questions.PERS, "maxLength": WORD_LENGTH, "description": "What it is put for."},
    "answer_kind": {"type": "string", "enum": ADDED_KINDS, "maxLength": WORD_LENGTH, "description": "Text if left out."},
    "pair": {"type": "array", "items": LABEL, "maxItems": 2, "description": "Two teams or two systems, as the sources name them."},
    "order": {"type": "array", "items": ID, "maxItems": 40, "description": "Question IDs: the whole of each exchange."}}}
QUESTION_CHALLENGE = {"type": "object", "additionalProperties": False, "required": ["token", "question", "act"], "properties": {
    "token": TOKEN, "question": {"type": "string", "maxLength": ID_LENGTH, "description": "An added question's ID."},
    "act": {"type": "string", "enum": ("objected", "none"), "maxLength": WORD_LENGTH},
    "reason": {"type": "string", "maxLength": schema.REASON.limit,
               "description": "The words that presume an answer, and a wording that would not."},
    "source": SOURCE, "missing": MISSING}}
INSTRUCTION = {"type": "object", "additionalProperties": False, "required": ["token"], "properties": {
    "token": TOKEN, "source": SOURCE, "page": CITED_PAGE,
    "quote": {"type": "string", "maxLength": schema.QUOTE.limit, "description": "Its words, exactly as the page has them."},
    "what": {"type": "string", "maxLength": schema.QUOTE.limit, "description": "What it asks for, or where it stands."}}}
PROPOSE = {"type": "object", "additionalProperties": False, "required": ["token", "kind", "subject", "key", "statement"],
           "properties": {
               "token": TOKEN, "kind": {"type": "string", "enum": kinds.NAMES, "maxLength": WORD_LENGTH},
               "subject": {"type": "string", "maxLength": ID_LENGTH, "description": "A subject's ID, or path."},
               "key": {"type": "string", "maxLength": WORD_LENGTH, "description": "As own_findings lists what you owe."},
               "last": {"type": "boolean", "description": "Yes on the last pair found, when no pair was named to you."},
               **CONTENT}}
REVISE = {"type": "object", "additionalProperties": False, "required": ["token", "finding", "statement"], "properties": {
    "token": TOKEN, "finding": FINDING,
    "challenge": {"type": "string", "maxLength": ID_LENGTH, "description": "The objection it answers."}, **CONTENT}}
CHALLENGE = {"type": "object", "additionalProperties": False, "required": ["token", "finding", "act"], "properties": {
    "token": TOKEN, "finding": FINDING, "act": {"type": "string", "enum": ("objected", "none"), "maxLength": WORD_LENGTH,
                                                "description": "none: examined, no challenge."},
    "text": {"type": "string", "maxLength": schema.REASON.limit, "description": "The objection, one sentence."},
    "source": SOURCE, "missing": MISSING,
    "would_change": {"type": "string", "maxLength": schema.WORDS.limit, "description": "What would change the result."},
    "would_change_to": {"type": "string", "enum": RESULTS, "maxLength": WORD_LENGTH, "description": "And to which."},
    "needs_person": {"type": "boolean", "description": "Yes when only the person can supply what is missing."}}}
ANSWER = {"type": "object", "additionalProperties": False, "required": ["token", "challenge", "act", "reason"], "properties": {
    "token": TOKEN, "challenge": {"type": "string", "maxLength": ID_LENGTH, "description": "The objection's or point's ID."},
    "act": {"type": "string", "enum": ("accepted", "revised", "held", "reworded", "withdrawn"), "maxLength": WORD_LENGTH},
    "reason": REASON, "revision": {"type": "integer", "minimum": 1, "maximum": 9, "description": "The revision that answers it."},
    "text": {"type": "string", "maxLength": questions.ADDED_LENGTH, "description": "The reworded question."}}}
REJOIN = {"type": "object", "additionalProperties": False, "required": ["token", "challenge", "act", "reason"], "properties": {
    "token": TOKEN, "challenge": {"type": "string", "maxLength": ID_LENGTH, "description": "Your objection's ID."},
    "act": {"type": "string", "enum": ("settled", "maintained"), "maxLength": WORD_LENGTH}, "reason": REASON}}
CHECK = {"type": "object", "additionalProperties": False, "required": ["token", "finding", "act"], "properties": {
    "token": TOKEN, "finding": FINDING, "act": {"type": "string", "enum": ("supported", "refused"), "maxLength": WORD_LENGTH},
    "reason": REASON}}

TOOLS = {
    "sources_index": (PAGED, agentreads.sources_index, "Lists files, imported records and answers, each with its date and what "
                      "it is; an answer with its role, question and subject.", AGENT),
    "source_read": (READ, agentreads.source_read, "Returns one page of a source or an answer. The page counts as read by your "
                    "token.", AGENT),
    "subjects_read": (PAGED, agentreads.subjects_read, "Lists the register in order; to the one who answers the cross-check, "
                      "its points too.", AGENT),
    "subject_propose": (SUBJECT, agentwrites.subject_propose, "Proposes, changes or withdraws one step, system or agent team.",
                        AGENT),
    "own_findings": (PAGED, agentreads.own_findings, "Lists what you still owe with its keys, what you filed, and the "
                     "objections to it.", AGENT),
    "batch_findings": (PAGED, agentreads.batch_findings, "Lists the findings your token names with their citations, your own "
                       "objections and the answers to them.", AGENT),
    "funding_candidates": (PAGED, agentreads.funding_candidates, "Lists the findings a funding sentence may be about, in order.",
                           AGENT),
    "question_propose": (QUESTION, agentwrites.question_propose, "Adds a question, names a pair, or records the order, which "
                         "closes the dispatch.", AGENT),
    "questions_read": (PAGED, agentreads.questions_read, "Lists the interview's questions, those added, and the objections to "
                       "these.", AGENT),
    "question_challenge": (QUESTION_CHALLENGE, agentwrites.question_challenge, "Records an objection to an added question, or "
                           "that it was examined.", AGENT),
    "instruction_report": (INSTRUCTION, agentwrites.instruction_report, "Records that a text tells its reader to do something.",
                           AGENT),
    "finding_propose": (PROPOSE, agentfindings.finding_propose, "Files one finding you owe.", AGENT),
    "finding_revise": (REVISE, agentfindings.finding_revise, "Gives a challenged finding of yours a new text.", AGENT),
    "challenge_file": (CHALLENGE, agentfindings.challenge_file, "Records an objection to a finding, or that it was examined.",
                       AGENT),
    "challenge_answer": (ANSWER, agentfindings.challenge_answer, "Answers one objection, or one point of the cross-check.", AGENT),
    "challenge_rejoin": (REJOIN, agentfindings.challenge_rejoin, "Says whether an answer settles your objection.", AGENT),
    "crosscheck_record": (CROSSCHECK, agentwrites.crosscheck_record, "Records the points against the register, or that there "
                          "are none.", AGENT),
    "check_record": (CHECK, agentfindings.check_record, "Records whether the sources carry a finding.", AGENT),
}
