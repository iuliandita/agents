## OpenCode Notes
- This is OpenCode V2: write `permissions`, `shell`, and `subagent` in new config. V1 names (`permission`, `bash`, `task`) still work in agent files through translation; V1 plugins do not run.
- Effort is the model variant (`provider/model#variant`). On a single-model setup, tiers differ by effort, not model.
- Skills in `.opencode/skills` and `~/.config/opencode/skills` override those in `.agents` and `.claude`.
