#!/usr/bin/env python3
"""Match your invoices to your bank export: who has not paid, who paid short, what late payment law adds.
Reads only, standard library, no network.

usage: who_owes_me.py invoices.csv bank.csv [more-bank.csv] [--country uk] [--today 2026-12-31]
                      [--dates dmy|mdy] [--messages]

invoices.csv  number, customer, amount, due (or date, then 30 days are added). Optional: currency, country, type
              (business, public, consumer), asked (how many times you already wrote) and hold (yes = the customer
              disputes it, so it is not chased)
bank.csv      any export with a date, a description and an amount or a money-in column
--country     your law, for invoices with no country column: an EU country, uk or india
--messages    print the message to send to each customer, all overdue invoices in one

A payment counts as PAID when the invoice number or the customer's name is in the bank line and the amount fits. The
same amount with no name is only LOOK: you decide. Bank lines are named by file and line, their text is never printed.
It does NOT see cash, payments to another account, credit notes or a payer whose name differs from your invoice.
Interest is counted on what is still open today, so after a part payment the real figure is a little higher.
Exit code: 0 nothing overdue, 1 something is overdue or needs a look, 2 the files could not be read.
"""
import argparse
import csv
import datetime as dt
import io
import itertools
import os
import re
import sys

BANK = {"date": ("date", "transaction date", "trans date", "posting date", "posted date", "booking date", "completed date",
                 "date completed (utc)", "value date", "started date", "created (utc)"),
        "text": ("description", "payee", "payer", "name", "narrative", "narration", "details", "transaction details", "counterparty",
                 "reference", "memo", "particulars", "merchant"),
        "amount": ("amount", "transaction amount", "amount (gbp)", "amount (usd)", "amount (eur)", "amount (inr)", "value"),
        "in": ("credit", "credit amount", "money in", "paid in", "deposit", "deposits", "deposit amt."),
        "currency": ("currency", "ccy", "payment currency")}
INVOICE = {"number": ("number", "invoice", "invoice number", "invoice no", "invoice no.", "invoice id", "id", "no", "no."),
           "customer": ("customer", "client", "customer name", "company", "bill to", "name"),
           "amount": ("amount", "total", "amount due", "invoice total", "gross", "balance"),
           "due": ("due", "due date", "date due", "payment due"), "date": ("date", "invoice date", "issued", "issue date"),
           "currency": ("currency", "ccy"), "country": ("country", "law"), "type": ("type", "customer type"),
           "hold": ("hold", "disputed", "dispute"), "asked": ("asked", "reminders", "reminders sent", "times asked")}
NOISE = set("ltd limited inc llc llp gmbh bv ag sa sas srl oy ab pvt private plc corp co company the and group of".split())
FEE = 0.05  # a payment up to 5% short is read as "maybe a bank or card fee". A rule of thumb
YES, NO = ("yes", "y", "x", "true", "1"), ("", "no", "n", "false", "0")


def fail(message):
    print(f"who_owes_me: {message}", file=sys.stderr)
    raise SystemExit(2)


def read_table(path, wanted, required):
    try:
        with open(path, "rb") as fh:
            raw = fh.read()
    except OSError as err:
        fail(f"cannot open {path}: {err.strerror}")
    text = None
    for enc in ["utf-16"] if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else ["utf-8-sig", "cp1252"]:
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        fail(f"{path} is not a text file. Save it as CSV first")
    lines = [x for x in text.splitlines() if x.strip()]
    if not lines:
        fail(f"{path} is empty")
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=max(",;\t", key=lines[0].count))
    cols, rows = None, []
    for row in reader:
        if not any(c.strip() for c in row):
            continue
        if cols is None:
            names = [" ".join(c.strip().lower().replace("_", " ").split()) for c in row]
            cols = {f: next(names.index(o) for o in opts if o in names) for f, opts in wanted.items() if any(o in names for o in opts)}
            missing = [" or ".join(r) for r in required if not any(f in cols for f in r)]
            if missing:
                fail(f"{path} has no column for: {', '.join(missing)}. The header read was: {', '.join(names)[:120]}")
            continue
        out = {f: (row[i].strip() if i < len(row) else "") for f, i in cols.items()}
        out["at"] = f"{os.path.basename(path)} line {reader.line_num}"
        rows.append(out)
    if not rows:
        fail(f"{path} has a header but no rows, so nothing was checked")
    return rows


