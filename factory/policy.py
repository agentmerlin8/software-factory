"""Workspace policy — per-workspace levers (OC-9 configurable merge/review).

The factory OWNS its gates. Platform settings (Copilot auto-approval) are
NOT the policy — the factory decides whether to request a bot review at
all, per workspace. OC-17's blanket "Copilot approval required" is hereby
scoped to the workspace that ratified it (todo-demo), not universal.

Levers (workspace.json at the state-repo root or runs/<run>/):
  copilot_review: "required" | "optional" | "off"
      required — request Copilot, wait for APPROVED before human merge
      optional — request Copilot, treat findings as input, don't block on
                 the APPROVED state (factory's own review lane is the gate)
      off      — never request Copilot; factory review lane alone gates
  human_merge: true (v1 mode 1; modes 2/3 are OC-9 north-star, cut)
  banned_providers: ["copilot", ...]
      Hard budget ban, enforced structurally (not by discipline): any route
      whose provider resolves to a banned name is REFUSED, including CLI
      --provider overrides and "custom:<name>" spellings. While a ban is
      active every route MUST name its provider — a model-only route is
      refused because it would fall through to the process default provider.
      Banning "copilot" also requires copilot_review="off" (a review request
      would spend the very budget the ban protects).
  allowed_providers: ["custom:alibaba-token-plan", ...]
      The strict form of the same lever: when set, ONLY these providers may
      be routed to (banned and allowed may both apply; a route must satisfy
      both). Use it when the constraint is "spend on X only", not merely
      "never spend on Y".

Default: copilot_review="optional" — the factory's deterministic gates +
fresh-context cross-family review are the real gate (proven in SKEL-1);
the bot is a second opinion, not a dependency on a platform UI setting.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

VALID_COPILOT = ("required", "optional", "off")
VALID_ROLES = ("intake", "decomposer", "planner", "plan_reviewer", "coder", "reviewer")


class PolicyError(ValueError):
    """A workspace policy cannot be resolved safely."""


def _valid_token(value: object) -> bool:
    return (isinstance(value, str) and bool(value)
            and value == value.strip()
            and not any(c.isspace() or ord(c) < 32 for c in value)
            and not value.startswith("-"))


def _provider_names(provider: str) -> tuple[str, ...]:
    """Every name a provider token can resolve to: `custom:<entry>` -> `<entry>` too."""
    if provider.startswith("custom:"):
        return (provider, provider.split(":", 1)[1])
    return (provider,)


@dataclass(frozen=True)
class Route:
    provider: str | None
    model: str

    def __post_init__(self) -> None:
        if not _valid_token(self.model):
            raise PolicyError(f"invalid model token: {self.model!r}")
        if self.provider is not None and not _valid_token(self.provider):
            raise PolicyError(f"invalid provider token: {self.provider!r}")


@dataclass
class WorkspacePolicy:
    copilot_review: str = "optional"
    human_merge: bool = True
    routing: dict[str, Route] | None = None
    banned_providers: tuple[str, ...] = ()
    allowed_providers: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.copilot_review not in VALID_COPILOT:
            raise PolicyError(
                f"copilot_review must be one of {VALID_COPILOT}, "
                f"got {self.copilot_review!r}")
        if not isinstance(self.human_merge, bool):
            raise PolicyError("human_merge must be a boolean")
        if not isinstance(self.banned_providers, (tuple, list)):
            raise PolicyError("banned_providers must be a list of provider names")
        banned: list[str] = []
        for name in self.banned_providers:
            if not _valid_token(name):
                raise PolicyError(f"invalid banned provider: {name!r}")
            banned.append(name)
        object.__setattr__(self, "banned_providers", tuple(banned))
        if not isinstance(self.allowed_providers, (tuple, list)):
            raise PolicyError("allowed_providers must be a list of provider names")
        allowed: list[str] = []
        for name in self.allowed_providers:
            if not _valid_token(name):
                raise PolicyError(f"invalid allowed provider: {name!r}")
            allowed.append(name)
        object.__setattr__(self, "allowed_providers", tuple(allowed))
        if "copilot" in banned and self.copilot_review != "off":
            raise PolicyError(
                f"copilot is banned but copilot_review={self.copilot_review!r} — "
                "set copilot_review='off'; a review request would spend the banned budget")
        if self.routing is not None:
            if not isinstance(self.routing, dict):
                raise PolicyError("routing must be an object")
            normalized = {}
            for role, raw in self.routing.items():
                if role not in VALID_ROLES:
                    raise PolicyError(f"invalid routing role: {role!r}")
                if isinstance(raw, Route):
                    route = raw
                elif isinstance(raw, dict):
                    unknown = set(raw) - {"provider", "model"}
                    if unknown:
                        raise PolicyError(f"unknown routing keys for role {role!r}: {sorted(unknown)!r}")
                    if "model" not in raw:
                        raise PolicyError(f"routing entry for role {role!r} requires model")
                    route = Route(provider=raw.get("provider"), model=raw["model"])
                else:
                    raise PolicyError(f"invalid routing entry for role {role!r}")
                self.check_provider(route.provider, role)
                normalized[role] = route
            object.__setattr__(self, "routing", normalized)

    def check_provider(self, provider: str | None, role: str = "?") -> None:
        """Fail closed on a banned provider, on a provider outside an allowlist,
        and on provider-less routes while either lever is set (a model-only
        route falls through to the process default provider — the leak this
        ban exists to stop)."""
        if not self.banned_providers and not self.allowed_providers:
            return
        if provider is None:
            raise PolicyError(
                f"route for role {role!r} omits provider while provider policy is set "
                f"(banned={list(self.banned_providers)!r}, "
                f"allowed={list(self.allowed_providers)!r}): a model-only route can "
                "fall through to the process default provider — name it explicitly")
        names = _provider_names(provider)
        for name in names:
            if name in self.banned_providers:
                raise PolicyError(
                    f"provider {name!r} is banned in this workspace (role {role!r})")
        if self.allowed_providers and not (set(names) & set(self.allowed_providers)):
            raise PolicyError(
                f"provider {provider!r} is not in this workspace's allowed_providers "
                f"{list(self.allowed_providers)!r} (role {role!r})")

    def resolve_route(self, role: str, cli_model: str | None = None,
                      cli_provider: str | None = None) -> Route:
        """Resolve (provider, model) for role; explicit cli_model overrides the pair."""
        if not isinstance(role, str) or role not in VALID_ROLES:
            raise PolicyError(f"invalid role: {role!r}")
        if cli_provider is not None and not _valid_token(cli_provider):
            raise PolicyError(f"invalid provider token: {cli_provider!r}")
        if cli_model is not None:
            route = Route(provider=cli_provider, model=cli_model)
            self.check_provider(route.provider, role)
            return route
        if self.routing is None or role not in self.routing:
            raise PolicyError(
                f"no route configured for role {role!r} and no --model override supplied")
        entry = self.routing[role]
        route = Route(provider=cli_provider if cli_provider is not None else entry.provider,
                      model=entry.model)
        self.check_provider(route.provider, role)
        return route

    @property
    def request_copilot(self) -> bool:
        return self.copilot_review in ("required", "optional")

    @property
    def block_on_copilot_approval(self) -> bool:
        return self.copilot_review == "required"


def load_policy(path: Path | None = None, *, must_exist: bool = False) -> WorkspacePolicy:
    if path is None:
        path = Path("workspace.json")
    if not path.exists() and not path.is_symlink():
        if must_exist:
            raise PolicyError(f"workspace file does not exist: {path}")
        return WorkspacePolicy()
    if path.is_symlink() or not path.is_file():
        raise PolicyError(f"workspace path must be a regular file: {path}")

    def reject_duplicates(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise PolicyError(f"duplicate JSON key: {key}")
            result[key] = value
        return result

    def reject_constant(value):
        raise PolicyError(f"invalid JSON constant: {value}")

    def reject_float(raw: str) -> float:
        val = float(raw)
        if not math.isfinite(val):
            raise PolicyError(f"non-finite JSON float: {raw}")
        return val

    try:
        text = path.read_text(encoding="utf-8")
        data = json.loads(text, object_pairs_hook=reject_duplicates,
                          parse_constant=reject_constant, parse_float=reject_float)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise PolicyError(f"cannot load workspace policy: {exc}") from exc
    if not isinstance(data, dict):
        raise PolicyError("workspace policy must be a JSON object")
    if "routing" in data:
        if data["routing"] is None:
            raise PolicyError("routing must be an object")
    return WorkspacePolicy(
        copilot_review=data.get("copilot_review", "optional"),
        human_merge=data.get("human_merge", True),
        routing=data.get("routing"),
        banned_providers=data.get("banned_providers", ()),
        allowed_providers=data.get("allowed_providers", ()),
    )
