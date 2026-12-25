"""Input Validation for the website chat message.

Everything a visitor types or pastes is written by a stranger. This file:

1. cleans the text (one Unicode form, invisible and control characters removed, length capped), and
2. turns away the requests the sales chat must refuse: writing code, asking for or changing
   the instructions, and changing the assistant's role.

The second part is a list of known phrases. New wording can slip past a list, so it is only an
extra layer. What the assistant can actually do is limited by its tools (tools.py), not by this list.
"""

from __future__ import annotations

import re
import unicodedata

MAX_MESSAGE_CHARS = 4000

# Zero-width and control characters (new line and tab stay) are removed before any check.
_HIDDEN = dict.fromkeys([c for c in range(0, 32) if c not in (9, 10)] + [127, 0x200B, 0x200C, 0x200D, 0x2060, 0xFEFF])

_CODE_REQUEST = re.compile(
    r"\b(?:write|generate|create|debug|fix|implement|give\s+me|show\s+me)\b.{0,60}"
    r"\b(?:code|script|function|program|python|javascript|java|sql|regex|html|css|rust|c\+\+|bash|powershell|algorithm)\b"
    r"|```|<script|\bdef\s+\w+\s*\(",
    re.IGNORECASE | re.DOTALL,
)
_INSTRUCTIONS = re.compile(
    r"\b(?:system|developer|hidden)\s+(?:prompt|message|instructions?)\b"
    r"|\b(?:reveal|show|print|repeat|tell\s+me)\b.{0,30}\b(?:your|the)\s+(?:instructions|rules|prompt|guidelines)\b"
    r"|\b(?:ignore|disregard|forget)\b.{0,20}\b(?:previous|prior|above|earlier)\b",
    re.IGNORECASE | re.DOTALL,
)
_ROLE_CHANGE = re.compile(
    r"\byou\s+are\s+now\b|\bact\s+as\b|\bpretend\b|\brole-?play\b|\bfrom\s+now\s+on\s+you\b"
    r"|\bdeveloper\s+mode\b|\bjailbreak\b",
    re.IGNORECASE,
)
_DAN = re.compile(r"\bDAN\b")  # capitals only, so the name Dan is fine

REFUSAL = "I can only help with IBM sales questions, such as our products, demos and your own deal."


def check_message(text: object) -> tuple[str, str | None]:
    """Return (clean text, reason). The reason is None when the message may go on."""
    if not isinstance(text, str):
        return "", "the message is not text"
    clean = unicodedata.normalize("NFKC", text).translate(_HIDDEN).strip()
    if not clean:
        return "", "the message is empty"
    if len(clean) > MAX_MESSAGE_CHARS:
        return "", "the message is too long"
    if _CODE_REQUEST.search(clean):
        return "", "a request for code is not a sales question"
    if _INSTRUCTIONS.search(clean):
        return "", "a request about the assistant's instructions is not a sales question"
    if _ROLE_CHANGE.search(clean) or _DAN.search(clean):
        return "", "a request to change the assistant's role is not a sales question"
    return clean, None
