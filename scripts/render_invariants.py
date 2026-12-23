#!/usr/bin/env python3
"""Compatibility entry point: remove the per-turn invariants hooks that v6 installed.

A v6 updater that pulls v7 still runs this script with its v6 arguments, so it stays
through v7. `render-agents --deploy` does the same cleanup for its selected targets.
"""
from __future__ import annotations

import sys

if sys.version_info < (3, 11):
    import json

    message = "error: render-invariants: Python 3.11+ is required; see INSTALL.md."
    print(message, file=sys.stderr)
    if "--json" in sys.argv[1:]:
        print(json.dumps({"ok": False, "errors": [message], "warnings": [], "notes": [], "mode": None, "records": []}))
    raise SystemExit(3)

import argparse
from pathlib import Path

from render_agents import RETIRED_HOOKS, hook_paths, plan_hook_removal, retire_hook
from render_prompts import (
    EXIT_CODES_HELP, JsonArgumentParser, require_unlinked_path, resolve_repo_paths, run_json, run_plain,
)

HELP_EPILOG = """\
Environment:
  AGENTS_PYTHON            Python 3.11+ executable the launcher runs (a path, not a command).
  CLAUDE_HOOKS_DIR, CLAUDE_SETTINGS_PATH, CLAUDE_CONFIG_DIR, HOME
                           Locate the hook and settings file, as for render-agents.

""" + EXIT_CODES_HELP


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = JsonArgumentParser(
        allow_abbrev=False,
        description="Remove the retired per-turn invariants hooks. Previews unless --deploy is given.",
        epilog=HELP_EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--deploy", action="store_true", help="Back up and remove the managed hooks and their settings entries.")
    parser.add_argument("--dry-run", action="store_true", help="Print the removals without writing.")
    parser.add_argument("--harness", choices=(*RETIRED_HOOKS, "all"), default="all", help="Hook to remove (default: all).")
    parser.add_argument("--hooks-dir", type=Path, help="Claude hooks directory.")
    parser.add_argument("--settings-path", type=Path, help="Claude settings.json.")
    parser.add_argument("--antigravity-config-dir", type=Path, help="Antigravity hook and hooks.json directory.")
    parser.add_argument("--backup-dir", type=Path, default=Path(".backups"), help="Directory for backups.")
    parser.add_argument("--out-dir", type=Path, default=Path("build/generated/invariants"), help="Accepted for v6 callers; unused.")
    parser.add_argument("--adopt", action="store_true", help="Accepted for v6 callers; unused.")
    parser.add_argument("--json", action="store_true", help="Print one JSON object to stdout; human output goes to stderr.")
    return resolve_repo_paths(parser.parse_args(argv), parser)


def run(args: argparse.Namespace) -> int:
    require_unlinked_path(args.backup_dir)
    plans = {}
    for harness in RETIRED_HOOKS if args.harness == "all" else (args.harness,):
        hooks_dir, settings = hook_paths(harness)
        if harness == "claude":
            hooks_dir, settings = args.hooks_dir or hooks_dir, args.settings_path or settings
        elif args.antigravity_config_dir:
            hooks_dir, settings = args.antigravity_config_dir, args.antigravity_config_dir / "hooks.json"
        plans[harness] = plan_hook_removal(harness, hooks_dir.expanduser(), settings.expanduser())
    for harness, plan in plans.items():
        if plan is None:
            print(f"no managed {harness} hook to remove")
        else:
            retire_hook(harness, plan, args.backup_dir, args.dry_run or not args.deploy)
    return 0


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if not args.json:
        return run_plain(lambda: run(args), "render-invariants")
    return run_json(
        lambda: run(args), "render-invariants", "actions", mode="deploy", dry_run=args.dry_run or not args.deploy
    )


if __name__ == "__main__":
    raise SystemExit(main())
