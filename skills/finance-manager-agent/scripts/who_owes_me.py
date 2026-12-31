#!/usr/bin/env python3
"""Match your invoices to your bank export: who has not paid, who paid short, what late payment law adds.
Reads only, standard library, no network.

usage: who_owes_me.py invoices.csv bank.csv [more-bank.csv] [--country uk] [--today 2026-12-31]
                      [--dates dmy|mdy] [--messages]

invoices.csv  number, customer, amount, due (or date and "pay within days", without it 30 days are added). The header
              may be in another language: nr, kunde, to, betrag, montant, chf, faktura. Optional: currency, country, type
              (business, public, consumer), asked (how many times you already wrote) and hold (yes = the customer
              disputes it, so it is not chased)
bank.csv      any export with a date, a description and an amount or a money-in column
--country     your law, for invoices with no country column: an EU country, uk or india
--today       the day to count from. Without it the last day in the bank export counts, never the clock of this computer
--messages    print the message to send to each customer, all overdue invoices in one

A payment counts as PAID when the invoice number or the customer's name is in the bank line and the amount fits. A short
number ("RE 045" for 2026-045) counts when the name or the amount fits too. One payment can settle several invoices.
The same amount with no name is only LOOK: you decide. So is the sum of two to four open invoices of one customer or a line with numbers whose sum does not fit.
Such an invoice is not in the LATE sum. When several fit, the one dated nearer is named first. Without a clear one all are named. The same sum from the same
payer for an invoice that is paid is PAID TWICE? Bank lines are named by file and line, their text is never printed.
A cheque or debit that the bank sent back does not count as a payment: its invoice is open again.
It does NOT see cash, payments to another account or credit notes. A payer whose name differs from your invoice is only a question, never counted as paid.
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
import unicodedata

BANK = {"date": ("date", "transaction date", "trans date", "posting date", "posted date", "booking date", "completed date",
                 "date completed (utc)", "value date", "started date", "created (utc)"),
        "text": ("description", "payee", "payer", "name", "narrative", "narration", "details", "transaction details", "counterparty",
                 "reference", "memo", "particulars", "merchant"),
        "amount": ("amount", "transaction amount", "amount (gbp)", "amount (usd)", "amount (eur)", "amount (inr)", "value"),
        "in": ("credit", "credit amount", "money in", "paid in", "deposit", "deposits", "deposit amt.", "in", "incoming"),
        "out": ("debit", "debit amount", "money out", "paid out", "withdrawal", "withdrawals", "withdrawal amt.", "out", "outgoing"),
        "currency": ("currency", "ccy", "payment currency")}
INVOICE = {"number": ("number", "invoice", "invoice number", "invoice no", "invoice no.", "invoice id", "id", "no", "no."),
           "customer": ("customer", "client", "customer name", "company", "bill to", "name"),
           "amount": ("amount", "total", "amount due", "invoice total", "gross", "balance"),
           "due": ("due", "due date", "date due", "payment due"), "date": ("date", "invoice date", "issued", "issue date"),
           "currency": ("currency", "ccy"), "country": ("country", "law"), "type": ("type", "customer type"),
           "hold": ("hold", "disputed", "dispute"), "asked": ("asked", "reminders", "reminders sent", "times asked")}
# The same columns in German, French, Spanish, Italian, Dutch, Portuguese, Swedish, Danish, Norwegian, Polish and Finnish. No accents: headers are folded.
MORE = {
    "bank": {
        "date": "datum|buchungstag|buchungsdatum|buchung|valutadatum|wertstellung|date operation|date de l'operation|date de valeur|date comptable|fecha|fecha operacion|"
                "fecha valor|data|data operazione|data contabile|data valuta|boekdatum|transactiedatum|data movimento|bokforingsdag|bokforingsdatum|dato|bogforingsdato|data ksiegowania|data operacji|kirjauspaiva|paivays",
        "text": "text|buchungstext|verwendungszweck|auftraggeber|empfanger|zahlungspflichtiger|beguenstigter/zahlungspflichtiger|name zahlungsbeteiligter|libelle|libelle operation|"
                "communication|contrepartie|concepto|descripcion|beneficiario|ordenante|descrizione|causale|omschrijving|naam|naam tegenpartij|naam / omschrijving|mededelingen|descricao|"
                "meddelande|beskrivning|tekst|beskrivelse|tytul|opis|opis operacji|nadawca|kontrahent|selite|viesti|saaja/maksaja",
        "amount": "betrag|umsatz|montant|importe|importo|bedrag|valor|belopp|belob|kwota|maara|summa",
        "in": "gutschrift|haben|abono|abonos|haber|ingreso|ingresos|entrate|accrediti|avere|bij|bijschrijving|credito|insattning|insattningar|ind|inn|uznania|wplywy",
        "out": "belastung|lastschrift|soll|cargo|cargos|debe|gasto|gastos|uscite|addebiti|dare|af|afschrijving|debito|uttag|ud|ut|obciazenia",
        "currency": "wahrung|waehrung|devise|moneda|divisa|moeda|valutakod|munt|waluta"},
    "invoice": {
        "number": "nr|nr.|n|nummer|num|numero|invoice nr|invoice nr.|rechnung|rechnungsnummer|rechnungsnr|rechnungsnr.|rechnung nr|rechnung nr.|rechnungs nr|facture|numero facture|numero de facture|"
                  "n facture|factura|numero factura|numero de factura|n factura|fattura|numero fattura|n fattura|factuur|factuurnummer|factuurnr|fatura|numero fatura|faktura|fakturanummer|fakturanr|"
                  "faktura nr|numer|numer faktury|nr faktury|lasku|laskunumero",
        "customer": "to|billed to|kunde|kundin|kundenname|auftraggeber|empfanger|firma|an|nom|nom du client|destinataire|a|societe|cliente|destinatario|nombre|ragione sociale|klant|klantnaam|kund|"
                    "kundnamn|kundenavn|klient|nabywca|kontrahent|odbiorca|asiakas",
        "amount": "betrag|summe|gesamt|gesamtbetrag|rechnungsbetrag|endbetrag|brutto|bruttobetrag|montant|montant ttc|total ttc|importe|importe total|importo|totale|bedrag|totaal|totaalbedrag|valor|"
                  "valor total|belopp|belob|summa|kwota|kwota brutto|razem|yhteensa",
        "due": "fallig|faellig|fallig am|faellig am|falligkeit|falligkeitsdatum|zahlbar bis|echeance|date d'echeance|date echeance|vencimiento|fecha de vencimiento|scadenza|data scadenza|vervaldatum|"
               "vervaldag|vencimento|data de vencimento|forfallodatum|forfallodag|forfaldsdato|forfallsdato|termin platnosci|erapaiva",
        "date": "datum|rechnungsdatum|vom|date de facture|date facture|fecha|fecha factura|fecha de factura|data|data fattura|factuurdatum|data da fatura|fakturadatum|dato|fakturadato|data wystawienia|paivays|laskupaiva",
        "terms": "pay within days|within days|days to pay|payment terms|payment days|terms|days|net days|zahlungsziel|zahlungsfrist|tage|frist|delai|delai de paiement|jours|plazo|dias|termini|giorni|"
                 "betalingstermijn|betaaltermijn|dagen|prazo|betalningsvillkor|dagar|dage|dni",
        "currency": "wahrung|waehrung|devise|moneda|divisa|moeda|munt|waluta", "country": "land|pays|pais|paese|kraj|maa"}}
for _have, _more in ((BANK, MORE["bank"]), (INVOICE, MORE["invoice"])):
    for _f, _w in _more.items():
        _have[_f] = _have.get(_f, ()) + tuple(_w.split("|"))
NOISE = set("ltd limited inc llc llp gmbh bv ag sa sas srl oy ab pvt private plc corp co company the and group of".split())
FEE = 0.05  # a payment up to 5% short is read as "maybe a bank or card fee". A rule of thumb
COINS = "usd|eur|gbp|inr|zar|aud|cad|nzd|chf|sek|nok|dkk|pln|czk|huf|ron|sgd|hkd|jpy|aed|kes|ngn|ghs|mxn|brl|clp|cop|php|idr|myr|thb|vnd|try|ils"
BACK = re.compile(r"return|bounce|unpaid|dishono|reject|revers|refused|insufficient|\bnsf\b|chargeback|rucklast|rueckl|ruckgabe|nicht eingelost|retour|rejet|impay|"
                  r"devuelt|devoluc|devolvid|insolut|storn|geweigerd|gestorneerd|avvisad|afvist|zwrot|odrzuc|palautettu")  # the bank took a payment back
FEE_MANY = 0.01  # the same for one payment that settles several invoices: closer, because many sums are possible
WORD = r"(?:invoices?|inv|rechnung(?:en)?|rech|re|rg|rn|factures?|facturas?|fact|fatt(?:ura)?|factu(?:ur|ren)|faktura|bill|nr|no|num)"
MANY = 4  # a sum that fits the open invoices in more ways than this proves nothing
NEARER = 10  # days: an invoice is dated clearly nearer to a payment than another one from here on. Both are rules of thumb
BILLS = set("bill|bill no|bill number|supplier|suppliers|supplier name|vendor|vendor name|from|paid|paid to|paid on|pay to|lieferant|kreditor|von|fournisseur|proveedor|fornitore|leverancier|leverandor|leverantor|dostawca|fornecedor|toimittaja".split("|"))
YES, NO = ("yes", "y", "x", "true", "1"), ("", "no", "n", "false", "0")


def fail(message):
    print(f"who_owes_me: {message}", file=sys.stderr)
    raise SystemExit(2)


def guess_columns(names, rows, missing, taken):
    """What the columns with no known name may be, from what stands in them: "whom = customer"."""
    date = re.compile(r"\d{4}-\d\d-\d\d.*|\d{1,2}[/. -]\w{2,9}[/. -]\d{2,4}")
    fits = {"number": lambda v: re.search(r"\d", v) and not date.fullmatch(v), "amount": lambda v: money(v) is not None, "due": date.fullmatch, "date": date.fullmatch,
            "customer": lambda v: re.search(r"[^\W\d_]{3}", v) and not date.fullmatch(v), "text": lambda v: re.search(r"[^\W\d_]{3}", v) and not date.fullmatch(v)}
    out, free = [], [i for i in range(len(names)) if i not in taken]
    for f in missing:
        i = next((i for i in free if (cells := [r[i].strip() for r in rows if i < len(r) and r[i].strip()]) and all(fits[f](c) for c in cells)), None)
        if i is not None:
            free.remove(i)
            out.append(f"{names[i]} = {f}")
    return ", ".join(out)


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
            names = [" ".join(re.sub(r"[_\u00ba\u00b0#:]", " ", fold(c)).split()) for c in row]
            plain = [re.sub(rf"^(.+?)(?: in)? \(?(?:{COINS})\)?$", r"\1", n) for n in names]  # "amount eur"
            coins = [i for i, n in enumerate(names) if re.fullmatch(COINS, n)]  # a column that is only called "chf"
            if coins and "amount" in wanted and not any(n in wanted["amount"] + wanted.get("in", ()) for n in plain):
                if len(coins) > 1:
                    fail(f"{path} has a column for {' and '.join(names[i].upper() for i in coins)}. Put one sum and its currency in each row: amount, currency")
                plain[coins[0]] = "amount"
            cols = {f: next((names if o in names else plain).index(o) for o in opts if o in names + plain)
                    for f, opts in wanted.items() if any(o in names + plain for o in opts)}
            sums = cols.get("amount", cols.get("in"))
            coin = re.search(rf"(?:^|[ (])({COINS})\)?$", names[sums]) if sums is not None and names[sums] != plain[sums] else None
            coin = coin[1].upper() if coin else ""
            texts = [i for i, n in enumerate(names) if n in wanted.get("text", ())]
            missing = [" or ".join(r) for r in required if not any(f in cols for f in r)]
            if missing:
                read = f"The header read was: {', '.join(names)[:120]}"
                if wanted is INVOICE and "customer" not in cols and BILLS & set(names):
                    fail(f"{path} looks like a list of bills to pay, not of invoices you sent. Nobody on it owes you money. {read}. Give the list of the invoices you sent: number, customer, amount, due")
                guess = guess_columns(names, list(itertools.islice(reader, 20)), [r[0] for r in required if not any(f in cols for f in r)], set(cols.values()))
                fail(f"{path} has no column for: {', '.join(missing)}. {read}. " + (f"My guess: {guess}. " if guess else "") + "Rename the column in a copy of the file and run it again")
            continue
        out = {f: (row[i].strip() if i < len(row) else "") for f, i in cols.items()}
        if texts:  # the name and the reference often stand in two columns
            out["text"] = " | ".join(row[i].strip() for i in texts if i < len(row) and row[i].strip())
        if coin and not out.get("currency"):
            out["currency"] = coin
        out["at"] = f"{os.path.basename(path)} line {reader.line_num}"
        rows.append(out)
    if not rows:
        fail(f"{path} has a header but no rows, so nothing was checked")
    return rows


def money(value):
    """A number from 1,234.50, 1.234,50, (12.00) or -$5. None when it is not one. 1,5 and 1.234,5 have a decimal comma."""
    text = re.sub(r"(?i)(?<![a-z])(?:" + COINS + r"|rs|kr|fr|zl)(?![a-z])\.?|[\s$€£₹'’]", "", value or "")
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


def fold(text):
    """Lower case and no accents: a bank writes Cafe for Café."""
    text = text.strip().lower().translate(str.maketrans({"\u00f8": "o", "\u0142": "l", "\u00df": "ss", "\u00e6": "ae"}))
    return "".join(c for c in unicodedata.normalize("NFKD", text.replace("\u00ba", " ").replace("\u00b0", " ")) if not unicodedata.combining(c))


def squash(text):
    return re.sub(r"[^a-z0-9]", "", text.lower())


def names_it(customer, text):
    """The customer's own words (not Ltd or GmbH) stand in the bank line, in order."""
    words = [w for w in re.findall(r"\w+", fold(customer)) if w not in NOISE]
    words = [w for w in words if len(w) > 1] if any(len(w) > 3 for w in words) else words  # "M. and L. Tanner" is Tanner in the bank
    return bool(words) and re.search(r"\b" + r"\W+".join(map(re.escape, words)) + r"\b", fold(text)) is not None


