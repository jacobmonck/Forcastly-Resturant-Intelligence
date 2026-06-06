from __future__ import annotations

import logging

from app.config import get_settings
from app.modules.email.providers.base import EmailProvider, EmailSendResult

logger = logging.getLogger(__name__)


class ResendEmailProvider(EmailProvider):
    def __init__(self) -> None:
        settings = get_settings()
        self._api_key = settings.resend_api_key
        if not self._api_key:
            raise ValueError("RESEND_API_KEY is not configured.")

    def send(
        self,
        to: str,
        from_address: str,
        subject: str,
        html_body: str,
        text_body: str | None = None,
    ) -> EmailSendResult:
        try:
            import resend

            resend.api_key = self._api_key
            params = {
                "from": from_address,
                "to": [to],
                "subject": subject,
                "html": html_body,
            }
            if text_body:
                params["text"] = text_body

            email = resend.Emails.send(params)
            message_id = email.get("id") if isinstance(email, dict) else str(email)
            logger.info("Resend email sent: message_id=%s", message_id)
            return EmailSendResult(provider_message_id=message_id, success=True)
        except Exception as e:
            logger.error("Resend send failed: %s", e)
            return EmailSendResult(
                provider_message_id=None,
                success=False,
                error_message=str(e),
            )
