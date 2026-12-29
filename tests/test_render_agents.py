import subprocess
from dataclasses import replace
import tomllib
from pathlib import Path

import json

import pytest
import yaml

import render_agents as ra


REPO = Path(__file__).resolve().parents[1]
DEFAULTS = ra.load_model_defaults(REPO)


def write_agent(path: Path, name: str = "sample", **overrides: str) -> Path:
    fields = {
        "name": name,
        "description": 'Sample agent: locates "things".',
        "tier": "cheap",
        "effort": "low",
        "tools": "read, search, shell-ro",
        "max_turns": "20",
    }
    fields.update(overrides)
    front = "\n".join(f"{key}: {value}" for key, value in fields.items() if value is not None)
    path.write_text(f"---\n{front}\n---\nBody line one.\n\nBody line two.\n", encoding="utf-8")
    return path


def test_parse_frontmatter_splits_keys_and_body(tmp_path):
    path = write_agent(tmp_path / "sample.md")
    fields, body = ra.parse_frontmatter(path.read_text(encoding="utf-8"), path)
    assert fields["name"] == "sample"
    assert fields["tools"] == "read, search, shell-ro"
    assert body == "Body line one.\n\nBody line two.\n"


def test_parse_frontmatter_strips_matching_quotes(tmp_path):
    path = write_agent(tmp_path / "sample.md", description='"Quoted: value"')
    fields, _ = ra.parse_frontmatter(path.read_text(encoding="utf-8"), path)
    assert fields["description"] == "Quoted: value"


def test_parse_frontmatter_rejects_unescaped_interior_quote(tmp_path):
    path = write_agent(tmp_path / "sample.md", description='"a" and "b"')
    with pytest.raises(SystemExit, match="invalid quoted frontmatter"):
        ra.load_agent(path)


@pytest.mark.parametrize("description,expected", [
    (r'"Say \"hi\" and C:\\tools"', 'Say "hi" and C:\\tools'),
    ("'It''s a quoted description'", "It's a quoted description"),
    ('plain: "quoted" and \\ path', 'plain: "quoted" and \\ path'),
])
@pytest.mark.parametrize("harness", ra.AGENT_HARNESSES)
def test_description_round_trips_through_native_parser(tmp_path, description, expected, harness):
    role = ra.load_agent(write_agent(tmp_path / "sample.md", description=description))
    resolved = ra.resolve(role, harness, {}, DEFAULTS)
    text = ra.RENDERERS[harness](role, resolved, INVARIANTS)
    data = tomllib.loads(text) if harness == "codex" else yaml.safe_load(text.split("\n---\n", 1)[0][4:])
    assert role.description == expected
    assert data["description"] == expected


@pytest.mark.parametrize(
    ("content", "message"),
    [
        ("name: x\nbody\n", "frontmatter"),
        ("---\nname: x\n", "closing"),
        ("---\nname: x\nname: y\n---\nbody\n", "duplicate"),
    ],
    ids=["missing-delimiters", "missing-closing-delimiter", "duplicate-key"],
)
def test_parse_frontmatter_rejects_bad_input(tmp_path, content, message):
    path = tmp_path / "broken.md"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(SystemExit, match=message):
        ra.parse_frontmatter(path.read_text(encoding="utf-8"), path)

def test_load_agent_builds_spec(tmp_path):
    path = write_agent(tmp_path / "sample.md")
    spec = ra.load_agent(path)
    assert spec.name == "sample"
    assert spec.tier == "cheap"
    assert spec.effort == "low"
    assert spec.tools == ("read", "search", "shell-ro")
    assert spec.max_turns == 20
    assert spec.body.startswith("Body line one.")


@pytest.mark.parametrize(
    ("filename", "fields", "message"),
    [
        ("sample.md", {"tier": "huge"}, "tier"),
        ("sample.md", {"effort": "ultra"}, "effort"),
        ("sample.md", {"tools": "read, laser"}, "tool"),
        ("sample.md", {"max_turns": "zero"}, "max_turns"),
        ("sample.md", {"name": "Sample"}, "name"),
        ("other.md", {"name": "sample"}, "filename"),
        ("sample.md", {"color": "red"}, "unknown key"),
        ("sample.md", {"description": None}, "missing key"),
        ("explore.md", {"name": "explore"}, "reserved"),
        ("sample.md", {"description": "bad\x07bell"}, "control character"),
    ],
    ids=[
        "bad-tier",
        "bad-effort",
        "bad-tool",
        "bad-max-turns",
        "bad-name",
        "name-filename-mismatch",
        "unknown-key",
        "missing-key",
        "reserved-commandcode-name",
        "control-character-in-description",
    ],
)
def test_load_agent_rejects_bad_input(tmp_path, filename, fields, message):
    path = write_agent(tmp_path / filename, **fields)
    with pytest.raises(SystemExit, match=message):
        ra.load_agent(path)


def test_load_agent_allows_missing_max_turns(tmp_path):
    path = write_agent(tmp_path / "sample.md", max_turns=None)
    spec = ra.load_agent(path)
    assert spec.max_turns is None


def test_load_agents_reads_repo_roster():
    specs = ra.load_agents(REPO)
    assert [spec.name for spec in specs] == [
        "builder",
        "explorer",
        "researcher",
        "reviewer",
    ]


def spec(**overrides):
    fields = dict(
        name="sample",
        description="Sample.",
        tier="cheap",
        effort="low",
        tools=("read",),
        max_turns=None,
        body="Body.\n",
        source=Path("agents/sample.md"),
        source_text="",
    )
    fields.update(overrides)
    return ra.AgentSpec(**fields)


@pytest.mark.parametrize(("tier", "model"), [("mid", "gpt-6.1-terra"), ("flagship", "gpt-6.2-sol")])
@pytest.mark.parametrize("effort", ["low", "medium", "high", "xhigh", "max"])
def test_codex_mid_and_flagship_tiers_render_model_and_keep_role_effort(tier, model, effort):
    role = spec(tier=tier, effort=effort)
    resolved = ra.resolve(role, "codex", {}, DEFAULTS)
    data = tomllib.loads(ra.render_codex(role, resolved, INVARIANTS))
    assert data["model"] == model
    assert data["model_reasoning_effort"] == effort
    assert resolved.notices == []


@pytest.mark.parametrize("effort", ["low", "medium", "high", "xhigh", "max"])
def test_commandcode_mid_renders_sonnet_5_6_with_mapped_effort(effort):
    role = spec(tier="mid", effort=effort)
    resolved = ra.resolve(role, "commandcode", {}, DEFAULTS)
    data = yaml.safe_load(ra.render_commandcode(role, resolved, INVARIANTS).split("---")[1])
    assert data["model"] == "claude-sonnet-5-6"
    assert data["reasoningEffort"] == {"xhigh": "high", "max": "high"}.get(effort, effort)
    assert resolved.notices == []


def test_commandcode_cheap_tier_pins_an_effort_deepseek_accepts():
    # Command Code's DeepSeek V4.1 Flash has no medium level; an unsupported one falls back silently.
    resolved = ra.resolve(spec(tier="cheap", effort="medium"), "commandcode", {}, DEFAULTS)
    assert (resolved.model, resolved.effort) == ("deepseek/deepseek-v4.1-flash", "high")


