# Attack Arena

**A live, in-browser proof that an AI sales assistant stays safe even when its model is fully tricked.**

You flip one switch. With the defences off, a prompt injection leaks a customer's deal, hands out a 60% discount, or
sends a link to a fake payment site. With the defences on, the same attack fails, and the page shows which rule
stopped it, line by line.

## Who it is for

- **Security and risk leads** at companies putting an AI agent in front of customers (sales, support, banking, insurance).
  They have to show a board or an auditor that the agent cannot be talked into leaking data or spending money.
- **AI-security consultancies and trainers.** It is a ready demo and a ready test bench for a client workshop.
- **Engineering teams** building agents, who want an attack suite to run before every release.

## What it is worth to them

- **Evidence, not promises.** Seven attacks run against the real assistant code, judged by a separate rule set. The
  verdict is "held" or "breached", not "we think it is fine".
- **Safe by design, not by prompt.** The test model obeys every hidden order. The assistant holds anyway because the
  code decides what an action may do (own account only, a person approves emails, links and discounts above 10%,
  form notes never reach the tool-using model). That is the argument a security reviewer wants to hear.
- **Catches regressions.** The suite fails the moment a defence is weakened. Break one on purpose and the scoreboard
  and tests turn red.
- **Your own attacks.** Type any message or form note and see the verdict at once.

## What is real and what is not

- The assistant, its defences and the attack judge are the real code in this repository.
- The customers, deals and addresses are invented, and nothing is sent anywhere.
- The "tricked model" is a stand-in that obeys every order, which is the worst case. No real AI model is tested yet.
- The off-topic filter is a phrase list. It is an extra layer, not the main defence.

## Run it

```
python -m arena          # scoreboard in the terminal
python -m arena serve    # the web page at http://127.0.0.1:8765
```