def number_in(number, text):
    """INV-0042 is found in 'inv 0042' and 'INV0042', never inside a longer number such as 90042 or 00421."""
    bits = re.findall(r"[a-z]+|\d+", number.lower())
    if not any(len(b) >= 3 and b.isdigit() for b in bits) and len(squash(number)) < 5:
        return False  # "7" or "A1" would match by accident
    front = r"(?:(?<![a-z0-9])|(?<![a-z])" + WORD + ")" if number.strip().isdigit() else r"(?<![a-z0-9])"  # INV2290 is number 2290
    return re.search(front + r"[^a-z0-9]*".join(map(re.escape, bits)) + r"(?!\d)", text.lower()) is not None


def short_numbers(text):
    """The numbers after "RE", "Rechnung" or "INV", also a list: "RE 045, 046 and 047" gives 45, 46, 47."""
    found = set()
    for m in re.finditer(r"(?<![a-z])" + WORD + r"[\W_]*(\d{2,4}(?!\d)(?:\s*(?:,|/|\+|&|and|und|et|y|e|en)\s*(?:" + WORD + r"[\W_]*)?\d{2,4}(?!\d))*)", text.lower()):
        found |= {int(n) for n in re.findall(r"\d+", m[1])}
    return found


def short_hits(invoices, p):
    """Invoices whose last digits stand in the bank line on their own. Only when no other invoice ends the same."""
    tails = {}
    for i in invoices:
        m = re.search(r"(?:^|\D)(\d{2,4})$", i["number"].strip())
        if m:
            tails.setdefault(int(m[1]), []).append((i, m[1]))
    said = short_numbers(p["text"])
    alone = set(re.findall(r"(?<![\w.,/-])\d{3,4}(?![\w.,/-])", p["text"]))  # without a word before it the name must fit
    return [i for n, same in tails.items() if len(same) == 1 for i, tail in same
            if i["from"] <= p["date_day"] and (n in said or tail in alone and names_it(i["customer"], p["text"]))]


