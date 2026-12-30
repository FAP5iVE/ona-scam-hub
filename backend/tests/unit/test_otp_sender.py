import json

import pytest

from app.config import Settings
from app.security.otp_sender import ConsoleOtpSender, configured_otp_sender

pytestmark = pytest.mark.usefixtures("synthetic_settings")
_PHONE = "+265000000123"


@pytest.mark.parametrize("environment", ["dev", "test", "demo"])
async def test_console_output_contains_only_the_synthetic_code(
    environment: str, capsys: pytest.CaptureFixture[str]
) -> None:
    settings = Settings(_env_file=None, ENV=environment)
    sender = configured_otp_sender(settings)
    assert isinstance(sender, ConsoleOtpSender)
    await sender.send(_PHONE, "120123")
    assert json.loads(capsys.readouterr().err) == {
        "event": "synthetic_registration_otp",
        "code": "120123",
    }
    with pytest.raises(ValueError):
        await sender.send("not a synthetic phone", "120123")
    with pytest.raises(ValueError):
        await sender.send(_PHONE, "not a code")
    assert not capsys.readouterr().err


def test_production_and_no_sender_do_not_enable_console() -> None:
    settings = Settings(_env_file=None, ENV="prod")
    assert configured_otp_sender(settings) is None
    assert configured_otp_sender(settings.model_copy(update={"ENV": "test"})) is None
    with pytest.raises(ValueError):
        ConsoleOtpSender("prod")