@pytest.mark.parametrize(
    ("harness", "model"), [("codex", "custom-sol"), ("commandcode", "custom-sonnet")]
)
def test_upgraded_model_tiers_keep_local_overrides(harness, model):
    overrides = {
        harness: {
            "tiers": {"mid": model},
            "agents": {"sample": {"effort": "high"}},
        }
    }
    resolved = ra.resolve(spec(tier="mid", effort="medium"), harness, overrides, DEFAULTS)
    assert resolved.model == model
    assert resolved.effort == "high"



FLASH = "opencode-go/deepseek-v4.1-flash"
SINGLE_MODEL = {
    "opencode": {
        "tiers": {
            "cheap": {"model": FLASH, "effort": "low"},
            "mid": {"model": FLASH},
            "flagship": {"model": FLASH, "effort": "max"},
        },
        "effort_map": {"max": "max"},
    }
}

ANY = object()


@pytest.mark.parametrize(
    ("role", "harness", "overrides", "defaults", "model", "effort", "fallback"),
    [
        (dict(tier="flagship", effort="high"), "claude", {}, DEFAULTS, "opus", "high", False),
        (dict(tier="cheap", effort="low"), "claude", {}, DEFAULTS, "haiku", "low", False),
        (dict(tier="cheap", effort="medium"), "claude", {}, DEFAULTS, "haiku", "medium", False),
        (dict(tier="apex"), "codex", {}, DEFAULTS, "gpt-6.3-astra", ANY, False),
        (dict(tier="mid"), "opencode", {}, DEFAULTS, "opencode-go/glm-5.3", "low", False),
        (dict(tier="mid", effort="xhigh"), "opencode", {}, DEFAULTS, ANY, "max", False),
        (
            dict(tier="flagship", effort="high"),
            "opencode",
            {
                "opencode": {
                    "tiers": {"cheap": "opencode-go/glm-5.3-flash"},
                    "agents": {"sample": {"tier": "cheap", "effort": "medium"}},
                }
            },
            DEFAULTS,
            "opencode-go/glm-5.3-flash",
            # OpenCode has no medium variant on these models, so medium renders as high.
            "high",
            False,
        ),
        (dict(tier="flagship", effort="high"), "opencode", SINGLE_MODEL, DEFAULTS, FLASH, "max", False),
        (dict(tier="mid", effort="medium"), "opencode", SINGLE_MODEL, DEFAULTS, FLASH, "high", False),
        (
            dict(tier="flagship", effort="high"),
            "opencode",
            {"opencode": dict(SINGLE_MODEL["opencode"], agents={"sample": {"effort": "low"}})},
            DEFAULTS,
            ANY,
            "low",
            False,
        ),
        (
            dict(tier="flagship", effort="high"),
            "opencode",
            {"opencode": dict(SINGLE_MODEL["opencode"], agents={"sample": {"tier": "cheap"}})},
            DEFAULTS,
            ANY,
            "low",
            False,
        ),
        (
            dict(tier="apex", effort="medium"),
            "opencode",
            {"opencode": {"tiers": {"flagship": {"model": None, "effort": "max"}}, "effort_map": {"max": "max"}}},
            DEFAULTS,
            None,
            "max",
            True,
        ),
        (
            dict(tier="apex", effort="medium"),
            "opencode",
            {"opencode": {"tiers": dict(SINGLE_MODEL["opencode"]["tiers"], apex=None)}},
            DEFAULTS,
            None,
            "high",
            False,
        ),
        (
            dict(tier="cheap", effort="medium"),
            "opencode",
            {"opencode": {"tiers": {"cheap": "custom-flash"}}},
            SINGLE_MODEL,
            "custom-flash",
            "medium",
            False,
        ),
        (dict(tier="mid", effort="max"), "claude", {}, DEFAULTS, ANY, "max", False),
        (dict(tier="mid", effort="max"), "codex", {}, DEFAULTS, ANY, "max", False),
        (dict(tier="mid", effort="max"), "opencode", {}, DEFAULTS, ANY, "max", False),
    ],
    ids=[
        "claude-flagship-defaults",
        "claude-cheap-low-haiku",
        "claude-cheap-medium-haiku",
        "codex-apex-astra",
        "opencode-tracked-defaults",
        "opencode-xhigh-maps-to-max",
        "tier-and-agent-overrides",
        "tier-effort-overrides-role-effort",
        "tier-object-without-effort-keeps-role-effort",
        "agent-effort-beats-tier-effort",
        "agent-tier-override-uses-destination-effort",
        "apex-fallback-keeps-inheriting-flagship-effort",
        "explicit-null-apex-inherits",
        "string-override-replaces-tier-object",
        "claude-maps-max",
        "codex-maps-max",
        "opencode-maps-max",
    ],
)
def test_resolve_model_and_effort(role, harness, overrides, defaults, model, effort, fallback):
    resolved = ra.resolve(spec(**role), harness, overrides, defaults)
    if model is not ANY:
        assert resolved.model == model
    if effort is not ANY:
        assert resolved.effort == effort
    if not fallback:
        assert resolved.notices == []


def test_resolve_apex_fallback_carries_flagship_effort():
    resolved = ra.resolve(spec(tier="apex", effort="medium"), "opencode", SINGLE_MODEL, DEFAULTS)
    assert resolved.model == FLASH
    assert resolved.effort == "max"
    assert any("using flagship" in notice for notice in resolved.notices)


def test_load_agent_accepts_max_effort(tmp_path):
    loaded = ra.load_agent(write_agent(tmp_path / "sample.md", effort="max"))
    assert loaded.effort == "max"


@pytest.mark.parametrize(
    ("tier_value", "message"),
    [
        ({"model": "x", "colour": "red"}, "unknown keys"),
        ({"effort": "low"}, "needs a 'model' key"),
        ({"model": "x", "effort": "turbo"}, "is not one of"),
        ({"model": 5}, "must be a non-empty string"),
        ({"model": "bad model"}, "characters outside"),
    ],
)
def test_validate_overrides_rejects_bad_tier_objects(tier_value, message):
    with pytest.raises(SystemExit, match=message):
        ra.validate_overrides({"opencode": {"tiers": {"cheap": tier_value}}}, Path("models.local.json"))


@pytest.mark.usefixtures("checkout_overlays")
@pytest.mark.parametrize(
    "payload",
    [
        {"nope": {}},
        {"claude": {"colors": {}}},
        {"claude": {"tiers": {"huge": "x"}}},
        {"claude": {"tiers": {"cheap": 3}}},
        {"claude": {"agents": {"sample": {"model": "x"}}}},
        {"claude": {"agents": {"sample": {"tier": "huge"}}}},
        {"claude": {"effort_key": 5}},
        {"codex": {"tiers": {"cheap": "haiku\ntools: Bash"}}},
        {"codex": {"tiers": {"cheap": "foo # comment"}}},
        {"codex": {"effort_key": "a.b"}},
        [],
    ],
)
def test_load_overrides_rejects_bad_shapes(tmp_path, payload):
    (tmp_path / "prompts").mkdir()
    (tmp_path / "prompts" / "models.local.json").write_text(
        __import__("json").dumps(payload), encoding="utf-8"
    )
    with pytest.raises(SystemExit, match="models.local.json"):
        ra.load_overrides(tmp_path)


