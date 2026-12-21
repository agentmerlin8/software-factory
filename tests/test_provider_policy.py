"""Provider policy levers — banned/allowed providers are enforced, not promised.

Context (2026-12-21): the owner ran over budget on the Copilot plan and ordered
that NO Copilot tokens be spent for the rest of the month, with factory work
routed strictly to the Alibaba token-plan pool. A routing edit alone would be
discipline, not enforcement: a CLI `--provider copilot` override, or a
model-only route that inherits the process default provider, would leak spend.
These tests pin the fail-closed behavior.
"""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.policy import PolicyError, Route, WorkspacePolicy, load_policy

REPO_ROOT = Path(__file__).resolve().parents[1]
ALIBABA = "custom:alibaba-token-plan"


def _write(tmp_path: Path, payload: dict) -> Path:
    f = tmp_path / "workspace.json"
    f.write_text(json.dumps(payload), encoding="utf-8")
    return f


def _routing() -> dict:
    return {"coder": {"provider": ALIBABA, "model": "deepseek-v4.1-flash"}}


def test_banned_provider_is_refused_from_config(tmp_path):
    f = _write(tmp_path, {
        "copilot_review": "off",
        "banned_providers": ["copilot"],
        "routing": {"coder": {"provider": "copilot", "model": "mai-code-2-flash"}},
    })
    with pytest.raises(PolicyError, match="banned"):
        load_policy(f)


def test_banned_provider_is_refused_from_cli_override(tmp_path):
    f = _write(tmp_path, {
        "copilot_review": "off",
        "banned_providers": ["copilot"],
        "routing": _routing(),
    })
    policy = load_policy(f)
    with pytest.raises(PolicyError, match="banned"):
        policy.resolve_route("coder", cli_model="gemini-4-carbon", cli_provider="copilot")


def test_banned_name_matches_custom_spelling(tmp_path):
    # `custom:copilot` must not be a loophole around banning `copilot`.
    f = _write(tmp_path, {
        "copilot_review": "off",
        "banned_providers": ["copilot"],
        "routing": _routing(),
    })
    policy = load_policy(f)
    with pytest.raises(PolicyError, match="banned"):
        policy.resolve_route("coder", cli_model="x", cli_provider="custom:copilot")


def test_model_only_route_refused_while_ban_active(tmp_path):
    # No provider named -> hermes would fall back to config default (copilot).
    f = _write(tmp_path, {
        "copilot_review": "off",
        "banned_providers": ["copilot"],
        "routing": _routing(),
    })
    policy = load_policy(f)
    with pytest.raises(PolicyError, match="omits provider"):
        policy.resolve_route("coder", cli_model="gemini-4-carbon")


def test_allowlist_refuses_any_other_provider(tmp_path):
    f = _write(tmp_path, {
        "copilot_review": "off",
        "allowed_providers": [ALIBABA],
        "routing": _routing(),
    })
    policy = load_policy(f)
    assert policy.resolve_route("coder") == Route(provider=ALIBABA, model="deepseek-v4.1-flash")
    with pytest.raises(PolicyError, match="allowed_providers"):
        policy.resolve_route("coder", cli_model="qwen3.8-flash", cli_provider="openrouter")
    # A generic bare `custom` could resolve to a different custom entry: refused.
    with pytest.raises(PolicyError, match="allowed_providers"):
        policy.resolve_route("coder", cli_model="qwen3.8-flash", cli_provider="custom")
    # The allowlisted provider accepts a per-role model override.
    assert policy.resolve_route("coder", cli_model="qwen3.8-flash",
                                cli_provider=ALIBABA).model == "qwen3.8-flash"


def test_allowlist_entry_in_routing_is_refused_when_not_permitted(tmp_path):
    f = _write(tmp_path, {
        "copilot_review": "off",
        "allowed_providers": [ALIBABA],
        "routing": {"reviewer": {"provider": "openrouter", "model": "some/model"}},
    })
    with pytest.raises(PolicyError, match="allowed_providers"):
        load_policy(f)


def test_providerless_routing_entry_refused_while_allowlist_active(tmp_path):
    f = _write(tmp_path, {
        "copilot_review": "off",
        "allowed_providers": [ALIBABA],
        "routing": {"coder": {"model": "deepseek-v4.1-flash"}},
    })
    with pytest.raises(PolicyError, match="omits provider"):
        load_policy(f)


def test_copilot_ban_requires_copilot_review_off(tmp_path):
    for mode in ("required", "optional"):
        with pytest.raises(PolicyError, match="copilot_review"):
            WorkspacePolicy(copilot_review=mode, banned_providers=("copilot",))
    WorkspacePolicy(copilot_review="off", banned_providers=("copilot",))


def test_no_provider_policy_keeps_permissive_legacy_semantics(tmp_path):
    # Existing workspaces without the levers are unaffected.
    policy = WorkspacePolicy(routing={"coder": Route(provider="x", model="m")})
    assert policy.resolve_route("coder", cli_model="local-qwen").provider is None


def test_real_workspace_routes_strictly_to_alibaba():
    """The live workspace.json is the owner's cost directive: pin it."""
    policy = load_policy(REPO_ROOT / "workspace.json", must_exist=True)
    assert policy.copilot_review == "off"
    assert "copilot" in policy.banned_providers
    assert policy.allowed_providers == (ALIBABA,)
    for role in ("intake", "decomposer", "planner", "plan_reviewer", "coder", "reviewer"):
        route = policy.resolve_route(role)
        assert route.provider == ALIBABA, role
        assert route.model, role
    # Copilot is unreachable from the live policy by every route surface.
    for banned in ("copilot", "custom:copilot"):
        with pytest.raises(PolicyError):
            policy.resolve_route("coder", cli_model="gemini-4-carbon", cli_provider=banned)