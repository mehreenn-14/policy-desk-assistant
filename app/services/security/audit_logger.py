"""Layer 4 — Privacy-Preserving Security and Operational Audit Logger (SEC-05).

Allowed fields:
- timestamp (UTC ISO-8601)
- event_category
- security_outcome
- escalate_to_human
- error_category (optional technical error class name)

Strictly prohibited:
- API keys, tokens, or secrets
- Full student conversations or raw prompts
- Confidential staff contact details
- Other students' personal data
"""

from __future__ import annotations

from collections import deque
import logging
from typing import Literal

from app.services.security.models import AuditEvent

AUDIT_LOGGER_NAME = "policy_desk.security.audit"


class SecurityAuditLogger:
    """Emits structured, privacy-preserving security and operational audit events."""

    def __init__(
        self,
        *,
        logger_name: str = AUDIT_LOGGER_NAME,
        max_recent_events: int = 200,
    ) -> None:
        self._logger = logging.getLogger(logger_name)
        self._recent_events: deque[AuditEvent] = deque(maxlen=max_recent_events)

    @property
    def recent_events(self) -> list[AuditEvent]:
        """Return a snapshot of recent in-memory audit events (session/process only)."""
        return list(self._recent_events)

    def clear_recent_events(self) -> None:
        """Clear in-memory audit buffer (primarily for isolated tests)."""
        self._recent_events.clear()

    def record(
        self,
        *,
        event_category: str,
        security_outcome: str,
        escalate_to_human: bool = False,
        error_category: str | None = None,
        severity: Literal["INFO", "WARNING", "ERROR"] = "INFO",
    ) -> AuditEvent:
        """Create and log a privacy-preserving ``AuditEvent``.

        Only controlled metadata fields are accepted; raw user text, secrets,
        and confidential data are structurally excluded.
        """
        safe_category = self._sanitize_token(event_category, fallback="unknown")
        safe_outcome = self._sanitize_token(security_outcome, fallback="unknown")
        safe_error = (
            self._sanitize_token(error_category, fallback="UnknownError")
            if error_category
            else None
        )

        event = AuditEvent(
            event_category=safe_category,
            security_outcome=safe_outcome,
            escalate_to_human=bool(escalate_to_human),
            error_category=safe_error,
            severity=severity,
        )
        self._recent_events.append(event)

        message = (
            f"security_audit timestamp={event.timestamp} "
            f"event_category={event.event_category} "
            f"security_outcome={event.security_outcome} "
            f"escalate_to_human={event.escalate_to_human} "
            f"error_category={event.error_category or 'none'}"
        )
        if severity == "ERROR":
            self._logger.error(message)
        elif severity == "WARNING":
            self._logger.warning(message)
        else:
            self._logger.info(message)

        return event

    @staticmethod
    def _sanitize_token(value: str, *, fallback: str) -> str:
        """Ensure logged metadata tokens are short, single-token identifiers."""
        cleaned = "".join(
            ch if (ch.isalnum() or ch in ("_", "-", ".")) else "_"
            for ch in value.strip()
        )
        cleaned = cleaned.strip("_")[:64]
        return cleaned or fallback