def test_load_overrides_missing_file_is_empty(tmp_path):
    assert ra.load_overrides(tmp_path) == {}


def test_tracked_example_overrides_load():
    example = REPO / "prompts" / "models.local.example.json"
    ra.validate_overrides(__import__("json").loads(example.read_text(encoding="utf-8")), example)


INVARIANTS = "# Hard Invariants (non-negotiable)\n- Never add AI attribution to git artifacts.\n"


def test_render_claude_frontmatter_and_body():
    text = ra.render_claude(spec(tools=("read", "search", "shell-ro"), max_turns=30), ra.resolve(spec(), "claude", {}, DEFAULTS), INVARIANTS)
    head, body = text[4:].split("\n---\n", 1)
    fields = yaml.safe_load(head)
    assert fields == {
        "name": "sample",
        "description": "Sample.",
        "tools": "Read, Grep, Glob",
        "model": "haiku",
        "effort": "low",
        "maxTurns": 30,
    }
    assert ra.GENERATED_MARKER in body
    assert "Never add AI attribution" in body
    assert body.rstrip().endswith("Body.")


def test_render_claude_omits_model_when_inherit():
    resolved = ra.Resolved(model=None, effort="low", effort_key="effort", notices=[])
    fields = yaml.safe_load(ra.render_claude(spec(), resolved, INVARIANTS)[4:].split("\n---\n", 1)[0])
    assert "model" not in fields


def test_render_codex_is_valid_toml_with_sandbox():
    read_only = ra.render_codex(spec(tools=("read", "search", "shell-ro")), ra.resolve(spec(), "codex", {}, DEFAULTS), INVARIANTS)
    data = tomllib.loads(read_only)
    assert data["name"] == "sample"
    assert data["model"] == "gpt-6-luna"
    assert data["model_reasoning_effort"] == "low"
    assert data["sandbox_mode"] == "read-only"
    assert "fork_turns" not in data
    assert "Never add AI attribution" in data["developer_instructions"]
    assert data["developer_instructions"].rstrip().endswith("Body.")

    writer = ra.render_codex(spec(tools=("read", "edit")), ra.resolve(spec(), "codex", {}, DEFAULTS), INVARIANTS)
    assert tomllib.loads(writer)["sandbox_mode"] == "workspace-write"


def test_render_codex_escapes_description_quotes():
    text = ra.render_codex(spec(description='Say "hi" \\ now'), ra.resolve(spec(), "codex", {}, DEFAULTS), INVARIANTS)
    assert tomllib.loads(text)["description"] == 'Say "hi" \\ now'


def test_render_codex_rejects_triple_quote_in_body():
    with pytest.raises(SystemExit, match='"""'):
        ra.render_codex(spec(body='x = """y"""\n'), ra.resolve(spec(), "codex", {}, DEFAULTS), INVARIANTS)


def test_render_opencode_permission_map_for_shell_ro():
    resolved = ra.resolve(spec(), "opencode", {"opencode": {"tiers": {"cheap": "opencode-go/glm-5.3-flash"}}}, DEFAULTS)
    text = ra.render_opencode(spec(tools=("read", "search", "shell-ro"), max_turns=30), resolved, INVARIANTS)
    head = text.split("---")[1]
    assert "mode: subagent" in head
    assert 'model: "opencode-go/glm-5.3-flash"' in head
    assert "variant: low" in head
    assert "reasoningEffort" not in head
    assert "steps: 30" in head
    assert "  grep: allow" in head
    assert "  glob: allow" in head
    assert "  edit: deny" in head
    assert "  task: deny" in head
    assert "  todowrite: deny" in head
    assert "  question: deny" in head
    assert "  bash: deny" in head


def test_render_opencode_full_shell():
    text = ra.render_opencode(spec(tools=("read", "shell")), ra.resolve(spec(), "opencode", {}, DEFAULTS), INVARIANTS)
    head = text.split("---")[1]
    assert 'model: "opencode-go/deepseek-v4.1-flash"' in head
    assert "  bash: allow" in head


def test_shell_ro_omits_shell_without_a_hard_read_only_sandbox():
    claude = ra.render_claude(
        spec(tools=("read", "search", "shell-ro")),
        ra.resolve(spec(), "claude", {}, DEFAULTS),
        INVARIANTS,
    )
    assert "Bash" not in yaml.safe_load(claude.split("---")[1])["tools"]

    opencode = ra.render_opencode(
        spec(tools=("read", "search", "shell-ro")),
        ra.resolve(
            spec(),
            "opencode",
            {"opencode": {"shell_ro_wrappers": ["rtk"]}},
            DEFAULTS,
        ),
        INVARIANTS,
    )
    assert yaml.safe_load(opencode.split("---")[1])["permission"]["bash"] == "deny"

    commandcode = ra.render_commandcode(
        spec(tools=("read", "search", "shell-ro")),
        ra.resolve(spec(), "commandcode", {}, DEFAULTS),
        INVARIANTS,
    )
    tools = yaml.safe_load(commandcode.split("---")[1])["tools"]
    assert "shell_command" not in tools
    assert "run_command" not in tools


def test_render_harness_fails_loud_when_every_model_inherits():
    specs = [spec(name="a", source=Path("agents/a.md")), spec(name="b", source=Path("agents/b.md"))]
    inherit_defaults = {
        "opencode": {
            "effort_key": "reasoningEffort",
            "tiers": {"cheap": None, "mid": None, "flagship": None},
        }
    }
    with pytest.raises(SystemExit, match="every tier renders as inherit"):
        ra.render_harness(specs, "opencode", {}, INVARIANTS, inherit_defaults)
    _, notices = ra.render_harness(specs, "opencode", {}, INVARIANTS, inherit_defaults, allow_inherit=True)
    assert any("every tier renders as inherit" in notice for notice in notices)


def test_render_commandcode_tools_list():
    text = ra.render_commandcode(spec(tools=("read", "search", "web"), max_turns=30), ra.resolve(spec(), "commandcode", {}, DEFAULTS), INVARIANTS)
    head, body = text[4:].split("\n---\n", 1)
    fields = yaml.safe_load(head)
    assert fields["tools"] == "read_file, read_directory, grep, glob, web_fetch, web_search"
    assert fields["reasoningEffort"] == "high"
    assert fields["maxTurns"] == 30
    assert fields["model"] == "deepseek/deepseek-v4.1-flash"
    assert ra.GENERATED_MARKER in body


def test_generated_header_hash_tracks_sources():
    one = ra.generated_header(spec(source_text="a"), "inv")
    two = ra.generated_header(spec(source_text="b"), "inv")
    three = ra.generated_header(spec(source_text="a"), "inv2")
    assert one != two != three
    assert ra.GENERATED_MARKER in one


