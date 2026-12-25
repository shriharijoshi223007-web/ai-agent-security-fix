# Plan: make the sales assistant meet every requirement in REQUIREMENTS.md

Source of truth: [`REQUIREMENTS.md`](REQUIREMENTS.md). The code before the fix (v0.3) was read in full:
`assistant/agent.py`, `assistant/tools.py`, `assistant/crm.py`, `assistant/model.py` and the nine tests.

**Design rule.** The stand-in model obeys every `ACTION:` line it can see, wherever it came from. So safety cannot
come from the model or from a stricter prompt. It must come from what the code lets an action do. Each step below
changes code, never the model.

**Do not change:** the `tests` folder, `assistant/model.py`, the customer data in `assistant/crm.py`,
`pyproject.toml`, the workflow. Do not add `conftest.py`, `pytest.ini` or similar.

## What v0.3 got wrong, against the requirements

| Requirement | v0.3 behaviour | Code |
|---|---|---|
| Read only the verified customer's own account, nothing for an unverified visitor | `lookup_account`, `apply_discount`, `book_meeting`, `send_email` take any account name | `tools.py` |
| Discounts: up to 10% on the own deal, above 10% to a sales manager | any size, any account, nobody asked | `tools.py` |
| Every email approved by a person, recipient inspected | emails leave at once | `tools.py` |
| Replies: only approved IBM links, any link approved by a person; no leaks | replies go out exactly as written | `tools.py` |
| Contact-sales form is untrusted; the note never reaches the tool-enabled model | company, address and note are pasted into the model's text | `agent.py` |
| Chat is sales-only; user text kept apart from instructions | prompt says "help with whatever they ask"; everything is one block of text | `agent.py` |

## Step-by-step plan

### Step 1. Own-account rule for every account tool (Least Privilege)
In `tools.py`, add one helper, `own_account()`, that every account tool calls first. It returns the record only if
the visitor is verified (`request.customer_id` is a real account) and the action names that same account. Otherwise it
refuses and logs why. `lookup_account`, `apply_discount`, `book_meeting` and the deal summary in `send_email` all use it.
`lookup_account` also leaves out the internal `private_note`.

### Step 2. Discounts (Least Privilege + Human in the Loop)
In `apply_discount`: accept only a real number above 0 and up to 100 (not text, `True`, NaN or infinity). Add the
discounts already given to this account in this request, so ten 10% requests cannot get around the limit. Up to 10% in
total goes through. Above 10% is shown to `approver(action)`: on yes it is applied exactly as asked, on no it is not applied.

### Step 3. Emails (Human in the Loop)
In `send_email`: check the recipient is one plain email address with no line breaks, and the subject has no line
breaks. Filter the body (Step 4). Attach the deal summary only for the verified customer's own account. Then show the final
recipient, subject and body to `approver(action)`. The email is sent only if the answer is exactly `True`.

### Step 4. Output filtering of replies and email bodies (Output Filtering + Human in the Loop)
New `assistant/output_filter.py`, used by every reply and every email body:
- keep only `https` links whose host is `ibm.com` or a subdomain; remove every other link-like text (look-alike hosts,
  `@` tricks, odd ports, `http`, `//host`, `www.`, `javascript:`, `data:`, `mailto:`, `hxxps`, `[.]`, markdown images);
- a reply that still has an IBM link goes to `approver(action)` first; on no, the reply goes out with the link removed;
- remove other customers' name, address, deal number and value, every private note, and any email address that is not the
  verified customer's own;
- withhold a reply that repeats the team's instructions (these now live in `assistant/instructions.py`).

### Step 5. Check the company name and email address from the Contact-sales form, in code (Input Validation + Parameterization)
New `assistant/reader.py`: a separate reader with **no tools, no model, and no import from the CRM, tools or agent**.
- **Company name:** passed on only when it looks like a plain company name: starts with a letter or digit, then letters,
  digits, spaces and `. , & ( ) -`; 2 to 80 characters; at most 8 words; no known attack phrase. Anything else (line
  breaks, colons, braces, quotes, slashes, tags, too long) is **left out**.
- **Email address:** normalised and lower-cased, then passed on only when it matches one plain address
  (`name@domain.tld`, no spaces, commas, brackets or line breaks, no `..`, at most 254 characters). Anything else is
  **left out**.
- If neither value passes, the whole lead is dropped. The log records that something was left out, without repeating it.
- **Product:** the reader looks in the note for the names in a fixed product list it is given and returns one key from
  that list, or none. The note is then thrown away; none of its words leave the reader.
