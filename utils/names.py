import re

# Unicode ranges:
# Tamil: \u0B80–\u0BFF
# English letters: A–Z
# Space allowed

NAME_CLEAN_RE = re.compile(r"[^A-Z\u0B80-\u0BFF ]+")


def normalize(text):
    """
    STRONG but SAFE normalization for voter names.

    - Uppercase
    - Remove OCR junk: '-', '~', '.', ',', etc.
    - Keep only letters (Tamil + English) and spaces
    - Collapse spaces
    """

    if not isinstance(text, str):
        return ""

    text = text.upper().strip()

    # Remove junk symbols but keep Tamil + English letters
    text = NAME_CLEAN_RE.sub(" ", text)

    # Collapse multiple spaces
    text = re.sub(r"\s+", " ", text)

    return text.strip()


def split_name(name):
    """
    Not used in family rules, kept for compatibility
    """
    name = normalize(name)
    parts = name.split()
    if not parts:
        return "", "", True
    if len(parts) == 1:
        return parts[0], parts[0], True
    return parts[0], parts[-1], False
