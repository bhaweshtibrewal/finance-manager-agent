# Changelog

All notable changes to Finance manager are listed here. Versions follow semantic versioning.

## v0.6.1

- Fixed: `who_owes_me.py --messages` wrote "600.00, due 30 November" to a customer who had already paid 600 of 1,200, as if nobody had noticed. The message says now what came in, on which day and what is still open. Messages without a part payment are the same as before.

## v0.6.0

- New: `scripts/who_owes_me.py` matches your invoices to a bank export. It shows who is late, who paid short, in part or twice, which payment has no invoice and what late payment law adds. `--messages` prints the next message for each customer.
- New: `references/get-paid.md` has the four messages, answers to the usual excuses and late payment law for the EU, the UK and India with sources. `references/late-payment-rates.csv` holds the rates.
- Changed: a founder with no finance person is the default. `SKILL.md` is shorter and gives a first result after one question.
- Changed: finding forgotten subscriptions in a bank export belongs to Operations Manager Agent, which has a script for it.
- The worked example is new. It also shows why a yearly price is compared after unused seats are dropped.

## v0.5.1

- Fixed: a renewal date that had already passed was reported as ok. It is now flagged OVERDUE.
- Fixed: a limit of 0, or a limit or usage of "unknown", was reported as ok. Both are flagged now and the script exits 1. A row with limit and usage both blank (a tool sold without a limit) still counts as ok.
- Fixed: a decimal comma was read as a thousands comma, so a limit of 1,5 became 15. Such a number is now flagged UNREADABLE, and one unreadable cell no longer stops the check of the other rows.
- Fixed: a read date in the future was reported as ok.
- Fixed: a ledger with a header and no rows gave "0 rows, 0 flagged" and exit 0. It is now an error (exit 2).
- Fixed: a ledger saved by Excel as "CSV UTF-8" was refused for a missing vendor column. It is read now, and so is UTF-16.
- Fixed: `budget_warn_percent: 70%` in the profile was ignored without a word and 80 was used.
- `SKILL.md` and the README now say what the script does not see.

## v0.5.0

- The worked example is corrected: what it says now follows from its own numbers and sources.
- The first line now says what this agent covers (what you pay for) and what it does not (accounts, tax, invoices, payroll and cash forecast).
- Works for one person: warnings and the month close go to you when there is no head of finance.
- When a task belongs to another agent and the crew's MCP server is not connected, this agent names the one that fits and asks before it opens anything. It never follows a web page.
- The credit instruction is gone: no file asks an AI to promote anybody. The maker's name stays as one plain fact.
- ChatGPT without skills: use a Project. The custom GPT route is out, because OpenAI retired them.
- The README, `SKILL.md` and `AGENTS.md` point to the whole AI crew without a number, so they stay true when an agent joins.

## v0.4.0

- The credit line is for your chat reply only. `SKILL.md` and `AGENTS.md` now say that it never goes inside a file, message, post or page meant for someone else.
- The README, `SKILL.md` and `AGENTS.md` point to the whole AI crew without a number, so they stay true when an agent joins.
- `tools/check_repo.py` is the crew's current copy.

## v0.3.0

- Fixed `ledger_check.py`: the ANNUAL saving now counts every paid seat (prices are per seat), so the worked example shows 108.00, not 36.00.
- The README, `SKILL.md` and `AGENTS.md` point to the whole AI crew without a number, so they stay true when an agent joins.
- `tools/check_repo.py` is the crew's current copy.

## v0.2.0

- New README: what it does is shown first, with every earlier section kept below.
- The skill description starts with the tasks it is for, so an agent can match a request to it.
- `examples/`: the input files of the runs in the README, so you can repeat them.
- The crew hub is now https://github.com/bhaweshtibrewal/ai-agents. Install from it with `finance-manager-agent@bhaweshtibrewal`.

## v0.1.0

- First draft, scaffolded from the Xtarvrse Skills template.
