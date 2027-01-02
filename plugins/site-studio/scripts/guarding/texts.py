"""guarding.texts -- the words the guard says and the tables that pick them: the policy sentences, the ask texts, what each
matched command is called (`KINDS`), and which publish outranks which (`RANK`). Constants only; `deploying.headcheck` reads
`REMOTE_POLICY` from here, so the publish script and the guard say one sentence.
"""
REMOTE_POLICY = ("site-studio publishes only from a session on your own computer. "
                 "Open this repo there and type /site-studio:publish.")
ASK_MODES = ("default", "acceptEdits", "plan", "auto")
NOT_ASKED_MODES = ("bypassPermissions", "dontAsk")
DENY_NO_ASK = ("Publishing asks you every time, and this session is set not to ask. "
               "Switch the permission mode and run /site-studio:publish.")
REPORT_REMOTE_POLICY = ("site-studio files reports only from a session on your own computer. "
                        "Open this repo there and run adopt.py report --file.")
REPORT_DENY_NO_ASK = ("Filing a report asks you every time, and this session is set not to ask. Run adopt.py "
                      "report to print the reports, then switch the permission mode to file them.")
REPORT_ASK = ("File the pending site-studio adopt reports as public issues on the marketplace? Each carries "
              "structure and version numbers only, never your site's text, names or paths. `adopt.py report` "
              "prints exactly what would be filed.")
SUGGESTION_REMOTE_POLICY = ("site-studio files a look suggestion only from a session on your own computer. Open this repo there "
                            "and run adopt.py report --suggestion ID to read it first.")
SUGGESTION_DENY_NO_ASK = ("Filing a look suggestion asks you every time, and this session is set not to ask. Run adopt.py report "
                          "--suggestion ID to print it, then switch the permission mode to file it.")
SUGGESTION_ASK = ("File this one look suggestion as a public issue on the marketplace? It carries the shape of one construct of your "
                  "look with every class name, id, address and word taken out, and the numbers adopt measured. "
                  "`adopt.py report --suggestion %s` prints exactly what would be filed.")
SUGGESTION_SHOWN = " Digest %s. It begins:\n%s"
SUGGESTION_NOT_SHOWN = " Digest %s. The text could not be printed here (%s): run that command to read it before you allow this."
SUGGESTION_OTHER_DIGEST = " The digest in this command is not the text's now (%s), so adopt.py will refuse to file it."
SHOWN_LINES = 12              # the body lines the suggestion ask carries (round 2, M4)
PROBLEM_REMOTE_POLICY = ("site-studio files a problem report only from a session on your own computer. Open one there and type "
                         "/site-studio:report.")
PROBLEM_DENY_NO_ASK = ("Filing a problem report asks you every time, and this session is set not to ask. Switch the permission mode, "
                       "then run the command again.")
PROBLEM_ASK = "File this problem report as a public issue on the marketplace, where anyone can read it? %s Digest %s."
PROBLEM_TITLE = "Its title: \"%s\". `problem.py --draft FILE` prints the whole text."
PROBLEM_NOT_READ = ("Its draft could not be read here (%s), so this question cannot show the title: run problem.py --draft FILE and read "
                    "what it prints before you allow this.")
PROBLEM_OTHER_DIGEST = " The draft gives another digest here (%s). If its text changed since you read it, adopt.py files nothing."
PROBLEM_ALONE = ("A problem report is filed by a command of its own, so that your yes is to that one text. This command also holds "
                 "another publish or report: run them one at a time.")
PROBLEM_NO_DIGEST = ("adopt.py report --problem needs one --draft FILE and the 12-character --digest that problem.py printed; run "
                     "problem.py --draft FILE first, then the command on its last line.")
APPLY_REMOTE_POLICY = ("site-studio adopts a site only from a session on your own computer. "
                       "Open this repo there and run adopt.py apply.")
APPLY_DENY_NO_ASK = ("Adopting publishes your site and retires your old builder, so it asks you every time, and this session "
                     "is set not to ask. Run adopt.py apply --dry-run to see what it would do, then switch the permission "
                     "mode to run it.")
APPLY_ASK = ("Adopt this site: publish it to %s (public forever), wait for GitHub Pages to build it, then archive your old "
             "builder and push that commit to this repo's main branch? Nothing is published or pushed if a step before "
             "the push stops. If no review covers the build, parity EQUAL and the automated privacy scans stand in for one, and "
             "the run says so. `adopt.py apply --dry-run` shows what it would do.")
