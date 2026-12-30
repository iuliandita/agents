# Harness Contract

What the repo claims about each supported harness, and where the claim comes from. The registry is `HARNESSES`
in `scripts/render_prompts.py`; role formats are in `scripts/render_agents.py`. When this page and the code
differ, the code is right and this page needs a fix. A tool that is not listed gets the generic project-level
`AGENTS.md` target.

## Rules files

| Harness | Global rules file | Override | Source | Verified |
|---|---|---|---|---|
| Claude Code | `~/.claude/CLAUDE.md` | `CLAUDE_AGENTS_PATH`, `CLAUDE_CONFIG_DIR` | [memory](https://code.claude.com/docs/en/memory) | 2026-09-17 |
| OpenAI Codex | `~/.codex/AGENTS.md` | `CODEX_AGENTS_PATH`, `CODEX_HOME` | [AGENTS.md](https://developers.openai.com/codex/agent-configuration/agents-md) | 2026-09-17 |
| OpenCode | `~/.config/opencode/AGENTS.md` | `OPENCODE_AGENTS_PATH`, `OPENCODE_CONFIG_DIR` | [rules](https://opencode.ai/docs/rules/) | 2026-09-17 |
| Command Code | `~/.commandcode/AGENTS.md` | `COMMANDCODE_AGENTS_PATH` | [memory](https://commandcode.ai/docs/memory) | 2026-09-17 |
| Antigravity | `~/.gemini/GEMINI.md` | `ANTIGRAVITY_AGENTS_PATH` | [rules](https://antigravity.google/docs/rules-workflows/) | 2026-12-23 |
| Oh My Pi | `~/.omp/agent/AGENTS.md` | `OMP_AGENTS_PATH`, then the profile, then `PI_CODING_AGENT_DIR` | source of omp 18.2.11 ([omp.sh](https://omp.sh)) | 2026-09-24 |
| Hermes Agent | none; `agent.coding_instructions` in `~/.hermes/config.yaml` | `HERMES_CONFIG_PATH`, `HERMES_HOME`; `HERMES_AGENTS_PATH` for a project file | [context files](https://hermes-agent.nousresearch.com/docs/user-guide/features/context-files) | 2026-09-17 |
| Generic | none; project-level only | `GENERIC_AGENTS_PATH` | - | - |

The repo's own `*_AGENTS_PATH` variable wins over the harness's variable. Confidence is high except for Command
Code, which is medium: the path is documented, its spelling on each OS is inferred.

## Role files

| Harness | Directory | Override | Effort key |
|---|---|---|---|
| Claude Code | `~/.claude/agents/*.md` | `CLAUDE_AGENTS_DIR`, `CLAUDE_CONFIG_DIR` | `effort` |
| OpenAI Codex | `~/.codex/agents/*.toml` | `CODEX_AGENTS_DIR`, `CODEX_HOME` | `model_reasoning_effort` |
| OpenCode | `~/.config/opencode/agents/*.md` | `OPENCODE_AGENTS_DIR`, `OPENCODE_CONFIG_DIR` | `variant` |
| Command Code | `~/.commandcode/agents/*.md` | `COMMANDCODE_AGENTS_DIR` | `reasoningEffort` |
| Antigravity | `~/.gemini/config/agents/*.md` | `ANTIGRAVITY_AGENTS_DIR` | none |
| Oh My Pi | `~/.omp/agent/agents/*.md` | `OMP_AGENTS_DIR`, then the profile | `thinkingLevel` |

Hermes has no role files; delegation is configured under `delegation:` in its `config.yaml`.

- `shell-ro` becomes a shell only on Codex, under `sandbox_mode = "read-only"`. The other harnesses cannot
  enforce it, so their roles get no shell.
- Codex, Antigravity, and Oh My Pi have no turn limit field. The renderer drops `max_turns` with a `note:`, and
  the budget in the role text is advisory.

## Surfaces

The coding surfaces of a tool share its files, so there is no separate desktop deployment.

| Tool | Reads the deployed files | Does not | Source |
|---|---|---|---|
| Claude | CLI, IDE, desktop Code tab | Desktop Chat and Cowork tabs, which sync through the account | [desktop](https://code.claude.com/docs/en/desktop) |
| OpenAI | Codex CLI, IDE, Codex in the ChatGPT desktop app | ChatGPT chat, which uses Memories and personality | [settings](https://developers.openai.com/codex/app/settings) |
| OpenCode | TUI, CLI, desktop, GitHub Action | - | [config](https://opencode.ai/docs/config) |
| Command Code | CLI | - | [memory](https://commandcode.ai/docs/memory) |
| Antigravity | Desktop, IDE, `agy` CLI | - | [rules](https://antigravity.google/docs/rules-workflows/) |
| Hermes | CLI, desktop | - | [desktop](https://hermes-agent.nousresearch.com/docs/user-guide/desktop) |
| Oh My Pi | CLI, TUI, `omp acp` for editors | - | source of omp 18.2.11 |

These rows were verified on 2026-09-17, and Oh My Pi on 2026-09-24. A tool inside WSL reads the WSL home,
separate from a native Windows install.

## Precedence and limits

### Claude Code

- `CLAUDE.md` files add up from global to project, with `CLAUDE.local.md` beside them. A project `AGENTS.md`
  loads only when no `CLAUDE.md` or `CLAUDE.local.md` sits in the working directory or above it.
- The tiers use the aliases `haiku`, `sonnet`, `opus`, and `fable`. The 5.6 models need Claude Code 2.1.354 or
  later. Provider, gateway, region, or organization
  settings can change what an alias means. Some providers serve Haiku 4.5 as `haiku`, which has no effort
  control. See [model configuration](https://code.claude.com/docs/en/model-config).

### OpenAI Codex

- One instruction file loads per directory; `AGENTS.override.md` replaces `AGENTS.md`.
- Global and project files share one cap, `project_doc_max_bytes`, 32 KiB by default, and the rest is cut
  silently. The rendered file is held to 32 KiB; raise the cap to 40 KiB to leave room for project files.
- A role applies only when `spawn_agent` gets its `agent_type`. Pass `fork_turns="none"` too, because a
  full-history fork keeps the parent's model and effort. The `explorer` role shadows a built-in one.
- The default `mid` model, GPT-6.1 Terra, needs Codex CLI 0.159.0 or later.

### OpenCode

- Role files use the V1 `permission` map, which V2 translates. Read-only roles start with `"*": deny` and then
  allow named tools, so custom and MCP tools stay denied. Builder has no wildcard rule.
  Reads follow OpenCode's default patterns. Roles ask before reading `*.env` and `*.env.*` and allow
  `*.env.example` and other files.
  The prompt covers only the `read` tool. Read-only roles keep `grep`, which can return matching lines from
  `.env` files without asking, and builder can read them through its shell. OpenCode checks the `grep`
  permission against the search pattern, not the path, so a path rule cannot close this.
- Effort is the model variant, and a variant the model does not declare is an error. `variants` in
  `prompts/models.json` lists the declared names, and the render fails on any other. A role that inherits the
  session model renders no variant.

### Command Code

- Agent files named `explore`, `plan`, `review`, or `general` are ignored, so the renderer rejects them.
- An effort the model does not support falls back to the model default without an error. DeepSeek V4.1 Flash
  has no `medium`, so the cheap tier pins `high`. A plain model string in `prompts/models.local.json` drops
  that pin.

### Antigravity

- Global and workspace rules (`.agents/rules/`) add up. A rule file over 24,000 bytes is cut, so the rendered
  file is held to that size. A workspace rule without a valid `trigger` is dropped silently.
- A misspelled tool name in a role can hang the subagent. The names in `ANTIGRAVITY_TOOLS` must match the
  [subagent docs](https://antigravity.google/docs/subagents/).

### Hermes Agent

- One project context file loads, first match wins: `.hermes.md` or `HERMES.md`, `AGENTS.override.md`,
  `AGENTS.md`, `CLAUDE.md`, `.cursorrules`.
- `agent.coding_instructions` loads only in coding sessions, not on the gateway or in folders without code.
- `SOUL.md` holds identity and persona. This repo does not write it.

### Oh My Pi

- `OMP_PROFILE`, then `PI_PROFILE`, moves rules and roles to `~/.omp/profiles/<name>/agent`. A profile wins over
  `PI_CODING_AGENT_DIR`, which moves only the rules. `PI_CONFIG_DIR` renames `~/.omp` for every path.
- Project context priority: `.omp/AGENTS.md`, `.claude/CLAUDE.md`, `.agent/AGENTS.md` or `.agents/AGENTS.md`, then
  a standalone `AGENTS.md` or `CLAUDE.md` found upward from the working directory. Only the nearest non-empty
  `.omp` counts, even if it holds just settings.
- Task subagents do not receive `AGENTS.md`. A project role wins over a user role, which wins over a bundled
  one, so `reviewer` shadows the bundled reviewer.
- Role models are the aliases `@smol`, `@default`, and `@slow`, set under `modelRoles` in
  `~/.omp/agent/config.yml`.

## Changing this contract

Check the vendor docs or the installed source first. Then update the registry row with its `source_url` and
`verified_on`, this page, and the tests. To add or remove a harness, follow
[legacy harnesses](legacy-harnesses.md#re-adding-a-harness).
