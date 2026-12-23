import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

import install_workflow


@pytest.fixture
def repo(tmp_path, monkeypatch):
    root = tmp_path / "repo"
    source = root / "skills" / "consolidate-agents-md" / "SKILL.md"
    source.parent.mkdir(parents=True)
    source.write_text("---\nname: consolidate-agents-md\ndescription: Consolidate instructions\n---\nBody\n")
    monkeypatch.setattr(install_workflow, "REPO_ROOT", root)
    return root


def destination(directory: Path) -> Path:
    return directory / "consolidate-agents-md" / "SKILL.md"


def test_dry_run_does_not_write(repo, tmp_path):
    skills = tmp_path / "new skills"
    legacy = tmp_path / "old.md"
    legacy.write_text("private old content")
    assert install_workflow.main(["--skills-dir", str(skills), "--legacy-command", str(legacy)]) == 0
    assert not skills.exists()
    assert legacy.read_text() == "private old content"
    assert not (repo / ".backups").exists()


def test_deploy_copies_all_and_is_idempotent(repo, tmp_path):
    first, second = tmp_path / "one", tmp_path / "two"
    legacy = tmp_path / "commands" / "consolidate.md"
    args = ["--skills-dir", str(first), "--skills-dir", str(second),
            "--legacy-command", str(legacy), "--deploy"]
    assert install_workflow.main(args) == 0
    source = destination(repo / "skills")
    for target in (destination(first), destination(second), legacy):
        assert target.read_bytes() == source.read_bytes()
        assert not target.is_symlink()
    assert install_workflow.main(args) == 0
    assert not (repo / ".backups").exists()


def test_overwrite_preserves_private_backups(repo, tmp_path, capsys):
    skills = tmp_path / "skills"
    target = destination(skills)
    target.parent.mkdir(parents=True)
    target.write_text("private skill")
    legacy = tmp_path / "command.md"
    legacy.write_text("private command")
    args = ["--skills-dir", str(skills), "--legacy-command", str(legacy), "--deploy"]
    assert install_workflow.main(args) == 0
    backups = list((repo / ".backups").glob("workflow-*"))
    assert len(backups) == 1
    assert backups[0].stat().st_mode & 0o777 == 0o700
    assert {item.read_text() for item in backups[0].iterdir()} == {"private skill", "private command"}
    assert install_workflow.main(args) == 0
    assert list((repo / ".backups").iterdir()) == backups
    assert "private skill" not in capsys.readouterr().out


def test_installed_files_are_owner_only(repo, tmp_path):
    skills = tmp_path / "skills"
    legacy = tmp_path / "command.md"
    legacy.write_text("old command")
    legacy.chmod(0o644)
    assert install_workflow.main(["--skills-dir", str(skills), "--legacy-command", str(legacy), "--deploy"]) == 0
    for target in (destination(skills), legacy):
        assert target.stat().st_mode & 0o777 == 0o600


@pytest.mark.parametrize("collision", ["ancestor_link", "file_link", "directory", "ancestor_file", "legacy_directory"])
def test_late_invalid_target_prevents_all_writes(repo, tmp_path, collision):
    first = tmp_path / "first"
    second = tmp_path / "second"
    args = ["--skills-dir", str(first), "--deploy"]
    if collision == "ancestor_link":
        second.symlink_to(repo, target_is_directory=True)
    elif collision == "ancestor_file":
        second.write_text("keep")
    else:
        destination(second).parent.mkdir(parents=True)
        if collision == "file_link":
            destination(second).symlink_to(tmp_path / "missing")
        else:
            destination(second).mkdir()
    if collision == "legacy_directory":
        args += ["--legacy-command", str(destination(second))]
    else:
        args += ["--skills-dir", str(second)]
    assert install_workflow.main(args) == 1
    assert not first.exists()
    assert not (repo / ".backups").exists()