def money(value):
    """A number from 1,234.50, 1.234,50, (12.00) or -$5. None when it is not one. 1,5 and 1.234,5 have a decimal comma."""
    text = re.sub(r"(?i)\b(?:usd|eur|gbp|inr|aud|cad|rs)\b\.?|[\s$€£₹']", "", value or "")
    minus = text.startswith(("(", "-")) or text.endswith("-")
    text = text.strip("()+-")
    if re.fullmatch(r"\d{1,3}(\.\d{3})+,\d{1,2}|\d+,\d{1,2}", text):
        text = text.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(,\d{2,3})*(\.\d+)?|\d+(\.\d+)?|\.\d+", text):
        text = text.replace(",", "")
    else:
        return None
    return -float(text) if minus else float(text)


def read_dates(rows, field, order, where):
    """Fill row[field + '_day']. A file of dates that can be read two ways stops the run."""
    parts = []
    for row in rows:
        text = re.split(r"[ T]\d{1,2}:", row.get(field, ""))[0].strip().rstrip(",")
        day = None
        m = re.fullmatch(r"(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4}|\d{2})", text)
        if m:
            parts.append((row, int(m[1]), int(m[2]), int(m[3]) + (2000 if len(m[3]) == 2 else 0)))
        for style in () if m else ("%Y-%m-%d", "%Y/%m/%d", "%d %b %Y", "%d %B %Y", "%b %d, %Y", "%B %d, %Y", "%d-%b-%Y", "%d-%b-%y"):
            try:
                day = dt.datetime.strptime(text, style).date()
                break
            except ValueError:
                pass
        row[field + "_day"] = day
    if parts and order is None:
        first, second = max(p[1] for p in parts), max(p[2] for p in parts)
        order = "dmy" if first > 12 >= second else "mdy" if second > 12 >= first else None
        if order is None:
            fail(f"dates like 03/04/2026 in {where} can be read two ways. Run again with --dates dmy (3 April) or --dates mdy (March 4)")
    for row, one, two, year in parts:
        try:
            row[field + "_day"] = dt.date(year, two, one) if order == "dmy" else dt.date(year, one, two)
        except ValueError:
            pass


def squash(text):
    return re.sub(r"[^a-z0-9]", "", text.lower())


def names_it(customer, text):
    """The customer's own words (not Ltd or GmbH) stand in the bank line, in order."""
    words = [w for w in re.findall(r"\w+", customer.lower()) if w not in NOISE]
    return bool(words) and re.search(r"\b" + r"\W+".join(map(re.escape, words)) + r"\b", text.lower()) is not None


def number_in(number, text):
    """INV-0042 is found in 'inv 0042' and 'INV0042', never inside a longer number such as 90042 or 00421."""
    bits = re.findall(r"[a-z]+|\d+", number.lower())
    if not any(len(b) >= 3 and b.isdigit() for b in bits) and len(squash(number)) < 5:
        return False  # "7" or "A1" would match by accident
    return re.search(r"(?<![a-z0-9])" + r"[^a-z0-9]*".join(map(re.escape, bits)) + r"(?!\d)", text.lower()) is not None


def match(invoices, credits):
    """Give each invoice its payments. Strongest proof first, each payment is used once."""
    for i in invoices:
        i["paid"], i["how"], i["maybe"] = [], "", None
    free = list(credits)

    def left(i):
        return round(i["sum"] - sum(p["sum"] for p in i["paid"]), 2)

    def ok(i, p):
        return not (i.get("currency") and p.get("currency")) or i["currency"].upper() == p["currency"].upper()

    def take(i, p, how):
        i["paid"].append(p)
        i["how"] = how
        free.remove(p)
    for p in list(free):  # the number is in the bank line
        hits = [i for i in invoices if ok(i, p) and number_in(i["number"], p["text"])]
        if len(hits) == 1:
            take(hits[0], p, "number")
        elif len(hits) > 1 and abs(sum(left(i) for i in hits) - p["sum"]) < 0.01:
            free.remove(p)
            for i in hits:
                i["paid"].append({**p, "sum": left(i)})
                i["how"] = "number"
    for p in list(free):  # the name is in the bank line and the amount is one invoice, or two to four together
        mine = sorted((i for i in invoices if ok(i, p) and left(i) > 0 and names_it(i["customer"], p["text"]) and i["from"] <= p["date_day"]),
                      key=lambda i: i["due_day"])
        exact = [i for i in mine if abs(left(i) - p["sum"]) < 0.01]
        if exact:
            take(exact[0], p, "name and amount")
            continue
        groups = [g for n in (2, 3, 4) for g in itertools.combinations(mine[:12], n) if abs(sum(map(left, g)) - p["sum"]) < 0.01]
        if len(groups) == 1:
            free.remove(p)
            for i in groups[0]:
                i["paid"].append({**p, "sum": left(i)})
                i["how"] = "name, several in one payment"
            continue
        near = [i for i in mine if 0 < left(i) - p["sum"] <= FEE * i["sum"]]
        if len(near) == 1:
            take(near[0], p, "name")
        elif mine:
            p["who"] = mine[0]["customer"]
    for p in free:  # only the amount fits
        same = [i for i in invoices if ok(i, p) and not i["paid"] and not i["maybe"] and abs(i["sum"] - p["sum"]) < 0.01 and i["from"] <= p["date_day"]]
        if same:
            same[0]["maybe"] = p
    return free