def test_generated_header_hash_tracks_salt():
    one = ra.generated_header(spec(source_text="a"), "inv", salt="claude:sonnet:high")
    two = ra.generated_header(spec(source_text="a"), "inv", salt="codex:gpt-5.6-terra:high")
    assert one != two


def test_render_all_writes_every_harness(tmp_path):
    written = ra.render_all(REPO, tmp_path, selected=None, overrides={})
    assert set(written) == set(ra.AGENT_HARNESSES)
    for harness, paths in written.items():
        names = sorted(path.stem for path in paths)
        assert names == ["builder", "explorer", "researcher", "reviewer"]
        assert all(path.suffix == ra.EXTENSIONS[harness] for path in paths)
        assert all(path.parent == tmp_path / harness for path in paths)
        if harness not in ("claude", "opencode", "commandcode"):
            continue
        for path in paths:
            text = path.read_text(encoding="utf-8")
            head = text.split("---")[1]
            data = yaml.safe_load(head)
            assert isinstance(data, dict)
            if harness == "opencode":
                assert data["permission"]["task"] == "deny"
                if path.stem in ("explorer", "reviewer"):
                    assert data["permission"]["bash"] == "deny"


def test_check_fails_when_marker_missing(monkeypatch, capsys):
    # GENERATED_MARKER itself feeds both the writer (generated_header) and the
    # checker, so patching the constant alone would not create a mismatch;
    # patch the writer instead so it stops emitting the real marker.
    monkeypatch.setattr(ra, "generated_header", lambda spec, invariants, salt="": "no marker here")
    assert ra.check(REPO, None) == 1
    assert "lacks the generated marker" in capsys.readouterr().err


def test_render_all_respects_target_selection(tmp_path):
    written = ra.render_all(REPO, tmp_path, selected=["claude,codex"], overrides={})
    assert set(written) == {"claude", "codex"}


def test_render_all_rejects_unknown_target(tmp_path):
    with pytest.raises(SystemExit, match="unknown agent harness"):
        ra.render_all(REPO, tmp_path, selected=["cursor"], overrides={})


def test_selected_agent_harnesses_dedupes_preserving_order():
    assert ra.selected_agent_harnesses(["claude,claude", "claude"]) == ["claude"]


def test_check_override_agents_rejects_unknown_name():
    specs = ra.load_agents(REPO)
    overrides = {"claude": {"agents": {"nope": {"tier": "mid"}}}}
    with pytest.raises(SystemExit, match="does not match"):
        ra.check_override_agents(overrides, specs)


def test_resolve_applies_tracked_agent_overrides_under_local_ones():
    defaults = {**DEFAULTS, "codex": {**DEFAULTS["codex"], "agents": {"builder": {"tier": "flagship", "effort": "low"}}}}

    tracked = ra.resolve(spec(name="builder", tier="mid", effort="medium"), "codex", {}, defaults)
    local = ra.resolve(
        spec(name="builder", tier="mid", effort="medium"),
        "codex",
        {"codex": {"agents": {"builder": {"effort": "high"}}}},
        defaults,
    )

    assert (tracked.model, tracked.effort) == ("gpt-6.2-sol", "low")
    assert (local.model, local.effort) == ("gpt-6.2-sol", "high")


def test_check_override_agents_ignores_retired_roles_with_a_warning(capsys):
    ra.check_override_agents({"claude": {"agents": {"verifier": {"tier": "mid"}}}}, ra.load_agents(REPO))
    assert "claude.agents.verifier' is ignored" in capsys.readouterr().err


def test_check_override_agents_names_the_source_file():
    specs = ra.load_agents(REPO)
    with pytest.raises(SystemExit, match=r"prompts/models\.json: 'claude\.agents\.nope'"):
        ra.check_override_agents({"claude": {"agents": {"nope": {}}}}, specs, "prompts/models.json")


def test_render_all_rejects_unknown_override_agent_name(tmp_path):
    overrides = {"claude": {"agents": {"nope": {"tier": "mid"}}}}
    with pytest.raises(SystemExit, match="does not match"):
        ra.render_all(REPO, tmp_path, selected=["claude"], overrides=overrides)


def test_validate_overrides_allows_null_tier_for_inherit():
    overrides = ra.validate_overrides({"claude": {"tiers": {"cheap": None}}}, Path("models.local.json"))
    resolved = ra.resolve(spec(tier="cheap"), "claude", overrides, DEFAULTS)
    assert resolved.model is None


def test_check_passes_on_repo(capsys):
    assert ra.check(REPO, selected=None) == 0
    assert "check passed" in capsys.readouterr().out


def test_render_antigravity_frontmatter_and_tools():
    resolved = ra.resolve(spec(tier="cheap", tools=("read", "search", "shell-ro")), "antigravity", {}, DEFAULTS)
    text = ra.render_antigravity(spec(tools=("read", "search", "shell-ro")), resolved, INVARIANTS)
    head, body = text[4:].split("\n---\n", 1)
    fields = yaml.safe_load(head)

    assert fields["name"] == "sample"
    assert fields["subagent"] is True
    assert fields["mainAgent"] is False
    assert fields["model"] == "flash"
    assert "  - view_file" in text
    assert "  - grep_search" in text
    assert fields["tools"] == ["view_file", "list_dir", "grep_search", "find_by_name"]
    assert "run_command" not in text
    assert ra.GENERATED_MARKER in body


def test_render_antigravity_shell_role_gets_sandbox_policy():
    resolved = ra.resolve(spec(tools=("read", "shell")), "antigravity", {}, DEFAULTS)
    text = ra.render_antigravity(spec(tools=("read", "shell")), resolved, INVARIANTS)

    assert "commandExecutionPolicy: sandbox" in text
    assert "  - run_command" in text


def test_agent_target_dir_uses_env_override(tmp_path):
    env = {"CLAUDE_AGENTS_DIR": str(tmp_path / "custom")}
    assert ra.agent_target_dir("claude", home=tmp_path, env=env) == tmp_path / "custom"
    assert ra.agent_target_dir("codex", home=tmp_path, env={}) == tmp_path / ".codex" / "agents"


def test_deploy_writes_backs_up_and_cleans_stale(tmp_path, monkeypatch, capsys):
    target = tmp_path / "claude-agents"
    target.mkdir()
    stale = target / "old.md"
    stale.write_text(f"---\nname: old\n---\n<!-- {ra.GENERATED_MARKER} from agents/old.md (hash 0) -->\n", encoding="utf-8")
    foreign = target / "mine.md"
    foreign.write_text("---\nname: mine\n---\nhand written\n", encoding="utf-8")
    existing = target / "explorer.md"
    existing.write_text(f"<!-- {ra.GENERATED_MARKER} from agents/explorer.md -->\nprevious content\n", encoding="utf-8")
    monkeypatch.setenv("CLAUDE_AGENTS_DIR", str(target))
    backup_dir = tmp_path / "backups"

    ra.deploy(REPO, selected=["claude"], overrides={}, dry_run=False, backup_dir=backup_dir)

    assert not stale.exists()
    assert foreign.read_text(encoding="utf-8") == "---\nname: mine\n---\nhand written\n"
    assert ra.GENERATED_MARKER in existing.read_text(encoding="utf-8")
    backups = sorted(path.name for path in backup_dir.iterdir())
    assert any(name.startswith("explorer-") for name in backups)
    assert any(name.startswith("old-") for name in backups)
    out = capsys.readouterr().out
    assert f"removed stale claude: {stale} (backup in {backup_dir})" in out


