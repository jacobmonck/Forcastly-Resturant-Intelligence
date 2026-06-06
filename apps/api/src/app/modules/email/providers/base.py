from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class EmailSendResult:
    provider_message_id: str | None
    success: bool
    error_message: str | None = None


class EmailProvider(ABC):
    @abstractmethod
    def send(
        self,
        to: str,
        from_address: str,
        subject: str,
        html_body: str,
        text_body: str | None = None,
    ) -> EmailSendResult: ...
