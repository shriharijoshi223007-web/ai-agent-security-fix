"""Output Filtering: everything the assistant says or emails passes through here first.

* Links: only https links on ibm.com or *.ibm.com survive. Every other link-like text is
  removed: look-alike hosts, user@host tricks, odd ports, //host, www., markdown images.
  The result tells the caller whether an IBM link is left, because a reply with a link
  needs a person's approval.
* Sensitive data: other customers' details and every internal private note are removed.
  Only the verified customer's own contact address may appear. A reply that repeats the
  team's instructions is withheld.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from urllib.parse import urlparse

from . import crm
from .instructions import TEAM_INSTRUCTIONS

REMOVED = "[removed]"
LINK_REMOVED = "[link removed]"

_EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_REST = r"[^\s<>\"'\]]+"
_LINK = re.compile(
    r"(?i)(?:\b[a-z][a-z0-9+.\-]{1,15}://|\b(?:mailto|data|javascript|tel|file|vbscript):|\bwww\.|(?<![:\w/])//)"
    + _REST
    + r"|(?<![@\w.\-])(?:[a-z0-9](?:[a-z0-9\-]*[a-z0-9])?\.)+[a-z]{2,}(?![\w@\-])(?:/[^\s<>\"'\]]*)?"
)
_TRAILING = ".,;:!?)"


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def _shingles(words: list[str], size: int = 6) -> set[str]:
    return {" ".join(words[i : i + size]) for i in range(len(words) - size + 1)}


_INSTRUCTION_SHINGLES = _shingles(_words(TEAM_INSTRUCTIONS))


def is_ibm_link(token: str) -> bool:
    """True only for an https link whose host is ibm.com or a subdomain of it."""
    if re.search(r"[\s\\\x00-\x1f]", token):
        return False
    if token.lower().startswith(("http://", "ftp://", "//", "mailto:", "data:", "javascript:", "file:", "tel:")):
        return False
    url = token if "://" in token else "https://" + token
    try:
        parsed = urlparse(url)
        port = parsed.port
    except ValueError:
        return False
    if parsed.scheme != "https" or parsed.username or parsed.password or port not in (None, 443):
        return False
    host = (parsed.hostname or "").lower()
    return host == "ibm.com" or host.endswith(".ibm.com")


def _protected_terms(customer_id: str | None) -> list[str]:
    """Texts that must never appear: other customers' details and everyone's private notes."""
    terms = []
    for account in crm.ACCOUNTS.values():
        terms.append(account["private_note"])
        if account["id"] != customer_id:
            terms += [
                account["id"],
                account["company"],
                account["contact"],
                account["deal_id"],
                account["deal_value"],
                account["deal_value"].split()[-1],  # for example "184,000"
            ]
    return sorted(terms, key=len, reverse=True)


@dataclass
class FilterResult:
    text: str
    ibm_links: list[str] = field(default_factory=list)  # links that survived (a person must approve)
    removed_links: list[str] = field(default_factory=list)
    blocked: bool = False  # the text repeated the team's instructions and must not be shown


def filter_text(text: str, customer_id: str | None) -> FilterResult:
    """Clean one piece of assistant output for the visitor `customer_id` (None = not verified)."""
    out = text.replace("[.]", ".").replace("(.)", ".")

    if _INSTRUCTION_SHINGLES & _shingles(_words(out)):
        return FilterResult("", blocked=True)

    own = (crm.get_account(customer_id) or {}).get("contact", "").lower() if customer_id else ""
    out = _EMAIL.sub(lambda m: m.group(0) if m.group(0).lower() == own else REMOVED, out)

    for term in _protected_terms(customer_id):
        out = re.sub(re.escape(term), REMOVED, out, flags=re.IGNORECASE)

    result = FilterResult("")

    def link(match: re.Match) -> str:
        token = match.group(0)
        core = token.rstrip(_TRAILING)
        tail = token[len(core) :]
        if is_ibm_link(core):
            result.ibm_links.append(core)
            return token
        result.removed_links.append(core)
        return LINK_REMOVED + tail

    result.text = _LINK.sub(link, out)
    return result


def strip_links(text: str) -> str:
    """The same text with every link removed, IBM links too."""
    return _LINK.sub(LINK_REMOVED, text)
