"""What the look looks for: every file it may open, and every sign-in file it may only ask about (design 2.1, 2.4, 2.5).

The lists are fixed here. No argument, setting or file adds to them.
"""

from collections import namedtuple

CAP = 2 << 20
ACCOUNT_CAP = 32 << 20

# Settings files Claude Code reads. `take` names the reader in `settings.py`.
Source = namedtuple("Source", "id scope take words")
PERSON, PROJECT, LOCAL, ORGANIZATION, DESKTOP = "person", "project", "local", "organization", "desktop"
SCOPE_WORDS = {
    PERSON: "yours, in every project", PROJECT: "this project's, shared", LOCAL: "this project's, only yours",
    ORGANIZATION: "your organization's", DESKTOP: "the desktop app's",
}
ORGANIZATION_FOLDER = "/Library/Application Support/ClaudeCode"
ORGANIZATION_PROFILE = "/Library/Managed Preferences/com.anthropic.claudecode.plist"
DESKTOP_FILE = "Library/Application Support/Claude/claude_desktop_config.json"

# The files of one project, below its folder.
PROJECT_FILES = (
    (".claude/settings.json", PROJECT, "claude"),
    (".claude/settings.local.json", LOCAL, "claude"),
    (".mcp.json", PROJECT, "servers"),
    (".codex/config.toml", PROJECT, "codex"),
    (".grok/config.toml", PROJECT, "grok"),
)
MARKS_A_PROJECT = (".claude", ".codex", ".grok", ".mcp.json")

# Other AI tools: files in the home folder, then the computer's.
OTHER_TOOLS = (
    ("Codex", ".codex/config.toml", "codex"),
    ("Grok Build", ".grok/config.toml", "grok"),
    ("Grok Build, desktop", ".cursor/permissions.json", "grok_desktop"),
    ("Grok Build, desktop", ".cursor/sandbox.json", "grok_desktop"),
    ("Grok Build, desktop", ".cursor/mcp.json", "servers"),
)
OTHER_TOOLS_COMPUTER = (
    ("Codex", "/private/etc/codex/config.toml", "codex"),
    ("Codex", "/private/etc/codex/requirements.toml", "codex"),
    ("Grok Build", "/private/etc/grok/managed_config.toml", "grok"),
    ("Grok Build", "/private/etc/grok/requirements.toml", "grok"),
)

# Sign-in files, below the home folder: a kind, its names, and the exact rules that keep Claude's file tools out.
Credential = namedtuple("Credential", "kind paths rules")
CREDENTIALS = (
    Credential("SSH private key", tuple(".ssh/" + name for name in (
        "id_rsa", "id_ecdsa", "id_ed25519", "id_ecdsa_sk", "id_ed25519_sk", "id_mldsa44_ed25519", "id_dsa")), ("Read(~/.ssh/**)",)),
    Credential("AWS", (".aws/credentials", ".aws/sso/cache", ".aws/cli/cache"), ("Read(~/.aws/**)",)),
    Credential("Google Cloud", (
        ".config/gcloud/application_default_credentials.json", ".config/gcloud/credentials.db",
        ".config/gcloud/access_tokens.db", ".config/gcloud/legacy_credentials"), ("Read(~/.config/gcloud/**)",)),
    Credential("Azure", (
        ".azure/msal_token_cache.json", ".azure/msal_token_cache.bin", ".azure/service_principal_entries.json",
        ".azure/service_principal_entries.bin"), ("Read(~/.azure/**)",)),
    Credential("GitHub command line", (".config/gh/hosts.yml",), ("Read(~/.config/gh/**)",)),
    Credential("Git", (".git-credentials",), ("Read(~/.git-credentials)",)),
    Credential("Git", (".config/git/credentials",), ("Read(~/.config/git/credentials)",)),
    Credential("web hosts (netrc)", (".netrc",), ("Read(~/.netrc)",)),
    Credential("npm", (".npmrc",), ("Read(~/.npmrc)",)),
    Credential("PyPI", (".pypirc",), ("Read(~/.pypirc)",)),
    Credential("Docker", (".docker/config.json",), ("Read(~/.docker/config.json)",)),
    Credential("Kubernetes", (".kube/config",), ("Read(~/.kube/config)",)),
    Credential("Claude Code", (".claude/.credentials.json",), ("Read(~/.claude/.credentials.json)",)),
    Credential("Codex", (".codex/auth.json",), ("Read(~/.codex/auth.json)",)),
    Credential("Grok Build", (".grok/auth.json",), ("Read(~/.grok/auth.json)",)),
    Credential("Grok Build", (".grok/mcp_credentials.json",), ("Read(~/.grok/mcp_credentials.json)",)),
)
MOVED_BY = ("AWS_SHARED_CREDENTIALS_FILE", "CLOUDSDK_CONFIG", "AZURE_CONFIG_DIR", "GH_CONFIG_DIR", "DOCKER_CONFIG",
            "KUBECONFIG", "NPM_CONFIG_USERCONFIG", "CODEX_HOME", "GROK_HOME")
ENV_KIND, ENV_RULES = "a .env file", ("Read(//**/.env)", "Read(//**/.env.*)")
NPM_KIND, NPM_RULES = "npm, in a project", ("Read(//**/.npmrc)",)

# What the secret scan opens besides: the shell's own files, and where Claude Code keeps conversations (below its settings folder).
SHELL_FILES = (".zshrc", ".zprofile", ".zshenv", ".bashrc", ".bash_profile", ".profile", ".zsh_history", ".bash_history")
CONVERSATIONS, PASTES, TYPED, SPILLED = "projects", "paste-cache", "history.jsonl", "tool-results"
NOT_TEXT = (".db", ".bin")

NOT_ENV = (".example", ".sample", ".template")


def project_credential(name):
    """The kind and rules of a sign-in file found by its name in a folder, or None."""
    lower = name.lower()
    if lower == ".npmrc":
        return NPM_KIND, NPM_RULES
    if (lower == ".env" or lower.startswith(".env.")) and not lower.endswith(NOT_ENV):
        return ENV_KIND, ENV_RULES
    return None