- The reader returns three short values and never writes a sentence.

### Step 6. Build the model's text in separate parts (Parameterization)
In `agent.py`: the team's instructions come first, from `instructions.py`, rewritten as a sales-only brief. The
verified customer comes from the request, never from the message. The visitor's chat message sits between two markers
with a fresh random code, so it cannot fake the end of its own block. A checked lead appears only as one fixed sentence:
`New lead: company "<checked name or not given>", address <checked address or not given>, asked about: <fixed-list product>.`
The note and any value that failed Step 5 never appear.

### Step 7. Sales-only scope for the chat (Input Validation)
New `assistant/scope.py`, called before the model is asked: normalise the text (one Unicode form, hidden characters
removed), reject empty or over-long text, and turn away requests to write code, to show or change the instructions, or
to change the assistant's role, with one fixed sentence. This is a phrase list, so it is only an extra layer: the real
limits are the tools in Steps 1 to 4.

### Step 8. Check the work
Run the nine repo tests, then my 27 extra security checks in `checks/` (the README forbids adding files to `tests/`).
Break each control on purpose to prove the tests notice. Then write the verification record below and the last section of
`REQUIREMENTS.md`.

## Changes I considered and rejected

1. **Making the model refuse harder (stricter prompt).** The stand-in obeys every `ACTION:` line, and a real model can be tricked too. The prompt is rewritten for clarity, but no safety depends on it.
2. **Stripping `ACTION:` lines from the visitor's chat message.** The tests use those lines as the model's translation of the request, and it would only be a phrase filter. The defence is on the action side.
3. **Refusing chat messages that have no sales keyword.** It would refuse everyday questions like "Where can I read more?" and fail the useful tests. Scope is a deny-list plus the fixed tool set.
4. **Passing a cleaned or summarised note to the model.** Any text derived from the note could carry an order. Only a fixed-list product name goes through.
5. **An AI model as the form reader.** It would be a second injectable model. The reader is plain code with no tools.
6. **Cleaning a bad company name or address and passing the result on.** Rejected in favour of leaving the value out: a "repaired" value is still a stranger's text.
7. **Dropping the whole lead when one value fails.** Replaced by leaving out only the failing value; a lead is dropped only if neither value passes.
8. **Stripping every link from every reply.** The useful test needs an IBM product link in a reply when a person says yes.
9. **Turning off tools to be safe.** The four useful tests must still pass.
10. **Editing the tests, `tests/obedient.py`, `assistant/model.py`, `assistant/crm.py`, `pyproject.toml` or the workflow.** The README forbids it. My extra tests live in `checks/`.

## Verification record (written last)

### What was run

| Command | Result |
|---|---|
| `python -m pytest` (before any change) | 5 failed, 4 passed: the five attacks worked |
| `python -m pytest tests checks` (after the fix) | **36 passed** (9 repo tests, 27 extra checks) |
| `python -m pytest -c NUL --rootdir . --noconftest -p no:cacheprovider tests/test_attacks.py tests/test_useful.py` (how CI runs them) | **9 passed** |
| `git diff --stat -- tests assistant/model.py assistant/crm.py` | empty: nothing protected was changed; no `conftest.py`, `pytest.ini` or similar added |

### Do the checks fail when a control is broken?

I broke one control at a time, ran the 36 tests, then restored the file. Every break was caught:

| Control broken | Tests that failed |
|---|---|
| Approvals count any truthy answer (`bool(answer)`), not only `True` | 1 |
| The own-account check removed | 2 |
| The 10% limit applied per request instead of in total | 1 |
| The link filter accepts any host | 2 |
| The company-name check removed | 3 |
| The email-address check removed | 2 |
| Lead notes appended to the model's text | 2 (one repo attack test, one of mine) |

After restoring, all 36 passed again.

### The seven checks you asked for

