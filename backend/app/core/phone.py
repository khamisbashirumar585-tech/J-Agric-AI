def normalize_phone(value: str) -> str:
    """Return a phone number in +<country><digits> form, treating a leading 0 as Nigeria (+234)."""
    normalized = value.strip().replace(" ", "").replace("-", "")
    if normalized.startswith("0"):
        normalized = "+234" + normalized[1:]
    if not normalized.startswith("+"):
        normalized = "+" + normalized
    if not normalized[1:].isdigit():
        raise ValueError("Phone number must contain digits only.")
    if not 8 <= len(normalized) - 1 <= 15:
        raise ValueError("Phone number length is not valid.")
    return normalized
