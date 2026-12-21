"""Load-test safety enforcement: loopback/allowlist, hard caps, redirect checks (D-35)."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from urllib.parse import urlsplit

from caliper.config import SafetyConfig
from caliper.safety.policy import (
    ActionKind,
    SafetyAction,
    SafetyBlockedError,
    SafetyDecision,
    SafetyPolicy,
)

LOOPBACK_HOSTS: frozenset[str] = frozenset({"127.0.0.1", "::1", "localhost"})


def _normalize_host(raw: str) -> str:
    host = raw.strip().lower()
    if host.startswith("[") and host.endswith("]"):
        host = host[1:-1]
    return host.rstrip(".")


def validate_load_test_target(url: str, allowed_hosts: Sequence[str]) -> str:
    """Validate that a load-test URL targets loopback or an explicitly allowlisted host.

    `safety.allow_production_targets` does NOT override this allowlist (D-35).
    """
    parsed = urlsplit(url.strip())
    if parsed.scheme not in {"http", "https"}:
        raise SafetyBlockedError(
            f"Load-test target URL must use http or https scheme, got {parsed.scheme!r}."
        )
    if not parsed.hostname:
        raise SafetyBlockedError(f"Load-test target URL has no hostname: {url!r}.")

    host = _normalize_host(parsed.hostname)
    normalized_allowlist = {_normalize_host(h) for h in allowed_hosts if h.strip()}
    if host not in LOOPBACK_HOSTS and host not in normalized_allowlist:
        raise SafetyBlockedError(
            f"Load-test target host {host!r} is denied: only loopback "
            "(127.0.0.1, ::1, localhost) or hosts listed in "
            "safety.load_test_allowed_hosts are permitted."
        )
    return host


def validate_load_test_caps(
    *,
    duration_seconds: int,
    virtual_users: int | None = None,
    request_rate: int | None = None,
    config: SafetyConfig,
) -> None:
    """Reject load-test definitions that exceed hard config caps (never trim silently)."""
    if duration_seconds <= 0:
        raise SafetyBlockedError("Load-test duration_seconds must be positive.")
    if duration_seconds > config.load_test_max_duration_seconds:
        raise SafetyBlockedError(
            f"Load-test duration ({duration_seconds}s) exceeds "
            f"safety.load_test_max_duration_seconds ({config.load_test_max_duration_seconds}s)."
        )
    if virtual_users is not None:
        if virtual_users <= 0:
            raise SafetyBlockedError("Load-test virtual_users must be positive.")
        if virtual_users > config.load_test_max_virtual_users:
            raise SafetyBlockedError(
                f"Load-test virtual_users ({virtual_users}) exceeds "
                f"safety.load_test_max_virtual_users ({config.load_test_max_virtual_users})."
            )
    if request_rate is not None:
        if request_rate <= 0:
            raise SafetyBlockedError("Load-test request_rate must be positive.")
        if request_rate > config.load_test_max_request_rate:
            raise SafetyBlockedError(
                f"Load-test request_rate ({request_rate}) exceeds "
                f"safety.load_test_max_request_rate ({config.load_test_max_request_rate})."
            )


def check_redirect_target(
    initial_url: str,
    redirect_url: str,
    allowed_hosts: Sequence[str],
) -> None:
    """Reject redirects to hosts outside loopback or `safety.load_test_allowed_hosts`."""
    try:
        validate_load_test_target(redirect_url, allowed_hosts)
    except SafetyBlockedError as exc:
        raise SafetyBlockedError(
            f"Redirect from {initial_url!r} to disallowed host in {redirect_url!r}: {exc}"
        ) from exc


def enforce_load_test_launch(
    policy: SafetyPolicy,
    *,
    target_url: str,
    duration_seconds: int,
    virtual_users: int | None = None,
    request_rate: int | None = None,
    interactive: bool | None = None,
    prompt_fn: Callable[[str], bool] | None = None,
    approval_token: str | None = None,
    actor: str | None = None,
) -> SafetyDecision:
    """Enforce D-35 target allowlist, hard caps, and explicit approval before load testing."""
    host = validate_load_test_target(target_url, policy.config.load_test_allowed_hosts)
    validate_load_test_caps(
        duration_seconds=duration_seconds,
        virtual_users=virtual_users,
        request_rate=request_rate,
        config=policy.config,
    )
    summary_parts = [f"target={target_url}", f"duration={duration_seconds}s"]
    if virtual_users is not None:
        summary_parts.append(f"vus={virtual_users}")
    if request_rate is not None:
        summary_parts.append(f"rate={request_rate}/s")
    action = SafetyAction(
        kind=ActionKind.NETWORK_ACCESS,
        target=f"load_test:{host}",
        detail=", ".join(summary_parts),
        reversible=True,
        approval_token=approval_token,
    )
    return policy.enforce(
        action,
        interactive=interactive,
        prompt_fn=prompt_fn,
        actor=actor,
    )
