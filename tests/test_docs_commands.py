import re
import shlex
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SHELL_FENCES = ("", "bash", "sh", "shell", "zsh")


def snippets(text):
    """Inline code outside fences, and shell fence lines with backslash continuations joined."""
    fence = None
    for line in text.replace("\\\n", " ").splitlines():
        stripped = line.strip()
        if stripped.startswith("```"):
            fence = stripped[3:].lower() if fence is None else None
        elif fence is None:
            yield from re.findall(r"`([^`]+)`", line)
        elif fence in SHELL_FENCES:
            yield stripped


def flag_source(script):
    text = (REPO / script).read_text(encoding="utf-8")
    modules = re.findall(r"scripts/([a-z0-9_]+\.py)", text)
    return "\n".join([text, *((REPO / "scripts" / name).read_text(encoding="utf-8") for name in modules)])


def command_failures(text, tracked):
    failures = []
    for snippet in snippets(text):
        if "scripts/" not in snippet or snippet.startswith("#"):
            continue
        script = None
        for token in shlex.split(snippet, comments=True):
            candidate = token.removeprefix("./")
            if token in ("|", "&&", "||", ";"):
                script = None
            elif re.fullmatch(r"scripts/[A-Za-z0-9_.-]+", candidate):
                script = candidate if candidate in tracked else None
                if script is None:
                    failures.append(f"missing script {candidate}")
            elif script and re.match(r"--\w", token):
                flag = token.split("=", 1)[0]
                if not re.search(rf"{re.escape(flag)}(?![\w-])", flag_source(script)):
                    failures.append(f"{script} has no {flag}")
    return failures


def test_documented_script_commands_and_flags_exist():
    tracked = set(subprocess.run(
        ["git", "-C", str(REPO), "ls-files"], capture_output=True, text=True, check=True,
    ).stdout.splitlines())
    # The changelog is history, and prompts/ is agent context rather than commands to run here.
    docs = [name for name in tracked
            if name.endswith(".md") and name != "CHANGELOG.md" and not name.startswith("prompts/")]
    failures = [f"{doc}: {failure}" for doc in sorted(docs)
                for failure in command_failures((REPO / doc).read_text(encoding="utf-8"), tracked)]
    assert not failures, failures

    bad = "Run `scripts/gone --x`.\n```bash\nscripts/update \\\n  --no-such-flag\n```\n"
    assert command_failures(bad, tracked) == ["missing script scripts/gone", "scripts/update has no --no-such-flag"]
