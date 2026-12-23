<h1><img src="assets/wordmark.png" alt="agents" width="360"></h1>

Portable instructions, subagent roles, and context-consolidation workflows for people who run several coding agents, with shared and private project context.

It renders one rule set into the global rules file of each harness you use, and four subagent roles into each harness's native format. The rules are opinionated and come from years of IT and DevOps work. Use the parts that fit.

Status: stable since v4.0.0. `main` is the stable channel and `develop` the nightly.

## Install

Paste this into your coding agent:

> Set up https://github.com/iuliandita/agents for the coding agents I use, following its INSTALL.md
> "Agent-Driven Setup" runbook, and keep it updated daily.

The [runbook](INSTALL.md#agent-driven-setup) detects your harnesses, asks before it picks targets or sends private context anywhere, previews, deploys, verifies, and schedules a daily `scripts/update`.

To install by hand, you need Git, Python 3.11+, and Bash. On Windows, use [WSL](INSTALL.md#windows).

```bash
git clone -b main https://github.com/iuliandita/agents.git
cd agents
```

See [Prerequisites](INSTALL.md#prerequisites) for macOS and virtual environments, and [Upgrade to v7](INSTALL.md#upgrade-to-v7) if you run v6.

## Usage

Preview, then deploy, only the harnesses you use:

```bash
scripts/sync-ai-prompts --target claude,codex --dry-run
scripts/render-agents --target claude,codex --dry-run
scripts/sync-ai-prompts --target claude,codex --deploy
scripts/render-agents --target claude,codex --deploy
```

Changed files are backed up to `.backups/` first. A file this repo did not write is refused unless you pass `--adopt`.

Without a mode flag, both commands only render, into `build/`. `scripts/update` pulls and then deploys everything for the harnesses you saved. Every command takes `--json`; see [messages, exit codes, and JSON](INSTALL.md#messages-exit-codes-and-json-output).

## What gets deployed

```mermaid
flowchart LR
    core["prompts/<br>canonical fragments"] --> sync["scripts/sync-ai-prompts"]
    local["prompts/local.md<br>every harness, gitignored"] -.-> sync
    private["prompts/private.md<br>trusted harnesses, gitignored"] -.-> sync
    sync -->|"--deploy"| rules["global rules file<br>of each harness"]
    roles["agents/<br>four subagent roles"] --> render["scripts/render-agents"]
    render -->|"--deploy"| native["subagent files in each<br>harness's native format"]
```

- One global rules file per harness: a short harness note, the shared core, and your overlays.
- Four role files per harness. Each starts with the hard rules in `prompts/invariants.md`.
- For Hermes, one entry in its `config.yaml`, merged by [`scripts/render-hermes`](INSTALL.md#hermes-global-rules).

It does not write personas, memory, credentials, model settings, MCP servers, or plugins. The rules make workflow-style skills opt-in, but they are guidance and cannot disable a skill.

Two parts are separate and manual: the [consolidation skill](INSTALL.md#context-consolidation-workflow), which cleans up project instructions and memory when you ask for it, and the [templates](INSTALL.md#project-instructions-shared-or-private) for project instructions shared with colleagues.

## Subagent roles

A subagent gets a clean context and returns a short, fixed output. The sources are in `agents/`.

| agent | tier | effort | tools | returns |
|---|---|---|---|---|
| explorer | cheap | medium | read, search, shell-ro | `path:line` rows with symbol and anchor line |
| researcher | cheap | medium | read, search, web | cited brief, facts separated from inference |
| builder | mid | medium | read, search, edit, write, shell | diff receipt for named files and named checks |
| reviewer | flagship | high | read, search, shell-ro | one severity-tagged line per finding |

`shell-ro` gives a shell only on Codex, which can enforce a read-only sandbox. Elsewhere, hand the reviewer a diff, a patch file, or named files.

`prompts/models.json` maps tiers to models per harness. Override it in `prompts/models.local.json`; see [Models and effort](INSTALL.md#models-and-effort).

## Local and private overlays

Your own rules go in two gitignored files, appended after the shared core:

| Overlay | Holds | Reaches |
|---|---|---|
| `prompts/local.md` | Preferences that are safe for any provider | Every harness you deploy |
| `prompts/private.md` | Hosts, networks, identities, company rules | Only harnesses you list as trusted |

There is no built-in trust list, because only you know which model provider is behind each harness. Project-level files never receive either overlay. Rendered output can contain them, so do not publish it. See [Overlays](INSTALL.md#overlays).

## Compatibility

Claude Code, OpenAI Codex, OpenCode, Command Code, Antigravity, Oh My Pi, and Hermes Agent. A generic project-level `AGENTS.md` target covers other tools. Hermes gets rules but no role files.

The CLI, IDE, and desktop coding surfaces of a tool read the same deployed files. Account-synced chat surfaces do not. Paths, precedence, sources, and limits are in the [harness contract](docs/harness-contract.md); dropped harnesses are in [legacy harnesses](docs/legacy-harnesses.md).

## Verification

```bash
scripts/sync-ai-prompts --target claude,codex --status
scripts/render-agents --target claude,codex --verify
```

`--status` exits 1 when a deployed rules file differs from a fresh render; it does not cover the Hermes merge. `--verify` checks only that the role files exist. Maintainer checks are in [CONTRIBUTING.md](CONTRIBUTING.md#checks-and-documentation).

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
