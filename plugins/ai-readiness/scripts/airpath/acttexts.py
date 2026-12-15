"""What the person's prompts and cards say in plain words (design 5.4): a sentence for each act, each argument's name, the
question put for what the person supplies, and the choices on its card.

A card holds four choices at most, as the app's does: what a file is has five, so its card shows four and the question
names all five, the fifth typed in the person's own words. `TELLS` is the first line of every prompt but `confirm`'s, which begins with the person's own answer and words: a finding takes
the room. `NAMES` gives the name an argument has in the prompt where its short name is not plain. `ASKS` is the question for what
no question of the set asks; `CARDS` the choices where a few answers are common, and `CHOICES` the rest. All of it is read by a person, so all of it is approved with the other drafted texts.
"""

# What follows from each setting, and from a late subject: the prompt's `what_follows` (200 characters at most).
CONSEQUENCES = {
    "just_you": "This assessment is about you alone: some sixteen questions, no request, sponsor, roles, owners or files, and "
                "a report on your own setup. It cannot be changed once you choose it.",
    "quick": "A quick assessment about a group, meant to take about 10 minutes: the request, its path, and this "
             "computer's setup, with nothing challenged. It can be continued into the full one later.",
    "group": "This assessment is about a group: a request, a sponsor, roles and files. It cannot be changed once you choose it.",
    "role_only": "From now on no owner is named, file names show as IDs and no quote from a file is shown. A name typed in an "
                 "answer or inside a file cannot be found, so it may stay. This run cannot go back.",
    "deletion_date": "That day is printed in the evidence file and said when the report is made, as the day to delete this "
                     "assessment by. Nothing deletes itself.",
    "new_run": "This assessment is closed and its record and reports are kept; its key is replaced. Another begins beside "
               "it, with its own key.",
    "continue_full": "The quick report is kept as it is. The full assessment goes on in this record, asks only what the quick "
                     "one did not, and makes a report of its own.",
    "late_subject": "It goes at the end of the list, and the report marks it \"added late\": work already done did not look at "
                    "it.",
}

TELLS = {
    "consent_record": "Records that someone in your organization agreed this assessment may read the files copied into its "
                      "folder. Their number, formats and size follow.",
    "sources_describe": "Records what each of these files is, the period it covers and when it was last changed.",
    "import_file": "Takes in this summary of another assessment, and records whether it is about the same organization.",
    "delete_all": "Deletes what this assessment wrote in this folder; the .gitignore stays while your copies do. Your own "
                  "copies stay. It cannot be undone.",
    "route_record": "Records which account and service this session runs on, and whether they are approved for this material.",
    "route_confirm": "Confirms that this session runs on the account and service shown here.",
    "scope_record": "Records the one customer request this assessment follows, and whether its sponsor agreed to it.",
    "settings_set": "Changes one setting of this assessment.",
    "scan_choice": "Reads the files listed here.",
    "scan_confirm": "Records which of these lines go into the report.",
    "dispatch_give_up": "Gives up the work this agent still owed on the items listed.",
    "answer_demonstration": "Records that an answer was shown to be so, and what showed it.",
    "answers_read_back": "Confirms that these answers are recorded as they were given. If one is not, decline, and it is said again.",
    "subjects_confirm": "Confirms these names for the parts of the path, in this order.",
    "subject_add_late": "Adds one step, system or agent team to the confirmed list, which the report marks \"added late\".",
    "owner_accept": "Records that the owner named, or that person's lead, accepts the items listed.",
    "confirm_group": "Records that you confirm every finding listed, as a group. To take one out, reject this and say which.",
    "decide": "Records a decision of an open dispute for one of its two positions.",
    "person_done": "Ends the person's part of this assessment, with the counts as they stand.",
}
# consent_record's first line in a run about one person (AIR-14 and RDC-4 at `f8df9313`, AI-SDLC's words).
TELLS_ALONE = "Records that you agreed, for yourself."

CONSENT = {"act": "what_this_does", "role": "who_agreed", "date": "when_they_agreed",
           "synced": "is_the_folder_copied_elsewhere", "folder": "project_folder", "case": "kind_of_folder",
           "files": "how_many_files", "formats": "their_formats", "size": "total_size_in_bytes",
           "loaded": "settings_the_app_loaded", "loaded_count": "how_many_settings", "list_sha256": "check_code"}
ROUTE = {"account_holder": "whose_account", "service": "which_service", "contract": "under_which_agreement",
         "approved": "approved_for_this_material", "approved_by": "who_approved_it", "respondent": "you_work_as",
         "model_setting": "sent_elsewhere_or_other_model"}

