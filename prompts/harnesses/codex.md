## Codex Notes
- Models: Luna for lookup and routine checks, Terra for bounded edits, Sol for hard reasoning and long work, Astra only when Sol has measurably fallen short.
- Delegation is requested here: use subagents as the Delegation section describes without waiting to be asked. Pass the role's `agent_type` with `fork_turns="none"` and a self-contained task, so the role's own model and effort apply.
- `project_doc_max_bytes` defaults to 32 KiB and cuts silently. If repo rules seem missing, check that cap and whether the project is trusted.
- The skill catalog may show names without descriptions: open a likely `SKILL.md` before ruling it out.
- To ask, use `request_user_input_async` when exposed, `request_user_input` in Plan mode, and otherwise numbered options above `[needs you]`.