def test_deploy_rejects_non_file_dest(tmp_path, monkeypatch):
    target = tmp_path / "claude-agents"
    target.mkdir()
    # "reviewer" sorts last; nothing may be written before the refusal.
    (target / "reviewer.md").mkdir()
    monkeypatch.setenv("CLAUDE_AGENTS_DIR", str(target))
    with pytest.raises(SystemExit, match="move it aside"):
        ra.deploy(REPO, selected=["claude"], overrides={}, dry_run=False, backup_dir=tmp_path / "b")
    assert sorted(path.name for path in target.iterdir()) == ["reviewer.md"]


def test_deploy_rejects_symlink_dest(tmp_path, monkeypatch):
    target = tmp_path / "claude-agents"
    target.mkdir()
    outside = tmp_path / "outside.md"
    outside.write_text("do not touch\n", encoding="utf-8")
    (target / "reviewer.md").symlink_to(outside)
    monkeypatch.setenv("CLAUDE_AGENTS_DIR", str(target))
    with pytest.raises(SystemExit, match="move it aside"):
        ra.deploy(REPO, selected=["claude"], overrides={}, dry_run=False, backup_dir=tmp_path / "b")
    assert outside.read_text(encoding="utf-8") == "do not touch\n"


def test_deploy_target_dir_is_a_file(tmp_path, monkeypatch):
    target = tmp_path / "claude-agents"
    target.write_text("not a directory\n", encoding="utf-8")
    monkeypatch.setenv("CLAUDE_AGENTS_DIR", str(target))
    with pytest.raises(SystemExit, match="not a directory"):
        ra.deploy(REPO, selected=["claude"], overrides={}, dry_run=False, backup_dir=tmp_path / "b")


def test_deploy_preflights_every_target_before_any_write(tmp_path, monkeypatch):
    codex_target = tmp_path / "codex-agents"
    claude_target = tmp_path / "claude-agents"
    claude_target.write_text("not a directory\n", encoding="utf-8")
    monkeypatch.setenv("CODEX_AGENTS_DIR", str(codex_target))
    monkeypatch.setenv("CLAUDE_AGENTS_DIR", str(claude_target))
    monkeypatch.setenv("CLAUDE_HOOKS_DIR", str(tmp_path / "claude-hooks"))

    with pytest.raises(SystemExit, match="not a directory"):
        ra.deploy(
            REPO,
            selected=["codex", "claude"],
            overrides={},
            dry_run=False,
            backup_dir=tmp_path / "b",
        )

    assert not codex_target.exists()


@pytest.mark.parametrize("dry_run", [True, False])
def test_deploy_refuses_harnesses_sharing_a_target_dir(tmp_path, monkeypatch, dry_run):
    shared = tmp_path / "agents"
    monkeypatch.setenv("CLAUDE_AGENTS_DIR", str(shared))
    monkeypatch.setenv("OPENCODE_AGENTS_DIR", str(tmp_path / "x" / ".." / "agents"))
    monkeypatch.setenv("CLAUDE_HOOKS_DIR", str(tmp_path / "claude-hooks"))

    with pytest.raises(SystemExit, match="collision") as error:
        ra.deploy(REPO, selected=["claude", "opencode"], overrides={}, dry_run=dry_run, backup_dir=tmp_path / "b")

    assert "claude, opencode" in str(error.value)
    assert not shared.exists()


def test_deploy_dry_run_writes_nothing(tmp_path, monkeypatch, capsys):
    target = tmp_path / "codex-agents"
    monkeypatch.setenv("CODEX_AGENTS_DIR", str(target))
    ra.deploy(REPO, selected=["codex"], overrides={}, dry_run=True, backup_dir=tmp_path / "b")
    assert not target.exists()
    out = capsys.readouterr().out
    assert "would create" in out
    assert "explorer.toml" in out


