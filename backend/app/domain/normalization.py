import re
import unicodedata
from dataclasses import dataclass, field

from app.domain.enums import IdentifierType
from app.exceptions import ValidationDomainError


@dataclass(frozen=True, slots=True)
class NormalizedIdentifier:
    type: IdentifierType
    normalized_value: str = field(repr=False)


def _phone(value: str) -> str | None:
    compact: list[str] = []
    groups: list[int] = []
    for char in value:
        if char.isdecimal():
            compact.append(str(unicodedata.decimal(char)))
        elif char == "+" and not compact and not groups:
            compact.append(char)
        elif char == "(":
            groups.append(len(compact))
        elif char == ")":
            if not groups or groups.pop() == len(compact):
                return None
        elif char not in " -":
            return None
    if groups:
        return None
    match = re.fullmatch(r"(?:\+265|00265|0)([0-9]{9})", "".join(compact))
    if not match:
        return None
    national = match[1]
    if national.startswith("000000") or (national[0] in "789" and not national.startswith("900")):
        return "+265" + national
    return None


_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")


def _host(domain: str) -> str | None:
    if not domain.isascii():
        return None
    host = domain.removesuffix(".").lower()
    labels = host.split(".")
    if len(host) > 253 or len(labels) < 2 or not all(_LABEL.fullmatch(s) for s in labels):
        return None
    if len(labels[-1]) < 2 or not re.search("[a-z]", labels[-1]):
        return None
    return host


_LOCAL = re.compile(r"[a-z0-9.!#$%&'*+/=?^_\x60{|}~-]{1,64}")


def _email(value: str) -> str | None:
    if not value.isascii() or len(value) > 254:
        return None
    local, _, domain = value.lower().partition("@")
    if not _LOCAL.fullmatch(local) or local.startswith(".") or local.endswith(".") or ".." in local:
        return None
    host = _host(domain)
    return f"{local}@{host}" if host else None


def _social(value: str) -> str | None:
    if not value.isascii():
        return None
    match = re.fullmatch(
        r"(facebook|instagram|tiktok|whatsapp|x):@?([a-z0-9._]{1,64})", value.lower()
    )
    if not match or not re.search("[a-z0-9]", match[2]):
        return None
    if match[1] == "whatsapp" and match[2].isdecimal():
        return None
    return f"{match[1]}:{match[2]}"


def _website(value: str) -> str | None:
    if re.search(r"[\s\\]", value):
        return None
    # Parse the authority before lowercasing so a Unicode host cannot fold into ASCII.
    scheme = re.match("https?://", value, re.IGNORECASE | re.ASCII)
    authority = re.split("[/?#]", value[scheme.end() :], maxsplit=1)[0] if scheme else value
    host, separator, port = authority.partition(":")
    if separator and (not re.fullmatch("[0-9]+", port) or not 1 <= int(port) <= 65535):
        return None
    return _host(host)


_PARSERS = {
    IdentifierType.PHONE: _phone,
    IdentifierType.EMAIL: _email,
    IdentifierType.SOCIAL: _social,
    IdentifierType.WEBSITE: _website,
}


def normalize(type: str, raw: str) -> NormalizedIdentifier:
    try:
        kind = IdentifierType(type)
    except ValueError:
        raise ValidationDomainError(details={"reason": "invalid_type"}) from None
    if len(raw) <= 512 and not any(unicodedata.category(c) == "Cc" for c in raw):
        canonical = _PARSERS[kind](raw.strip())
        if canonical:
            return NormalizedIdentifier(kind, canonical)
    raise ValidationDomainError(details={"reason": f"invalid_{kind}"})
