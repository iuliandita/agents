import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

OVERRIDE_PREFIXES = (
    "AGENTS_", "CLAUDE_", "CODEX_", "OPENCODE_", "COMMANDCODE_",
    "ANTIGRAVITY_", "OMP_", "PI_", "HERMES_",
)


@pytest.fixture(autouse=True)
def isolated_environment(tmp_path, monkeypatch):
    for name in os.environ:
        if name.startswith(OVERRIDE_PREFIXES + ("GIT_CONFIG_", "GIT_AUTHOR_", "GIT_COMMITTER_")):
            monkeypatch.delenv(name)
    home = tmp_path / "isolated-home"
    home.mkdir()
    for name in ("HOME", "USERPROFILE"):
        monkeypatch.setenv(name, str(home))
    for name in ("APPDATA", "LOCALAPPDATA", "XDG_CONFIG_HOME"):
        monkeypatch.setenv(name, str(home / name.lower()))
    config = tmp_path / "gitconfig"
    config.write_text("[core]\n\tautocrlf = false\n[commit]\n\tgpgsign = false\n", encoding="utf-8")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(config))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    templates = tmp_path / "git-templates"
    templates.mkdir()
    monkeypatch.setenv("GIT_TEMPLATE_DIR", str(templates))
    # Scripts run against the real checkout would otherwise read its gitignored overlays.
    overlays = tmp_path / "isolated-overlays"
    overlays.mkdir()
    monkeypatch.setenv("AGENTS_OVERLAY_DIR", str(overlays))


@pytest.fixture
def checkout_overlays(monkeypatch):
    """For a test that builds its own tmp checkout and writes overlay files into its prompts/."""
    monkeypatch.delenv("AGENTS_OVERLAY_DIR")