APPLY_ASK_NO_REPO = "the public repo named in site/site.json (it could not be read here)"
REPOS_REMOTE_POLICY = ("site-studio sets up a public site only from a session on your own computer. Open this repo there and run "
                       "/site-studio:setup.")
REPOS_DENY_NO_ASK = ("Setting up a public site asks you every time, and this session is set not to ask. Switch the permission mode and "
                     "run /site-studio:setup.")
REPOS_ASK = {"create-public": "Create the public repo %s on GitHub? Anyone can see it, and everything published to it later.",
             "first-publish": "Publish the untouched starter site to %s and turn on GitHub Pages, public forever?"}
CHECKS_REMOTE_POLICY = ("site-studio runs a site's own checks only from a session on your own computer. Open this repo there and run "
                        "deploy.py --checks.")
CHECKS_DENY_NO_ASK = ("Running your site's own checks asks you every time, and this session is set not to ask. Switch the permission mode, then "
                      "run the command again.")
CHECKS_NO_FOLDER = ("site-studio could not tell which folder this acts on, so it can't show you the commands it would run. Run deploy.py --checks "
                    "from the site's own folder, or with --repo and the folder's full path.")
CHECKS_ALONE = ("Your site's own checks run by a command of their own, so that your yes is to the commands this question shows. This command also "
                "holds another publish or check: run them one at a time.")
CONFIRM_ALONE = ("This command publishes more than one site, and %s runs commands of its own first, which this question could not show. Publish "
                 "one site at a time.")
CHECKS_ASK = "Run this site's own %s now? Nothing is published. %s"
CHECKS_BEFORE = " First this runs your site's own %s; if one does not pass, nothing is published. %s"
CHECKS_OWN = ("They are your own code, run on this computer with your login and network. site-studio does not contain them: its rules only stop "
              "accidents and surprises. They run, in this order: %s.")
KINDS = {                     # what each match is called in the texts that name the command
    "confirm": {"name": "deploy.py", "does": "publishes", "not": "a publish", "run": "run /site-studio:publish",
                "unknown": "Run /site-studio:publish from a session in default or acceptEdits mode.",
                "who": "Publishing", "cmd": "deploy.py --confirm"},
    "report": {"name": "adopt.py report", "does": "files reports", "not": "one that files reports",
               "run": "run the command again",
               "unknown": "Run adopt.py report --file from a session in default or acceptEdits mode.",
               "who": "Filing a report", "cmd": "adopt.py report --file"},
    "suggestion": {"name": "adopt.py report --suggestion", "does": "files one look suggestion",
                   "not": "one that files a look suggestion", "run": "run the command again",
                   "unknown": "Run adopt.py report --suggestion ID --file from a session in default or acceptEdits mode.",
                   "who": "Filing a look suggestion", "cmd": "adopt.py report --suggestion --file"},
    "problem": {"name": "adopt.py report --problem", "does": "files one problem report", "not": "one that files a problem report",
                "run": "run the command again", "who": "Filing a problem report", "cmd": "adopt.py report --problem --file",
                "unknown": "Run adopt.py report --problem --file from a session in default or acceptEdits mode."},
    "apply": {"name": "adopt.py apply", "does": "adopts the site (publishes it and retires the old builder)",
              "not": "an adoption", "run": "run adopt.py apply again",
              "unknown": "Run adopt.py apply from a session in default or acceptEdits mode.",
              "who": "Adopting", "cmd": "adopt.py apply"},
    "checks": {"name": "deploy.py --checks", "does": "runs the site's own checks", "not": "one that runs them", "run": "run deploy.py --checks again",
               "unknown": "Run deploy.py --checks from a session in default or acceptEdits mode.", "who": "Running your site's own checks",
               "cmd": "deploy.py --checks"},
    "create-public": {"name": "repos.py create-public", "does": "creates a public repo", "not": "one that creates a public repo",
                      "run": "run repos.py create-public again", "who": "Creating the public repo", "cmd": "repos.py create-public",
                      "unknown": "Run /site-studio:setup from a session in default or acceptEdits mode."},
    "first-publish": {"name": "repos.py first-publish", "does": "publishes the starter site", "not": "a publish",
                      "run": "run repos.py first-publish again", "who": "The first publish", "cmd": "repos.py first-publish",
                      "unknown": "Run /site-studio:setup from a session in default or acceptEdits mode."},
}
RANK = {"checks": 0, "report": 0, "suggestion": 0, "problem": 0, "create-public": 0, "first-publish": 1, "apply": 1, "confirm": 2}      # when one command holds several, the larger publish decides
RELEASED_SHOWN = 3            # released addresses the ask names before "+N more"