NAMES = {
    "consent_record": CONSENT,
    "sources_describe": {"files": "file_names", "natures": "what_each_is", "dates": "last_changed",
                         "covers_from": "covers_from", "covers_to": "covers_to",
                         "unread": "parts_no_agent_is_given", "list": "check_code"},
    "import_file": {"file": "file_name", "size": "size_in_bytes", "plugin": "made_by", "date": "date_it_gives",
                    "unit": "unit_it_names", "same_organization": "same_organization"},
    "delete_all": {"files": "how_many_files"},
    "route_record": ROUTE,
    "route_confirm": dict(ROUTE, run_date="assessment_began", confirmations="findings_acted_on", made_in="made_in_folder"),
    "scope_record": {"request": "the_request", "accepted": "sponsor_agreed", "accepted_by": "who_said_so", "date": "when"},
    "settings_set": {"consequence": "what_follows", "run": "next_run", "date": "delete_by"},
    "scan_choice": {"choice": "your_choice", "reads": "what_it_reads", "account": "account_connectors"},
    "scan_confirm": {"answers": "your_answers", "lines": "what_it_found", "page": "names_page", "list": "check_code"},
    "dispatch_give_up": {"dispatch": "reference", "phase": "stage", "subjects": "what_is_given_up"},
    "answer_demonstration": {"answer": "reference", "role": "who_answered", "text": "what_they_answered",
                             "nature": "kind_of_evidence", "shown": "what_was_shown", "shown_on": "when_it_was_shown"},
    "answers_read_back": {"answers": "answers_as_recorded", "list": "check_code"},
    "subjects_confirm": {"labels": "names", "list": "check_code"},
    "subject_add_late": {"kind": "what_kind", "label": "its_name", "consequence": "what_follows"},
    "owner_accept": {"subjects": "what_they_own", "accepted_by": "who_accepts", "relation": "they_are",
                     "date": "when_they_accepted", "list": "check_code"},
    "confirm": {"act": "your_answer", "words": "your_words", "statement": "says",
                "sources": "shown_by", "others": "others_cited"},
    "confirm_group": {"words": "your_words", "group": "which_group", "about": "what_it_is_about", "findings": "findings_in_it",
                      "list": "check_code"},
    "decide": {"words": "why", "author": "author_says", "challengers": "challengers_say",
               "position": "decided_for", "result": "result_of_that", "who": "who_decides", "date": "when"},
    "person_done": {"confirmed": "findings_confirmed", "disputed": "findings_disputed",
                    "unconfirmed": "findings_not_confirmed", "operator_answered": "keyboard_person_answered",
                    "operator_confirmed": "keyboard_person_confirmed"},
}

ASKS = {
    "sources_describe": {
        "natures": "What is each file: a document or policy, a log extract, a test result, a configuration export, or a record "
                   "of the work (an export of requests with dates)?",
        "dates": "When was each file last changed?",
        "covers_from": "What period does each file cover: from which day?",
        "covers_to": "And to which day?"},
    "import_file": {"same_organization": "Is that summary about the same organization as this assessment?"},
    "scope_record": {"accepted_by": "Which role says the sponsor agreed, or did not?", "date": "On what date was that said?"},
    "settings_set": {"date": "By which day should this assessment be deleted?"},
    "scan_choice": {"choice": "Connectors added through your Claude account are in none of these files. If this session "
                              "sent a list of them, its names are in this conversation's transcript. If you scan, they are "
                              "kept on this computer, on the page named below, and a report about just you prints them; a "
                              "report about a group gives how many. Scan this computer's Claude Code setup, or skip it?"},
    "scan_confirm": {"answers": "The names behind each line are on the page named here, on this computer: open it before you "
                                "answer. A report about just you prints each line with its names; a report about a group "
                                "prints counts only. For each line: put it in the report, which others may read, or leave "
                                "it out?"},
    "answer_demonstration": {"shown": "What was shown?", "shown_on": "On what date was it shown?",
                             "nature": "What was it: a log extract, a test result, a configuration export, or a demonstration?"},
    "owner_accept": {"accepted_by": "Which role is accepting this?", "relation": "Is that the owner, or the owner's lead?",
                     "date": "On what date did they accept?"},
    "confirm": {"act": "Is this finding right, or do you dispute it?",
                "words": "If you dispute it, why, in your own words (200 characters at most; to confirm, you may leave it "
                         "empty)?"},
    "confirm_group": {"words": "Anything to add, in your own words (200 characters at most; you may leave it empty)?"},
    "subject_add_late": {"kind": "Is it a step, a system, or an agent team?", "label": "What is it called, in a few words?"},
    "decide": {"position": "Which of the two positions is it decided for?", "result": "Which result does that position have?",
               "words": "Why, in the words of whoever decides (100 characters at most)?",
               "who": "Which role decides?", "date": "On what date was it decided?"},
    "person_done": {"operator_answered": "Did you answer any of the questions yourself?",
                    "operator_confirmed": "Did you confirm any findings yourself?"},
}

