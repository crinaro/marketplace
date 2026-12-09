"""The report of a quick group (AIR-14 at crinaro/ai-sdlc `ed1352eb`; `OWN 2026-12-06 (quick group)`).

A quick group is asked the path of one request and the scan, and holds no finding, so its report prints answers by just
you's render rules (`alonereport`): an answer prints only where an approved read-back covers it, and a typed one only as
`You said: "…"`. In order: the title, the request, its sponsor and the run, the sentence that a quick group was chosen;
"What Claude can reach from here" as a group's report prints it; the answers in the order they were given; what a quick
group is not asked, each *not checked*, and where the path went on past the step cap, that the steps after it were not
asked; the limits with the no-challenger sentence, those not true of a run that reads no file left out; how it was made, with
12.8's quick form; 12.4 last. Pure functions from the view to blocks.
"""

from airpath import alonereport, questions, reachreport, reportparts, runplan
from airpath.pages import Block
from airpath.shown import WORDS, escape

# The limits a quick group leaves out: no source was supplied, since no agent reads one. 12.8 in its quick form.
NOT_TRUE_QUICK = ("limits.supplied",)
INSTEAD = {"limits.session_typed": "quick.session_typed"}


def blocks(view, facts, length=(0, 0)):
    """The report's blocks, in print order."""
    return (opening(view, facts) + reachreport.section(view, group=True) + answers(view) + not_asked(view)
            + reportparts.statements(view, NOT_TRUE_QUICK + reachreport.leaving(view),
                                     dict(INSTEAD, **reachreport.instead(view)))
            + [Block("limits", "statement", "<p>%s</p>" % view.texts.fill_html("quick.no_review"))]
            + reportparts.method(view, facts, *length) + reportparts.closing(view))


def opening(view, facts):
    """The title, the request, its sponsor and the run, and that a quick group was chosen."""
    texts, scope = view.texts, view.state.scope
    return [Block("head", "title", "<h1>%s</h1>" % texts.fill_html("report.title")),
            Block("head", "text", "<p>%s</p>" % texts.fill_html("report.scope", request=scope["request"])),
            Block("head", "text", "<p>%s %s</p>" % (
                texts.fill_html("report.sponsor", sponsor=scope["sponsor"]),
                texts.fill_html("report.run", run=facts.run, date=facts.date, version=facts.version,
                                questions=facts.questions))),
            Block("head", "text", "<p>%s</p>" % texts.fill_html("quick.chose"))]


def latest(view):
    """{(question id, what it is about): its last answer, with its ID as `id`}, in the order first given: one answer for
    each step, figure and person, a correction made on reading back replacing what it corrected."""
    made = {}
    for name, held in view.state.answers.items():
        if held["question"] is not None and not held["follow_up"] and alonereport.known(view, held["question"]):
            made[held["question"], runplan.target(held["about"])] = dict(held, id=name)
    return made


def answers(view):
    """Every answer, in the order it was given, each as just you's are printed, a step's named by its number."""
    made = [Block("answers", "heading", "<h2>%s</h2>" % escape(WORDS["answers"]))]
    for (question, about), held in latest(view).items():
        line = alonereport.said(view, question, held)
        if isinstance(about, int):
            line = line.replace("<p>", "<p>%s %d. " % (escape(WORDS["step"]), about), 1)
        elif about in questions.FIGURES:
            line = line.replace("</b>", " (%s)</b>" % escape(about), 1)
        made.append(Block("answers", "answer", line))
    return made


def not_asked(view):
    """What a quick group is not asked, each *not checked*; then, where the path went on past the cap, that the steps after
    it were not asked."""
    unchecked = escape(view.texts.fill("result.7"))
    made = [Block("answers", "text", "<p>%s</p>" % view.texts.fill_html("quick.not_asked"))]
    for question, target in questions.not_asked_quick(view.question_set):
        about = "" if target is None else " (%s)" % escape(questions.DEVICE_WORDS.get(target, target))
        made.append(Block("answers", "answer", "<p><b>%s</b>%s %s</p>" % (escape(question.asked), about, unchecked)))
    if past_cap(view.state):
        made.append(Block("answers", "text", "<p>%s</p>" % view.texts.fill_html("quick.cap", n=questions.QUICK_CAP)))
    return made


def past_cap(state):
    """Whether the path went on past the cap: an answer about the cap's last step, and none said a step was the last."""
    steps = [held for held in state.answers.values() if held["about"]["per"] == questions.STEP]
    reached = max([held["about"]["item"] for held in steps] or [0]) >= questions.QUICK_CAP
    return reached and not any(held["last_item"] for held in steps)
