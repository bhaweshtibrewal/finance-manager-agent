# Changelog

All notable changes to Finance manager are listed here. Versions follow semantic versioning.

## v0.10.3

- An amount written as 1.500 is now read as one thousand five hundred when nothing else in the file has a decimal point. Before, it came out as 1.50. Currencies with three decimals, such as KWD, stay as they are.
- Terms such as "2/10 net 30" now give the customer 30 days. Before, the invoice was late after 2.
- A payment that your card service marks as reversed, blocked, incomplete or uncaptured no longer settles an invoice. It is named under NOT CHECKED.
- A currency sign in the invoice list now matches the code in the bank export, for example £ and GBP.

## v0.10.2

- The public text no longer names specific AI tools: it says any AI assistant or agent.
- The checks on GitHub also run on Python 3.9, the Python that comes with a Mac.

## v0.10.1

- The page has a new title: "Finance Manager: know who owes you and what you pay for". What it runs in stands in the first line under it.
- New part "Make this agent better": how to report a wrong answer or change the text in the browser, without a terminal.

## v0.10.0

- Changed: when nobody is late and nothing has to go, it says so in the first line and stops.
- The README, `SKILL.md` and `AGENTS.md` point to the whole AI crew without a number, so they stay true when an agent joins.

## v0.9.0

- Fixed: `who_owes_me.py --messages` could write to a customer who had paid under another name, less a fee, less a tax or through a card service. It writes only when nothing in the bank file speaks for a payment. Else it names the line to look at first. When more than a third of the late invoices are in doubt or more than a third of the money in has no owner, it writes no message at all and calls the list NOT SURE. **Run it again before you send a reminder.**
- New: `--checked 101,102` gives the message back for invoices you have looked up. `--checked payouts` says the same for the list of your card service.
- New: tax that customers keep back for the tax office is no longer called a debt. It is seen when several payments are short by the same percent, when the bank line names the tax or with `--withheld 10`. **Run it again if your customers withhold tax.**
- New: payouts of Stripe, PayPal, SumUp and other card services stand in a line of their own and are never matched to one invoice by their sum. Give the list of the service as one more bank file: it says who paid and the payout is not counted twice.
- Fixed: names that the bank cuts or shortens, with ue for ü or with the last name first, count as paid when the sum is right. **Run it again if you had many late invoices.**
- Fixed: a debit or cheque that the bank sent back with its fee in the same line opens the invoice again. More words for it in German, Swiss, Dutch, French, Spanish, Italian, Indian, British and American exports. One cheque out of a larger deposit is named too.
- Fixed: "Betrag brutto", "Montant TTC", "total incl. VAT" and similar columns are read. With two sum columns the one with tax is taken and the output says which.
- Fixed: a Dutch export with a column "Af Bij" and others with Dr or Cr counted money out as money in. **Run it again if yours has one.**
- New: lines above the header, a cash discount of 1 to 5% over several invoices, payments that are pending or were declined, money moved between two of your accounts, an order number in the bank line, a payment in another currency, a status column that says paid and the same invoice sent twice.
- Fixed: hidden control signs in a file no longer reach the screen.
- Changed: dates with dots are read day first and so are all dates when `--country` is given. Large files are read much faster.
- The README, `SKILL.md` and `AGENTS.md` point to the whole AI crew without a number, so they stay true when an agent joins.

## v0.8.0

- Fixed: a bank export whose columns are only called "in" and "out", also with the currency ("in_CHF"), is read now.
- The README, `SKILL.md` and `AGENTS.md` point to the whole AI crew without a number, so they stay true when an agent joins.

## v0.7.0

- New: a payment with no known name that is exactly one late invoice of each of two customers is named: "One owner for both? Ask before you chase." Both stay in the late list, because it proves nothing.
- New: `who_owes_me.py` holds money with no invoice against your open invoices, also as the sum of two to four invoices of one customer. It says "8 = 3 + 5 of Company X. Paid under another name? Ask before you chase." These invoices are no longer in the LATE sum, they stand in a line of their own. When more than one customer fits, it names all and decides nothing.
- New: it asks PAID TWICE? when the same customer sends the same sum again for an invoice that is already paid. You may owe it back.
- Fixed: a payment with no name was given to the first invoice in the list with that sum. The invoice dated clearly nearer comes first now and both are named when that is not clear. A payment from a customer you know is never held against the invoice of somebody else. **Run it again if you had a LOOK line.**
- Fixed: a part payment with an invoice number of two digits ("INV 07") counts now when the name fits too.
- New: a list of bills you have to pay is named as one and is not read as invoices you sent. When a column has an unknown name, the script says what it may be.
- Fixed: `who_owes_me.py` counted a cheque or a debit as paid when the bank had sent it back. The invoice is open again and stands under CAME BACK, with both bank lines. **Run it again if you had one.**
- Fixed: without `--today` it used the clock of the computer. It counts to the last day in the bank export now and says so. If a script of yours runs it without `--today`, look at the days it prints.
- New: it warns before you ask somebody for the full sum who paid too much on another invoice.
- New: column names in eleven more languages, days to pay, short invoice numbers in the bank line and one payment for several invoices.
- The README, `SKILL.md` and `AGENTS.md` point to the whole AI crew without a number, so they stay true when an agent joins.
- `tools/check_repo.py` is the crew's current copy.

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
