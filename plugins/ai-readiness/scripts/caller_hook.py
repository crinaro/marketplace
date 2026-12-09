"""The hook before every helper call: one payload in, one answer out (design 3.5, 5.2). The logic is `readiness/hookcore.py`.

Whatever goes wrong, importing that module included, ends in one fixed refusal on the output, one fixed line on the error
output and exit code 2, which the host always takes as a refusal. Python itself is given no error output, so
that a warning of its own writes nothing there either.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
GRANTS = os.path.join(os.path.dirname(HERE), "reference", "grants.json")
FOLDER_NAME = "ai-readiness"
MARK = "readiness-file/1 ai-readiness"
FAILED = b"Refused: the check of who is calling did not finish."
DENY = (b'{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"deny","permissionDecisionReason":"'
        + FAILED + b'"}}')

sys.stderr = None
sys.path.insert(0, HERE)
try:
    from readiness import hookcore
except BaseException:
    hookcore = None


def write_all(fd, data):
    """Every byte, past Python's own buffers, so that nothing is left to fail when the program ends."""
    while data:
        data = data[os.write(fd, data):]


def refuse():
    """The one way this program fails."""
    for fd, data in ((1, DENY), (2, FAILED)):
        try:
            write_all(fd, data)
        except BaseException:
            continue
    return 2


def main():
    try:
        write_all(1, hookcore.run(GRANTS, FOLDER_NAME, MARK, os.environ))
        return 0
    except BaseException:
        return refuse()


if __name__ == "__main__":
    sys.exit(main())