def load_rates():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "references", "late-payment-rates.csv")
    with open(path, encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def law_adds(owed, due, today, place, rates):
    """(interest, fixed sum text, days counted, days with no rate in the table, rate text). None: no table for the place."""
    mine = [r for r in rates if r["place"] == place]
    if not mine:
        return None
    late_from, days, total, used = due + dt.timedelta(days=1), 0, owed, []
    if place == "uk":  # one rate for the whole time: the one of the half-year in which the debt became late
        r = next((r for r in mine if r["from"] <= late_from.isoformat() <= r["to"]), None)
        spans = [(r, late_from, today)] if r else []
    else:
        spans = [(r, max(late_from, dt.date.fromisoformat(r["from"])), min(today, dt.date.fromisoformat(r["to"]))) for r in mine]
    for r, a, b in spans:
        n = (b - a).days + 1
        if n > 0:
            rate = float(r["rate"]) / 100
            total = total * (1 + rate / 12) ** (n / 30.4375) if place == "india" else total + owed * rate / 365 * n
            days += n
            used.append(r["rate"] + "%")
    fixed = mine[0]["fixed"]
    if fixed == "uk":
        fixed = f"{40 if owed < 1000 else 70 if owed < 10000 else 100} GBP"
    return total - owed, fixed, days, (today - due).days - days, " then ".join(used)


def cash(x):
    return f"{x:,.2f}"


MESSAGES = (  # days late, name, text
    (1, "1 friendly", "Subject: {numbers}\n\nHi [first name],\n\n{list}\n\n{was} due and I cannot see {rest} yet. Is it on its way? If something on the "
     "invoice is wrong, tell me and I fix it today.\n\nBank details are on the invoice. Please put {ref} in the reference."),
    (8, "2 a date", "Subject: {numbers}: which day will it be paid?\n\nHi [first name],\n\n{list}\n\nThis is still open. Which day will it be paid? One line with the "
     "date is enough. If somebody else approves payments, who is it? I write to them directly."),
    (15, "3 the law", "Subject: {numbers}: {days} days late\n\nHi [first name],\n\n{list}\n\n{law}I would rather have the invoice paid than add to it. If it arrives by "
     "[day, 5 working days from now], I leave the extra out.\n\nIf cash is tight, offer me two dates and two amounts today."),
    (31, "4 last step", "Subject: Final reminder: {numbers}\n\nHi [first name],\n\n{list}\n\nI have written several times and have no date from you. If {full} "
     "is not here by [day, 7 days from now], I [pause the work / close the access] and take the next formal step.{law2}\n\nYou can still stop this with one "
     "payment, or with two dates in writing."))


def line_for(i, currency):
    """The invoice in a message. After a part payment it says what came in, or the customer thinks you missed it."""
    due = f"due {i['due_day'].day} {i['due_day']:%B %Y}"
    if not i["paid"]:
        return f"{i['number']}: {cash(i['left'])}{currency}, {due}"
    day = max(p["date_day"] for p in i["paid"])
    when = f"on {day.day} {day:%B %Y}"
    return (f"{i['number']}: {cash(i['left'])}{currency} of {cash(i['sum'])} is still open, {due}. {cash(sum(p['sum'] for p in i['paid']))} came in"
            + (f" {when}" if len(i["paid"]) == 1 else f", the last of it {when}") + ", thank you.")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("invoices")
    ap.add_argument("bank", nargs="+")
    ap.add_argument("--country", default="")
    ap.add_argument("--today", default="")
    ap.add_argument("--dates", choices=("dmy", "mdy"))
    ap.add_argument("--messages", action="store_true")
    a = ap.parse_args(argv)
    try:
        today = dt.date.fromisoformat(a.today) if a.today else dt.date.today()
    except ValueError:
        fail(f"--today {a.today!r} is not a date like 2026-12-31")
    rates = load_rates()
    places = {r["place"] for r in rates}
    invoices = read_table(a.invoices, INVOICE, (("number",), ("customer",), ("amount",), ("due", "date")))
    credits, unread, outs = [], [], 0
    for path in a.bank:
        rows = read_table(path, BANK, (("date",), ("text",), ("amount", "in")))
        read_dates(rows, "date", a.dates, path)
        for r in rows:
            v = money(r.get("in") or r.get("amount") or "")
            if "in" in r and not r["in"]:
                v = 0.0
            if v is None or r["date_day"] is None:
                unread.append(f"{r['at']}: the {'amount' if v is None else 'date'} could not be read")
            elif v > 0:
                credits.append({**r, "sum": v})
            else:
                outs += 1
    if not credits:
        fail("no money coming in was found in the bank export. Is it the right account, and are payments in shown as positive numbers?")
    read_dates(invoices, "due", a.dates, a.invoices)
    read_dates(invoices, "date", a.dates, a.invoices)
    good, seen = [], {}
    for i in invoices:
        i["sum"] = money(i["amount"])
        i["place"] = (i.get("country") or a.country).strip().lower()
        i["place"] = {"gb": "uk", "united kingdom": "uk", "the netherlands": "netherlands", "czech republic": "czechia"}.get(i["place"], i["place"])
        guess = i["due_day"] is None and not i.get("due") and i["date_day"] is not None
        if guess:
            i["due_day"] = i["date_day"] + dt.timedelta(days=45 if i["place"] == "india" else 30)
        if i["sum"] is None or i["sum"] <= 0 or i["due_day"] is None or not i["number"]:
            unread.append(f"{i['at']}: invoice {i['number'] or 'with no number'} has no readable " +
                          ("amount above 0" if i["sum"] is None or i["sum"] <= 0 else "due date" if i["due_day"] is None else "number"))
            continue
        if squash(i["number"]) in seen:
            unread.append(f"{i['at']}: invoice number {i['number']} is there twice (first on {seen[squash(i['number'])]}), second one not counted")
            continue
        seen[squash(i["number"])] = i["at"]
        hold = i.get("hold", "").lower()
        if hold not in YES + NO:
            unread.append(f"{i['at']}: hold says {hold!r}, read as yes so nobody is chased by mistake")
        asked = i.get("asked", "")
        if asked and not asked.isdigit():
            unread.append(f"{i['at']}: asked says {asked!r}, not a number. Read as 0")
        i["asked"] = int(asked) if asked.isdigit() else 0
        i["held"], i["guess"] = hold not in NO, guess
        i["from"] = i["date_day"] or dt.date.min
        good.append(i)
    if not good:
        fail("no invoice could be read:\n  " + "\n  ".join(unread))
    free = match(good, credits)
    late, soon, short, over, paid, look = [], [], [], [], [], []
    for i in good:
        got = round(sum(p["sum"] for p in i["paid"]), 2)
        i["left"], i["late"] = round(i["sum"] - got, 2), (today - i["due_day"]).days
        if i["left"] < 0:
            over.append(i)
        elif i["left"] == 0:
            paid.append(i)
        elif i["paid"] and i["left"] <= FEE * i["sum"]:
            short.append(i)
        elif i["maybe"]:
            look.append(i)
        elif i["late"] > 0:
            late.append(i)
        else:
            soon.append(i)

    def cur(i):
        return (" " + i["currency"].upper()) if i.get("currency") else ""

    def total(rows):
        sums = {}
        for i in rows:
            sums[cur(i)] = sums.get(cur(i), 0) + i["left"]
        return " + ".join(cash(v) + c for c, v in sorted(sums.items())) or "0"
    last = max(p["date_day"] for p in credits)
    def n(count, word):
        return f"{count} {word}{'' if count == 1 else 's'}"
    print(f"{n(len(good), 'invoice')}, {n(len(credits), 'payment')} in, {n(outs, 'line')} of money out left alone. Last payment in: {last}.")
    if (today - last).days > 7:
        print(f"CAREFUL: the bank export ends {(today - last).days} days ago. Get a fresh one before you write to anybody.")
    print(f"\nLATE: {total(late)} on {n(len(late), 'invoice')}" + (". Largest first:" if late else ""))
    for i in sorted(late, key=lambda i: -i["left"]):
        part = f" ({cash(sum(p['sum'] for p in i['paid']))} of {cash(i['sum'])} came in)" if i["paid"] else ""
        print(f"  {i['number']}  {i['customer']}  {cash(i['left'])}{cur(i)}  {i['late']} days late{part}" + ("  ON HOLD, do not chase" if i["held"] else "") +
              ("  due date assumed: none on the invoice" if i["guess"] else ""))
        i["law"] = ""
        kind = i.get("type", "").strip().lower()
        if kind in ("consumer", "private", "person"):
            print("      law: a private person, so no statutory interest between businesses. Your contract decides")
        elif i["place"]:
            r = law_adds(i["left"], i["due_day"], today, i["place"], rates)
            if r is None:
                print(f"      law: no rate for {i['place']!r} in the table. Your contract decides, ask locally")
            elif not r[2]:
                print(f"      law: no rate in the table for these days ({i['late']} days). Look it up before you name a sum")
            else:
                gap = f", {r[3]} earlier or later days not counted: no rate in the table" if r[3] else ""
                i["law"] = f"{cash(r[0])}{cur(i)} interest" + (f" and a fixed {r[1]}" if r[1] else "")
                print(f"      law adds: {i['law']} ({r[4]} a year, {r[2]} days{gap})" +
                      (". Only with a Udyam registration" if i["place"] == "india" else ""))
    if not a.country and not any(i["place"] for i in late) and late:
        print("  Add --country (uk, india or an EU country) to see what the law lets you add.")
    if short:
        print("\nPAID SHORT, maybe a bank or card fee. Ask once, or book it as a fee:")
        for i in short:
            print(f"  {i['number']}  {i['customer']}  {cash(i['left'])}{cur(i)} missing of {cash(i['sum'])}")
    if over:
        print("\nPAID TOO MUCH or twice. Tell them before they find out:")
        for i in over:
            print(f"  {i['number']}  {i['customer']}  {cash(-i['left'])}{cur(i)} too much, {len(i['paid'])} payments ({', '.join(p['at'] for p in i['paid'])})")
    if look:
        print("\nLOOK before you chase: the same amount came in, but no name or number fits:")
        for i in look:
            print(f"  {i['number']}  {i['customer']}  {cash(i['sum'])}{cur(i)}  = {i['maybe']['at']}, {i['maybe']['date_day']}")
    taken = {id(i["maybe"]) for i in good if i["maybe"]}
    rest = [p for p in free if id(p) not in taken]
    if rest:
        print(f"\nMONEY IN WITH NO INVOICE: {cash(sum(p['sum'] for p in rest))} in {n(len(rest), 'payment')}. Your accountant will ask what each one is:")
        for p in rest[:20]:
            print(f"  {p['date_day']}  {cash(p['sum'])}  {p['at']}" + (f"  (from {p['who']}, fits none of their open invoices)" if p.get("who") else ""))
        if len(rest) > 20:
            print(f"  and {len(rest) - 20} more")
    print(f"\nNot due yet: {total(soon)} on {n(len(soon), 'invoice')}. Paid in full: {len(paid)}.")
    if unread:
        print(f"\nNOT CHECKED ({len(unread)}):\n  " + "\n  ".join(unread))
    if a.messages:
        if not any("asked" in i and i["asked"] for i in late):
            print("\nNo invoice says how often you asked, so everybody gets the first message. Keep the count in a column called asked.")
        groups = {}
        for i in late:
            if not i["held"]:
                groups.setdefault(i["customer"].lower(), []).append(i)
        for rows in sorted(groups.values(), key=lambda g: -max(i["late"] for i in g)):
            rows.sort(key=lambda i: i["due_day"])
            days = rows[0]["late"]
            step = [m for n, m in enumerate(MESSAGES) if n == 0 or (days >= m[0] and n <= max(i["asked"] for i in rows))][-1]
            laws = "; ".join(f"{i['number']}: {i['law']}" for i in rows if i["law"])
            law = f"The law lets me add this for late payment ({laws}). " if laws else ""
            print(f"\n--- {rows[0]['customer']}, message {step[1]} ---")
            print(step[2].format(numbers=", ".join(i["number"] for i in rows) if len(rows) < 4 else f"{len(rows)} open invoices", days=days,
                                 ref="the invoice number" if len(rows) == 1 else "the invoice numbers",
                                 was="It was" if len(rows) == 1 else "They were", law=law, law2=" " + law.strip() if law else "",
                                 rest="the rest" if any(i["paid"] for i in rows) else "the payment", full="the rest" if any(i["paid"] for i in rows) else "the full amount",
                                 list="\n".join(line_for(i, cur(i)) for i in rows)))
    return 1 if late or look or short or over or unread else 0


if __name__ == "__main__":
    sys.exit(main())
