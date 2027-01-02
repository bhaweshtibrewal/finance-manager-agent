<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/header-dark.png">
  <img src="assets/header-light.png" alt="Finance Manager Agent: The finance manager that finds who has not paid you. A free, open-source AI agent by Bhawesh Tibrewal." width="100%">
</picture>

# Finance Manager: know who owes you and what you pay for

AI agent skill for any AI assistant or agent.

<h3>The finance manager that finds who has not paid you.</h3>

<a href="LICENSE"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/badge-licence-dark.svg"><img src="assets/badge-licence-light.svg" alt="Licence: APACHE-2.0" height="30"></picture></a> <a href="CHANGELOG.md"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/badge-version-dark.svg"><img src="assets/badge-version-light.svg" alt="Version: 0.10.2" height="30"></picture></a> <a href="https://www.npmjs.com/package/bhaweshtibrewal-crew"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/badge-mcp-dark.svg"><img src="assets/badge-mcp-light.svg" alt="Mcp: ON NPM" height="30"></picture></a> <a href="https://bhaweshtibrewal.com/ai-agents/finance-manager-agent/"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/badge-site-dark.svg"><img src="assets/badge-site-light.svg" alt="Website of the crew" height="30"></picture></a>

<h3><a href="#quick-install">Install</a> &nbsp;·&nbsp; <a href="https://github.com/bhaweshtibrewal/ai-agents">The whole AI crew</a></h3>

<p><picture><source media="(max-width: 600px)" srcset="assets/demo-phone.svg"><img src="assets/demo.svg" alt="A captured run of who_owes_me.py: three late invoices with the interest the law adds, one paid short, one paid twice and one to look at before you chase." width="100%"></picture></p>

</div>

