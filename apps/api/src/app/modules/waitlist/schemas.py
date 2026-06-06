from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, EmailStr


class WaitlistCreateIn(BaseModel):
    """Public POST body for joining the waitlist.

    ``company_phone`` is a honeypot — bots tend to fill every visible
    field, so a populated value is a high-confidence bot signal. The
    handler treats those submissions as silently-dropped successes so
    the bot can't probe for the field's purpose.
    """

    email: EmailStr
    source: Literal["hero", "final_cta"] | None = None
    company_phone: str | None = None


class WaitlistCreateOut(BaseModel):
    """Response is intentionally identical for new + duplicate emails so the
    endpoint can't be used to confirm whether an address is on the list."""

    status: Literal["joined"]