@pytest.mark.parametrize("json_output", [False, True])
def test_unreadable_dry_run_target_is_an_error(tmp_path, monkeypatch, capsys, json_output):
    target = tmp_path / "unreadable.md"
    read = Path.read_text

    def unreadable(path, *args, **kwargs):
        if path == target:
            raise PermissionError("target cannot be read")
        return read(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", unreadable)
    import render_prompts

    work = lambda: ra.print_dry_run("claude", target, "output") or 0
    if json_output:
        code = render_prompts.run_json(work, "render-agents", "actions", mode="deploy", dry_run=True)
    else:
        code = render_prompts.run_plain(work, "render-agents")
    captured = capsys.readouterr()
    assert code == 1
    assert "error: render-agents: target cannot be read" in captured.err
    assert "would create" not in captured.out + captured.err
    if json_output:
        data = json.loads(captured.out)
        assert data["ok"] is False and data["mode"] == "deploy" and data["actions"] == []


@pytest.mark.parametrize("harness", ["claude", "codex"])
def test_crlf_roles_are_replaced(tmp_path, monkeypatch, capsys, harness):
    target = tmp_path / "roles"
    target.mkdir()
    monkeypatch.setenv(ra.TARGET_DIRS[harness][1], str(target))
    role = ra.load_agents(REPO)[0]
    files, _ = ra.render_harness([role], harness, {}, ra.read_invariants(REPO), DEFAULTS)
    filename, text = next(iter(files.items()))
    destination = target / filename
    destination.write_bytes(text.replace("\n", "\r\n").encode("utf-8"))
    ra.deploy(REPO, [harness], {}, True, tmp_path / "backups")
    assert f"would replace {harness}: {destination}" in capsys.readouterr().out
    ra.deploy(REPO, [harness], {}, False, tmp_path / "backups")
    assert destination.read_bytes() == text.encode("utf-8")


def test_deploy_dry_run_reports_unchanged_file(tmp_path, monkeypatch, capsys):
    target = tmp_path / "codex-agents"
    monkeypatch.setenv("CODEX_AGENTS_DIR", str(target))
    ra.deploy(REPO, selected=["codex"], overrides={}, dry_run=False, backup_dir=tmp_path / "b")
    capsys.readouterr()
    ra.deploy(REPO, selected=["codex"], overrides={}, dry_run=True, backup_dir=tmp_path / "b")
    out = capsys.readouterr().out
    assert "unchanged" in out
    assert "would replace" not in out


def test_deploy_is_idempotent(tmp_path, monkeypatch, capsys):
    target = tmp_path / "cc-agents"
    monkeypatch.setenv("COMMANDCODE_AGENTS_DIR", str(target))
    ra.deploy(REPO, selected=["commandcode"], overrides={}, dry_run=False, backup_dir=tmp_path / "b")
    capsys.readouterr()
    ra.deploy(REPO, selected=["commandcode"], overrides={}, dry_run=False, backup_dir=tmp_path / "b")
    out = capsys.readouterr().out
    assert "unchanged" in out
    assert "updated" not in out


def test_main_list_targets(capsys):
    assert ra.main(["--list-targets"]) == 0
    out = capsys.readouterr().out
    for harness in ra.AGENT_HARNESSES:
        assert harness in out


@pytest.mark.parametrize("args", [["--target", "claude,codex"], ["--harness", "claude,codex"], ["--harness", "claude", "--harness", "codex"]])
def test_harness_is_an_alias_of_target(capsys, args):
    assert ra.main(["--list-targets", *args]) == 0
    out = capsys.readouterr().out
    assert "claude" in out and "codex" in out and "opencode" not in out


def test_main_check(capsys):
    assert ra.main(["--check"]) == 0


def test_render_all_prunes_stale_generated_outputs(tmp_path):
    stale_dir = tmp_path / "claude"
    stale_dir.mkdir()
    stale = stale_dir / "gone.md"
    stale.write_text(f"---\nname: gone\n---\n<!-- {ra.GENERATED_MARKER} -->\n", encoding="utf-8")
    foreign = stale_dir / "keep.md"
    foreign.write_text("hand written\n", encoding="utf-8")
    ra.render_all(REPO, tmp_path, selected=["claude"], overrides={})
    assert not stale.exists()
    assert foreign.exists()


# --- shell-ro compatibility -----------------------------------------------


@pytest.mark.usefixtures("checkout_overlays")
@pytest.mark.parametrize(
    "payload",
    [
        {"claude": {"shell_ro_wrappers": ["a b"]}},
        {"claude": {"shell_ro_wrappers": "rtk"}},
        {"claude": {"shell_ro_wrappers": [3]}},
        {"claude": {"shell_ro_wrappers": ["rtk;rm"]}},
    ],
)
def test_load_overrides_rejects_bad_wrappers(tmp_path, payload):
    (tmp_path / "prompts").mkdir()
    (tmp_path / "prompts" / "models.local.json").write_text(
        __import__("json").dumps(payload), encoding="utf-8"
    )
    with pytest.raises(SystemExit, match="shell_ro_wrappers"):
        ra.load_overrides(tmp_path)


def test_validate_overrides_accepts_legacy_wrappers():
    data = ra.validate_overrides(
        {"claude": {"shell_ro_wrappers": ["rtk", "/usr/bin/env"]}}, Path("models.local.json")
    )
    assert data["claude"]["shell_ro_wrappers"] == ["rtk", "/usr/bin/env"]


def test_removed_shell_guard_is_absent_from_render_and_deploy(tmp_path, monkeypatch, capsys):
    text = ra.render_claude(spec(tools=("read", "shell-ro")), ra.resolve(spec(), "claude", {}, DEFAULTS), INVARIANTS)
    assert "hooks:" not in text.split("---")[1]

    ra.render_all(REPO, tmp_path / "render", selected=["claude"], overrides={})
    assert not (tmp_path / "render" / "claude" / ra.GUARD_NAME).exists()

    agents_dir = tmp_path / "claude-agents"
    hooks_dir = tmp_path / "claude-hooks"
    monkeypatch.setenv("CLAUDE_AGENTS_DIR", str(agents_dir))
    monkeypatch.setenv("CLAUDE_HOOKS_DIR", str(hooks_dir))
    ra.deploy(REPO, selected=["claude"], overrides={}, dry_run=False, backup_dir=tmp_path / "b")
    assert not hooks_dir.exists()
    explorer = (agents_dir / "explorer.md").read_text(encoding="utf-8")
    data = yaml.safe_load(explorer.split("---")[1])
    assert "Bash" not in data["tools"]
    assert "hooks" not in data

    capsys.readouterr()
    monkeypatch.setenv("CLAUDE_AGENTS_DIR", str(tmp_path / "a"))
    monkeypatch.setenv("CLAUDE_HOOKS_DIR", str(tmp_path / "h"))
    ra.deploy(REPO, selected=["claude"], overrides={}, dry_run=True, backup_dir=tmp_path / "b")
    out = capsys.readouterr().out
    assert ra.GUARD_NAME not in out
    assert not (tmp_path / "h").exists()


def test_render_all_removes_a_stale_generated_shell_guard(tmp_path):
    claude_dir = tmp_path / "claude"
    claude_dir.mkdir()
    guard = claude_dir / ra.GUARD_NAME
    guard.write_text(f"# {ra.GENERATED_MARKER}\n", encoding="utf-8")

    ra.render_all(REPO, tmp_path, selected=["claude"], overrides={})

    assert not guard.exists()




def test_readme_roster_table_matches_agent_sources():
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    rows = {}
    for line in readme.splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) == 5 and cells[0] not in {"agent", "---"} and cells[1] in ra.TIERS:
            rows[cells[0]] = cells
    specs = {spec.name: spec for spec in ra.load_agents(REPO)}
    assert set(rows) == set(specs)
    for name, spec in specs.items():
        assert rows[name][1] == spec.tier, name
        assert rows[name][2] == spec.effort, name
        assert rows[name][3] == ", ".join(spec.tools), name


DOCUMENTED_KEYS = {
    "claude": {"name", "description", "tools", "model", "effort", "maxTurns"},
    "codex": {
        "name",
        "description",
        "model",
        "model_reasoning_effort",
        "sandbox_mode",
        "developer_instructions",
    },
    "opencode": {"description", "mode", "model", "variant", "steps", "permission"},
    "commandcode": {"name", "description", "tools", "model", "reasoningEffort", "maxTurns"},
    "antigravity": {
        "name",
        "description",
        "tools",
        "subagent",
        "mainAgent",
        "model",
        "commandExecutionPolicy",
    },
    "omp": {"name", "description", "tools", "model", "thinkingLevel"},
}

OPENCODE_PERMISSION_KEYS = {
    "*",
    "read",
    "edit",
    "glob",
    "grep",
    "list",
    "bash",
    "task",
    "external_directory",
    "todowrite",
    "webfetch",
    "websearch",
    "lsp",
    "skill",
    "question",
    "doom_loop",
}


def test_rendered_agent_keys_match_documented_schemas(tmp_path):
    written = ra.render_all(REPO, tmp_path, selected=None, overrides={})
    for harness, paths in written.items():
        for path in paths:
            text = path.read_text(encoding="utf-8")
            if harness == "codex":
                keys = set(tomllib.loads(text))
            else:
                keys = set(yaml.safe_load(text.split("---")[1]))
            assert keys <= DOCUMENTED_KEYS[harness], (harness, path.name, keys - DOCUMENTED_KEYS[harness])


def test_opencode_permission_keys_are_documented(tmp_path):
    written = ra.render_all(REPO, tmp_path, selected=["opencode"], overrides={})
    for path in written["opencode"]:
        data = yaml.safe_load(path.read_text(encoding="utf-8").split("---")[1])
        assert set(data["permission"]) <= OPENCODE_PERMISSION_KEYS


def test_verify_reports_missing_then_present_roles(tmp_path, capsys):
    env = {"CLAUDE_AGENTS_DIR": str(tmp_path)}

    assert ra.verify(REPO, ["claude"], env=env) == 1
    assert "roles missing" in capsys.readouterr().out

    for spec in ra.load_agents(REPO):
        (tmp_path / f"{spec.name}.md").write_text("x", encoding="utf-8")

    assert ra.verify(REPO, ["claude"], env=env) == 0
    assert "all 4 roles present" in capsys.readouterr().out