def test_invalid_source_prevents_writes(repo, tmp_path):
    destination(repo / "skills").write_text("---\nname: wrong\ndescription: test\n---\n")
    target = tmp_path / "target"
    assert install_workflow.main(["--skills-dir", str(target), "--deploy"]) == 1
    assert not target.exists()


def test_workflow_backups_prune_per_source_and_remove_empty_bundles(repo, tmp_path):
    from render_prompts import prune_backups

    skills = tmp_path / "skills"
    target = destination(skills)
    target.parent.mkdir(parents=True)
    for index in range(3):
        target.write_text(str(index))
        assert install_workflow.main(["--skills-dir", str(skills), "--deploy"]) == 0
    backup_root = repo / ".backups"
    assert len(list(backup_root.glob("workflow-*"))) == 3
    assert prune_backups(backup_root, 1, False) == 0
    remaining = list(backup_root.glob("workflow-*"))
    assert len(remaining) == 1
    assert [path.read_text() for path in remaining[0].iterdir()] == ["2"]


def test_workflow_backups_cap_long_destination_names(repo, tmp_path):
    target = tmp_path / ("command" * 30 + ".md")
    target.write_text("old command")
    assert install_workflow.main([
        "--skills-dir", str(tmp_path / "skills"), "--legacy-command", str(target), "--deploy",
    ]) == 0
    backups = list((repo / ".backups").glob("workflow-*/*.bak"))
    assert len(backups) == 1 and len(backups[0].name) < 255
    assert backups[0].read_text() == "old command"


@pytest.mark.skipif(sys.platform == "win32", reason="the documented blocks are POSIX shell")
@pytest.mark.parametrize("case", ["unchanged", "changed-last", "not-checksummed", "not-archived", "changed-during-backup"])
def test_consolidation_skill_shell_clears_only_verified_memory(tmp_path, case):
    skill = Path(__file__).resolve().parents[1] / "skills" / "consolidate-agents-md" / "SKILL.md"
    backup_block, verify_block, clear_block = re.findall(r"^```sh\n(.*?)^```$", skill.read_text(), re.M | re.S)
    env = {"PATH": os.environ["PATH"], "HOME": str(tmp_path)}

    def shell(script):
        if sys.platform == "darwin":
            script = script.replace("sha256sum", "shasum -a 256")
        return subprocess.run(["sh", "-c", script], env=env, cwd=tmp_path, capture_output=True, text=True)

    created = shell(backup_block)
    assert created.returncode == 0, created.stderr
    backup = Path(created.stdout.strip())
    assert backup.parent == tmp_path / ".local" / "state" / "consolidate-agents-md"
    assert backup.stat().st_mode & 0o777 == 0o700

    memory = [tmp_path / "first fact.md", tmp_path / "last fact.md"]
    for path in memory:
        path.write_text(path.name)
    listing = "\n".join(map(str, memory))  # no trailing newline
    (backup / "manifest").write_text(str(memory[0]) if case == "not-archived" else listing)
    (backup / "memory").write_text(listing)
    race = f'tar() {{ command tar "$@" && {{ [ "$1" != -cf ] || echo new > "{memory[0]}"; }}; }}\n'
    verified = shell(f"backup='{backup}'\n{race if case == 'changed-during-backup' else ''}{verify_block}")
    if case in ("not-archived", "changed-during-backup"):
        assert verified.returncode != 0
        return
    assert verified.returncode == 0, verified.stderr

    if case == "changed-last":
        memory[-1].write_text("changed after the backup")
    if case == "not-checksummed":
        memory.append(tmp_path / "extra.md")
        memory[-1].write_text("never backed up")
    (backup / "clear").write_text("\n".join(map(str, memory)))
    cleared = shell(f"backup='{backup}'\n{clear_block}")

    if case == "unchanged":
        assert cleared.returncode == 0, cleared.stderr
        assert not any(path.exists() for path in memory)
    else:
        assert cleared.returncode != 0
        assert all(path.exists() for path in memory)