UNKNOWN = "I don't know"
FIND_OUT = "I need to find out first"
CARDS = {
    "consent_record": {"role": ("I did (type your role)", "I need to find out first", "Nobody has agreed yet")},
    "route_record": {
        "account_holder": ("My own account", "My organization's account", "Another organization's account", "I don't know"),
        "service": ("Claude, through a Claude plan", "Claude, through Anthropic's API", "Claude, through a cloud provider",
                    "I don't know"),
        "contract": ("A company contract", "A paid plan of my own", "I don't know")},
    "sources_describe": {"natures": ("document", "log", "record", "config"), "dates": ("Not known", "Another date (type it)"), "covers_from": ("It covers no period", "Another date (type it)"),
                         "covers_to": ("It covers no period", "Another date (type it)")},
    "scope_record": {"accepted": ("yes", "no", "I need to find out first"), "sponsor": ("I do (type your role)", "I need to find out first",
                                                                                         "I would rather not say")},
    "settings_set": {"date": ("Another date (type it)", "Leave it as it is")},
    "scan_choice": {"choice": ("Scan this computer's Claude Code setup (scan)", "Skip (skip)")},
    "scan_confirm": {"answers": ("Put it in the report (in)", "Leave it out (out)")},
    "confirm": {"act": ("confirm", "dispute", "Leave it unconfirmed")},
}
# For any other text a record needs, where neither choice records anything; for a day; before consent over no file; and when
# an answer of "no" holds the run.
CHOICES = {
    "who": ("Just you (just_you)", "A quick group (quick)", "A full group (group)"),
    "open": ("I need to find out first", "I would rather not say"),
    "days": ("Today", "Another date (type it)"),
    "content": ("I've copied them", "I have nothing to copy", "Show me examples"),
    "closed": ("yes", "no", "not known"),
    "dispatch_give_up": ("Try again", "Give up what it still owed"),
    "route_record": ("Stop here", "Only the approval changed", "Another answer changed"),
    "scope_record": ("Stop here", "Only the sponsor's agreement changed", "Another answer changed"),
}
# The question of each card above that no question of the set asks.
QUESTIONS = {
    "content": "Have you copied in what you want read, or is there nothing to copy?",
    "route_record": "What has changed since?",
    "scope_record": "What has changed since?",
    "dispatch_give_up": "This part of the work ended before it was done, twice. What would you like to do?",
}

# Choices a record keeps as a short word, shown in plain words with the word after them in brackets (screens page, item 7).
LABELS = {
    "document": "A document or policy", "log": "A log extract", "test": "A test result", "config": "A configuration export",
    "record": "A record of the work (an export of requests with dates)",
    "demo": "Something shown to me", "author": "The author's position", "challenger": "The challenger's position",
    "confirm": "It is right", "dispute": "I dispute it", "owner": "The owner", "lead": "The owner's lead",
    "employee": "I work for the organization", "outside advisor": "I advise it from outside",
    "step": "A step of the request", "system": "A system", "agent_team": "A team of AI agents",
}

# What the app's prompt is called, where the app shows a tool's title (UNDETERMINED whether it does).
TITLES = {
    "consent_record": "Record who agreed", "sources_describe": "Record what each file is", "import_file": "Take in a summary",
    "delete_all": "Delete this assessment", "route_record": "Record the account and service",
    "route_confirm": "Confirm the account and service", "scope_record": "Record the request and its sponsor",
    "settings_set": "Change a setting", "scan_choice": "Scan this computer's setup",
    "scan_confirm": "Confirm the lines of the scan", "dispatch_give_up": "Give up unfinished work",
    "answer_demonstration": "Record what was shown", "answers_read_back": "Confirm the answers as recorded",
    "subjects_confirm": "Confirm the names on the path", "subject_add_late": "Add a part found late",
    "owner_accept": "Record an owner's acceptance", "confirm": "Record your answer to a finding", "confirm_group": "Confirm findings as a group",
    "decide": "Record a decision", "person_done": "End your part",
}

# When a question is put only after another answer.
ONLY = {"route_record": {"approved_by": ("approved", "yes")}}


def name(tool, argument):
    """The name an argument has in the prompt."""
    return NAMES[tool].get(argument, "what_this_does" if argument == "act" else argument)
