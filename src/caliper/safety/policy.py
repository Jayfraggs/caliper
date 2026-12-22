"""Safety policy, risk tiers, and approval enforcement (spec §8b)."""

from __future__ import annotations

import getpass
import sys
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from caliper.config import SafetyConfig
from caliper.storage import JsonStorage
from caliper.utils import generate_id, utc_now_iso


class RiskTier(StrEnum):
    GREEN = "GREEN"
    AMBER = "AMBER"
    RED = "RED"


class ActionKind(StrEnum):
    RUN_COMMAND = "run_command"
    WRITE_FILE = "write_file"
    MODIFY_DEPENDENCY = "modify_dependency"
    NETWORK_ACCESS = "network_access"
    DELETE_DATA = "delete_data"
    PRODUCTION_TARGET = "production_target"
    DESTRUCTIVE_OPERATION = "destructive_operation"


class DecisionOutcome(StrEnum):
    ALLOW = "allow"
    REQUIRE_APPROVAL = "require_approval"
    DENY = "deny"


@dataclass(frozen=True)
class SafetyAction:
    kind: ActionKind
    target: str
    detail: str = ""
    reversible: bool = True
    is_production: bool = False
    approval_token: str | None = None

    @property
    def scope(self) -> str:
        return f"{self.kind.value}:{self.target}"


@dataclass(frozen=True)
class SafetyDecision:
    outcome: DecisionOutcome
    tier: RiskTier
    reason: str


class SafetyBlockedError(Exception):
    """Raised when an action is denied or lacks required approval (exit code 7)."""


class SafetyPolicy:
    """Enforces Caliper GREEN/AMBER/RED rules for actions routed through the toolkit."""

    def __init__(
        self,
        config: SafetyConfig,
        *,
        storage: JsonStorage | None = None,
        history_path: Path | None = None,
    ) -> None:
        self.config = config
        self.storage = storage
        self.history_path = history_path

    def check(self, action: SafetyAction) -> SafetyDecision:
        if action.kind == ActionKind.PRODUCTION_TARGET or action.is_production:
            if not self.config.allow_production_targets:
                return SafetyDecision(
                    outcome=DecisionOutcome.DENY,
                    tier=RiskTier.RED,
                    reason=(
                        "Production targets are blocked (safety.allow_production_targets=false)."
                    ),
                )
            return SafetyDecision(
                outcome=DecisionOutcome.REQUIRE_APPROVAL,
                tier=RiskTier.RED,
                reason="Production target requires explicit RED approval.",
            )

        if action.kind in (ActionKind.DESTRUCTIVE_OPERATION, ActionKind.DELETE_DATA):
            if self.config.require_approval_for_destructive_operations:
                return SafetyDecision(
                    outcome=DecisionOutcome.REQUIRE_APPROVAL,
                    tier=RiskTier.RED,
                    reason=f"{action.kind.value} requires explicit RED approval.",
                )
            return SafetyDecision(
                outcome=DecisionOutcome.ALLOW,
                tier=RiskTier.AMBER,
                reason="Destructive operation permitted by configuration.",
            )

        if action.kind == ActionKind.MODIFY_DEPENDENCY:
            if self.config.require_approval_for_dependencies:
                return SafetyDecision(
                    outcome=DecisionOutcome.REQUIRE_APPROVAL,
                    tier=RiskTier.AMBER,
                    reason="Dependency changes require AMBER approval.",
                )
            return SafetyDecision(
                outcome=DecisionOutcome.ALLOW,
                tier=RiskTier.AMBER,
                reason="Dependency change permitted by configuration.",
            )

        if action.kind == ActionKind.NETWORK_ACCESS:
            return SafetyDecision(
                outcome=DecisionOutcome.REQUIRE_APPROVAL,
                tier=RiskTier.AMBER,
                reason="Network access requires AMBER approval.",
            )

        if not action.reversible:
            return SafetyDecision(
                outcome=DecisionOutcome.REQUIRE_APPROVAL,
                tier=RiskTier.AMBER,
                reason="Irreversible action requires AMBER approval.",
            )

        return SafetyDecision(
            outcome=DecisionOutcome.ALLOW,
            tier=RiskTier.GREEN,
            reason="Reversible local action within GREEN scope.",
        )

    def _record_approval(self, action: SafetyAction, decision: SafetyDecision, actor: str) -> None:
        if self.storage is None or self.history_path is None:
            return
        from caliper.storage import append_chained_event

        append_chained_event(
            self.history_path,
            {
                "schema_version": "1.0",
                "id": generate_id("appr"),
                "event": "approval",
                "created_at": utc_now_iso(),
                "actor": actor,
                "tier": decision.tier.value,
                "scope": action.scope,
                "reason": decision.reason,
            },
        )

    def enforce(
        self,
        action: SafetyAction,
        *,
        interactive: bool | None = None,
        prompt_fn: Callable[[str], bool] | None = None,
        actor: str | None = None,
    ) -> SafetyDecision:
        decision = self.check(action)
        if decision.outcome == DecisionOutcome.ALLOW:
            return decision
        if decision.outcome == DecisionOutcome.DENY:
            raise SafetyBlockedError(decision.reason)

        who = actor or getpass.getuser()
        if action.approval_token is not None and action.approval_token == action.scope:
            self._record_approval(action, decision, who)
            return SafetyDecision(
                outcome=DecisionOutcome.ALLOW,
                tier=decision.tier,
                reason=f"Approved via explicit scope token ({action.scope}).",
            )

        is_tty = sys.stdin.isatty() if interactive is None else interactive
        if is_tty:
            msg = f"[{decision.tier.value}] Approve {action.scope}? ({decision.reason}) [y/N]: "
            if prompt_fn is not None:
                approved = prompt_fn(msg)
            else:  # pragma: no cover - interactive TTY input
                approved = input(msg).strip().lower() in {"y", "yes"}
            if approved:
                self._record_approval(action, decision, who)
                return SafetyDecision(
                    outcome=DecisionOutcome.ALLOW,
                    tier=decision.tier,
                    reason=f"Approved interactively by {who}.",
                )
            raise SafetyBlockedError(f"Approval declined for {action.scope}.")

        raise SafetyBlockedError(f"Non-interactive run denied {action.scope}: {decision.reason}")

    def authorize_command(
        self,
        argv: tuple[str, ...] | list[str],
        cwd: Path,
        *,
        approval_token: str | None = None,
    ) -> None:
        """ApprovalPolicy hook for CommandRunner."""
        cmd_str = " ".join(argv[:3])
        self.enforce(
            SafetyAction(
                kind=ActionKind.RUN_COMMAND,
                target=f"{cwd}:{cmd_str}",
                approval_token=approval_token,
            )
        )
