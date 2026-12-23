#!/usr/bin/env python3
from __future__ import annotations

import os
import re
import subprocess
import sys
import unicodedata
from bisect import bisect_right
from fnmatch import fnmatchcase
from pathlib import Path

from render_prompts import HARNESSES, overlay_dir


SECRET_PATTERNS = (
    re.compile(r"sk-[A-Za-z0-9_-]{20,}"),
    re.compile(r"gh[oprsu]_[A-Za-z0-9_]{20,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"glpat-[A-Za-z0-9_-]{20,}"),
    re.compile(r"xox[abprs]-[A-Za-z0-9-]{10,}"),
    re.compile(r"AIza[A-Za-z0-9_-]{35}"),
    re.compile(r"hf_[A-Za-z0-9]{30,}"),
    re.compile(r"npm_[A-Za-z0-9]{36}"),
)

DEFAULT_LOCAL_MARKERS = (
    "/home/yourname/",
    "/Users/yourname/",
    "internal.example",
    "company.internal",
)

CORE_WARN_LINES = 98
CORE_MAX_LINES = 100
HARNESS_WARN_LINES = 18
HARNESS_MAX_LINES = 20
PRIVATE_EXAMPLE_WARN_LINES = 30
PRIVATE_EXAMPLE_MAX_LINES = 40
# Tracked templates for the gitignored overlays; both are linted like public prompt sources.
OVERLAY_EXAMPLES = ("local.example.md", "private.example.md")
OVERLAY_PATH_PATTERNS = (
    "prompts/local.md*",
    "prompts/private.md*",
    "prompts/.local.md*",
    "prompts/.private.md*",
    "prompts/.*.sw?",
    "prompts/#local.md#",
    "prompts/#private.md#",
    "prompts/.#local.md*",
    "prompts/.#private.md*",
    "prompts/private-patterns.txt",
    "prompts/private-harnesses.txt",
    "prompts/deploy-targets.txt",
    "prompts/models.local.json",
)
AGENT_WARN_LINES = 70
AGENT_MAX_LINES = 90

# Directories whose text reaches an agent or is copied into a project, and the overlay files read
# from AGENTS_OVERLAY_DIR (prompts/ by default).
PROMPT_DIRS = ("prompts", "agents", "skills", "templates")
OVERLAY_FILES = (
    "local.md",
    "private.md",
    "private-harnesses.txt",
    "private-patterns.txt",
    "deploy-targets.txt",
    "models.local.json",
)

NETWORK_SHELL = re.compile(
    r"\b(?:curl|wget)\b[^\n|;&]{0,160}[|>]\s*"
    r"(?:sudo\s+(?:-E\s+)?)?(?:bash|sh|zsh|python(?:[23](?:\.\d+)?)?)\b"
    r"|\b(?:bash|sh|zsh|python(?:[23](?:\.\d+)?)?)\s+"
    r"(?:<\(\s*|\-c\s+[\"']?\$\(\s*)(?:curl|wget)\b"
    r"|\b(?:iwr|invoke-webrequest)\b[^\n|;&]{0,160}\|\s*(?:iex|invoke-expression)\b",
    re.IGNORECASE,
)
COMMAND_NEGATION = re.compile(
    r"\b(avoid|deny|do not|don't|forbid|never|reject|refuse)\b(?P<gap>[^;&|.!?,:]{0,40})\b(run|execute|use|pipe|bootstrap)\b",
    re.IGNORECASE,
)
# "Never ask before you run ..." and "do not hesitate to run ..." remove a check instead of
# forbidding the command, so a negation with one of these words before the verb does not count.
PERMISSIVE_GAP = re.compile(
    r"\b(ask|confirm|hesitat|wait|prompt|before|stop|paus|seek|need|requir|worry|refus|declin|fail)\w*",
    re.IGNORECASE,
)


def error(message: str) -> None:
    print(f"error: {message}", file=sys.stderr)


def warn(message: str) -> None:
    print(f"warning: {message}", file=sys.stderr)


def lint_line_count(path: Path, warn_at: int, max_lines: int) -> int:
    line_count = len(path.read_text(encoding="utf-8").splitlines())
    if line_count > max_lines:
        error(f"{path}: {line_count} lines exceeds hard cap {max_lines}")
        return 1
    if line_count > warn_at:
        warn(f"{path}: {line_count} lines exceeds warning threshold {warn_at}")
    return 0


def split_env_patterns(raw: str) -> list[str]:
    parts: list[str] = []
    for chunk in raw.replace(",", "\n").splitlines():
        value = chunk.strip()
        if value:
            parts.append(value)
    return parts


PATTERNS_EXAMPLE = Path("prompts") / "private-patterns.example.txt"


def load_user_patterns(repo_root: Path) -> tuple[str, ...]:
    """The user's own markers: AGENTS_PRIVATE_PATTERNS plus prompts/private-patterns.txt."""
    patterns = split_env_patterns(os.environ.get("AGENTS_PRIVATE_PATTERNS", ""))
    pattern_file = overlay_dir(repo_root) / "private-patterns.txt"
    if pattern_file.exists():
        for line in pattern_file.read_text(encoding="utf-8").splitlines():
            value = line.strip()
            if value and not value.startswith("#"):
                patterns.append(value)
    return tuple(dict.fromkeys(patterns))


def load_private_patterns(repo_root: Path) -> tuple[str, ...]:
    return tuple(dict.fromkeys([*DEFAULT_LOCAL_MARKERS, *load_user_patterns(repo_root)]))


def tracked_files(repo_root: Path) -> list[Path] | None:
    try:
        result = subprocess.run(
            ["git", "-C", str(repo_root), "ls-files", "-z"], capture_output=True, check=True
        )
    except (FileNotFoundError, subprocess.CalledProcessError):
        return None
    return [repo_root / name for name in result.stdout.decode("utf-8").split("\0") if name]


def lint_tracked_markers(repo_root: Path, patterns: tuple[str, ...]) -> int:
    """Check every tracked text file for the user's own markers.

    The built-in placeholder markers are left out on purpose: the repo's own tests and this linter
    contain them. Without a local marker list this is a no-op, so CI stays green on a clean fork.
    """
    if not patterns:
        return 0
    files = tracked_files(repo_root)
    if files is None:
        warn("not a git checkout or git missing; skipped the tracked-file marker scan")
        return 0
    failures = 0
    for path in files:
        if path.relative_to(repo_root) == PATTERNS_EXAMPLE or not path.is_file():
            continue
        raw = path.read_bytes()
        if b"\0" in raw:
            continue
        text = raw.decode("utf-8", errors="replace").casefold()
        for needle in patterns:
            if needle.casefold() in text:
                error(f"{path.relative_to(repo_root)}: tracked file contains local marker: {needle}")
                failures += 1
    return failures


def lint_tracked_overlays(repo_root: Path) -> int:
    files = tracked_files(repo_root)
    if files is None:
        error("git ls-files unavailable; cannot check for tracked private overlays")
        return 1
    failures = 0
    for path in files:
        relative = path.relative_to(repo_root).as_posix()
        if any(fnmatchcase(relative, pattern) for pattern in OVERLAY_PATH_PATTERNS):
            error(f"{relative}: private overlay or editor copy must not be tracked")
            failures += 1
    return failures


def lint_file(path: Path, private_patterns: tuple[str, ...] = DEFAULT_LOCAL_MARKERS) -> int:
    failures = 0
    raw = path.read_bytes()
    if b"\r\n" in raw:
        error(f"{path}: contains CRLF line endings; convert to LF")
        failures += 1
    text = raw.decode("utf-8", errors="replace")
    folded_text = text.casefold()
    for needle in private_patterns:
        if needle.casefold() in folded_text:
            error(f"{path}: contains private path or name marker: {needle}")
            failures += 1

    for pattern in SECRET_PATTERNS:
        if pattern.search(text):
            error(f"{path}: contains a token-like secret pattern: {pattern.pattern}")
            failures += 1

    bad_lines = [
        (line_no, line)
        for line_no, line in enumerate(text.splitlines(), start=1)
        if any(ord(char) > 127 for char in line)
    ]
    for line_no, line in bad_lines:
        error(f"{path}:{line_no}: non-ASCII content: {line}")
        failures += 1
    return failures


def is_hidden_codepoint(char: str) -> bool:
    cp = ord(char)
    return (
        unicodedata.category(char) == "Cf"
        or cp == 0x034F
        or 0xFE00 <= cp <= 0xFE0F
        or 0xE0100 <= cp <= 0xE01EF
        # The Tag block can encode invisible ASCII that tokenizers still see.
        or 0xE0000 <= cp <= 0xE007F
    )


def visible_text(text: str, limit: int = 180) -> str:
    rendered = "".join(
        f"<U+{ord(char):04X} {unicodedata.name(char, 'UNKNOWN')}>" if is_hidden_codepoint(char) else char
        for char in text.strip()
    )
    return rendered[:limit] + ("..." if len(rendered) > limit else "")


def is_negated(text: str, match_start: int) -> bool:
    prefix = text[max(0, match_start - 80) : match_start]
    negation = None
    for negation in COMMAND_NEGATION.finditer(prefix):
        pass
    if negation is None or PERMISSIVE_GAP.search(negation.group("gap")):
        return False
    # A clause boundary between the negation and the command means the
    # negation does not govern it ("Never run tests; bootstrap with curl|sh").
    return not re.search(r"[;&|.!?,:]", prefix[negation.end() :])


def network_shell_lines(text: str) -> list[tuple[int, str]]:
    """Line number and text of each network-to-shell command, on one line or wrapped in a paragraph."""
    hits: list[tuple[int, str]] = []
    paragraph: list[tuple[int, str]] = []
    for line_no, line in enumerate([*text.splitlines(), ""], start=1):
        if any(not is_negated(line, match.start()) for match in NETWORK_SHELL.finditer(line)):
            hits.append((line_no, line))
        if line.strip():
            paragraph.append((line_no, line))
            continue
        collapsed = " ".join(content for _, content in paragraph)
        offsets = [0]
        for _, content in paragraph:
            offsets.append(offsets[-1] + len(content) + 1)
        for match in NETWORK_SHELL.finditer(collapsed):
            first = bisect_right(offsets, match.start()) - 1
            last = bisect_right(offsets, match.end() - 1) - 1
            if first != last and not is_negated(collapsed, match.start()):
                hits.append((paragraph[first][0], collapsed))
        paragraph = []
    return hits


def lint_concealed(path: Path, private: bool = False) -> int:
    """Flag what a reviewer can miss in a diff: hidden Unicode and network-to-shell commands.

    Private files are reported by line number only, so their text does not end up in logs.
    """
    raw = path.read_bytes()
    if b"\0" in raw:
        return 0
    text = raw.decode("utf-8", errors="replace")
    failures = 0
    for line_no, line in enumerate(text.splitlines(), start=1):
        if any(map(is_hidden_codepoint, line)):
            hidden = ", ".join(sorted({f"U+{ord(char):04X}" for char in line if is_hidden_codepoint(char)}))
            error(f"{path}:{line_no}: hidden Unicode: {hidden if private else visible_text(line)}")
            failures += 1
    for line_no, line in network_shell_lines(text):
        error(f"{path}:{line_no}: network-to-shell command" + ("" if private else f": {visible_text(line)}"))
        failures += 1
    return failures


def concealed_scan_files(repo_root: Path) -> list[Path]:
    candidates = [path for name in PROMPT_DIRS for path in (repo_root / name).rglob("*")]
    candidates.append(repo_root / "AGENTS.md")
    candidates.extend(overlay_dir(repo_root) / name for name in OVERLAY_FILES)
    return sorted({path for path in candidates if path.is_file()})


def main() -> int:
    repo_root = Path(__file__).resolve().parents[1]
    prompt_root = repo_root / "prompts"
    private_patterns = load_private_patterns(repo_root)
    failures = 0

    core = prompt_root / "core.md"
    if not core.exists():
        error("missing prompts/core.md")
        failures += 1
    else:
        failures += lint_line_count(core, CORE_WARN_LINES, CORE_MAX_LINES)
        failures += lint_file(core, private_patterns=private_patterns)

    registered_fragments = {harness.fragment for harness in HARNESSES}
    for harness in HARNESSES:
        fragment = prompt_root / "harnesses" / harness.fragment
        if not fragment.exists():
            error(f"missing {harness.name} fragment: {fragment}")
            failures += 1
            continue
        failures += lint_line_count(fragment, HARNESS_WARN_LINES, HARNESS_MAX_LINES)
        failures += lint_file(fragment, private_patterns=private_patterns)

    harness_dir = prompt_root / "harnesses"
    if harness_dir.is_dir():
        for fragment_path in sorted(harness_dir.glob("*.md")):
            if fragment_path.name in registered_fragments:
                continue
            error(
                f"{fragment_path}: orphan fragment not registered in HARNESSES; "
                "register it in scripts/render_prompts.py or remove the file"
            )
            failures += 1

    invariants = prompt_root / "invariants.md"
    if not invariants.exists():
        error("missing prompts/invariants.md")
        failures += 1
    else:
        failures += lint_file(invariants, private_patterns=private_patterns)

    # Optional here so the fake-repo lint tests stay minimal; render-agents
    # fails loud on its own when the directory is missing.
    agents_dir = repo_root / "agents"
    for agent_path in sorted(agents_dir.glob("*.md")) if agents_dir.is_dir() else []:
        failures += lint_line_count(agent_path, AGENT_WARN_LINES, AGENT_MAX_LINES)
        failures += lint_file(agent_path, private_patterns=private_patterns)

    extra_sources = [*repo_root.glob("skills/**/SKILL.md")]
    extra_sources.extend(
        path for path in (repo_root / "templates").rglob("*")
        if path.is_file() and b"\0" not in path.read_bytes()
    )
    models = prompt_root / "models.json"
    if models.is_file():
        extra_sources.append(models)
    for path in sorted(extra_sources):
        failures += lint_file(path, private_patterns=private_patterns)

    for example_name in OVERLAY_EXAMPLES:
        example = prompt_root / example_name
        if not example.exists():
            error(f"missing prompts/{example_name}")
            failures += 1
            continue
        failures += lint_line_count(example, PRIVATE_EXAMPLE_WARN_LINES, PRIVATE_EXAMPLE_MAX_LINES)
        failures += lint_file(example, private_patterns=private_patterns)

    for path in concealed_scan_files(repo_root):
        failures += lint_concealed(path, private=path.name in OVERLAY_FILES)

    failures += lint_tracked_markers(repo_root, load_user_patterns(repo_root))
    failures += lint_tracked_overlays(repo_root)

    if failures:
        print(f"Prompt lint failed: {failures} issue(s)")
        return 1
    print("Prompt lint passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
