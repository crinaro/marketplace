"""decide_plan: a role decided `pursue` is put on an approach in the same step (jobsearch 0.97.0; design-jobsearch-0.97.0.md 15.10.3; dev 1143).

`record.py decide <opp> pursue` writes the verdict and releases the write lock; `after` then runs `play_choice.py --apply --opp <opp>` as a child, so the person who said "pursue"
is never asked which approach to take (the chooser chooses once, `pursuits/choose_play.py`). A child is a separate process on purpose: it takes the lock itself and judges its own
write, so the verdict is never put in doubt by a failed choice. When the choice cannot be made (the profile is not at 0.97.0 yet, the lock is busy, a validator problem) the
verdict stands, the line `NOT CHECKED: no plan chosen yet ... the next run chooses it` is printed, and the exit code stays 0: `play_choice.py --apply` runs again at the start of
every daily run and picks the role up.

Capability module of `record.py` (`_store_verb`). Python 3.9+, standard library only."""

import os
import subprocess
import sys

from recording import profile_paths

CHILD = "play_choice.py"


def after(args, rc):
    """`rc` unchanged, after putting a just-pursued role on an approach. Nothing happens for another verb, a refusal, a `--dry-run` or a verdict that is not `pursue`."""
    if args.op != "decide" or rc != 0 or args.dry_run or args.rest != ["pursue"]:
        return rc
    cmd = [sys.executable, "-X", "utf8", "-B", os.path.join(profile_paths.ENGINE_SCRIPTS, CHILD), "--apply", "--opp", args.rid]
    if getattr(args, "today_arg", None):
        cmd += ["--today", args.today_arg]
    if args.already_locked:
        cmd.append("--already-locked")
    env = dict(os.environ, CLAUDESEARCH_ROOT=profile_paths.ROOT)
    try:
        done = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=120, encoding="utf-8")
    except (OSError, subprocess.SubprocessError) as e:
        print("NOT CHECKED: no plan chosen yet for this role (%s); the next run chooses it" % e)
        return rc
    out = done.stdout.strip()
    if done.returncode == 0 or "the next run chooses it" in out:
        if out:
            print(out)
        return rc
    why = ((out or done.stderr).strip().splitlines() or ["the chooser exited %d" % done.returncode])[-1].replace("NOT CHECKED: ", "", 1)
    print("NOT CHECKED: no plan chosen yet for this role (%s); the next run chooses it" % why)
    return rc
