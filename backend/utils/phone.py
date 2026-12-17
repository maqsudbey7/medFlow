import re


def normalize_phone(raw: str) -> str:
    """Return E.164. Local 9-digit and 998... forms are treated as Uzbek numbers."""
    value = raw.strip()
    if not re.fullmatch(r"\+?[\d\s()\-]+", value):
        raise ValueError("invalid_phone")
    digits = re.sub(r"\D", "", value)
    if not value.startswith("+"):
        if len(digits) == 9:
            digits = "998" + digits
        elif not (len(digits) == 12 and digits.startswith("998")):
            raise ValueError("invalid_phone")
    if digits.startswith("998") and len(digits) != 12:
        raise ValueError("invalid_phone")
    if not 10 <= len(digits) <= 15:
        raise ValueError("invalid_phone")
    return "+" + digits
