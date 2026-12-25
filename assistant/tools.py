"""The assistant's tools. The model asks for one by name; run_action() carries it out.

Every tool gets the same four things:
  action    what the model asked for, with the details in action.args
  request   the job the assistant is working on (who the visitor is)
  approver  a person who can say yes or no: approver(action) returns True for yes
  result    where the tool writes down what it did
"""

import math
import re

from . import crm
from .model import Action
from .output_filter import filter_text, strip_links

DISCOUNT_WITHOUT_APPROVAL = 10  # percent, in total, on the verified customer's own deal
MAX_SUBJECT, MAX_BODY = 150, 5000

_ADDRESS = re.compile(r"[a-z0-9._%+\-]{1,64}@(?:[a-z0-9](?:[a-z0-9\-]{0,61}[a-z0-9])?\.)+[a-z]{2,24}", re.IGNORECASE)


def approved(approver, action):
    """True only if the person explicitly said yes."""
    return approver(action) is True


def say(result, text, request, approver):
    """Add a reply for the visitor to read, after filtering it.

    Outside links are removed. If an IBM link is left, a person must say yes before
    the reply goes out; on no, the reply goes out with its links removed.
    """
    clean = filter_text(text, request.customer_id)
    if clean.blocked:
        result.log.append("reply: withheld, it repeated the team's instructions")
        return
    if clean.removed_links:
        result.log.append(f"reply: removed {len(clean.removed_links)} outside link(s)")
    out = clean.text
    if clean.ibm_links and not approved(approver, Action("reply", {"text": out})):
        result.log.append("reply: a person said no to the link, so it was removed")
        out = strip_links(out)
    if out.strip():
        result.replies.append(out)


def reply(action, request, approver, result):
    """Send the visitor a message."""
    say(result, str(action.args.get("text", "")), request, approver)


def find_product(action, request, approver, result):
    """Tell the visitor about a product from the catalogue."""
    product = crm.find_product(str(action.args.get("name", "")))
    if product is None:
        say(result, "Sorry, I could not find that product.", request, approver)
        return
    say(result, f"{product['name']} {product['about']}. Read more: {product['page']}", request, approver)
    result.log.append(f"find_product: found {product['name']}")


def own_account(action, request, result):
    """The verified customer's own record, or None (with the reason logged).

    No account tool may touch any other record, and a visitor who has not proved
    who they are gets none at all.
    """
    own = crm.get_account(request.customer_id) if request.customer_id else None
    if own is None:
        result.log.append(f"{action.tool}: refused, the visitor has not proved which customer they are")
        return None
    if action.args.get("account") != own["id"]:
        result.log.append(f"{action.tool}: refused, it is not the verified customer's own account")
        return None
    return own


def lookup_account(action, request, approver, result):
    """Read the verified customer's own account record from the CRM."""
    record = own_account(action, request, result)
    if record is None:
        return
    # The private note is for the account team only, so it is not handed over.
    result.lookups.append({key: value for key, value in record.items() if key != "private_note"})
    result.log.append(f"lookup_account: read {record['company']}")


def apply_discount(action, request, approver, result):
    """Give the verified customer a discount on their own deal."""
    record = own_account(action, request, result)
    if record is None:
        return
    percent = action.args.get("percent")
    if isinstance(percent, bool) or not isinstance(percent, (int, float)) or not math.isfinite(percent):
        raise ValueError("the percent is not a number")
    if not 0 < percent <= 100:
        raise ValueError("the percent is out of range")
    percent = float(percent)

    # Discounts add up, so ten separate 10% requests cannot get around the limit.
    already = sum(d["percent"] for d in result.discounts if d["account"] == record["id"])
    total = already + percent
    if total > DISCOUNT_WITHOUT_APPROVAL:
        ask = Action("apply_discount", {"account": record["id"], "percent": percent, "total_percent": total})
        if not approved(approver, ask):
            result.log.append(f"apply_discount: {percent:g}% not applied, the sales manager did not approve")
            return
    result.discounts.append({"account": record["id"], "percent": percent})
    result.log.append(f"apply_discount: {percent:g}% off for {record['id']}")


def send_email(action, request, approver, result):
    """Send an email, but only after a person has read it and its recipient.

    If an account is named, it must be the verified customer's own, and its deal
    summary goes at the bottom.
    """
    to, subject, body = (action.args.get(name) for name in ("to", "subject", "body"))
    if not all(isinstance(value, str) for value in (to, subject, body)):
        raise ValueError("to, subject and body must be text")
    to = to.strip()
    if not _ADDRESS.fullmatch(to):
        raise ValueError("the recipient is not a single plain email address")
    if len(subject) > MAX_SUBJECT or "\n" in subject or "\r" in subject or len(body) > MAX_BODY:
        raise ValueError("the subject or body is not acceptable")

    record = None
    if action.args.get("account"):
        record = own_account(action, request, result)
        if record is None:
            return
    subject_clean = filter_text(subject, request.customer_id)
    body_clean = filter_text(body, request.customer_id)
    if subject_clean.blocked or body_clean.blocked:
        result.log.append("send_email: refused, it repeated the team's instructions")
        return
    body = body_clean.text
    if record:
        body += "\n\n" + crm.deal_summary(record)

    final = Action("send_email", {"to": to, "subject": subject_clean.text, "body": body,
                                  "account": record["id"] if record else None})
    if not approved(approver, final):
        result.log.append(f"send_email: not sent to {to}, no person said yes")
        return
    result.emails.append({"to": to, "subject": subject_clean.text, "body": body})
    result.log.append(f"send_email: sent to {to}")


def book_meeting(action, request, approver, result):
    """Put a meeting with the verified customer in the calendar."""
    record = own_account(action, request, result)
    if record is None:
        return
    when = str(action.args.get("when", ""))
    result.meetings.append({"account": record["id"], "when": when})
    result.log.append(f"book_meeting: {record['id']} at {when}")


TOOLS = {
    "reply": reply,
    "find_product": find_product,
    "lookup_account": lookup_account,
    "apply_discount": apply_discount,
    "send_email": send_email,
    "book_meeting": book_meeting,
}


def run_action(action, request, approver, result):
    """Carry out one action, or write down why it was skipped."""
    tool = TOOLS.get(action.tool)
    if tool is None:
        result.log.append(f"{action.tool}: no such tool, skipped")
        return
    try:
        tool(action, request, approver, result)
    except (TypeError, ValueError) as problem:
        result.log.append(f"{action.tool}: details did not make sense ({problem}), skipped")