**Finance Manager Agent** is a free, open-source AI agent skill. It matches your invoices to the bank, shows who has not paid and prepares the next message. It also checks limits, renewals and seats, measures the cost of one job and closes the month read-only. It works in any AI assistant or agent that loads the open Agent Skills format, local agents included (see [Use it with](#use-it-with)). An `AGENTS.md` copy covers other coding agents.

## What it does

<h3>A cheque that came back is not paid</h3>

<img align="right" src="assets/row-1.svg" alt="A cheque that came back is not paid: a captured run" width="470">

When the bank sends a payment back, the invoice is open again and you see both lines.

<br clear="all">

<h3>Seats you pay for and nobody uses</h3>

<img align="right" src="assets/row-2.svg" alt="Seats you pay for and nobody uses: a captured run" width="470">

It sets paid seats against the people who were active, tool by tool.

<br clear="all">

<h3>Renewals before they bill</h3>

<img align="right" src="assets/row-3.svg" alt="Renewals before they bill: a captured run" width="470">

Anything renewing in the next 30 days is flagged with its date.

<br clear="all">

<h3>What one job really costs</h3>

<img align="right" src="assets/row-4.svg" alt="What one job really costs: quoted from the worked example" width="470">

The bill divided by real use, next to last month, with the likely reason it moved.

<br clear="all">

**What it won't do:** spend decisions or runway (use the [Chief Financial Officer Agent](https://github.com/bhaweshtibrewal/chief-financial-officer-agent)), cloud allowances (use the [Cloud Cost Controller Agent](https://github.com/bhaweshtibrewal/cloud-cost-controller-agent)) or finding forgotten subscriptions in a bank export (use the [Operations Manager Agent](https://github.com/bhaweshtibrewal/operations-manager-agent)).

<details>
<summary><b>Everything it does, in full</b></summary>

<h3>Who owes you money, checked against the bank</h3>

Give it your invoice list and a bank export. Part of a captured run of `who_owes_me.py` on invented files:

```text
$ python3 who_owes_me.py invoices.csv payments.csv --country uk --today 2026-12-31
LATE: 5,600.00 GBP on 3 invoices. Largest first:
  INV-1041  Company B Ltd  2,000.00 GBP  60 days late (400.00 of 2,400.00 came in)
      law adds: 38.63 GBP interest and a fixed 70 GBP (11.75% a year, 60 days)

PAID TOO MUCH or twice. Tell them before they find out:
  INV-1046  Company F  350.00 GBP too much, 2 payments (payments.csv line 6, payments.csv line 7)

LOOK before you chase: the same amount came in, but no name or number fits:
  INV-1045  Company E  480.00 GBP  = payments.csv line 5, 2026-12-14
  Not in the LATE sum: 480.00 GBP on 1 invoice, until you know.
```

`--messages` prints the next message for each customer. It writes none when money with no owner could be that invoice: it names the
bank line to look at first. `--checked 101` gives the message back after you have looked, `--withheld 10` settles tax your customers keep back. Rates for the UK, India and 26 EU countries, with sources and dates.

The skill turns your coding agent into a finance manager for one founder or a small company. It:

0. Matches invoices to the bank: late, short, part, double and unknown payments, cheques that came back, tax withheld, card payouts, what the law adds and the next message.

1. Builds a vendor ledger: plan, quoted limits, usage, monthly cost, renewal date and account holder, each dated.
2. Reads usage against limits and warns when less than 20 percent is left.
3. Measures what one unit of work in your product really costs, with sample sizes.
4. Closes the month: bills, receipts, usage at month end and open unknowns.
5. Keeps a renewals list with 30 days of notice.
6. Sends you to the Operations Manager Agent for subscriptions nobody listed.
7. Checks the ledger with `scripts/ledger_check.py`: room left, 80 percent warnings, stale rows, renewals, unused seats
   and tools where annual billing is cheaper. Records currency and tax for the accountant.
8. **Self-setup.** It works first and offers to save your answers in `.crew/finance-manager-agent.md` after (never a secret, never over your edits).

It never buys, upgrades or cancels anything. The references folder holds the ledger template (Markdown and CSV), the usage and
close templates, a checklist of commonly missed vendor limits and a worked example.

</details>

<details>
<summary><b>Repeat the runs on this page</b></summary>

Every terminal on this page is a captured run of the files in this repo. Nothing in it was edited, long lines are only
wrapped. To repeat them:

```bash
git clone https://github.com/bhaweshtibrewal/finance-manager-agent
cd finance-manager-agent/examples
python3 ../skills/finance-manager-agent/scripts/who_owes_me.py invoices.csv payments.csv --country uk --today 2026-12-31 | tail -n +5 | head -16
python3 ../skills/finance-manager-agent/scripts/ledger_check.py seats.csv --today 2026-03-10
python3 ../skills/finance-manager-agent/scripts/ledger_check.py renewals.csv --today 2026-03-10
python3 ../skills/finance-manager-agent/scripts/who_owes_me.py bills.csv cheque.csv --today 2026-10-01 | grep -e A-12 -e ^CAME
```

</details>

## Quick install

```bash
npx skills add bhaweshtibrewal/finance-manager-agent
```

It works in any AI assistant or agent that loads the open Agent Skills format. The routes are under [Use it with](#use-it-with). Every install route is under [Install](#install).

## Use it over MCP

Load this agent, or the whole AI crew, into any AI assistant or agent that speaks MCP with the free local MCP server [bhaweshtibrewal-crew](https://github.com/bhaweshtibrewal/bhaweshtibrewal-crew).
It runs on your own machine and checks every file against the hub catalogue.

```bash
# this agent only
npx -y bhaweshtibrewal-crew --only finance-manager-agent
# the whole crew
npx -y bhaweshtibrewal-crew
```

Add the line as an MCP server in your assistant's settings. Setup lines for each kind of client are in the [MCP server README](https://github.com/bhaweshtibrewal/bhaweshtibrewal-crew#readme).

<details>
<summary><b>First run, how it works and the rules it follows</b></summary>

## First run

The skill works first and sets up later. It asks for two files and your country. After the first result it can save your answers
in `.crew/finance-manager-agent.md`, next to `.crew/profile.md` (shared by every crew member), when you agree. Say "reconfigure" later to
change them. No secrets are stored, only environment variable names.

## How it works

1. The skill is one folder: `skills/finance-manager-agent/SKILL.md` plus reference files that load only when a step needs them and two standard-library scripts.
2. The agent loads it when a request matches the skill's description, or when it is asked for by name.
3. It follows the written workflow step by step and asks only for what is missing.
4. The skill is plain Markdown plus small standard-library Python scripts: no binary, no background process and no account.

## Rules it follows

From `SKILL.md`, word for word:

- Read only. You never send a message, pay, buy, upgrade or cancel.
- Bank lines are named by file and line. Never repeat card numbers, account numbers or the text of a private payment.
- A figure carries its source and date. An unknown stays unknown.
- Late payment law is general information. The contract comes first and a lawyer checks a real claim.
- No threat you will not carry out. No message to a customer whose complaint is open.
- Keep receipts that show the vendor's tax number and the tax charged. Short, plain sentences.

</details>

<details>
<summary><b>When to use it and example prompts</b></summary>

## When to use it

The skill loads when a request looks like one of these:

- "Who owes me money? Here are my invoices and my bank export."
- "This customer is 40 days late. What do I write?"
- "Build a list of every tool we pay for or depend on, with limits and usage."
- "Are we close to any free-tier limit?"
- "Close last month: bills, usage and receipts."
- "What does one job in our product really cost?"
- "Which renewals are coming up?"
- "Are we paying for seats nobody uses?"

## Example prompts

```text
Build our vendor ledger from these accounts: hosting, database, email and job runner.
Read usage against every free-tier limit and tell me what is above 80 percent.
Close November: here are the bills. Add unit cost per run.
Here are my invoices and the bank export. Who has not paid and what do I send them?
```

</details>

<details>
<summary><b>Use it with any AI assistant or agent</b></summary>

## Use it with

Finance Manager Agent is one folder in the open Agent Skills format (`skills/finance-manager-agent/SKILL.md`), so any AI assistant or agent that loads that format can use it as a skill. This repo's CI checks the format with the Agent Skills validator.

| Where you work | How to add it |
| --- | --- |
| A coding agent that loads skills | Copy `skills/finance-manager-agent/` into `.agents/skills/` in the project or `~/.agents/skills/` for every project, or into the skills folder your agent's docs name |
| An assistant with a plugin marketplace | `/plugin marketplace add bhaweshtibrewal/ai-agents` then `/plugin install finance-manager-agent@bhaweshtibrewal` |
| A chat assistant that takes skill uploads | Upload the folder, a `.zip` of it (ready on the [latest release](https://github.com/bhaweshtibrewal/finance-manager-agent/releases/latest)) or `SKILL.md` as a skill, with code execution on where it asks |
| A chat assistant without skills | Add `SKILL.md` to a project and ask it to follow the file |
| Any assistant that speaks MCP | Add `npx -y bhaweshtibrewal-crew --only finance-manager-agent` as an MCP server |
| A local agent on a local model | Copy the folder into the agent's skills folder, the same way as a coding agent |
| Any other agent | Point it at `AGENTS.md`, or paste `SKILL.md` into its instructions |

One copy into the shared `.agents/skills/` folder serves every agent that reads it:

```bash
git clone https://github.com/bhaweshtibrewal/finance-manager-agent
mkdir -p ~/.agents/skills && cp -R finance-manager-agent/skills/finance-manager-agent ~/.agents/skills/
```

Helper scripts run only where the agent can run code. Some hosted assistants give them no internet access.

</details>

<details>
<summary><b>FAQ</b></summary>

## FAQ

### What is Finance Manager Agent?

Finance Manager Agent is a free, open-source AI agent skill published as part of Bhawesh Tibrewal's AI Crew. It matches your invoices to the bank, shows who has not paid and prepares the next message. It also checks limits, renewals and seats, measures the cost of one job and closes the month read-only.

### Does Finance Manager Agent work with my AI assistant?

Yes. Finance Manager Agent is a skill in the open Agent Skills format, so any AI assistant or agent that loads `SKILL.md` folders can use it: coding agents, chat assistants that take skill uploads and local agents. One that does not load skills can follow `AGENTS.md`. Every route is under [Use it with](#use-it-with).

### Can Finance Manager Agent run with a local model?

Yes, through any local agent that loads skills. Copy the folder into `~/.agents/skills/` (or the folder that agent's docs name), then start the agent on a local model.

### How is Finance Manager Agent installed?

Run `npx skills add bhaweshtibrewal/finance-manager-agent`. The other routes are under [Install](#install): a plugin marketplace, a manual copy or `AGENTS.md`.

### Is Finance Manager Agent free?

Yes. It is licensed under Apache-2.0, so it can be used, changed and shared, in commercial work too.

</details>

<details>
<summary><b>Every install route</b></summary>

## Install

### 1. From the crew marketplace (all agents)

```text
/plugin marketplace add bhaweshtibrewal/ai-agents
/plugin install finance-manager-agent@bhaweshtibrewal
```

### 2. From this repo alone

```text
/plugin marketplace add bhaweshtibrewal/finance-manager-agent
/plugin install finance-manager-agent@finance-manager-agent
```

### 3. `npx skills add`

```bash
npx skills add bhaweshtibrewal/finance-manager-agent
```

### 4. Manual copy

```bash
git clone https://github.com/bhaweshtibrewal/finance-manager-agent
cp -R finance-manager-agent/skills/finance-manager-agent ~/.agents/skills/
```

For one project only, copy into `<project>/.agents/skills/` instead. An agent that reads skills from another folder names it in its docs.

### 5. Any other AI assistant or agent

Copy `skills/finance-manager-agent/` into `.agents/skills/` (one project) or `~/.agents/skills/` (all projects). The routes are
under [Use it with](#use-it-with). An agent that does not load skills can follow `AGENTS.md`.

Installer commands change between versions. If one fails, check it against your tool's docs.

</details>

<details>
<summary><b>Repo layout and checks</b></summary>

## Repo layout

```text
skills/finance-manager-agent/SKILL.md          the workflow (Agent Skills format)
AGENTS.md                         the same workflow for other agents
tools/check_repo.py               lint: leaks, ids, contact details, house style
.claude-plugin/plugin.json        plugin manifest
.claude-plugin/marketplace.json   single-plugin marketplace
.github/workflows/check.yml       CI: lint, skill format check, gitleaks
CHANGELOG.md                      release notes
assets/                           header, demo and social preview images
llms.txt                          a short map of this repo for coding agents
CITATION.cff                      how to cite this repo
.github/repo-meta.json            GitHub description and topics
```

## Checking the repo

```bash
export CHECK_BANNED_WORDS=path/to/banned-words.txt   # your own private list, one word per line, never committed
python3 tools/check_repo.py --generic   # --generic: the video-study checks (post ids, view counts, captions) are off
gitleaks detect --source .
pip install skills-ref && agentskills validate skills/finance-manager-agent   # the skills-ref package installs agentskills
```

In CI the word list comes from the `CHECK_BANNED_WORDS` repo secret (the words themselves, one per line) and the
allow list from the `CHECK_ALLOW_PATTERNS` repo secret (one pattern per line).

</details>

<details>
<summary><b>More</b></summary>

## What the scripts do not see

`who_owes_me.py`: It does not see cash, payments to another account, credit notes or what was agreed in a mail (a discount, a later day, a complaint). When the payer's name differs from the invoice it only asks (LOOK or LOOK FIRST) and never counts the invoice as paid.
A cut or short name with the right sum counts as paid and is listed for a quick look. Who paid by card stands only in the list of the card service: give it as one more bank file.
A list of bills you have to pay is named as one and not read. Interest is counted on what is open on the last day of the export or on `--today`. EU rates are in the table until 31 December 2026, later days are named and not counted.

`ledger_check.py`: It does not see a vendor that is not in the ledger, or whether a number you typed is true.
It does not convert units or currencies, and it refuses a decimal comma (1,5) instead of guessing.

</details>

## Make this agent better

Did it get something wrong? You can help from your browser. No terminal and no setup.

- **Tell us what went wrong:** [open the form](https://github.com/bhaweshtibrewal/finance-manager-agent/issues/new?template=agent-got-it-wrong.yml&agent=Finance%20Manager%20Agent). It asks three things: what you asked, what came back and what you expected.
- **Fix the words yourself:** [open this agent's text](https://github.com/bhaweshtibrewal/finance-manager-agent/edit/main/skills/finance-manager-agent/SKILL.md), change it and press the green button. GitHub makes
  your own copy and the pull request.
- **Suggest an agent we do not have:** [open the form](https://github.com/bhaweshtibrewal/ai-agents/issues/new?template=request-an-agent.yml).

Every report gets an answer or a fix within 15 days. [How it works, in one page](https://github.com/bhaweshtibrewal/ai-agents/blob/main/CONTRIBUTING.md).

## About the maker

Built by **Bhawesh Tibrewal**, an AI entrepreneur helping the world adapt to AI. His ventures:

- **[Xtarvrse](https://xtarvrse.com)**: starts and runs AI companies, one for each problem people face with AI.
- **[Quayutec](https://quayutec.com)**: one room where AI agents, tools and people work together.
- **[Xtarwall](https://xtarwall.com)**: agentic security for everything you ship.

Want help getting more from this skill, or a version tuned to your team? Connect with Bhawesh on
[LinkedIn](https://www.linkedin.com/in/bhaweshtibrewal), [GitHub](https://github.com/bhaweshtibrewal) or
[bhaweshtibrewal.com](https://bhaweshtibrewal.com).

## Licence

Apache License 2.0. See `LICENSE` and `NOTICE`. To cite this repo, use `CITATION.cff`.

Finance Manager Agent, Copyright 2026 Bhawesh Tibrewal.

> **See every agent in Bhawesh Tibrewal's AI Crew:** [the crew hub](https://github.com/bhaweshtibrewal/ai-agents) · [the website with every agent](https://bhaweshtibrewal.com/ai-agents/)
