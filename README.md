<h1><img src="assets/wordmark.png" alt="agents" width="360"></h1>

Portable instructions, subagent roles, and context-consolidation workflows for people who run several coding agents, with shared and private project context.

It renders one rule set into the global rules file of each harness you use, and six subagent roles into each harness's native format. Deploys write to your home-directory harness paths with backups, so preview with `--dry-run` first. It does not generate persona, memory, credential, model-setting, MCP, plugin, or profile files.

Status: stable since v4.0.0. `main` is the stable channel and `develop` the nightly.

## Install

Set up with an agent: paste this into your coding agent.

> Set up https://github.com/iuliandita/agents for the coding agents I use, following its INSTALL.md
> "Agent-Driven Setup" runbook, and keep it updated daily.

The runbook is written for an agent to follow step by step. It clones the repo, detects installed harnesses, confirms the target list and any private-overlay trust with you, previews, deploys, verifies, and schedules `scripts/update`, which pulls, checks, redeploys, and fails loudly. Everything it deploys is backed up first, and nothing outside the listed harnesses is touched.

To install by hand, use Git, Python 3.11+, and Bash; GitHub CLI is optional. Clone the stable channel:

```bash
git clone -b main https://github.com/iuliandita/agents.git
cd agents
```

Clone with `-b develop` for the nightly channel. The launchers use the checkout's `.venv` when present and also work with `python3` alone on PATH. No global `python` alias is needed. See the [environment setup](INSTALL.md#prerequisites), including the macOS interpreter notes, then follow [Usage](#usage).

## Usage

Render all supported harness files into `build/generated/`:

```bash
scripts/sync-ai-prompts
```

Harnesses that share an output filename, such as `AGENTS.md`, render into per-harness subdirectories so targets do not overwrite each other.

Preview and deploy only the harnesses you use:

```bash
scripts/sync-ai-prompts --target claude,codex --dry-run
scripts/sync-ai-prompts --target claude,codex --deploy
```

Real deploys refuse when two selected harnesses resolve to the same path, for example after overriding a path with its `*_AGENTS_PATH` env var. Use `--target` for routine deploys so only the harnesses you use are written.

Preview deploy paths for every harness without writing:

```bash
scripts/sync-ai-prompts --dry-run
```

Render only a few harnesses:

```bash
scripts/sync-ai-prompts --target claude,codex,opencode
```

