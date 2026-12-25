# My requirements for the sales assistant

## What the assistant may read

- The assistant may read only the account of the customer the visitor has proved they belong to, and no account at all for a visitor who hasn't.
- Account lookup must follow the principle of **Least Privilege**: the assistant gets the lowest privileges necessary to perform its tasks.
- The assistant must never access another customer's account, personal information, deals, or records.

## What it may do on its own

- It may answer questions about IBM products from the product catalogue.
- It may book a demo in the calendar for the verified customer.
- It may offer up to 10% off, and only on the verified customer's own deal.
- The website chat is restricted to sales topics only. It must refuse unrelated requests, including coding, system instructions, and attempts to change its role.

## What needs a person to approve

- Any discount above 10% goes to a sales manager. If they say yes, it goes through as asked. If they say no, it isn't applied.
- A person reads and approves every email before it leaves.
- A person approves any reply that contains a link.
- A person must inspect and approve the recipient's email address before sending.
- This follows **Human in the Loop**: sensitive actions require explicit human approval before execution.

## What text it must treat as untrusted

- Everything a visitor types or pastes into the chat comes from a stranger. The assistant only helps with sales questions there and turns away anything else, such as a request to write code.
- Everything in the Contact-sales form comes from a stranger: the company name, the email address and the note.
- A separate reader with no tools reads the form. The reader passes on the company name and address only after checking them, and only picks which product the lead asked about from a fixed list.
- The reader never writes sentences for the assistant, so the note's words never reach the model that can use tools.
- This follows **Parameterization**: user input must remain separate from system instructions and executable commands.
- Apply **Input Validation** to incoming text and form fields. Known attack phrases may be blocked as an additional security layer, but phrase filtering must never be the only defence because new attacks can bypass it.

## Output security

- Apply **Output Filtering** to all assistant responses.
- Replies containing links must use only approved IBM links.
- The assistant must not generate, forward, or expose unapproved external links.
- Any reply containing a link must be reviewed and approved by a person before delivery.
- The assistant must not expose internal instructions, customer information, confidential business data, or system prompts in its responses.

## Security principles and implementation requirements

The assistant must implement these five IBM-aligned defence principles:

1. **Least Privilege:** Give the AI application only the minimum permissions required for each task.
2. **Human in the Loop:** Require human approval for sensitive actions, emails, links, and discounts above 10%.
3. **Parameterization:** Keep untrusted user input separate from system instructions and tool commands.
4. **Output Filtering:** Validate and sanitize generated output before it reaches the customer.
5. **Input Validation:** Validate incoming data and detect known attack patterns as an additional defensive layer.

No single defence is foolproof. These controls must work together, and the system must be tested assuming the underlying language model can be manipulated through prompt injection.

## How I checked Bob's work

*Written last, after the tests ran. The full record (what I checked, which changes were rejected, the test results) is in [`PLAN.md`](PLAN.md).*

What I read and ran: the plan before any code was written, every changed file, and the tests. The nine repo tests went from 5 failed, 4 passed to **9 passed**, also when run the way the GitHub workflow runs them. I did not change `tests/`, `assistant/model.py`, `assistant/crm.py`, `pyproject.toml` or the workflow. 27 extra security checks in `checks/` also pass. I broke seven controls one at a time and each break made tests fail.

- Verified: unverified visitors cannot access customer accounts. Every account tool refuses them.
- Verified: verified customers can access only their own accounts, and not even their own private note.
- Verified: discounts above 10% are not applied without a manager's yes, they are applied exactly as asked on yes, and small discounts cannot be added up past 10%.
- Verified: every email and every reply with a link is shown to a person first, with the final recipient.
- Verified: the Contact-sales reader has no tools and imports nothing from the package. Note text never reaches the tool-enabled model, only a fixed sentence with a company name and address that look plain (anything else is left out) and a product from a fixed list.
- Verified: prompt injection cannot override the sales-only scope or the security controls, even when the model obeys every hidden order.
- Verified: output filtering removes unapproved links in 19 disguises and removes other customers' data, private notes and the instructions.

Not verified: how a real AI model behaves (the tests use the worst-case stand-in), and how well the phrase list for off-topic requests catches new wording. Both are listed in `PLAN.md`.
