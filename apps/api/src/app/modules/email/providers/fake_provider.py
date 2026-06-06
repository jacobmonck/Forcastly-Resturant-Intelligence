from __future__ import annotations

import logging
import uuid

from app.modules.email.providers.base import EmailProvider, EmailSendResult

logger = logging.getLogger(__name__)


class FakeEmailProvider(EmailProvider):
    """Test-only email provider. Logs but does not send real emails."""

    def send(
        self,
        to: str,
        from_address: str,
        subject: str,
        html_body: str,
        text_body: str | None = None,
    ) -> EmailSendResult:
        fake_id = f"fake-{uuid.uuid4()}"
        logger.info(
            "FakeEmailProvider: would send email to=%s subject='%s' id=%s", to, subject, fake_id
        )
        return EmailSendResult(provider_message_id=fake_id, success=True)