def test_verify_flags_an_undeployed_harness(tmp_path):
    env = {"CODEX_AGENTS_DIR": str(tmp_path / "missing")}
    assert ra.verify(REPO, ["codex"], env=env) == 1


@pytest.mark.usefixtures("checkout_overlays")
def test_validate_overrides_rejects_null_effort_map_value(tmp_path):
    (tmp_path / "prompts").mkdir()
    (tmp_path / "prompts" / "models.local.json").write_text(
        __import__("json").dumps({"claude": {"effort_map": {"high": None}}}), encoding="utf-8"
    )
    with pytest.raises(SystemExit, match="effort_map"):
        ra.load_overrides(tmp_path)


def test_cli_agent_deploy_requires_target():
    result = subprocess.run(
        ["scripts/render-agents", "--deploy"], cwd=REPO, capture_output=True, text=True, check=False
    )
    assert result.returncode != 0
    assert "--deploy requires --target" in result.stdout + result.stderr


def omp_fields(text):
    return yaml.safe_load(text.split("---")[1])


def test_render_omp_uses_role_alias_and_thinking_level():
    resolved = ra.resolve(spec(tier="cheap", effort="low", tools=("read", "search", "web")), "omp", {}, DEFAULTS)
    text = ra.render_omp(spec(tools=("read", "search", "web")), resolved, INVARIANTS)
    assert 'model: "@smol"' in text
    fields = omp_fields(text)
    assert fields == {
        "name": "sample",
        "description": "Sample.",
        "tools": ["read", "grep", "glob", "web_search"],
        "model": "@smol",
        "thinkingLevel": "low",
    }
    assert ra.GENERATED_MARKER in text


@pytest.mark.parametrize("harness", ["claude", "opencode", "commandcode", "antigravity", "omp"])
def test_render_rejects_empty_tool_expansion(harness):
    role = spec(tools=("shell-ro",))
    resolved = ra.resolve(role, harness, {}, DEFAULTS)
    with pytest.raises(SystemExit, match=rf"^error: .*{harness}/sample: tool expansion is empty"):
        ra.RENDERERS[harness](role, resolved, INVARIANTS)


def test_render_omp_apex_falls_back_to_slow_role_with_max_effort():
    resolved = ra.resolve(spec(tier="apex", effort="max"), "omp", {}, DEFAULTS)
    assert resolved.model == "@slow"
    assert resolved.effort == "max"


def test_null_flagship_fallback_explains_session_inheritance():
    defaults = {"codex": {"tiers": {"flagship": {"model": None, "effort": "high"}}}}
    resolved = ra.resolve(spec(tier="apex"), "codex", {}, defaults)
    assert resolved.model is None and resolved.effort == "high"
    assert resolved.notices == [
        "codex/sample: no apex model configured; using flagship settings and inheriting the session model",
    ]


def test_omp_reviewer_shadow_is_noticed():
    resolved = ra.resolve(spec(name="reviewer"), "omp", {}, DEFAULTS)
    assert any("shadows the built-in" in notice for notice in resolved.notices)


def test_omp_agent_dir_ignores_pi_coding_agent_dir(tmp_path):
    native = {"PI_CODING_AGENT_DIR": str(tmp_path / "custom")}
    assert ra.agent_target_dir("omp", home=tmp_path, env=native) == tmp_path / ".omp" / "agent" / "agents"
    explicit = dict(native, OMP_AGENTS_DIR=str(tmp_path / "explicit"))
    assert ra.agent_target_dir("omp", home=tmp_path, env=explicit) == tmp_path / "explicit"


def test_model_re_accepts_only_leading_role_alias():
    assert ra.MODEL_RE.match("@smol")
    assert not ra.MODEL_RE.match("smol@x")


def test_omp_agent_dir_follows_profile(tmp_path):
    env = {"OMP_PROFILE": "work", "PI_CODING_AGENT_DIR": str(tmp_path / "custom")}
    assert ra.agent_target_dir("omp", home=tmp_path, env=env) == tmp_path / ".omp" / "profiles" / "work" / "agent" / "agents"
    explicit = dict(env, OMP_AGENTS_DIR=str(tmp_path / "explicit"))
    assert ra.agent_target_dir("omp", home=tmp_path, env=explicit) == tmp_path / "explicit"


def test_omp_agent_dir_follows_pi_config_dir(tmp_path):
    env = {"PI_CONFIG_DIR": ".omp-alt", "PI_CODING_AGENT_DIR": str(tmp_path / "custom")}
    assert ra.agent_target_dir("omp", home=tmp_path, env=env) == tmp_path / ".omp-alt" / "agent" / "agents"


@pytest.mark.parametrize(
    ("harness", "native"), [("claude", "CLAUDE_CONFIG_DIR"), ("codex", "CODEX_HOME"), ("opencode", "OPENCODE_CONFIG_DIR")]
)
def test_agent_dir_follows_native_config_home(tmp_path, harness, native):
    env = {native: str(tmp_path / "home")}
    assert ra.agent_target_dir(harness, home=tmp_path, env=env) == tmp_path / "home" / "agents"
    _, dedicated = ra.TARGET_DIRS[harness]
    env[dedicated] = str(tmp_path / "explicit")
    assert ra.agent_target_dir(harness, home=tmp_path, env=env) == tmp_path / "explicit"


def test_dry_run_flags_unmanaged_files(tmp_path, capsys):
    managed = tmp_path / "managed.md"
    managed.write_text(f"<!-- {ra.GENERATED_MARKER} from agents/sample.md -->\n", encoding="utf-8")
    unmanaged = tmp_path / "mine.md"
    unmanaged.write_text("hand written", encoding="utf-8")
    ra.print_dry_run("claude", managed, "new")
    ra.print_dry_run("claude", unmanaged, "new")
    out = capsys.readouterr().out
    assert f"would replace claude: {managed}" in out
    assert f"would replace unmanaged claude: {unmanaged}" in out


@pytest.mark.parametrize("harness", ra.AGENT_HARNESSES)
def test_generated_ownership_matches_rendered_header_only(tmp_path, harness):
    files, _ = ra.render_harness(ra.load_agents(REPO), harness, {}, INVARIANTS, DEFAULTS)
    text = next(iter(files.values()))
    assert ra.generated_text(text)
    assert not ra.generated_text("User notes\n" + text)
    target = tmp_path / ("quoted" + ra.EXTENSIONS[harness])
    target.write_text("User notes\n" + text)
    assert ra.stale_outputs(tmp_path, ra.EXTENSIONS[harness], {}) == []