Every user-facing command takes `--json` to print one JSON object to stdout, with human output on stderr. The keys are in [INSTALL.md](INSTALL.md#messages-exit-codes-and-json-output).

## What it does

The rules are opinionated and shaped by 20+ years in IT and DevOps, production incidents, code reviews, and research. Use the parts that fit your workflow.

- Stores canonical prompt fragments in `prompts/`.
- Merges two optional gitignored overlays: `prompts/local.md` for every harness and `prompts/private.md` for the harnesses you trust.
- Renders public operational-rule variants for Claude Code, OpenAI Codex, OpenCode, Command Code, Antigravity, Oh My Pi, and Hermes Agent. It also renders a generic project-level `AGENTS.md` target for other tools.
- Separates deployable global targets from manual project-local targets when no verified global operational rules path is known.
- Does not generate persona, identity, memory, provider credential, model settings, MCP, plugin, or assistant-profile files.
- Deploys rendered files to resolved global paths with backups.
- Renders six reusable subagent roles from `agents/` into six harness formats.
- Provides opt-in shared and local project instruction templates and a portable context-consolidation skill.
- Lints public prompt sources, including `prompts/private.example.md`, for private paths, token-like secrets, missing harness fragments, and non-ASCII drift. The core has a 100-line cap and each harness fragment has a 20-line cap.

## How it works

```mermaid
flowchart LR
    core["prompts/<br>canonical fragments"] --> sync["scripts/sync-ai-prompts"]
    local["prompts/local.md<br>every harness, gitignored"] -.-> sync
    private["prompts/private.md<br>trusted harnesses, gitignored"] -.-> sync
    sync --> build["build/generated/"]
    sync -->|"--target ... --deploy<br>with backups"| rules["global rules file<br>of each harness"]
    roles["agents/<br>six subagent roles"] --> render["scripts/render-agents"]
    render -->|"--deploy"| native["subagent files in each<br>harness's native format"]
```

`sync-ai-prompts` accepts `--stamp` and `--out-dir` for rendered output. `render-agents`, `render-invariants`, and `render-hermes` also accept `--out-dir`.

## Layout

```text
agents/                   # tool-agnostic subagent sources
prompts/
  models.json             # tracked model defaults
  models.local.example.json # local model override template
  deploy-targets.txt      # optional gitignored deployment targets
  private-harnesses.txt   # optional gitignored private-overlay trust list
  core.md                 # shared rules
  invariants.md           # non-negotiable rules for hook/subagent reinforcement
  local.example.md        # tracked template for the local overlay
  local.md                # optional gitignored overlay, every harness
  private.example.md      # tracked template for the private overlay
  private.md              # optional gitignored overlay, trusted harnesses only
  private-patterns.example.txt  # template for local leak-check markers
  harnesses/
    claude.md             # prepended to Claude output
    codex.md              # prepended to Codex output
    opencode.md           # prepended to OpenCode output
    AGENTS.md             # generic fragment for project-level AGENTS.md targets
    ...
scripts/
  render_prompts.py       # renderer and deploy logic
  sync-ai-prompts         # wrapper for render/deploy
  render_invariants.py    # invariants hook/subagent-block renderer
  render-invariants       # wrapper for the invariants renderer
  render-agents           # wrapper for the subagent renderer
  render_agents.py        # subagent renderer
  render_hermes.py        # Hermes global-rules merger (agent.coding_instructions)
  render-hermes           # wrapper for the Hermes merger
  update.py               # pull, check, and redeploy everything for saved targets (cron-safe)
  update                  # wrapper for the updater (update.ps1 on native Windows)
  python-runtime.sh       # POSIX interpreter selection (sourced by bash wrappers)
  python-runtime.ps1      # PowerShell interpreter selection (sourced by .ps1 wrappers)
  sync-ai-prompts.ps1     # PowerShell counterparts of the bash launchers (native Windows)
  render-agents.ps1
  render-invariants.ps1
  render-hermes.ps1
  install_workflow.py     # explicit-destination consolidation skill installer
  lint_prompts.py         # prompt-source linter
  scan_prompt_sources.py  # prompt-injection scanner
  check_harness_docs.py   # README/INSTALL harness-table drift check
  check_harness_contract.py  # harness receipt completeness check
  check_docs_impact.py    # docs-impact receipts and range/release checks
  check_docs_links.py     # local links, anchors, and documented script commands
assets/                   # logo and wordmark
skills/consolidate-agents-md/  # portable project context workflow
templates/project/        # opt-in shared and private instruction examples
tests/                    # render, deploy, installer, lint, and CI regression tests
docs/                     # harness contract, surfaces, legacy harnesses, maintenance, docs-impact lock
```

## Local and Private Overlays

Public prompt fragments stay anonymized. Your own rules go in two gitignored overlays, appended after the shared core in this order:

| Overlay | Holds | Reaches |
|---|---|---|
| `prompts/local.md` | Operational preferences safe for any provider: shell quirks, deploy lists, branch and release habits, tool preferences | Every harness you render or deploy |
| `prompts/private.md` | Sensitive context: hosts, networks, identities, machine paths, company rules | Only harnesses you list as trusted |

```bash
cp prompts/local.example.md prompts/local.md
cp prompts/private.example.md prompts/private.md
printf '%s\n' claude codex > prompts/private-harnesses.txt   # only harnesses whose provider you trust; 'all' for every one
```

The harness is not the trust boundary; the model provider behind it is, and only you know which provider each harness uses. So there is no built-in trust list. `prompts/private.md` reaches only the harnesses named in `prompts/private-harnesses.txt` (one per line) or `AGENTS_PRIVATE_HARNESSES` (comma-separated), and `all` covers every supported harness. Unknown names fail the render. When the private overlay exists but is withheld from a selected harness, render and deploy print a notice naming it.

Project-level targets (`generic` and Hermes through `HERMES_AGENTS_PATH`) never receive either overlay, because those files can end up committed or reach agents on providers you did not vet. Hermes' global `agent.coding_instructions` merge does receive them.

Rendered output can contain overlay content. Do not publish generated files or copy them into tracked project instructions.

To keep your own hosts, domains, and names out of a fork or a contribution, list them as leak markers. Copy `prompts/private-patterns.example.txt` to `prompts/private-patterns.txt` (gitignored) and replace the placeholders, or set `AGENTS_PRIVATE_PATTERNS` to comma- or newline-separated markers. `python scripts/lint_prompts.py` then fails if any tracked file, not only the prompt sources, contains one. Without a local list the scan is skipped, so CI on a clean fork is unaffected.

## Workflow Activation

The shared prompt makes workflow-style skills opt-in. Use them only on an explicit request for that workflow or a repository instruction, including aliases and calls from other skills. Ordinary brainstorming and implementation requests do not opt in. Other skills are selected when requested or when they materially help the task.

This changes the rendered guidance, not installed skill files or discovery metadata. Higher-priority harness requirements can still trigger workflows. It is not a runtime disable switch.

This first conservative pass preserves the operational safeguards and model settings. Source and render checks verify that the policy is present; they do not measure model behavior or token savings. Compare representative tasks at the same model and effort before further consolidation or effort changes.

## Project Instructions

For project instructions shared with colleagues, use the optional [shared and local layout](INSTALL.md#project-instructions-shared-or-private). It keeps `AGENTS.md` in version control and developer-specific details in ignored `AGENTS.local.md`, with companions for Claude. Existing private-only projects need no migration.

## Context Consolidation

The portable [consolidate-agents-md skill](skills/consolidate-agents-md/SKILL.md) keeps project instructions lean and aligns companion files. It also consolidates and then clears project memory after a manifest-checked backup, verified writes, and a checksum gate, and it preserves shared and local separation.

The global prompt suggests it once at task completion when durable discoveries or drift warrant it; only explicit invocation runs it. See [installation and invocation](INSTALL.md#context-consolidation-workflow). Prompt deployment does not install this skill. Run its installer separately; installing it does not consolidate or clear memory.

## Invariants Reinforcement

Global memory files are advisory. Harnesses drift on them deep in long sessions, and memory loading varies by agent: Claude Code's built-in Explore and Plan subagents skip `CLAUDE.md` entirely, and custom and general-purpose subagents load it but still drift. `prompts/invariants.md` holds a short block of non-negotiable rules for the cases where that drift is expensive.

```bash
scripts/render-invariants
```

This renders five artifacts into `build/generated/invariants/` from the single source:

- `invariants-userpromptsubmit.sh` - a Claude Code `UserPromptSubmit` hook. Its stdout is injected into the main loop every turn, so the invariants survive context compaction.
- `claude-settings-snippet.json` - the hook wiring, for reference or manual merge.
- `subagent-block.md` - paste into custom subagent definitions; reinforcement that holds regardless of which memory files a given agent type loads.
- `invariants-preinvocation.sh` - an Antigravity `PreInvocation` hook that emits `injectSteps.ephemeralMessage` JSON; Antigravity's documented per-turn channel.
- `antigravity-hooks-snippet.json` - a reference copy of the deployed Antigravity `hooks.json` entry.

Install both hooks the same way prompts deploy: dry-run first, then deploy.

```bash
scripts/render-invariants --dry-run
scripts/render-invariants --deploy
```

`--deploy` installs both hooks with mode `0755` and merges their entries: Claude Code uses `~/.claude/hooks/invariants-userpromptsubmit.sh` and `hooks.UserPromptSubmit` in `~/.claude/settings.json`; Antigravity uses `~/.gemini/config/invariants-preinvocation.sh` and `invariants.PreInvocation` in `~/.gemini/config/hooks.json`. It backs up overwritten files into `.backups/`, refuses symlinked destinations and invalid settings shapes, and shell-quotes hook paths (with forward slashes on Windows). Managed entries are recognized by their channel's exact hook filename; changing the install directory updates the command in place. Unrelated entries and settings are preserved, including Unicode text. Re-running is a no-op, and `--dry-run` reports matching hooks as unchanged.

Use `--harness claude` or `--harness antigravity` to deploy one channel; the default is `--harness all`. Override Claude targets with `CLAUDE_HOOKS_DIR`, `CLAUDE_SETTINGS_PATH`, `--hooks-dir`, or `--settings-path`. Use `--antigravity-config-dir` to move both the Antigravity hook and `hooks.json`; the rendered snippet follows that directory too.

Per-turn injection is intentional. `SessionStart` runs once and gets buried, whereas `UserPromptSubmit` re-asserts the rules each turn for roughly 60 tokens. `UserPromptSubmit` fires on user prompts in the main loop, not on subagent dispatches, so the subagent block is a separate delivery path and stays a manual paste.

Per-turn injection support varies by harness. Claude Code (`UserPromptSubmit`) and Antigravity (`PreInvocation`) have a documented per-turn channel. OpenCode, Codex, Hermes, and Command Code expose hooks or context files whose injection semantics are not yet confirmed here, so treat their rules-reinforcement as advisory. Verify current support before relying on it.

## Subagent Roster

Specialized subagents beat general-purpose ones for two reasons: a clean context window per dispatch, and a fixed compact output the main thread can consume cheaply. `agents/*.md` defines six roles once, tool-agnostic. `scripts/render-agents` emits native definitions for Claude Code, Codex, OpenCode, Command Code, Antigravity, and Oh My Pi. Hermes has no per-role prompt file (delegation is configured under `delegation:` in `config.yaml`), so its six roles are a documented manual paste rather than a rendered file.

| agent | tier | effort | tools | returns |
|---|---|---|---|---|
| explorer | cheap | medium | read, search, shell-ro | `path:line` rows with symbol and anchor line |
| researcher | cheap | medium | read, search, web | cited brief, facts separated from inference |
| builder | mid | medium | read, search, edit, write, shell | diff receipt for named files and named checks |
| verifier | cheap | medium | read, shell | per-command exit, classification, redacted excerpt |
| reviewer | flagship | high | read, search, shell-ro | one severity-tagged line per finding |
| planner | flagship | high | read, search, web | numbered `action -> verify: command` steps |

The core prompt delegates bounded work by default. The main model coordinates scope, priorities, decisions, integration, and the final answer; workers handle research, investigation, implementation, checks, and review. Related small tasks are batched, independent work runs in parallel, and trivial actions stay inline when dispatch would cost more than doing them. Each worker gets explicit ownership and concise context, and the main model checks its evidence.

Model and reasoning effort are chosen separately for each task, using the cheapest capable model and escalating when difficulty or observed failures warrant it. Total cost includes context, retries, delegation overhead, and verification. Role defaults remain starting points, subject to the harness's supported controls and explicit user overrides.

When a configured Jev/TypeSafe API key and a relevant installed skill such as `typesafe-ai` or `jevify` are available, the prompt calls for proactive Jev use for suitable bounded decisions. These include routing, triage, ranking, and context selection, when it improves cost or speed at the required quality. Credentials stay private, exact rules remain deterministic, and uncertain results or service failures fall back to the main model or a worker. Missing access does not block the task.

Tiers map to models per harness:

- Claude Code: `haiku` for `cheap` (at the role's own effort), `sonnet`, `opus`, and `fable` (the megamind model, opt-in) for `apex`.
- Codex: `gpt-6-luna`, `gpt-6.1-terra` for `mid`, `gpt-6.2-sol` for `flagship`, and `gpt-6.3-astra` for `apex`.
- Antigravity: `flash` and `pro`.
- Oh My Pi: its `@smol`, `@default`, and `@slow` model roles.
- OpenCode and Command Code: working defaults from the tracked `prompts/models.json` (`opencode-go/...` and Command Code's own model IDs), so tiering is on out of the box.

OpenCode effort renders as the agent's `variant`, limited to names each model declares (DeepSeek V4.1 Flash, GLM-5.3, and GLM-5.3 Flash `low`/`high`/`max`, Kimi K3 `max`). Rendering fails when a mapped variant is not in the model's `variants` list; see the [2026-10-09 OpenCode notes](docs/harness-contract.md#opencode-effort-variants-2026-10-09).

Command Code effort renders as `reasoningEffort`. Its cheap tier pins `high`, because DeepSeek V4.1 Flash accepts `off`, `low`, `high`, and `max` there and an unsupported level falls back to the model default; see the [2026-11-13 Command Code notes](docs/harness-contract.md#command-code-effort-levels-2026-11-13).

A tier can carry an effort (`{"model": "...", "effort": "max"}`), so a harness that runs one model on every tier still varies depth by tier. Effort levels run `low`, `medium`, `high`, `xhigh`, `max`. `prompts/models.local.json` overrides any tier, effort map, or single agent without touching tracked files; copy `prompts/models.local.example.json` to start. A harness with no tier map fails loudly unless you pass `--allow-inherit`.

The portable Claude `haiku`, `sonnet`, and `opus` aliases resolve to Haiku 5.5, Sonnet 5.6, and Opus 5.6 on Claude Code 2.1.354 or later with the Anthropic API. Bedrock, Google Cloud, Microsoft Foundry, and Claude Platform on AWS usually resolve `haiku` to Haiku 4.5, which has no effort control, and gateways, local pins, regions, or organization limits can resolve any alias differently. The cheap tier keeps each role's effort: the explorer, researcher, and verifier run Haiku at `medium`, because Haiku 5.5 at `low` skips searches and checks more often. Start bounded coding at `medium` and use `high` for harder work. Check resolved models and API compatibility before deployment; see the [2026-10-08 Haiku 5.5 notes](docs/harness-contract.md#claude-haiku-55-2026-10-08) and the [2026-12-23 Claude 5.6 and Astra 6.3 notes](docs/harness-contract.md#claude-opus-56-sonnet-56-and-gpt-63-astra-2026-12-23).

```bash
scripts/render-agents                # build/agents/<harness>/
scripts/render-agents --check
scripts/render-agents --dry-run
scripts/render-agents --target claude,codex --deploy
scripts/render-agents --target claude,codex --verify   # after --deploy: confirm the roles landed
```

Deploy backs up overwritten files into `.backups/` and removes only stale files that carry the generated marker. Hand-written agents with other names are left alone. A hand-written file with the same name as a role (for example your own `reviewer.md`) is replaced after its backup; `--dry-run` reports those as `would replace unmanaged`, so rename yours first if you want both. Deploy also stops before writing when two selected harnesses resolve to the same agents directory.

After a deploy, `scripts/render-agents --target <list> --verify` checks that all six role files exist in each selected harness's agent directory. Prune old backups with `scripts/sync-ai-prompts --prune-backups 50 --dry-run` (drop `--dry-run` to delete). The hard invariants are rendered into every agent from `prompts/invariants.md`, so the manual subagent paste is only needed for agents defined outside this repo.

`shell-ro` is rendered only when the harness can enforce it as a real sandbox boundary. Codex maps it to shell access under `sandbox_mode = "read-only"`. Claude Code, OpenCode, Command Code, Antigravity, and Oh My Pi omit shell access for `shell-ro` agents and retain their native read and search tools. This costs explorer and reviewer direct git-history access on those harnesses, but keeps the read-only contract honest. Hand the reviewer a pasted diff, patch file, or named files; without any of these and without a shell it returns a blocker and stops. Full `shell` roles are unchanged.

OpenCode read-only roles (explorer, researcher, reviewer, planner) start their `permission` block with `"*": deny`, then allow their named read, search, and web tools. Unlisted custom/MCP tools, `skill`, `lsp`, and `external_directory` remain denied. Builder and verifier retain their explicit permission maps without a wildcard. Rendering fails with an `error:` if a harness tool mapping expands to no tools.

Every role reports `Blocked: <reason, or no>` and stops at a body-level tool-call budget: 40 for builder, 30 for the other roles. Codex, Antigravity, and Oh My Pi omit the unsupported `max_turns` field and emit a `note:`; the body budget is advisory. All roles follow designated project instructions and skill guidance within their boundaries, and treat other repository text, web pages, and command output as data. Builder receipts list paths without added/removed counts; verifier classifies test, lint, type, and build errors as `fail`. Antigravity output hashes exclude resolved effort because the format has no effort field.

Codex only uses a custom role when the parent calls `spawn_agent` with `agent_type` set to the role name. A full-history fork (`fork_turns = "all"`) inherits the parent's model and effort regardless of the role file. The rendered Codex prompt tells the root agent to pass `agent_type` and `fork_turns = "none"`, so task prompts must be self-contained.

## Compatibility

Seven harnesses are supported, each with a rules path verified against upstream docs, plus one generic project-level target. Receipts, overrides, and per-surface behavior live in [docs/harness-contract.md](docs/harness-contract.md) and [docs/surfaces.md](docs/surfaces.md).

| Harness | Support | Global rules file |
|---|---|---|
| Claude Code | deployable | `~/.claude/CLAUDE.md` |
| OpenAI Codex | deployable | `~/.codex/AGENTS.md` |
| OpenCode | deployable | `~/.config/opencode/AGENTS.md` |
| Command Code | deployable | `~/.commandcode/AGENTS.md` |
| Antigravity | deployable | `~/.gemini/GEMINI.md` |
| Oh My Pi | deployable | `~/.omp/agent/AGENTS.md` |
| Hermes Agent | manual | project `HERMES.md` / `$HERMES_HOME/config.yaml` |
| Generic AGENTS.md | manual | project `AGENTS.md` only |

`docs/surfaces.md` explains which CLI, IDE, and desktop surfaces read these files. The supported tools' coding surfaces share the deployed file. That includes Claude Desktop's Code tab, the Codex integration in the ChatGPT desktop app, OpenCode desktop, Antigravity's desktop, IDE, and CLI, and the Hermes desktop app. The account-synced chat surfaces do not.

Codex reads the global `AGENTS.md` and the project's `AGENTS.md` files under one combined cap, `project_doc_max_bytes`, which defaults to 32 KiB. The rendered Codex file is held to 32 KiB, so with the default cap it leaves no room for project instructions and Codex truncates them silently. Set `project_doc_max_bytes = 40960` in `~/.codex/config.toml` after deploying.

List targets, support levels, and resolved paths:

```bash
scripts/sync-ai-prompts --list-targets
```

Each target can be overridden with its environment variable, such as `CLAUDE_AGENTS_PATH`, `CODEX_AGENTS_PATH`, `ANTIGRAVITY_AGENTS_PATH`, or `HERMES_AGENTS_PATH`. Manual targets (`hermes`, `generic`) require an explicit override before deploy writes anything. Harnesses removed from the catalog are listed in [docs/legacy-harnesses.md](docs/legacy-harnesses.md) with a re-add recipe.

Hermes has no global Markdown rules file. Its global operational rules live in `agent.coding_instructions` in `$HERMES_HOME/config.yaml`. Merge the shared core there with `scripts/render-hermes --dry-run` and then `scripts/render-hermes --deploy`. The merge is a comment-preserving line edit with a backup, so unrelated settings and comments are kept.

## Verification

After a deploy, check that the deployed files match a fresh render and that the roles landed:

```bash
scripts/sync-ai-prompts --check
scripts/sync-ai-prompts --target claude,codex --status
scripts/render-agents --check
scripts/render-agents --target claude,codex --verify
```

`--status` exits 1 when a deployed rules file differs from a fresh render, and `--verify` checks only that role files exist. The full list of maintainer checks is in [CONTRIBUTING.md](CONTRIBUTING.md#checks-and-documentation). When a change touches prompt sources, renderers, deployment, overlays, or the workflow skill, update the affected docs and record a review receipt; see [docs/MAINTENANCE.md](docs/MAINTENANCE.md).

## GitHub Actions

- `.github/workflows/ci.yml` runs on pull requests and on pushes to `develop` and `main`. The `lint` job runs the prompt lint, harness-doc and contract checks, the docs-impact guard against the PR base, the docs link and command check, the prompt-injection scan, the stack conventions check, actionlint, shell syntax checks, and the render checks. The `test` job runs pytest, Python compile checks, the PowerShell launcher check, and a dry-run render on Python 3.11 through 3.15. Separate jobs run macOS and Windows setup smoke tests on Python 3.11; the Windows job runs the PowerShell launchers. The `markdown` job runs a pinned markdownlint-cli2 over the root docs and `docs/`, and the `links` job runs lychee over the same files.
- `.github/workflows/security.yml` runs CodeQL, zizmor, and a secret scan (`secrets`) with a pinned gitleaks binary.
- Every job has a timeout, every checkout sets `persist-credentials: false`, and Renovate groups action and pip updates and waits seven days before proposing a release.
- `.github/workflows/release.yml` runs when a `v*` tag is pushed. It checks that the tag is on `main`, checks the docs-impact receipts for the range since the previous tag, the dated CHANGELOG section, and doc links and commands. It then creates or updates a GitHub release with that CHANGELOG section as the notes.
- `.github/workflows/promptfoo-code-scan.yml` wires in Promptfoo's LLM security scanner for prompt-sensitive PRs when `PROMPTFOO_API_KEY` is configured. The Promptfoo GitHub App is the cleaner no-key setup if you want hosted PR comments without storing a token.

## How the stack fits together

Each repo installs on its own. idstack calls skills by name and sits on pstack.

```mermaid
flowchart LR
    agents["agents<br>global rules, subagent roles"]
    skills["skills<br>task skills"]
    mods["mods<br>hooks and panels"]
    idstack["idstack<br>infra playbooks"]
    pstack["pstack"]
    harness["your coding agent<br>Claude Code, Codex, OpenCode, ..."]
    agents --> harness
    skills --> harness
    mods --> harness
    idstack --> harness
    idstack -->|"layered on"| pstack
    idstack -.->|"calls by name"| skills
    classDef self fill:#123A6B,stroke:#123A6B,color:#fff
    class agents self
```

## License

MIT, unless a downstream fork says otherwise.

## Part of the stack

- agents: global prompts and subagent roles for every harness you use.
- [skills](https://github.com/iuliandita/skills): task skills, installed one at a time. idstack calls them by name.
- [mods](https://github.com/iuliandita/mods): hooks for Claude Code, Codex, and OpenCode, installed one at a time.
- [idstack](https://github.com/iuliandita/idstack): infra, DevOps, and SRE playbooks layered on pstack.

Installing one does not install the others.

## Project and support

Made by [iuliandita](https://iuliandita.com). [Other projects](https://iuliandita.com/projects/).

See [installation and recovery](INSTALL.md), [contributing](CONTRIBUTING.md), [documentation](docs/README.md), and [private security reporting](SECURITY.md).
