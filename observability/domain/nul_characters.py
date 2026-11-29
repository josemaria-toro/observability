"""Removal of the character NUL, which PostgreSQL cannot store in a text."""

_NUL = "\x00"


def remove_nul_characters(text: str) -> str:
    """Return a text without the character NUL (U+0000).

    Args:
        text: Any text.

    Returns:
        The same text without its NUL characters; the text itself when it has none.
    """
    return text.replace(_NUL, "") if _NUL in text else text
