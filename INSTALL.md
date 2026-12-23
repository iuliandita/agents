# Install And Deploy

## Prerequisites

You need Git, Python 3.11+, and Bash. `main` is the stable channel. `develop`, the repository default, is
the nightly; clone it with `-b develop`.

```sh
git clone -b main https://github.com/iuliandita/agents.git
cd agents
python3 --version
python3 -m venv .venv
. .venv/bin/activate
```

On macOS, `python3` may be an older system interpreter. With Homebrew Python (`brew install python`),
name it when you create the environment:

```sh
"$(brew --prefix python)/bin/python3" -m venv .venv
. .venv/bin/activate
```

Rendering and deploying use only the standard library. The test suite needs more:

```sh
python -m pip install -r requirements-dev.txt
```

The shell launchers use `AGENTS_PYTHON` when set, then `.venv/bin/python` in the checkout, then `python` and
`python3` on PATH. A broken `AGENTS_PYTHON` or `.venv` is an error, not a fallback. You need to activate the
environment only for the direct `python` commands in this guide. To use an environment elsewhere, give the
path of its executable:

```sh
AGENTS_PYTHON="$HOME/my environments/agents/bin/python" scripts/sync-ai-prompts --target claude --dry-run
```

## Windows

Native Windows is not supported. Install [WSL](https://learn.microsoft.com/windows/wsl/install) and run
every command in this guide inside it. A WSL install reads the WSL home, separate from a native Windows
install, so run the coding agent in WSL too.

## Components

`scripts/update` runs the first three deploys for the harnesses in `prompts/deploy-targets.txt`. The rest is
manual.

| Component | Command | Details |
|---|---|---|
| Global rules files | `scripts/sync-ai-prompts` | [Global rules](#global-rules) |
| Hermes global rules | `scripts/render-hermes` | [Hermes](#hermes-global-rules) |
| Subagent roles | `scripts/render-agents` | [Subagent roles](#subagent-roles) |
| Removal of the v6 per-turn hooks | `scripts/render-invariants` | [Upgrade to v7](#upgrade-to-v7) |
| Consolidation skill | `python scripts/install_workflow.py` | [Consolidation workflow](#context-consolidation-workflow) |
| Project instruction files | copy the templates | [Project instructions](#project-instructions-shared-or-private) |

## Agent-Driven Setup

This runbook is for a coding agent setting the repo up on its user's machine. Run each step, check its
result, and stop on any failure. Steps marked **ask** need the user's answer; do not guess them.

1. **Clone** with git, not a zip download, to a stable location, for example
   `git clone -b main https://github.com/iuliandita/agents.git ~/code/agents`, then `cd` into it. Use
   `-b develop` only if the user asks for the nightly channel; updates follow the checked-out branch.
   Check: `git status` shows a clean `main`.
2. **Python**: follow [Prerequisites](#prerequisites). Check: `python3 --version` is 3.11 or newer.
3. **Detect** installed harnesses: `scripts/update --detect`. It prints one harness per line with the evidence:
   a binary on PATH or an existing config home. A harness it misses can still be listed in the next step.
4. **ask** which harnesses to manage. Show where each one is written and get a yes:
   `scripts/sync-ai-prompts --list-targets` (rules files) and `scripts/render-agents --list-targets` (role
   directories). For Hermes, use `scripts/render-hermes --dry-run` and ignore its line in the first list.
   Customized homes are honored when their [variables](#environment-variables) are set in this shell. Then
   write the names to `prompts/deploy-targets.txt` (gitignored), one per line.
5. **Optional overlays** (see [Overlays](#overlays)): copy `prompts/local.example.md` to `prompts/local.md`
   for preferences that are safe with any model provider. **ask** before creating `prompts/private.md` or
   `prompts/private-harnesses.txt`: only the user knows which provider is behind each harness. Never write
   `all` without the user saying so. Check that `AGENTS_PRIVATE_HARNESSES` is not already set, since it
   overrides the file. If the user will edit or contribute to the repo, offer to list their private hosts and
   names in `prompts/private-patterns.txt`.
6. **Preview**: `scripts/update --no-pull --dry-run`. It prints who receives the private overlay, then every
   file it would write. Check: it ends with `update complete` and names only the confirmed targets.
   **ask** if any line says `would replace unmanaged`. The user wrote that content:
   - A rules or role file: the deploy refuses to replace it. Move what is worth keeping into an overlay, or
     rename a role file to keep both. If the user agrees to replace it, deploy that harness once with
     `scripts/sync-ai-prompts --target <name> --deploy --adopt` or
     `scripts/render-agents --target <name> --deploy --adopt`.
   - Hermes `coding_instructions`: the deploy replaces it after a backup, without `--adopt`.
7. **Deploy**: `scripts/update --no-pull`. Existing files are backed up to `.backups/` first. Check: it ends
   with `update complete`, after `--verify` (every role file exists) and `--status` (rules files in sync).
8. **Schedule** a daily run. **ask** which scheduler, what local time, and how failures should reach the user.
   Default to the platform's native scheduler, 06:30, and its own failure log. Read
   [Scheduled updates](#scheduled-updates) first. Check: trigger the job once, with
   `systemctl --user start agents-update.service` or the cron command under `env -i HOME="$HOME" sh -c '...'`,
   and confirm that it exits 0.

Report what was deployed where, the backup location, and when the schedule runs. To change targets later,
edit `prompts/deploy-targets.txt`; the next run applies it.

## Scheduled updates

`scripts/update` pulls fast-forward only, checks, deploys, and verifies. It never prompts, and it exits
non-zero on any failure. It refuses to run:

- with local edits to tracked files, or while another update runs in the same checkout;
- on a detached HEAD or any branch other than `main` or `develop`, or without an upstream.

Set `AGENTS_UPDATE_BRANCHES=main` to allow only the stable channel. `--no-pull` skips the branch checks and
deploys the checkout as it is. Use a separate clean clone for the schedule, so feature work cannot block it.

Schedulers start with a minimal environment. Copy every [variable](#environment-variables) your setup relies
on into the job, and replace `<checkout>` with the absolute path.

```bash
# cron (Linux/macOS): daily at 06:30; failures also go to syslog
mkdir -p "$HOME/.cache"
crontab -l 2>/dev/null | { cat; echo '30 6 * * * cd "<checkout>" && scripts/update >> "$HOME/.cache/agents-update.log" 2>&1 || logger -t agents-update "update failed, see ~/.cache/agents-update.log"'; } | crontab -
```

```ini
# systemd user units (Linux): two files, then
#   systemctl --user daemon-reload && systemctl --user enable --now agents-update.timer
# Failures show in `systemctl --user status agents-update` and `journalctl --user -u agents-update`.

# ~/.config/systemd/user/agents-update.service
[Service]
Type=oneshot
WorkingDirectory=<checkout>
ExecStart=<checkout>/scripts/update
# Environment=CODEX_HOME=/path/if/customized

# ~/.config/systemd/user/agents-update.timer
[Timer]
OnCalendar=*-*-* 06:30:00
Persistent=true

[Install]
WantedBy=timers.target
```

## Global rules

```bash
scripts/sync-ai-prompts
scripts/sync-ai-prompts --list-targets
scripts/sync-ai-prompts --target claude,codex --dry-run
scripts/sync-ai-prompts --target claude,codex --deploy
```

The first command renders every harness into `build/generated/` and deploys nothing. `--dry-run`
previews paths, unmanaged files, and skipped targets. Always pass `--target` to a deploy. It is refused when
two selected harnesses resolve to the same path, when a path goes through a symlink, or when the existing file
was not written by this repo and `--adopt` is not given.

`--harness` is an alias of `--target`, and of `--targets` in `scripts/update`. Each takes a comma-separated
list and can be repeated.

Two harnesses have size limits, and a render over the limit fails. Trim your overlays if that happens.

- Codex: 32 KiB. Codex also reads project files under the same cap (`project_doc_max_bytes`, 32 KiB by
  default) and cuts the rest silently. Set `project_doc_max_bytes = 40960` in `~/.codex/config.toml`.
- Antigravity: 24,000 bytes, where Antigravity cuts a rule file.

Two targets have no default path. They write a project file, so give the path:

```bash
HERMES_AGENTS_PATH="$HOME/my-project/HERMES.md" scripts/sync-ai-prompts --target hermes --deploy
GENERIC_AGENTS_PATH="$HOME/my-project/AGENTS.md" scripts/sync-ai-prompts --target generic --deploy
```

### Overlays

```bash
cp prompts/local.example.md prompts/local.md
cp prompts/private.example.md prompts/private.md
printf '%s\n' claude codex > prompts/private-harnesses.txt
```

`local.md` follows the shared core in every deployed rules file, and `private.md` follows `local.md`. The
private overlay goes only to the harnesses in `prompts/private-harnesses.txt` (one per line) or
`AGENTS_PRIVATE_HARNESSES`; `all` means every harness, and there is no default. An unknown name fails the
render. Render and deploy print a `note:` when they withhold it.

Neither overlay goes to project files (`generic`, and Hermes through `HERMES_AGENTS_PATH`), or to a target
that an environment variable places inside a Git worktree. Default global paths keep them, even when your home
directory is a worktree.

To keep your own names out of a fork or a contribution, copy `prompts/private-patterns.example.txt` to
`prompts/private-patterns.txt` and replace the placeholders. `python scripts/lint_prompts.py` then fails when a
tracked file contains one.

### Hermes global rules

Hermes has no global rules file. This merges the rules into `agent.coding_instructions` in
`$HERMES_HOME/config.yaml`:

```bash
scripts/render-hermes --dry-run
scripts/render-hermes --deploy
```

It backs the file up and edits only that entry, so other settings and comments stay. It stops without writing
on a symlinked file, on duplicate keys, and on an inline value such as `agent: {model: opus}`; rewrite that as a
block mapping. `--path` selects another config file.

## Subagent roles

```bash
scripts/render-agents --target claude,codex --dry-run
scripts/render-agents --target claude,codex --deploy
scripts/render-agents --target claude,codex --verify
```

`--list-targets` prints the directory and override variable for each harness. A deploy also removes stale role
files that carry this repo's marker, and the [v6 hooks](#upgrade-to-v7). Hand-written agents with other names
are left alone. Hermes has no role files; delegation is configured under `delegation:` in its `config.yaml`.

### Models and effort

`prompts/models.json` holds the defaults. Copy `prompts/models.local.example.json` to
`prompts/models.local.json` to override a tier, an effort map, or one role:

- A tier (`cheap`, `mid`, `flagship`, `apex`) is a model string, `null` to inherit the session model, or
  `{"model": "<id or null>", "effort": "<level>"}`. It replaces the whole default entry, so a plain string
  drops a default effort.
- Effort is `low`, `medium`, `high`, `xhigh`, or `max`. `agents.<name>.effort` wins, then the tier's effort,
  then the role's own. `effort_map` then translates the level into the harness's name for it.
- `agents.<name>.tier` moves one role to another tier. A role that does not exist fails the render.
- `variants` lists the effort names an OpenCode model declares. Add an entry when you point a tier at another
  model; a mapped name that is not listed fails the render.
- A missing `apex` falls back to `flagship`. A harness with no models at all fails unless you pass
  `--allow-inherit`.

Role files do not prove that your account can use a model. Check the resolved model in the running harness.

## Environment variables

Set these in the shell or scheduler that runs the command. Command-line options win over them.

| Variable | Effect |
|---|---|
| `AGENTS_PYTHON` | Python 3.11+ executable for the launchers; a path, not a command with flags. |
| `AGENTS_DEPLOY_TARGETS` | Comma-separated updater targets; overrides `prompts/deploy-targets.txt`. |
| `AGENTS_UPDATE_BRANCHES` | Comma-separated subset of `main,develop` allowed to pull; empty allows none. |
| `AGENTS_PRIVATE_HARNESSES` | Private-overlay trust list; overrides `prompts/private-harnesses.txt`. |
| `AGENTS_PRIVATE_PATTERNS` | More private markers for the leak linter, comma- or newline-separated. |
| `AGENTS_OVERLAY_DIR` | Absolute path of a directory to read the gitignored files from instead of `prompts/`: `local.md`, `private.md`, `private-harnesses.txt`, `private-patterns.txt`, `deploy-targets.txt`, `models.local.json`. |
| `CLAUDE_AGENTS_PATH`, `CODEX_AGENTS_PATH`, `OPENCODE_AGENTS_PATH`, `COMMANDCODE_AGENTS_PATH`, `ANTIGRAVITY_AGENTS_PATH`, `OMP_AGENTS_PATH` | Rules file of that harness. |
| `HERMES_AGENTS_PATH`, `GENERIC_AGENTS_PATH` | Project rules file; required for these two targets. |
| `CLAUDE_AGENTS_DIR`, `CODEX_AGENTS_DIR`, `OPENCODE_AGENTS_DIR`, `COMMANDCODE_AGENTS_DIR`, `ANTIGRAVITY_AGENTS_DIR`, `OMP_AGENTS_DIR` | Role directory of that harness. |
| `CLAUDE_CONFIG_DIR`, `CODEX_HOME`, `OPENCODE_CONFIG_DIR` | Config home; moves both the rules file and the roles. |
| `PI_CONFIG_DIR` | Oh My Pi config root relative to the home directory, default `.omp`. |
| `OMP_PROFILE`, `PI_PROFILE` | Oh My Pi profile; moves rules and roles. `OMP_PROFILE` wins, even when empty. |
| `PI_CODING_AGENT_DIR` | Oh My Pi rules directory when no profile is active. It does not move the roles. |
| `HERMES_HOME`, `HERMES_CONFIG_PATH` | Hermes home, default `~/.hermes`, or the exact config file, which wins. |
| `CLAUDE_HOOKS_DIR`, `CLAUDE_SETTINGS_PATH` | Where a deploy looks for the v6 Claude hook and the settings that run it. |
| `HOME`, `USERPROFILE` | Home directory; `USERPROFILE` applies only on native Windows. |
| `PATH` | Lookup of Python for the launchers and of harness binaries for `--detect`. |
| `GIT_SSH_COMMAND` | SSH command for updater pulls; default `ssh -o BatchMode=yes`. |

## Upgrade to v7

Version 7 removes the per-turn invariants hooks, the `planner` and `verifier` roles, and native Windows
support, and it rewrites the shared rules. The full list is in [CHANGELOG.md](CHANGELOG.md).

1. Back up your harness settings and role files, such as `~/.claude/settings.json`, `~/.claude/hooks/`,
   `~/.claude/agents/`, and `~/.gemini/config/hooks.json`, and your files in `prompts/`.
2. Remove `agents.planner` and `agents.verifier` from `prompts/models.local.json`, or the render fails.
3. Trim overlay rules that the shared core now states. This matters most for Antigravity and its size limit.
4. Run `scripts/update`. It deletes the old generated roles, the hook scripts, and their settings entries,
   each after a backup. Hand-written roles and other hooks stay.
5. If you no longer deploy to Antigravity but v6 did, also run
   `scripts/render-invariants --harness antigravity --deploy`. Without `--deploy` it only previews.

To go back, pause the schedule, because `scripts/update` does not pull on a detached HEAD. Then check out
`v6.0.1`, restore your `prompts/models.local.json`, and run `scripts/update --no-pull`. It reinstalls the
hooks and all six roles.

## Project instructions: shared or private

The default is private: keep `AGENTS.md` and its `CLAUDE.md` companion gitignored. To share project
instructions with colleagues, use this layout:

| File | Version control | Purpose |
|---|---|---|
| `AGENTS.md` | Tracked | Project context, conventions, and required checks |
| `CLAUDE.md` | Tracked symlink to `AGENTS.md` | Shared Claude instructions |
| `AGENTS.local.md` | Ignored | Developer and machine details |
| `CLAUDE.local.md` | Ignored symlink to `AGENTS.local.md` | Local Claude instructions |

1. Back up the current files. Start from the [shared template](templates/project/AGENTS.md.example) and the
   [local template](templates/project/AGENTS.local.md.example). Move private paths and preferences into
   `AGENTS.local.md`. Never copy rendered global output into a project; it can contain your overlays.
2. Keep the shared template's paragraph that asks the agent to read `AGENTS.local.md`. Codex loads one
   instruction file per directory, so it reads the local file only because of that request.
3. Stop ignoring `AGENTS.md` and `CLAUDE.md`, and ignore `/AGENTS.local.md` and `/CLAUDE.local.md`.
4. Create the links from the project root, without overwriting existing files:

   ```sh
   ln -s AGENTS.md CLAUDE.md
   ln -s AGENTS.local.md CLAUDE.local.md
   ```

   Where symlinks do not work, use regular files that contain `@AGENTS.md` and `@AGENTS.local.md`.
5. Check with `git check-ignore -v AGENTS.local.md CLAUDE.local.md` and `git status --short`. Inspect the
   staged diff before committing. Ignore rules do not untrack files that are already committed.
6. Start new sessions. Check `/memory` in Claude, and ask Codex which instruction files it read.

Local notes must not weaken shared security rules or required checks, and must not hold secrets.

## Context consolidation workflow

`skills/consolidate-agents-md/SKILL.md` moves durable facts from project memory into the project's instruction
files, then clears that memory after a checksummed backup. It works on one project and runs only when you
invoke it. Installing it changes no memory. Preview, then install into each skill directory you use:

```sh
python scripts/install_workflow.py --skills-dir "$HOME/.agents/skills" --skills-dir "$HOME/.claude/skills"
python scripts/install_workflow.py --skills-dir "$HOME/.agents/skills" --skills-dir "$HOME/.claude/skills" --deploy
```

Codex, OpenCode, and Command Code read `~/.agents/skills`; Claude reads `~/.claude/skills`. For another
harness, give it the path of the installed `SKILL.md` and ask it to follow the file. Changed files are backed
up under `.backups/workflow-*`, and symlinks are refused; pass the real directory instead. To replace an old
Claude command with the same content, add `--legacy-command "$HOME/.claude/commands/consolidate-agents-md.md"`.

Restart the harness, then invoke `/consolidate-agents-md [repo-path]` in Claude or `$consolidate-agents-md` in
Codex. Ask for review-only or no-memory behavior to narrow it.

## Messages, exit codes, and JSON output

Scripts print lower-case `error:`, `warning:`, and `note:` lines to stderr. Inventory and status lines, such as
`would update`, `unchanged`, and `update complete`, go to stdout.

| Exit code | Meaning |
|---|---|
| 0 | Done |
| 1 | Failed; for `--check`, `--status`, and `--verify`, something is missing or out of sync |
| 2 | Usage error: unknown or empty target, `--deploy` without `--target`, conflicting modes, negative backup count |
| 3 | A required tool is missing: Python 3.11+, or git for `scripts/update` |

`scripts/update` passes through the exit code of a failing step.

Choose one mode: `--check`, `--deploy`, `--status` or `--verify`, `--list-targets`, or `--prune-backups`.
`--dry-run` works alone or with `--deploy` or `--prune-backups`. Spell options in full; abbreviations are
rejected.

`--json` prints exactly one JSON object to stdout. Human output moves to stderr, and exit codes do not change.
Every object has:

- `ok`: true when the exit code is 0.
- `errors`, `warnings`, `notes`: the lines described above.
- `mode`, and one list of records named in the table. After a failure the list keeps the records made so far.
  When parsing fails or Python is unsupported, and the mode is unknown, `mode` is null and `records` is an
  empty list.

An unexpected exception exits 1 with `error: <prog>: <exception>` and no traceback. A failing step of
`scripts/update` appears in `errors` as one `error: update failed at ...` line.

| Command | `mode` | Records key | Record fields |
|---|---|---|---|
| `scripts/sync-ai-prompts` | `list-targets` | `targets` | `name`, `display`, `support`, `path` (null when none), `target` |
| | `check` | `checked` | `harness` |
| | `status` | `harnesses` | `harness`, `state` (`in-sync`, `drift`, `local-edits`, `not-deployed`, `manual`), `path` |
| | `deploy` (`--deploy` or `--dry-run`; adds `dry_run`) | `actions` | `harness`, `action` (`updated`, `unchanged`, `would-update`, `would-replace-unmanaged`, `skipped`), `path`, `bytes` (`total`, and `sections` as a list of `name` and `bytes` for the harness notes, core, and overlays) when rendered, and `reason` when skipped |
| | `prune-backups` (adds `keep`, `dry_run`) | `backups` | `path`, `action` (`removed`, `would-remove`) |
| | `render` | `rendered` | `harness`, `path` |
| `scripts/render-agents` | `list-targets` | `targets` | `name`, `display`, `path`, `env_var` |
| | `check` | `checked` | `harness`, `agents` |
| | `verify` | `harnesses` | `harness`, `path`, `roles`, `missing` |
| | `deploy` (adds `dry_run`) | `actions` | `harness`, `action` (`updated`, `unchanged`, `would-create`, `would-replace`, `would-replace-unmanaged`, `would-remove-stale`, `removed-stale`, and the `render-invariants` hook actions below), `path` |
| | `render` | `rendered` | `harness`, `path`, `agents` |
| `scripts/render-invariants` | `deploy` (adds `dry_run`) | `actions` | `harness`, `action` (`removed-hook`, `removed-hook-entry`, `would-remove-hook`, `would-remove-hook-entry`), `path` |
| `scripts/render-hermes` | `deploy` (adds `dry_run`) | `actions` | `harness`, `action` (`updated`, `unchanged`, `would-update`, `would-replace-unmanaged`), `path` |
| | `render` | `rendered` | `harness`, `path` |
| `scripts/update` | `detect` | `harnesses` | `harness`, `evidence` |
| | `update` (adds `dry_run`, `pull`, and `targets`, empty until they resolve) | `steps` | `step`, `exit` |
| `scripts/install_workflow.py` | `dry-run` or `deploy` (adds `dry_run`) | `actions` | `action` (`would-install`, `installed`, `backup`), `path`, and `backup` for a backup |

`scripts/lint_prompts.py` has no `--json`; it exits 0 when clean and 1 on findings.

## Recovery and removal

Before a deploy writes, every selected harness must render and pass its checks. Each file is then replaced
atomically. Components deploy one after another, so a later failure can leave earlier ones updated.

Backups go to `.backups/` in the checkout, or to `--backup-dir`. `build/deploy-manifest.json` records the path
and content hash of each deployed file. Both directories can hold overlay content; on POSIX, backups are
readable only by you.

To undo a deploy:

1. Stop the schedule, for example `systemctl --user disable --now agents-update.timer`, or remove this
   checkout's cron line.
2. Save the current file, then copy the backup to the path that the manifest records. Restore only the affected
   file. For Hermes and `settings.json`, restore only the affected entry if other settings changed since.
3. To stay on an older version, check it out, preview with `--dry-run`, and deploy again.

Prune old backups, keeping the newest 50 per source file:

```bash
scripts/sync-ai-prompts --prune-backups 50 --dry-run
scripts/sync-ai-prompts --prune-backups 50
```

There is no uninstall command. Remove the schedule, then restore or delete the files that `--list-targets`
names. Role files, rules files, and the Hermes entry written by this repo carry a `Generated by` marker.
