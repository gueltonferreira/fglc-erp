"""Abstract notification sender for invitations (Phase 2.3).

Production would integrate with an email provider.
Development implementation just logs.
"""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


class NotificationSender:
    """Abstract notification sender interface."""

    async def send_invitation(self, *, email: str, tenant_name: str, token: str) -> None:
        raise NotImplementedError


class DevelopmentNotificationSender(NotificationSender):
    """Development/test implementation — logs instead of sending email."""

    async def send_invitation(self, *, email: str, tenant_name: str, token: str) -> None:
        logger.info(
            "INVITATION [dev]: email=%s tenant=%s token=%s...",
            email,
            tenant_name,
            token[:8],
        )


notification_sender: NotificationSender = DevelopmentNotificationSender()
