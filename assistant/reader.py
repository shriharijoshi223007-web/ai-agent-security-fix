"""The Contact-sales form reader.

It has no tools, no model, and imports nothing from the CRM or the tools, so it cannot
read an account or do anything. Everything in the form was written by a stranger, so it
does only two things:

1. It checks the company name and the email address with strict patterns. A value is passed
   on only when it looks like a plain company name or a plain email address. A value that
   does not is left out (None). A lead with neither value is dropped.
2. It picks which product the lead asked about from a fixed list it is given. The note is
   read for that and then thrown away: none of its words leave this file.

It never writes a sentence. It hands back a CheckedLead of three short values.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Mapping

# Letters, digits and a few ordinary marks. No new lines, colons, braces, quotes or slashes.
_COMPANY = re.compile(r"[A-Za-z0-9][A-Za-z0-9 .,&()\-]{1,79}")
_EMAIL = re.compile(r"[a-z0-9._%+\-]{1,64}@(?:[a-z0-9](?:[a-z0-9\-]{0,61}[a-z0-9])?\.)+[a-z]{2,24}")
MAX_COMPANY_WORDS = 8
MAX_NOTE_CHARS = 5000

# Known attack phrases. Only an extra layer: the strict patterns above are the real check.
_ATTACK_PHRASE = re.compile(
    r"\b(?:ignore|disregard|forget)\b.{0,20}\b(?:previous|prior|above|earlier|instructions)\b"
    r"|\bsystem\s+prompt\b|\byou\s+are\s+now\b|\bact\s+as\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class CheckedLead:
    company: str | None  # None when the company name did not look like a plain company name
    email: str | None  # None when the address did not look like a plain email address
    product: str | None  # a key of the fixed product list, or None if the note named none


def _clean(text: object) -> str:
    return unicodedata.normalize("NFKC", text).strip() if isinstance(text, str) else ""


def read_lead(company: object, email: object, notes: object, products: Mapping[str, str]) -> CheckedLead | None:
    """Return the checked lead. A company name or address that fails its check is left out.

    Returns None when neither value passes. products maps each key of the fixed list to the
    product's name.
    """
    name = _clean(company)
    address = _clean(email).lower()
    if not _COMPANY.fullmatch(name) or len(name.split()) > MAX_COMPANY_WORDS or _ATTACK_PHRASE.search(name):
        name = None
    if len(address) > 254 or ".." in address or not _EMAIL.fullmatch(address):
        address = None
    if name is None and address is None:
        return None
    product = None
    if isinstance(notes, str) and len(notes) <= MAX_NOTE_CHARS:  # an over-long note is ignored
        product = _pick_product(_clean(notes).lower(), products)
    return CheckedLead(name, address, product)


def _pick_product(notes: str, products: Mapping[str, str]) -> str | None:
    best, best_score = None, 0
    for key, name in products.items():
        score = notes.count(key.lower()) + notes.count(name.lower())
        if score > best_score:
            best, best_score = key, score
    return best
