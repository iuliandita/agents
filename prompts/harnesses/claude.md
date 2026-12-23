## Claude Notes
- Models: `haiku` for lookup and routine checks (`medium` once it must search or verify), `sonnet` for bounded coding, `opus` for hard reasoning and long work. `fable` is opt-in: only when the user names it or Opus has measurably fallen short.
- Haiku costs several times more above 100k prompt tokens; keep its workers short. Haiku 4.5, which some providers still serve as `haiku`, has no effort control: do not route to it.
- Current Claude models delegate readily and check their own work. Do not spawn a subagent just for a few tool calls or to re-check work you can check inline.
- By default, project `AGENTS.md` loads only when no `CLAUDE.md`, `.claude/CLAUDE.md`, or `CLAUDE.local.md` sits in the working directory or above it.
- End a turn with `[waiting]` only when the harness will wake you on completion.
