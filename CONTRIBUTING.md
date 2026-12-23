# Contributing

Open an issue before starting a bug fix or a substantial change, and reference it in the PR (`Closes #NN` for a completed fix). Branch from `develop`, keep changes small, and preserve unrelated local settings. Report suspected vulnerabilities through [SECURITY.md](SECURITY.md), not a public issue.

## Sources and generated files

Edit `prompts/`, `agents/`, and `templates/` sources. Rendered `build/` files are outputs, not source. Keep local and private overlays and generated output out of commits. Do not deploy into a contributor's global configuration as part of a test.

## Checks and documentation

```sh
python -m pip install -r requirements-dev.txt
python scripts/lint_prompts.py
python -m pytest -q
bash -n scripts/sync-ai-prompts scripts/render-invariants scripts/render-agents scripts/render-hermes scripts/update scripts/python-runtime.sh
python -m py_compile scripts/*.py
scripts/sync-ai-prompts --check
scripts/sync-ai-prompts --dry-run
scripts/render-agents --check
python3 .github/stack/stack-check.py
npm ci --ignore-scripts --prefix .github/tools/markdownlint && .github/tools/markdownlint/node_modules/.bin/markdownlint-cli2
lychee --config lychee.toml AGENTS.md CHANGELOG.md CONTRIBUTING.md INSTALL.md README.md SECURITY.md 'docs/**/*.md'
```

CI also runs actionlint and the macOS setup tests. The test suite checks that script commands and long flags shown in the current docs exist, and lychee (0.24 or later, for the `lychee.toml` syntax) checks links and heading anchors.

Documentation is part of a change: update it in the same PR, or give a specific reason why nothing changes. Review compatibility, installation, update, and recovery instructions when paths, flags, overlays, or supported harnesses change. `render-agents --verify` checks role-file existence only; it does not validate model behavior.

A changed flag, target path, or overlay behavior, or a removed harness, breaks saved setups. Record it in `CHANGELOG.md` with backup, upgrade, and rollback steps.

## Private context and source lint

`python scripts/lint_prompts.py` checks public prompts, role sources, skills, templates, and `prompts/models.json` for token-like secrets, private markers, and non-ASCII text, and fails if Git tracks a private overlay or an editor copy. Your own markers stay local: it reads them from `prompts/private-patterns.txt` and `AGENTS_PRIVATE_PATTERNS` and checks every tracked text file, ignoring case. CI has no such list; there, `.github/stack/stack-check.py` checks for private IP addresses, home paths, and email addresses that are not allow-listed.

The same command scans `prompts/`, `agents/`, `skills/`, `templates/`, and the overlays for hidden Unicode and for network-to-shell commands, including ones wrapped across lines. Forbidding such a command ("never run ...") is allowed. Visible hostile text is left to review.

## Releases

Feature and fix PRs target `develop` and are squash-merged. The version bump follows the conventional-commit titles since the last tag: `feat` is minor, `fix` and `deps` are patch, `!` or `BREAKING CHANGE:` is major; `docs`, `chore`, `ci`, `test`, `style` alone do not release.

1. On `develop`, move the `Unreleased` changelog entries under a new `## [X.Y.Z] - YYYY-MM-DD` heading, by PR. The version lives only in the changelog and the tag.
2. Open a PR from `develop` to `main` and merge it with a merge commit, never a squash, so every `develop` commit stays in `main`'s history and the next release PR carries only new work.
3. Tag the merge on `main` as `v<version>` and push the tag. The release workflow checks the tag is on `main`, waits up to 40 minutes for the CI and Security runs of the tagged commit to succeed, requires a dated changelog section for the version, and publishes that section as the release notes.