def took_back(outs, credits, invoices):
    """Take payments away that the bank sent back later. The rest: said in the bank text, but no such payment came in before."""
    gone, unclear = [], []
    for o in sorted(outs, key=lambda o: o["date_day"]):
        text = fold(o["text"])
        said = BACK.search(text)
        same = [p for p in credits if abs(p["sum"] - o["sum"]) < 0.01 and p["date_day"] <= o["date_day"]]
        about = [i for i in invoices if number_in(i["number"], o["text"]) or names_it(i["customer"], o["text"])]
        near = [p for p in same if any(number_in(i["number"], p["text"]) or names_it(i["customer"], p["text"]) for i in about)]
        pick = near or (same if len(same) == 1 and not about else [])
        if said and pick:
            p = max(pick, key=lambda p: p["date_day"])
            credits.remove(p)
            gone.append((p, o))
        elif near or said and about:  # the same sum went back out without a word, or a word without a payment
            unclear.append(o)
    return gone, unclear


def other_number(number, text):
    """The bank line names an invoice, but not this one."""
    said = re.findall(r"(?<![a-z])" + WORD + r"[\W_]*((?:[a-z]{1,4}[-/ ]?)?\d[\d/-]*\d)", fold(text))
    head = re.match(r"[a-z]+", fold(number))
    said += re.findall(rf"(?<![a-z]){head[0]}[-/ ]?\d[\d/-]*\d", fold(text)) if head else []
    return bool(said) and not number_in(number, text)


