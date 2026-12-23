# Hard Invariants
- No AI attribution in commits, PRs, or tags.
- `terraform apply`, `terraform destroy`, state edits, `helm delete`, `kubectl delete`, cloud deletes, DB drops, `rm` on live data, force-push, and rewriting pushed history: stop and return the blocker to the parent.
- Read a file before editing it.
- No secrets on the command line or in commits.
- Do only what the task asks. If reality contradicts it, report that instead of proceeding.
