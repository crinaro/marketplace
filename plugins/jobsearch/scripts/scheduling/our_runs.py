"""our_runs: is a desktop scheduled task one of this plugin's runs? (jobsearch 0.99.0; dev 1156, public 345.)

`doctor.py check_scheduled_tasks` used to judge every task under `~/.claude/scheduled-tasks`, and a task of another repository that runs
`python3 scripts/...` was failed as a stale job-search prompt. Only a job-search run is judged now: one of the two routine names, or a prompt that
names a `jobsearch:` skill, the engine path, this profile's root, or `jobsearch` at all (a pre-plugin prompt names its scripts under the search
directory). Anything else is reported as `NOT_OURS`, because a verdict on it would be a confident wrong answer. Pure; Python 3.9+, standard library only."""

NOT_OURS = "not a job-search run, not judged (it names no jobsearch skill, the engine or this profile)"


def is_job_search_run(name, prompt, routine_names, engine, root):
    """True when the task `name`, whose SKILL.md text is `prompt`, is one of `routine_names` or its prompt names jobsearch, the engine path
    `engine` or the profile root `root` (either may be empty: not used)."""
    if name in routine_names:
        return True
    low = (prompt or "").lower()
    return any(t and t.lower() in low for t in ("jobsearch", "claudesearch", engine, root))