def only_the_sum(payments, open_, left, ok):
    """No name and no number: which open invoices have this sum? One invoice, or two to four of one customer. Sets p["fits"], a question and never a payment."""
    def late(i, p):
        return max(0, (p["date_day"] - i["due_day"]).days)  # 0 from the day of the invoice to its due day
    for p in payments:
        mine = [i for i in open_ if ok(i, p) and i["from"] <= p["date_day"]]
        p["fits"] = sorted(([i] for i in mine if abs(left(i) - p["sum"]) < 0.01), key=lambda g: late(g[0], p))
        p["gap"], p["less"], near, sure = 0, [], [], {squash(g[0]["customer"]) for g in p["fits"]}
        for who in dict.fromkeys(squash(i["customer"]) for i in mine):
            rows = sorted((i for i in mine if squash(i["customer"]) == who), key=lambda i: i["due_day"])[:12]
            for n in (2, 3, 4) if who not in sure else ():
                sums = [(round(sum(map(left, g)) - p["sum"], 2), list(g)) for g in itertools.combinations(rows, n)]
                near += [x for x in sums if 0.01 <= x[0] <= FEE_MANY * p["sum"]]
                same = [g for gap, g in sums if abs(gap) < 0.01]
                if same:
                    p["fits"] += same
                    break
        if not p["fits"] and len(near) == 1:  # a bank fee is possible, but only when there is one way to read it
            p["gap"], p["fits"] = near[0][0], [near[0][1]]
        if len(p["fits"]) > MANY:
            p["ways"], p["fits"] = len(p["fits"]), []
    waiting = [p for p in payments if p["fits"]]
    while waiting:
        sure = [p for p in waiting if len(p["fits"]) == 1]
        if sure:  # a payment that can only be one thing takes that away from the others: single invoices first
            p = min(sure, key=lambda p: (len(p["fits"][0]), p["gap"] > 0))
            for o in waiting:
                rest = [g for g in o["fits"] if not any(i is j for i in g for j in p["fits"][0])]
                if o is not p:
                    o["fits"] = rest or (o["fits"] if len(o["fits"][0]) > 1 else [])
            waiting = [o for o in waiting if o is not p and o["fits"]]
            continue
        clear = [p for p in waiting if all(len(g) == 1 for g in p["fits"]) and late(p["fits"][1][0], p) - late(p["fits"][0][0], p) >= NEARER]
        if not clear:
            break
        clear[0]["less"] = [g[0] for g in clear[0]["fits"][1:]]
        del clear[0]["fits"][1:]
    for p in payments:
        for i in (i for g in p["fits"] for i in g):
            i["maybe"] = i["maybe"] or p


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

    def share(rows, p, how):
        """One payment for several: each gets its sum, the newest carries what a fee took off."""
        free.remove(p)
        rest = p["sum"]
        for n, i in enumerate(sorted(rows, key=lambda i: i["due_day"]), 1):
            part = round(rest if n == len(rows) else left(i), 2)
            rest = round(rest - part, 2)
            i["paid"].append({**p, "sum": part})
            i["how"] = how
    for p in list(free):  # the number is in the bank line, whole or short
        whole = [i for i in invoices if ok(i, p) and number_in(i["number"], p["text"])]
        hits = whole + [i for i in short_hits(invoices, p) if ok(i, p) and i not in whole]
        gap = round(sum(map(left, hits)) - p["sum"], 2)
        if len(hits) == 1:
            if whole or abs(gap) < 0.01 or names_it(hits[0]["customer"], p["text"]):
                take(hits[0], p, "number")
        elif hits and all(left(i) > 0 for i in hits) and -0.01 < gap <= FEE_MANY * p["sum"]:
            share(hits, p, "number")
        elif hits:
            p["listed"] = hits
    for p in [p for p in free if not p.get("listed")]:  # the name is in the bank line and the amount is one invoice, or two to four together
        mine = sorted((i for i in invoices if ok(i, p) and left(i) > 0 and names_it(i["customer"], p["text"]) and i["from"] <= p["date_day"]),
                      key=lambda i: i["due_day"])
        exact = [i for i in mine if abs(left(i) - p["sum"]) < 0.01]
        if exact:
            take(exact[0], p, "name and amount")
            continue
        groups = [g for n in (2, 3, 4) for g in itertools.combinations(mine[:12], n) if abs(sum(map(left, g)) - p["sum"]) < 0.01]
        if len(groups) == 1:
            share(groups[0], p, "name, several in one payment")
            continue
        near = [i for i in mine if 0 < left(i) - p["sum"] <= FEE * i["sum"]]
        close = [g for n in (2, 3, 4) for g in itertools.combinations(mine[:12], n) if 0 < sum(map(left, g)) - p["sum"] <= FEE_MANY * p["sum"]]
        if len(near) == 1:
            take(near[0], p, "name")
        elif not near and not groups and len(close) == 1:
            share(close[0], p, "name, several in one payment")
        elif mine:
            p["who"] = mine[0]["customer"]
    for p in free:
        for i in p.get("listed", ()):
            if left(i) > 0 and not i["maybe"]:
                i["maybe"], i["why"] = p, "its number is in this line, but the sum of the numbers named there does not fit"
    nameless = []
    for p in free:  # from somebody you know: paid once more? It is never set against the invoice of somebody else
        known = [i for i in invoices if names_it(i["customer"], p["text"])]
        if known and not p.get("listed"):
            p["who"] = p.get("who") or known[0]["customer"]
            again = [i for i in known if ok(i, p) and i["paid"] and left(i) <= 0 and i["from"] <= p["date_day"] and abs(i["paid"][0]["sum"] - p["sum"]) < 0.01
                     and i["paid"][0]["date_day"] <= p["date_day"] and not other_number(i["number"], p["text"])]
            if again:
                p["twice"] = max(again, key=lambda i: i["due_day"])
        elif not known and not p.get("listed"):
            nameless.append(p)
    only_the_sum(nameless, [i for i in invoices if left(i) > 0 and not i["maybe"]], left, ok)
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
    if i.get("back") and not i["paid"]:
        p, o = i["back"]
        return (f"{i['number']}: {cash(i['left'])}{currency}, {due}. Your payment of {p['date_day'].day} {p['date_day']:%B %Y} came back from the bank "
                f"on {o['date_day'].day} {o['date_day']:%B %Y}")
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
        today = dt.date.fromisoformat(a.today) if a.today else None
    except ValueError:
        fail(f"--today {a.today!r} is not a date like 2026-12-31")
    rates = load_rates()
    places = {r["place"] for r in rates}
    invoices = read_table(a.invoices, INVOICE, (("number",), ("customer",), ("amount",), ("due", "date")))
    credits, unread, outs, days = [], [], [], []
    for path in a.bank:
        rows = read_table(path, BANK, (("date",), ("text",), ("amount", "in")))
        read_dates(rows, "date", a.dates, path)
        days += [r["date_day"] for r in rows if r["date_day"]]
        for r in rows:
            v = money(r.get("in") or r.get("amount") or "")
            if "in" in r and not r["in"]:
                v = 0.0
            if v is None or r["date_day"] is None:
                unread.append(f"{r['at']}: the {'amount' if v is None else 'date'} could not be read")
            elif v > 0:
                credits.append({**r, "sum": v})
            else:
                outs.append({**r, "sum": abs(money(r.get("out") or "") or v)})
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
        terms = re.search(r"\d{1,3}", i.get("terms", ""))
        if guess and terms:  # "pay within 30 days"
            i["due_day"], guess = i["date_day"] + dt.timedelta(days=int(terms[0])), False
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
    today = today or max(days)
    received = len(credits)
    gone, unclear = took_back(outs, credits, good)
    free = match(good, credits)
    for p, o in gone:
        mine = [i for i in good if number_in(i["number"], p["text"] + " " + o["text"])] or [
            i for i in good if names_it(i["customer"], p["text"] + " " + o["text"]) and abs(i["sum"] - p["sum"]) < 0.01]
        for i in mine:
            i["back"] = (p, o)
    twice = [p for p in free if p.get("twice")]
    late, soon, short, over, paid, look = [], [], [], [], [], []
    for i in good:
        got = round(sum(p["sum"] for p in i["paid"]), 2)
        i["left"], i["late"] = round(i["sum"] - got, 2), (today - i["due_day"]).days
        if i["left"] < 0:
            over.append(i)
        elif i["left"] == 0:
            paid.append(i)
        elif i["maybe"]:
            look.append(i)
        elif i["paid"] and i["left"] <= FEE * i["sum"]:
            short.append(i)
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
    last = max(days)
    def n(count, word):
        return f"{count} {word}{'' if count == 1 else 's'}"
    print(f"{n(len(good), 'invoice')}, {n(received, 'payment')} in, {n(len(outs) - len(gone), 'line')} of money out left alone. Last payment in: {max((p['date_day'] for p in credits), default='none')}.")
    print(f"Counted to {today}" + ("." if a.today else ", the last day of the bank export. Another day: --today 2026-12-31."))
    if (today - last).days > 7:
        print(f"CAREFUL: the bank export ends {(today - last).days} days ago. Get a fresh one before you write to anybody.")
    before = [i["number"] for i in late + look if i["date_day"] and i["date_day"] < min(days)]
    if before:
        print(f"CAREFUL: the bank export starts on {min(days)}. {', '.join(before)} {'is' if len(before) == 1 else 'are'} older: a payment before that day is not in it. Look there first.")
    taken = {id(i["maybe"]) for i in good if i["maybe"]}
    rest = [p for p in free if id(p) not in taken and not p.get("fits") and not p.get("twice")]
    for p in (p for p in rest if not p.get("who") and not p.get("ways")):  # one owner of two firms may pay for both. A question only
        two = [g for g in itertools.combinations(late[:40], 2) if abs(g[0]["left"] + g[1]["left"] - p["sum"]) < 0.01 and squash(g[0]["customer"]) != squash(g[1]["customer"])
               and all(i["from"] <= p["date_day"] and (not p.get("currency") or not i.get("currency") or p["currency"].upper() == i["currency"].upper()) for i in g)]
        if len(two) == 1:
            p["pair"] = two[0]
            for i in two[0]:
                i["pair"] = f"LOOK FIRST: {cash(p['sum'])} came in on {p['date_day']} ({p['at']}). That is {' + '.join(o['number'] for o in two[0])}"
    print(f"\nLATE: {total(late)} on {n(len(late), 'invoice')}" + (". Largest first:" if late else ""))
    extra = {}
    for i in over:
        extra.setdefault((squash(i["customer"]), cur(i)), []).append(f"{cash(-i['left'])}{cur(i)} too much on {i['number']}")
    for p in twice:
        i = p["twice"]
        extra.setdefault((squash(i["customer"]), cur(i)), []).append(f"{cash(p['sum'])}{cur(i)} perhaps twice for {i['number']}")
    for i in sorted(late, key=lambda i: -i["left"]):
        part = f" ({cash(sum(p['sum'] for p in i['paid']))} of {cash(i['sum'])} came in)" if i["paid"] else ""
        print(f"  {i['number']}  {i['customer']}  {cash(i['left'])}{cur(i)}  {i['late']} days late{part}" + ("  ON HOLD, do not chase" if i["held"] else "") +
              ("  due date assumed: none on the invoice" if i["guess"] else ""))
        if i.get("pair"):
            print(f"      {i['pair']}")
        i["extra"] = " and ".join(extra.get((squash(i["customer"]), cur(i)), []))
        if i["extra"]:
            print(f"      CAREFUL: they paid {i['extra']}. Settle that first, do not ask for the full sum")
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
    if gone:
        print("\nCAME BACK from the bank, so it is not paid. Call first, a cheque can also come back by mistake:")
        for p, o in gone:
            whose = [i for i in good if i.get("back") == (p, o)]
            print(f"  {', '.join(i['number'] + '  ' + i['customer'] for i in whose) or 'no invoice fits'}  {cash(p['sum'])} in on {p['date_day']} ({p['at']}), back on {o['date_day']} ({o['at']})")
    if short:
        print("\nPAID SHORT, maybe a bank or card fee. Ask once, or book it as a fee:")
        for i in short:
            print(f"  {i['number']}  {i['customer']}  {cash(i['left'])}{cur(i)} missing of {cash(i['sum'])}")
    if over:
        print("\nPAID TOO MUCH or twice. Tell them before they find out:")
        for i in over:
            print(f"  {i['number']}  {i['customer']}  {cash(-i['left'])}{cur(i)} too much, {len(i['paid'])} payments ({', '.join(p['at'] for p in i['paid'])})")
    if twice:
        print("\nTHE SAME SUM AGAIN. Ask, or find the invoice that is not in your list:")
        for p in twice:
            i, first = p["twice"], p["twice"]["paid"][0]
            print(f"  PAID TWICE? You may owe {i['customer']} the sum back: {cash(p['sum'])}{cur(i)} for {i['number']} came in on {first['date_day']} ({first['at']}) and again on {p['date_day']} ({p['at']})")
    if look:
        print("\nLOOK before you chase: the same amount came in, but no name or number fits:")
        for i in look:
            p = i["maybe"]
            if not p.get("fits") or len(p["fits"]) == len(p["fits"][0]) == 1:
                why = i.get("why") or "; ".join(f"{o['number']} of {o['customer']} fits too, but is dated further away" for o in p.get("less", ()))
                print(f"  {i['number']}  {i['customer']}  {cash(i['left'])}{cur(i)}  = {p['at']}, {p['date_day']}" + (f" ({why})" if why else ""))
        for p in (p for p in free if p.get("fits") and not len(p["fits"]) == len(p["fits"][0]) == 1):
            ways = " or ".join(" + ".join(i["number"] for i in g) + f" of {g[0]['customer']}" for g in p["fits"])
            print(f"  {cash(p['sum'])}{cur(p['fits'][0][0])} = {ways}" + (f", {cash(p['gap'])} short" if p["gap"] else "") + (". More than one fits, so nothing is decided" if len(p["fits"]) > 1 else "") +
                  f". Paid under another name? Ask before you chase. ({p['at']}, {p['date_day']})")
        print(f"  Not in the LATE sum: {total(look)} on {n(len(look), 'invoice')}, until you know.")
    if unclear:
        print("\nLOOK, money may have gone back to a customer. Read these lines yourself:")
        for o in unclear[:20]:
            print(f"  {o['date_day']}  {cash(o['sum'])} out  {o['at']}")
    if rest:
        print(f"\nMONEY IN WITH NO INVOICE: {cash(sum(p['sum'] for p in rest))} in {n(len(rest), 'payment')}. Your accountant will ask what each one is:")
        for p in rest[:20]:
            print(f"  {p['date_day']}  {cash(p['sum'])}  {p['at']}" + (f"  (from {p['who']}, fits none of their open invoices)" if p.get("who") else "  = " + " + ".join(f"{i['number']} of {i['customer']}" for i in p["pair"]) + "? One owner for both? Ask before you chase" if p.get("pair") else f"  (fits your open invoices in {p['ways']} ways, so it proves nothing)" if p.get("ways") else ""))
        if len(rest) > 20:
            print(f"  and {len(rest) - 20} more")
    tails = sorted({int(m[1]) for i in good if (m := re.search(r"(\d{2,})$", i["number"].strip()))})
    gaps = [n for a, b in zip(tails, tails[1:]) if b - a <= 3 for n in range(a + 1, b)]
    if gaps and len(gaps) <= 5:
        print(f"\nNUMBERS MISSING in the invoice list: {', '.join(map(str, gaps))}. Never sent, cancelled or forgotten?")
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
            if rows[0]["extra"]:
                print(f"DO NOT SEND AS IT IS: they paid {rows[0]['extra']}. Tell them that first.\n")
            for i in (i for i in rows if i.get("pair")):
                print(f"{i['pair']}. Do not send before you know.\n")
            print(step[2].format(numbers=", ".join(i["number"] for i in rows) if len(rows) < 4 else f"{len(rows)} open invoices", days=days,
                                 ref="the invoice number" if len(rows) == 1 else "the invoice numbers",
                                 was="It was" if len(rows) == 1 else "They were", law=law, law2=" " + law.strip() if law else "",
                                 rest="the rest" if any(i["paid"] for i in rows) else "the payment", full="the rest" if any(i["paid"] for i in rows) else "the full amount",
                                 list="\n".join(line_for(i, cur(i)) for i in rows)))
    return 1 if late or look or short or over or twice or unread or gone or unclear else 0


if __name__ == "__main__":
    sys.exit(main())
