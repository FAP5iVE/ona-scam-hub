import json
import logging
import re
from abc import ABC, abstractmethod

from app.config import Settings

_CONSOLE_ENVIRONMENTS = frozenset({"dev", "test", "demo"})
_SYNTHETIC_PHONE = re.compile(r"[+]2650{6}[0-9]{3}")
_SIX_DIGITS = re.compile(r"[0-9]{6}")


def synthetic_phone(phone: str) -> bool:
    return _SYNTHETIC_PHONE.fullmatch(phone) is not None


class OtpSender(ABC):
    @abstractmethod
    async def send(self, phone: str, code: str) -> None:
        """Deliver a single registration code through the configured channel."""


class ConsoleOtpSender(OtpSender):
    def __init__(self, environment: str) -> None:
        if environment not in _CONSOLE_ENVIRONMENTS:
            raise ValueError("Synthetic OTP console output is disabled")
        # Keep the one intentional disclosure out of the application logger and its handlers.
        self._logger = logging.Logger("ona.synthetic_otp", level=logging.INFO)
        self._logger.propagate = False
        self._logger.addHandler(logging.StreamHandler())

    async def send(self, phone: str, code: str) -> None:
        if not synthetic_phone(phone) or _SIX_DIGITS.fullmatch(code) is None:
            raise ValueError("Console OTP requires a synthetic subject and a six-digit code")
        self._logger.info(json.dumps({"event": "synthetic_registration_otp", "code": code}))


def configured_otp_sender(settings: Settings) -> OtpSender | None:
    if settings.ENV not in _CONSOLE_ENVIRONMENTS or settings.OTP_SENDER != "console":
        return None
    return ConsoleOtpSender(settings.ENV)
