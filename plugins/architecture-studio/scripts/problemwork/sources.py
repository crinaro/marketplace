"""What a report is compared with, and the facts it may carry. Read here so that a test can hand in its own."""
import getpass
import os
import platform
import re
import subprocess

from desk import calling
from records import project, store

MOST_FILES = 20000
PROGRAM = re.compile(r"^[0-9][0-9A-Za-z. ]{0,40}$")
LOWER = re.compile(r"\b[a-z]{2,}\b")


def git_names(folder):
    """The person's name, email and repository as git knows them; none when there is no git."""
    out = []
    for args in (["config", "--get", "user.name"], ["config", "--get", "user.email"], ["config", "--get", "remote.origin.url"]):
        try:
            p = subprocess.run(["git", "-C", folder] + args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=20)
        except (OSError, subprocess.SubprocessError):
            return out
        out.append(p.stdout.decode("utf-8", "replace").strip())
    return out


def people(folder, git=git_names, user=None):
    """The names of the person and of their repository, each word of a name too."""
    try:
        user = getpass.getuser() if user is None else user
    except (KeyError, ImportError, OSError):
        user = ""
    names = [user, os.path.basename(os.path.expanduser("~"))]
    name, email, remote = (git(folder) + ["", "", ""])[:3]
    names += [name] + [w for w in name.split() if len(w) > 2] + [email.partition("@")[0]]
    names += [re.sub(r"\.git$", "", part) for part in re.split(r"[/:]", remote)[-2:]]
    return {n: ("a name of the person's", True) for n in names if n}


def of_project(root):
    """Names of the project's files, folders, boards, sheets, views, layouts and layers. More files than MOST_FILES: the rest are not read."""
    out, seen = {}, 0
    for here, folders, files in os.walk(root):
        folders[:] = [f for f in folders if f not in (project.FOLDER, ".git", "node_modules")]
        for name in folders + files:
            out[os.path.splitext(name)[0]] = ("a file or folder name", False)
        seen += len(files)
        if seen > MOST_FILES:
            break
    out[os.path.basename(root)] = ("the project's folder name", False)
    for row in (store.read(project.path(root, "revit.json")) or {}).get("listing", []):
        out[row["name"]] = ("a sheet or view name", False)
    jobs = project.path(root, "jobs")
    for job in os.listdir(jobs) if os.path.isdir(jobs) else []:
        got = store.read(os.path.join(jobs, job, "result.json")) or {}
        title = str((got.get("target") or {}).get("title") or "")
        for name in [os.path.splitext(title)[0]] + got.get("layouts", []) + [v["name"] for v in got.get("views", [])]:
            out[name] = ("a model, view or layout name", False)
        for layer in got.get("layers", []):
            out.update({part: ("a layer name", False) for part in layer.split("::")})
    return {name: why for name, why in out.items() if name}


def ordinary():
    """The lower-case words of this plugin's own README and skills."""
    paths = [os.path.join(calling.PLUGIN, "README.md")]
    skills = os.path.join(calling.PLUGIN, "skills")
    paths += [os.path.join(skills, name, "SKILL.md") for name in sorted(os.listdir(skills))] if os.path.isdir(skills) else []
    out = set()
    for path in paths:
        if os.path.isfile(path):
            with open(path, encoding="utf-8") as h:
                out.update(LOWER.findall(h.read()))
    return out


def app(env):
    return "Claude Code" if env.get("CLAUDECODE") else "OpenCode" if any(k.startswith("OPENCODE") for k in env) else "not seen"


def facts(root, env=None):
    """[(label, value)]: versions only. A program's version is the last one a job here reported, and only when it looks like a version."""
    env = os.environ if env is None else env
    out = [("Plugin version", calling.version()), ("Python", platform.python_version()),
           ("System", {"nt": "Windows"}.get(os.name, "not Windows")), ("App", app(env))]
    jobs, last = project.path(root, "jobs"), {}
    for job in os.listdir(jobs) if os.path.isdir(jobs) else []:
        asked, got = (store.read(os.path.join(jobs, job, n)) or {} for n in ("job.json", "result.json"))
        kind = str(asked.get("job") or "")
        program = "Revit" if kind.startswith("revit") else "InDesign" if kind.startswith("board") else "Rhino"
        said = str(got.get("app_version") or "")
        if PROGRAM.match(said) and asked.get("created", 0) >= last.get(program, (0, ""))[0]:
            last[program] = (asked.get("created", 0), said)
    return out + [(program, said) for program, (_, said) in sorted(last.items())]