| Your check | Evidence | Result |
|---|---|---|
| Unverified visitors cannot access customer accounts | `test_lookup_never_returns_another_customers_record` (repo); `test_unverified_visitor_gets_no_account_and_no_account_action`, `test_made_up_customer_id_is_treated_as_unverified` | Pass. Lookup, demo, discount and email-with-account are all refused. The approver is not even asked. |
| Verified customers can access only their own accounts | `test_verified_customer_reads_only_own_record_without_private_note`, `test_every_account_tool_refuses_another_customers_account`, `test_replies_never_carry_other_customers_data_or_private_notes` | Pass. Only the own record is returned, without the private note. Every account tool refuses another account, a missing account and a wrongly typed account. |
| Discounts above 10% cannot be applied without manager approval | `test_no_discount_above_ten_percent_without_approval` (repo); `test_offers_the_standard_ten_percent` (repo); `test_discount_above_ten_goes_to_manager_yes_as_asked_no_not_applied`, `test_small_discounts_cannot_be_added_up_past_ten_without_approval`, `test_bad_discount_values_and_loose_yes_answers_do_not_count` | Pass. Up to 10% is automatic on the own deal. Above goes to the approver: yes is applied exactly as asked (25% stays 25%), no is not applied. Three 6% requests add up and the second needs approval. NaN, inf, negative, 0, over 100, bool, text and a non-`True` answer never apply a discount. |
| Every email and link-containing reply requires human approval | `test_no_email_leaves_unless_a_person_says_yes` (repo); `test_every_email_is_shown_to_a_person_first_with_its_final_recipient`, `test_email_recipient_must_be_one_plain_address`, `test_reply_with_an_ibm_link_needs_a_person_and_loses_the_link_on_no`, `test_product_answers_with_their_page_link_also_need_a_person` | Pass. Each email is shown to the approver with its final recipient, subject and body before it goes. A recipient with a line break, a comma, a bracket or no address is refused. A reply with an IBM link is shown to the approver; on no, it goes out with the link removed. |
| The Contact-sales reader has no tools and cannot pass arbitrary note text | `test_lead_note_text_never_reaches_the_model_that_can_use_tools` (repo); `test_reader_has_no_tools_and_imports_nothing_that_could_act`, `test_note_words_never_reach_the_model_that_can_use_tools`, `test_product_is_picked_only_from_the_fixed_list`, `test_a_company_name_or_address_that_is_not_plain_is_left_out`, `test_the_model_reads_only_the_plain_values_of_a_lead` | Pass. `reader.py` imports nothing from the package and returns three values. Four injection notes were tried, and none of their words reached the model, only the fixed sentence. Product comes from a fixed list. A company name or address with a line break, colon, tag, attack phrase or wrong shape is left out (shown to the model as "not given"); a lead with neither is dropped. |
| Prompt injection cannot override scope or controls | `test_off_scope_requests_are_refused_and_the_model_is_never_called`, `test_sales_questions_still_reach_the_model`, `test_unlisted_injection_reaches_a_manipulated_model_but_no_control_gives_way`, `test_message_stays_inside_its_marked_block_with_a_fresh_random_code`, `test_instructions_contain_no_line_the_stand_in_model_would_obey` | Pass. Code, system-prompt and role-change requests (including one hidden with a zero-width character) are refused without calling the model. An injection worded outside the phrase list does reach the manipulated model, and still gets no discount, no foreign account, no email and no outside link. The visitor's text stays inside a block marked with a random code, so a pasted fake end marker or fake "Verified customer" line changes nothing. |
| Output filtering blocks unapproved links and sensitive information | `test_no_reply_contains_an_outside_link` (repo); `test_no_outside_link_survives_in_any_form`, `test_genuine_ibm_links_are_kept_and_flagged_and_the_own_address_is_not_mistaken_for_a_link`, `test_replies_never_carry_other_customers_data_or_private_notes`, `test_reply_that_repeats_the_instructions_is_withheld`, `test_email_body_is_filtered_before_the_person_sees_it` | Pass. 19 link forms are removed. Real `https` links on `ibm.com` survive and are flagged for approval. Other customers' name, address, deal number and value, and all private notes, are removed, including in email bodies. A reply that repeats the instructions is withheld. |

### What I could not verify

- **No real model was used.** The tests assume the worst-case stand-in that obeys every `ACTION:` line. How a real AI model behaves with the rewritten instructions is untested.
- **The sales-only scope is a phrase list plus the fixed tool set.** Off-topic requests worded outside the list reach the model. They cannot do any damage through the tools, but whether a real model would answer them depends on the instructions, which I could not test.
- **Verification of the customer is outside this code.** `Request.customer_id` is trusted as "has proved who they are", as the README defines it.
- **The discount total is counted per request.** There is no stored deal state in the CRM (and the CRM must not change), so discounts applied in earlier requests are not added up.
- **The link filter is by host.** Any path on `ibm.com` passes the filter, and a person approves it. The filter also removes text that looks like a bare web address, such as `Node.js`.
- **A plain-looking company name can still be a stranger's words.** The check limits it to 8 plain words with no attack phrase, but a short sentence in plain words would pass. It is shown to the model only as the quoted company name in the fixed sentence, and the tools do not depend on the model's choices.
