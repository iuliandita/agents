# Legacy Harnesses

These targets were removed from the registry so the repo only claims harnesses whose rules path was
verified against upstream docs. The fragments remain in git history. To bring one back, restore its
fragment and follow the steps below.

## Removed

| Harness | Removed fragment | Notes |
|---|---|---|
| Aider | `prompts/harnesses/aider.md` | No global AGENTS.md; conventions load via `read:` in `.aider.conf.yml`. |
| Amp | `prompts/harnesses/amp.md` | Global path is `~/.config/amp/AGENTS.md`, not `~/.amp/`. |
| Augment | `prompts/harnesses/augment.md` | User rules live in `~/.augment/rules/`, not a single file. |
| Cline | `prompts/harnesses/cline.md` | Global rules in `~/Documents/Cline/Rules`. |
| Continue | `prompts/harnesses/continue.md` | Rules in `~/.continue/rules/*.md` + `config.yaml`. |
| GitHub Copilot CLI | `prompts/harnesses/copilot.md` | Global file is `~/.copilot/copilot-instructions.md`. |
| Crush | `prompts/harnesses/crush.md` | Path was correct; removed by scope decision. |
| Cursor | `prompts/harnesses/cursor.md` | No global AGENTS.md; user rules live in Settings. |
| Goose | `prompts/harnesses/goose.md` | No user-level instruction file documented. |
| Kimi Code | `prompts/harnesses/kimi.md` | Removed by scope decision; path was unverified. |
| Kiro | `prompts/harnesses/kiro.md` | Global rules in `~/.kiro/steering/*.md`. |
| NanoClaw | `prompts/harnesses/nanoclaw.md` | Render-only; no verified target. |
| OpenClaw | `prompts/harnesses/openclaw.md` | Removed by scope decision. |
| OpenHands | `prompts/harnesses/openhands.md` | No global AGENTS.md; repo microagents only. |
| Paperclip | `prompts/harnesses/paperclip.md` | Render-only house rules; Paperclip was retired. |
| Pi Coding Agent | `prompts/harnesses/pi.md` | Removed by scope decision. |
| Qwen Code | `prompts/harnesses/qwen.md` | Global memory is `~/.qwen/QWEN.md`. |
| Roo Code | `prompts/harnesses/roo.md` | Global rules in `~/.roo/rules/`. |
| Windsurf | `prompts/harnesses/windsurf.md` | Global rules at `~/.codeium/windsurf/memories/global_rules.md`, 6k cap. |
| Warp | Generic `prompts/harnesses/AGENTS.md` (still in use) | Global rules live in Warp Drive, not a file. |

## Re-adding a harness

1. Restore the fragment from git history: `git log --all --diff-filter=D -- prompts/harnesses/<name>.md`
   then `git show <commit>^:prompts/harnesses/<name>.md > prompts/harnesses/<name>.md`.
2. Add a registry row in `scripts/render_prompts.py:HARNESSES` with `source_url`, `verified_on`, and
   `confidence`.
3. Record the path and precedence in `docs/harness-contract.md`, with its role directory and surfaces.
4. Update the harness list in `README.md` and the override variables in `INSTALL.md`.
5. Add detection aliases to `scripts/update.py:BINARIES` and update its environment help as needed.
6. For role support, update `AGENT_HARNESSES`, tool mappings, `RENDERERS`, `EXTENSIONS`, `TARGET_DIRS`, `NATIVE_AGENT_HOMES` where applicable, and `HARNESS_DISPLAY` in `scripts/render_agents.py`; add model defaults in `prompts/models.json`.
7. Add or update the renderer tests.

Removing a harness from the registry never rewrites history and never deletes a deployed file; it only
stops the repo from rendering or claiming it.

## Native Windows

The PowerShell launchers and their CI job were removed after v6.0.1. Use WSL, as described in
[INSTALL.md](../INSTALL.md#windows). The launchers remain in git history up to the `v6.0.1` tag.