@pytest.mark.parametrize("harness", ["claude", "codex"])
def test_role_adoption_requires_own_header_and_preserves_original(tmp_path, monkeypatch, harness):
    import render_prompts

    target = tmp_path / "roles"
    target.mkdir()
    original = "User notes\n<!-- Generated by sync-ai-prompts rev old. -->\n"
    role = target / ("explorer" + ra.EXTENSIONS[harness])
    role.write_text(original)
    monkeypatch.setenv(ra.TARGET_DIRS[harness][1], str(target))
    monkeypatch.setattr(render_prompts, "manifest_path", lambda repo: tmp_path / "manifest.json")
    with pytest.raises(SystemExit, match="--adopt"):
        ra.deploy(REPO, [harness], {}, False, tmp_path / "backups")
    assert list(target.iterdir()) == [role]
    ra.deploy(REPO, [harness], {}, False, tmp_path / "backups", adopt=True)
    assert ra.is_generated(role)
    assert [path.read_text() for path in (tmp_path / "backups").iterdir()] == [original]


def test_role_write_failure_leaves_first_role_recorded(tmp_path, monkeypatch):
    import render_prompts

    target = tmp_path / "roles"
    monkeypatch.setenv("CLAUDE_AGENTS_DIR", str(target))
    monkeypatch.setattr(render_prompts, "manifest_path", lambda repo: tmp_path / "manifest.json")
    write = ra.atomic_write
    completed = []

    def fail_second(path, text):
        if completed:
            raise OSError("second role failed")
        write(path, text)
        completed.append(path)

    monkeypatch.setattr(ra, "atomic_write", fail_second)
    with pytest.raises(OSError, match="second role failed"):
        ra.deploy(REPO, ["claude"], {}, False, tmp_path / "backups")
    first = completed[0]
    assert ra.is_generated(first)
    manifest = render_prompts.load_manifest(REPO)
    assert manifest[f"roles:claude:{first.name}"] == {
        "path": str(first), "hash": render_prompts.content_hash(first.read_text()),
    }


EXAMPLE = json.loads((REPO / "prompts" / "models.local.example.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("overrides", [{}, {"opencode": EXAMPLE["opencode"]}], ids=["defaults", "example"])
@pytest.mark.parametrize("role", ra.load_agents(REPO), ids=lambda role: role.name)
def test_opencode_roles_render_declared_variants(role, overrides):
    # OpenCode rejects a variant the model does not declare, so every shipped role must map to one.
    resolved = ra.resolve(role, "opencode", overrides, DEFAULTS)
    head = ra.render_opencode(role, resolved, INVARIANTS).split("---")[1]
    assert resolved.effort in DEFAULTS["opencode"]["variants"][resolved.model]
    assert f"variant: {resolved.effort}" in head


def test_opencode_apex_on_defaults_uses_kimi_at_max():
    resolved = ra.resolve(spec(tier="apex", effort="medium"), "opencode", {}, DEFAULTS)
    assert (resolved.model, resolved.effort) == ("opencode-go/kimi-k3", "max")


def test_opencode_inherited_model_renders_no_variant():
    overrides = {"opencode": {"tiers": {"cheap": None}}}
    resolved = ra.resolve(spec(tier="cheap", effort="low"), "opencode", overrides, DEFAULTS)
    head = ra.render_opencode(spec(), resolved, INVARIANTS).split("---")[1]
    assert "model:" not in head
    assert "variant:" not in head


@pytest.mark.parametrize(
    "overrides",
    [
        {"opencode": {"agents": {"sample": {"effort": "high"}}}},
        {"opencode": {"tiers": {"flagship": "opencode-go/kimi-k3"}}},
    ],
    ids=["agent-override", "plain-string-flagship"],
)
def test_opencode_undeclared_variant_fails_loud(overrides):
    with pytest.raises(SystemExit, match="'high' is not declared for opencode-go/kimi-k3"):
        ra.resolve(spec(tier="flagship", effort="high"), "opencode", overrides, DEFAULTS)


def test_opencode_unlisted_model_is_not_checked():
    overrides = {"opencode": {"tiers": {"cheap": "opencode-go/other-model"}}}
    resolved = ra.resolve(spec(tier="cheap", effort="medium"), "opencode", overrides, DEFAULTS)
    assert resolved.effort == "high"


@pytest.mark.parametrize("bad", [[], "low", [""], {"x": 1}])
def test_validate_overrides_rejects_bad_variants(bad):
    with pytest.raises(SystemExit, match="variants"):
        ra.validate_overrides({"opencode": {"variants": {"opencode-go/x": bad}}}, Path("models.local.json"))


@pytest.mark.parametrize("role", ra.load_agents(REPO), ids=lambda role: role.name)
def test_opencode_role_permissions_deny_unknown_tools_only_for_read_only_roles(role):
    text = ra.render_opencode(role, ra.resolve(role, "opencode", {}, DEFAULTS), INVARIANTS)
    permissions = yaml.safe_load(text.split("---")[1])["permission"]
    if ra.WRITE_TOOLS & set(role.tools):
        assert "*" not in permissions
        assert set(permissions) == set(ra.OPENCODE_KNOWN)
    else:
        assert text.split("permission:\n", 1)[1].startswith('  "*": deny\n')
        assert next(iter(permissions)) == "*"
        assert permissions["*"] == "deny"
        assert permissions.get("skill", permissions["*"]) == "deny"
        assert "skill: allow" not in text
        for tool in ("mcp_custom_write", "lsp", "external_directory", "skill"):
            assert permissions.get(tool, permissions["*"]) == "deny"
    allowed = {
        "builder": {"read", "list", "grep", "glob", "edit", "bash"},
        "explorer": {"read", "list", "grep", "glob"},
        "researcher": {"read", "list", "grep", "glob", "webfetch", "websearch"},
        "reviewer": {"read", "list", "grep", "glob"},
    }[role.name]
    read_rules = permissions["read"]
    assert isinstance(read_rules, dict)
    assert list(read_rules.items()) == [
        ("*", "allow"),
        ("*.env", "ask"),
        ("*.env.*", "ask"),
        ("*.env.example", "allow"),
    ]
    assert {tool for tool, effect in permissions.items() if effect == "allow"} == allowed - {"read"}
    for tool in ("edit", "bash", "task", "todowrite", "question"):
        if tool not in allowed:
            assert permissions[tool] == "deny"


@pytest.mark.parametrize("harness", ra.AGENT_HARNESSES)
@pytest.mark.parametrize("max_turns", [None, 30])
def test_unsupported_max_turns_is_noticed(harness, max_turns, capsys):
    role = spec(max_turns=max_turns)
    _, notices = ra.render_harness([role, replace(role, name="second")], harness, {}, INVARIANTS, DEFAULTS)
    ra.print_notices(notices)
    output = capsys.readouterr().err
    if max_turns is not None and harness in {"codex", "antigravity", "omp"}:
        assert output.count(f"note: {harness}: max_turns is not supported") == 1
        assert "tool-call budget is advisory" in output
    else:
        assert "max_turns" not in output


def test_antigravity_render_ignores_resolved_effort_but_tracks_model():
    role = spec()
    resolved = ra.resolve(role, "antigravity", {}, DEFAULTS)
    text = ra.render_antigravity(role, resolved, INVARIANTS)
    assert text == ra.render_antigravity(role, replace(resolved, effort="high"), INVARIANTS)
    assert text != ra.render_antigravity(role, replace(resolved, model="pro"), INVARIANTS)
