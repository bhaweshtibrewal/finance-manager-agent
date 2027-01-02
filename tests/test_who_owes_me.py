import contextlib
import importlib.util
import io
import pathlib
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("who_owes_me", ROOT / "skills/finance-manager-agent/scripts/who_owes_me.py")
w = importlib.util.module_from_spec(spec)
spec.loader.exec_module(w)
HEAD = "number,customer,date,due,amount,currency,country,type,hold,asked\n"
BANK = "Date,Description,Amount\n"


def run(invoices, bank, *args, today="2026-12-31"):
    out = io.StringIO()
    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        a, b = pathlib.Path(tmp) / "invoices.csv", pathlib.Path(tmp) / "bank.csv"
        a.write_bytes(invoices if isinstance(invoices, bytes) else invoices.encode())
        b.write_bytes(bank if isinstance(bank, bytes) else bank.encode())
        try:
            code = w.main([str(a), str(b), *(["--today", today] if today else []), *args])
        except SystemExit as e:
            code = e.code
    return code, out.getvalue()


ONE = HEAD + "INV-100,Company B,2026-11-01,2026-12-01,1000,GBP,uk,,,\n"
EARLY = "2026-10-01,RENT,-5\n"  # an export that starts after the due day gives no message
OTHER = BANK + "2026-12-30,SOMETHING ELSE,77.00\n" + EARLY


def test_empty_header_only_and_missing_column_stop_the_run():
    for inv, bank in (("", OTHER), (HEAD, OTHER), ("customer,amount,due\nB,1,2026-12-01\n", OTHER), (ONE, ""), (ONE, BANK),
                      (ONE, "Date,Amount\n2026-12-01,5\n"), (ONE, BANK + "2026-12-01,HOSTING,-5\n")):
        code, out = run(inv, bank)
        assert code == 2 and "who_owes_me:" in out, (inv, bank, out)


def test_late_with_uk_law_sum():
    code, out = run(ONE, OTHER)
    # 30 days at 11.75% on 1,000 = 9.657..., and 70 for a debt from 1,000 to 9,999.99
    assert code == 1 and "1,000.00 GBP  30 days late" in out and "9.66 GBP interest and a fixed 70 GBP (11.75% a year, 30 days)" in out, out


def test_uk_rate_is_the_one_of_the_half_year_in_which_it_became_late():
    out = run(ONE, BANK + "2027-01-14,X,1\n", today="2027-01-15")[1]
    assert "(11.75% a year, 45 days)" in out, out
    out = run(ONE.replace("2026-12-01", "2027-01-05"), BANK + "2027-01-14,X,1\n", today="2027-01-15")[1]
    assert "(12.00% a year, 10 days)" in out, out


def test_eu_days_outside_the_table_are_said_and_not_counted():
    out = run(ONE.replace(",uk,", ",Germany,").replace("GBP", "EUR"), BANK + "2027-01-14,X,1\n", today="2027-01-10")[1]
    assert "10.52% a year, 30 days, 10 earlier or later days not counted" in out and "a fixed 40 EUR" in out, out


def test_no_law_for_a_consumer_or_an_unknown_place():
    assert "private person" in run(ONE.replace(",uk,,", ",uk,consumer,"), OTHER)[1]
    assert "no rate for 'atlantis'" in run(ONE.replace(",uk,", ",atlantis,"), OTHER)[1]


def test_paid_by_number_by_name_and_several_in_one():
    assert "Paid in full: 1" in run(ONE, BANK + '2026-12-02,"COMPANY X, inv 100","1,000.00"\n')[1]
    code, out = run(ONE, BANK + "2026-12-02,Company B Ltd thanks,1000\n")
    assert code == 0 and "Paid in full: 1" in out, out
    two = ONE + "INV-101,Company B,2026-11-01,2026-12-01,250.50,GBP,uk,,,\n"
    code, out = run(two, BANK + "2026-12-02,COMPANY B,1250.50\n")
    assert code == 0 and "Paid in full: 2" in out, out


def test_a_longer_number_is_not_the_invoice():
    assert not w.number_in("INV-100", "PAYMENT INV-1001") and not w.number_in("0042", "REF 90042") and not w.number_in("7", "7 DEC")
    assert w.number_in("INV-0042", "inv0042 thanks") and w.number_in("2026/014", "2026-014")


def test_same_amount_without_a_name_is_only_a_look():
    code, out = run(ONE, BANK + "2026-12-02,TRANSFER 5512,1000\n")
    assert code == 1 and "LOOK before you chase" in out and "LATE: 0 on 0 invoices" in out, out


def test_short_part_and_double_payment():
    assert "PAID SHORT" in run(ONE, BANK + "2026-12-02,INV-100,971.00\n")[1]
    out = run(ONE, BANK + "2026-12-02,INV-100,400\n")[1]
    assert "600.00 GBP  30 days late (400.00 of 1,000.00 came in)" in out, out
    assert "1,000.00 GBP too much, 2 payments" in run(ONE, BANK + "2026-12-02,INV-100,1000\n2026-12-03,INV-100,1000\n")[1]


def test_a_payment_before_the_invoice_does_not_pay_it_by_name():
    assert "30 days late" in run(ONE, BANK + "2026-10-02,COMPANY B,1000\n")[1]


def test_numbers():
    for text, value in (("1,234.50", 1234.5), ("1.234,50", 1234.5), ("(12.00)", -12), ("£1,234", 1234), ("1,5", 1.5), ("12 EUR", 12), ("-5", -5)):
        assert w.money(text) == value, text
    for bad in ("", "five", "1.2.3", "1,23,4"):
        assert w.money(bad) is None, bad


def test_bad_rows_are_named_never_dropped():
    inv = ONE + "INV-101,Company C,2026-11-01,soon,50,,,,,\nINV-102,Company C,2026-11-01,2026-12-01,much,,,,,\nINV-100,Company B,,2026-12-01,5,,,,,\n"
    out = run(inv, OTHER + "2026-12-30,Y,abc\n")[1]
    assert "NOT CHECKED (4)" in out and "INV-101 has no readable due date" in out and "there twice" in out, out


def test_dates_two_ways_stop_and_a_flag_settles():
    bank = BANK + "03/04/2026,X,5\n"
    assert run(ONE, bank)[0] == 2 and "--dates dmy" in run(ONE, bank)[1]
    assert run(ONE, bank, "--dates", "dmy")[0] == 1


def test_messages_follow_what_was_asked_and_skip_a_hold():
    out = run(ONE, OTHER, "--messages")[1]
    assert "message 1 friendly" in out and "several times" not in out, out
    late = ONE.replace("2026-12-01", "2026-11-01").replace("uk,,,", "uk,,,3")
    assert "message 4 last step" in run(late, OTHER, "--messages")[1]
    held = ONE.replace("uk,,,", "uk,,yes,")
    out = run(held, OTHER, "--messages")[1]
    assert "ON HOLD" in out and "---" not in out, out
    assert "read as yes so nobody is chased" in run(ONE.replace("uk,,,", "uk,,maybe,"), OTHER)[1]


def test_bank_text_is_never_printed_and_old_exports_are_named():
    out = run(ONE, BANK + "2026-12-01,JANE EXAMPLE PRIVATE,77\n")[1]
    assert "JANE" not in out and "bank.csv line 2" in out and "CAREFUL: the bank export ends 30 days ago" in out, out


def test_excel_marks_and_semicolons():
    code, out = run(ONE.encode("utf-16"), "Date;Description;Amount\n2026-12-02;INV-100;1.000,00\n".encode("utf-8-sig"))
    assert code == 0 and "Paid in full: 1" in out, out


def test_example_adds_up():
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = w.main([str(ROOT / "examples/invoices.csv"), str(ROOT / "examples/payments.csv"), "--country", "uk", "--today", "2026-12-31"])
    assert code == 1 and "LATE: 5,600.00 GBP on 3 invoices" in out.getvalue()


def test_a_message_after_a_part_payment_says_that_it_came_in():
    """A blind reader of 2026-12-31: a customer who had paid 600 of 1,200 was only told "600.00, due 30 November"."""
    inv = HEAD + "INV-100,Company B,2026-10-31,2026-11-30,1200,GBP,uk,,,\n"
    text = run(inv, BANK + "2026-12-14,INV-100,600\n" + EARLY, "--messages")[1].split("---")[-1]
    assert "INV-100: 600.00 GBP of 1,200.00 is still open, due 30 November 2026. 600.00 came in on 14 December 2026, thank you." in text, text
    assert "cannot see the rest yet" in text and "cannot see the payment" not in text, text
    text = run(inv, BANK + "2026-12-14,INV-100,600\n2026-12-20,INV-100,100.50\n" + EARLY, "--messages")[1].split("---")[-1]
    assert "499.50 GBP of 1,200.00 is still open" in text and "700.50 came in, the last of it on 20 December 2026, thank you." in text, text
    last = inv.replace("2026-11-30", "2026-10-31").replace("uk,,,", "uk,,,3")
    assert "If the rest is not here" in run(last, BANK + "2026-12-14,INV-100,600\n" + EARLY, "--messages")[1]


def test_a_message_without_a_part_payment_stays_the_same():
    text = run(ONE, OTHER, "--messages")[1]
    assert "INV-100: 1,000.00 GBP, due 1 December 2026\n" in text and "I cannot see the payment yet" in text, text
    two = ONE + "INV-101,Company B,2026-11-01,2026-12-01,500,GBP,uk,,,\n"
    text = run(two, BANK + "2026-12-14,INV-101,200\n" + EARLY, "--messages")[1].split("---")[-1]
    assert "INV-100: 1,000.00 GBP, due 1 December 2026\n" in text and "200.00 came in" in text and "cannot see the rest" in text, text


# --- found in a blind trial with two real-looking exports, 31 December 2026 -----------------------------------
SHORT = ("invoice,client,issued,due,amount_eur\n2026-044,Holm,2026-10-12,2026-10-26,476.00\n2026-045,Verlag Sechsacht,2026-10-20,2026-11-19,2261.00\n"
         "2026-047,Hofladen Quitte,2026-11-09,2026-11-23,1190.00\n")
TWO = "date,name,reference,amount,balance\n"


def test_an_amount_column_with_its_currency_is_read():
    out = run(SHORT, TWO + "2026-12-30,Someone,x,77.00,1\n")[1]
    assert "LATE: 3,927.00 EUR on 3 invoices" in out, out
    out = run(SHORT.replace("amount_eur", "Amount due"), TWO + "2026-12-30,Someone,x,77.00,1\n")[1]
    assert "LATE: 3,927.00 on 3 invoices" in out and "DUE" not in out, out


def test_a_short_number_with_the_name_is_a_part_payment():
    out = run(SHORT, TWO + "2026-11-23,Verlag Sechsacht,RE 045,2000.00,1\n")[1]
    assert "2026-045  Verlag Sechsacht  261.00 EUR  42 days late (2,000.00 of 2,261.00 came in)" in out, out


def test_a_short_number_needs_the_name_or_the_amount():
    out = run(SHORT, TWO + "2026-11-23,Somebody,RE 045,2000.00,1\n")[1]
    assert "2,000.00 of" not in out and "MONEY IN WITH NO INVOICE: 2,000.00" in out, out
    assert "Paid in full: 1" in run(SHORT, TWO + "2026-11-23,Somebody,Rechnung 45,2261.00,1\n")[1]
    assert "Paid in full: 0" in run(SHORT, TWO + "2026-10-19,Verlag Sechsacht,RE 045,2261.00,1\n")[1]  # before the invoice existed: last year's 045


def test_a_short_number_that_two_invoices_share_is_not_guessed():
    twice = SHORT + "2025-045,Other,2025-10-20,2025-11-19,99.00\n"
    out = run(twice, TWO + "2026-11-23,Somebody,RE 045,5.00,1\n")[1]
    assert "Paid in full: 0" in out and "came in)" not in out, out


def test_a_number_glued_to_inv():
    plain = "number,customer,due,amount\n2290,Nomvula,2026-11-18,500\n229,Other,2026-11-18,70\n"
    out = run(plain, BANK + "2026-11-30,INV2290,500\n")[1]
    assert "Paid in full: 1" in out and "229  Other" in out and "2290  Nomvula" not in out, out


def test_one_payment_for_several_invoices():
    for ref, amount, want in (("RE 044, 045 und 047", "3927.00", "Paid in full: 3"), ("2026-044 and 2026-045", "2737.00", "Paid in full: 2"), ("INV 044/047", "1666.00", "Paid in full: 2")):
        out = run(SHORT, TWO + f'2026-12-01,Somebody,"{ref}",{amount},1\n')[1]
        assert want in out, (ref, out)


def test_one_payment_for_several_less_a_bank_fee_is_short_not_late():
    out = run(SHORT, TWO + "2026-12-01,Somebody,RE 045 and 047,3441.00,1\n")[1]
    assert "PAID SHORT" in out and "2026-047  Hofladen Quitte  10.00 EUR missing of 1,190.00" in out and "Paid in full: 1" in out, out


def test_listed_numbers_with_another_sum_are_looked_at_not_guessed():
    out = run(SHORT, TWO + "2026-12-01,Somebody,RE 045 and 047,1000.00,1\n")[1]
    assert "Paid in full: 0" in out and out.count("the sum of the numbers named there does not fit") == 2, out


def test_a_parent_company_that_pays_two_invoices_with_no_name_is_a_look():
    inv = "invoice,client,due,amount_zar\n2291,Kaapbrook Foods,2026-11-25,18400\n2296,Kaapbrook Foods,2026-12-09,9775\n2297,Tafelkop,2026-12-23,12650\n"
    code, out = run(inv, TWO + "2026-12-11,HALDEN GROUP TREASURY,VENDOR RUN 1112,28100.00,1\n", "--messages")
    assert "28,100.00 ZAR = 2291 + 2296 of Kaapbrook Foods, 75.00 short. Paid under" in out and "LATE: 12,650.00 ZAR on 1 invoice" in out and "--- Kaapbrook" not in out, out


def test_a_name_without_its_accent_and_a_gap_in_the_numbers():
    out = run(SHORT.replace("Holm", "B\u00e4ckerei Holm"), TWO + "2026-12-01,BACKEREI HOLM,thanks,476.00,1\n")[1]
    assert "Paid in full: 1" in out and "NUMBERS MISSING in the invoice list: 46." in out, out


def test_the_age_of_the_export_counts_from_its_last_line():
    assert "the bank export ends" not in run(SHORT, TWO + "2026-12-01,A,x,5,1\n2026-12-30,Rent,x,-640,1\n")[1]


def test_headers_in_other_languages():
    bank = "Buchungstag;Verwendungszweck;Betrag\n30.12.2026;Etwas anderes;77,00\n"
    for head, row in (("Rechnungsnr.;Kunde;Betrag;Fällig am", "R-100;Holm;1.250,00;01.12.2026"),
                      ("N° facture;Client;Montant TTC;Date d'échéance", "R-100;Holm;1250,00;01.12.2026"),
                      ("Nº factura;Cliente;Importe;Vencimiento", "R-100;Holm;1250,00;01.12.2026"),
                      ("Numero;Cliente;Importo;Scadenza", "R-100;Holm;1250,00;01.12.2026"),
                      ("Factuurnummer;Klant;Bedrag;Vervaldatum", "R-100;Holm;1250,00;01.12.2026"),
                      ("Fakturanr;Kunde;Beløb;Forfaldsdato", "R-100;Holm;1250,00;01.12.2026"),
                      ("Nr faktury;Nabywca;Kwota brutto;Termin płatności", "R-100;Holm;1250,00;01.12.2026"),
                      ("Faktura;Kund;Belopp;Förfallodatum", "R-100;Holm;1 250,00;01.12.2026")):
        code, out = run(f"{head}\n{row}\n", bank, "--dates", "dmy")
        assert code == 1 and "R-100  Holm  1,250.00" in out and "30 days late" in out, (head, out)


SWISS = "nr,date,to,what,chf,pay within days\n26-031,2026-09-22,Verein Hof,run,760.00,30\n26-032,2026-10-05,M. and L. Tanner,wedding,2380.00,10\n26-033,2026-12-20,Museum,views,1900.00,30\n"


def test_a_column_called_chf_and_pay_within_days():
    code, out = run(SWISS, "date,text,chf\n2026-10-01,Rent,-680\n2026-10-21,Credit Tanner Marie pictures,2380.00\n2026-12-28,Fee,-5\n")
    assert code == 1 and "26-031  Verein Hof  760.00 CHF  70 days late" in out and "assumed" not in out, out
    assert "Paid in full: 1" in out and "Not due yet: 1,900.00 CHF" in out, out
    assert "export starts on 2026-10-01. 26-031 is older" in out, out


def test_two_currency_columns_are_not_guessed():
    code, out = run("nr,to,date,chf,eur\n1,B,2026-10-01,5,\n", OTHER)
    assert code == 2 and "CHF and EUR" in out, out


CHEQUE = BANK + "2026-12-10,COMPANY B INV-100 CHEQUE,1000\n2026-12-14,COMPANY B CHEQUE RETURNED INV-100,-1000\n2026-12-14,FEE RETURNED CHEQUE,-10\n2026-12-30,OTHER,77\n" + EARLY


def test_a_cheque_that_came_back_is_not_paid():
    code, out = run(ONE, CHEQUE, "--messages")
    assert code == 1 and "INV-100  Company B  1,000.00 GBP  30 days late" in out and "Paid in full: 0" in out, out
    assert "CAME BACK" in out and "in on 2026-12-10 (bank.csv line 2), back on 2026-12-14 (bank.csv line 3)" in out, out
    assert "Your payment of 10 December 2026 came back from the bank on 14 December 2026" in out and "LOOK, money" not in out, out


def test_paid_again_after_it_came_back_is_paid():
    out = run(ONE, CHEQUE + "2026-12-29,COMPANY B INV-100,1000\n")[1]
    assert "LATE: 0" in out and "Paid in full: 1" in out and "CAME BACK" in out, out


def test_came_back_in_other_words_and_with_a_column_for_money_out():
    for text in ("Rücklastschrift Company B", "Company B REJET PRELEVEMENT", "devolucion Company B", "UNPAID ITEM COMPANY B"):
        out = run(ONE, "Date,Description,Debit,Credit\n2026-12-10,COMPANY B,,1000\n2026-12-14," + text + ",1000,\n")[1]
        assert "CAME BACK" in out and "INV-100  Company B  1,000.00 GBP  30 days late" in out, (text, out)


def test_the_same_sum_out_without_a_word_is_only_look():
    out = run(ONE, BANK + "2026-12-10,COMPANY B INV-100,1000\n2026-12-14,COMPANY B,-1000\n")[1]
    assert "Paid in full: 1" in out and "money may have gone back" in out and "bank.csv line 3" in out, out
    out = run(ONE, BANK + "2026-12-10,COMPANY B INV-100,1000\n2026-12-14,RENT,-1000\n2026-12-15,HOSTING RETURN FLIGHT,-55\n")[1]
    assert "gone back" not in out and "CAME BACK" not in out, out


def test_without_a_day_the_export_decides_and_not_the_clock():
    out = run(ONE, OTHER, today="")[1]
    assert "29 days late" in out and "Counted to 2026-12-30, the last day of the bank export" in out, out
    assert "Counted to 2026-12-31.\n" in run(ONE, OTHER)[1]


def test_who_paid_too_much_is_not_asked_for_the_full_sum():
    two = ONE + "INV-101,Company B,2026-11-05,2026-12-05,1600,GBP,uk,,,\n"
    out = run(two, BANK + "2026-12-10,COMPANY B INV-100,1000\n2026-12-20,COMPANY B INV-100,1000\n", "--messages")[1]
    assert "LOOK FIRST: they paid 1,000.00 GBP too much on INV-100" in out and "\n--- " not in out, out


# --- money that fits an invoice only by its sum, 31 December 2026 ----------------------------------------------
ORCHARD = ("number,customer,date,due,amount\nK-301,Dovecote Inn,2026-08-03,2026-09-02,730\nK-302,Millrace Yard,2026-08-20,2026-09-19,415\n"
           "K-303,Dovecote Inn,2026-08-24,2026-09-23,1290\nK-304,Alder Hall,2026-08-28,2026-09-27,88\n")


def test_money_with_no_name_that_is_two_invoices_of_one_customer():
    code, out = run(ORCHARD, BANK + "2026-09-28,QUILLON GROUP RUN 7,2020\n", "--messages")
    assert code == 1 and "2,020.00 = K-301 + K-303 of Dovecote Inn. Paid under another name? Ask before you chase. (bank.csv line 2, 2026-09-28)" in out, out
    assert "LATE: 503.00 on 2 invoices" in out and "Not in the LATE sum: 2,020.00 on 2 invoices" in out, out
    assert "MONEY IN WITH NO INVOICE" not in out and "--- Dovecote" not in out and "QUILLON" not in out, out


def test_two_customers_whose_invoices_fit_are_both_named_and_nothing_is_decided():
    inv = ORCHARD + "K-305,Tern Quay,2026-08-10,2026-09-09,2020\n"
    out = run(inv, BANK + "2026-09-28,QUILLON GROUP,2020\n")[1]
    assert "2,020.00 = K-305 of Tern Quay or K-301 + K-303 of Dovecote Inn. More than one fits, so nothing is decided" in out, out
    assert "LATE: 503.00 on 2 invoices" in out, out


def test_a_sum_that_fits_in_too_many_ways_proves_nothing():
    inv = "number,customer,date,due,amount\n" + "".join(f"K-31{n},Dovecote Inn,2026-08-0{n},2026-09-0{n},100\n" for n in range(1, 7))
    out = run(inv, BANK + "2026-09-28,QUILLON GROUP,200\n")[1]
    assert "NOT SURE: 600.00 on 6 invoices look late" in out and "fits your open invoices in 15 ways" in out, out


def test_the_nearer_invoice_wins_and_a_draw_is_a_look_for_both():
    inv = "number,customer,date,due,amount\nK-401,Dovecote Inn,2026-06-01,2026-07-01,640\nK-402,Tern Quay,2026-09-01,2026-10-01,640\n"
    out = run(inv, BANK + "2026-09-29,TRANSFER 5,640\n")[1]
    assert "K-402  Tern Quay  640.00  = bank.csv line 2, 2026-09-29 (K-401 of Dovecote Inn fits too, but is dated further away)" in out, out
    assert "NOT SURE: 640.00 on 1 invoice" in out and "K-401  Dovecote Inn  640.00  183 days late" in out, out  # not late for sure: the money can be theirs
    draw = inv.replace("2026-06-01,2026-07-01", "2026-09-03,2026-10-03")
    for rows in (draw, "\n".join([draw.split("\n")[0], *draw.split("\n")[2:0:-1]]) + "\n"):
        out = run(rows, BANK + "2026-10-02,TRANSFER 5,640\n")[1]
        assert "LATE: 0 on 0" in out and "K-401 of Dovecote Inn" in out and "K-402 of Tern Quay" in out and "nothing is decided" in out, out
    out = run(draw, BANK + "2026-10-02,TRANSFER 5,640\n2026-10-03,TRANSFER 6,640\n")[1]
    assert "LATE: 0 on 0" in out and out.count("nothing is decided") == 2, out


def test_one_payment_that_is_sure_leaves_the_other_invoice_for_the_other_payment():
    inv = ORCHARD + "K-306,Dovecote Inn,2026-09-20,2026-10-20,730\n"
    out = run(inv, BANK + "2026-09-18,QUILLON 1,1145\n2026-09-24,QUILLON 2,2020\n2026-10-19,QUILLON 3,730\n")[1]
    assert "2,020.00 = K-301 + K-303 of Dovecote Inn" in out and "K-306  Dovecote Inn  730.00  = bank.csv line 4" in out, out


def test_a_payer_you_know_does_not_pay_for_somebody_else():
    out = run(ORCHARD + "K-307,Tern Quay,2026-08-20,2026-09-19,88\n", BANK + "2026-09-28,ALDER HALL,88\n2026-10-05,ALDER HALL OCT,88\n")[1]
    assert "K-307  Tern Quay  88.00  103 days late" in out and "LOOK" not in out, out


def test_paid_twice_by_name_is_said():
    inv = ORCHARD + "K-308,Alder Hall,2026-10-28,2026-11-27,300\n"
    code, out = run(inv, BANK + "2026-09-28,ALDER HALL K-304,88\n2026-10-05,ALDER HALL OCT,88\n", "--messages")
    assert "PAID TWICE? You may owe Alder Hall the sum back: 88.00 for K-304 came in on 2026-09-28 (bank.csv line 2) and again on 2026-10-05 (bank.csv line 3)" in out, out
    assert "MONEY IN WITH NO INVOICE" not in out and "LOOK FIRST: they paid 88.00 perhaps twice for K-304" in out and "--- Alder" not in out, out
    code, out = run(ORCHARD.split("K-302")[0].replace("730", "88"), BANK + "2026-09-01,DOVECOTE INN,88\n2026-09-20,DOVECOTE INN,88\n")
    assert code == 1 and "PAID TWICE?" in out, out


def test_not_twice_when_it_was_before_the_invoice_or_names_another_one():
    for line in ("2026-08-01,ALDER HALL,88", "2026-10-05,ALDER HALL INV K-277,88", "2026-10-05,ALDER HALL INVOICE 2026-277,88", "2026-10-05,ALDER HALL,87"):
        out = run(ORCHARD, BANK + "2026-09-28,ALDER HALL K-304,88\n" + line + "\n")[1]
        assert "PAID TWICE" not in out and "(from Alder Hall, fits none of their open invoices)" in out, (line, out)


def test_half_paid_with_a_number_of_two_digits():
    inv = "number,customer,date,due,amount\n07,Alder Hall,2026-08-28,2026-09-27,500\n08,Tern Quay,2026-08-28,2026-09-27,90\n"
    out = run(inv, BANK + "2026-09-28,ALDER HALL PART OF INV 07,250\n2026-09-29,ALDER HALL INV 08,20\n")[1]
    assert "07  Alder Hall  250.00  95 days late (250.00 of 500.00 came in)" in out and "08  Tern Quay  90.00  95 days late\n" in out, out


def test_a_list_of_bills_is_named_as_one():
    for head in ("bill,date,from,for,amount", "invoice,supplier,due,amount", "number,due,amount,paid", "Rechnung;Lieferant;Datum;Betrag", "invoice no,vendor name,due date,total"):
        cut = ";" if ";" in head else ","
        code, out = run(head + "\n" + cut.join(("ab-1", "Quoin", "2026-09-01", "2026-09-02", "70")[:len(head.split(cut))]) + "\n", OTHER)
        assert code == 2 and "a list of bills to pay, not of invoices you sent" in out and "Nobody on it owes you" in out, (head, out)
    assert run("number,customer,due,amount,paid\nK-1,Alder Hall,2026-09-01,70,no\n", OTHER)[0] == 1


def test_an_unknown_header_names_the_columns_and_a_guess():
    code, out = run("ref,whom,deadline,sum of it\nK-1,Alder Hall,2026-09-01,70.00\nK-2,Tern Quay,2026-09-02,75.00\n", OTHER)
    assert code == 2 and "The header read was: ref, whom, deadline, sum of it" in out, out
    assert "My guess: ref = number, whom = customer, deadline = due" in out and "bills" not in out, out
    code, out = run("ref,x\n,\n", OTHER)
    assert code == 2 and "guess" not in out, out


def test_the_rest_of_a_part_payment_that_comes_with_no_name_is_a_look():
    out = run(ORCHARD, BANK + "2026-09-20,MILLRACE YARD K-302,400\n2026-10-01,TRANSFER 9,15\n")[1]
    assert "K-302  Millrace Yard  15.00  = bank.csv line 3" in out and "PAID SHORT" not in out and "Not in the LATE sum: 15.00" in out, out


def test_money_that_is_one_invoice_of_each_of_two_customers():
    """One owner of two firms pays both at once. It proves nothing, so both stay late, but nobody gets a reminder unseen."""
    pay = BANK + "2026-09-28,QUILLON GROUP RUN 7,1145\n"
    code, out = run(ORCHARD, pay, "--messages")
    assert code == 1 and "1,145.00  bank.csv line 2  = K-301 of Dovecote Inn + K-302 of Millrace Yard? One owner for both? Ask before you chase" in out, out
    assert "NOT SURE: 2,523.00 on 4 invoices look late, but 2 of 4" in out and "NO MESSAGES" in out and "\n--- " not in out and out.count("LOOK FIRST: 1,145.00 came in on 2026-09-28 (bank.csv line 2)") == 2 and "QUILLON" not in out, out
    twin = ORCHARD + "K-305,Tern Quay,2026-08-28,2026-09-27,415\n"
    assert "One owner" not in run(twin, pay)[1] and "One owner" not in run(ORCHARD, BANK + "2026-08-10,QUILLON,1145\n")[1]


def test_a_bank_export_with_in_and_out_columns_and_the_currency_in_their_names():
    for head in ("date,text,out_CHF,in_CHF,balance_CHF", "Date,Description,Out,In,Balance", "date,text,outgoing (CHF),incoming (CHF),balance (CHF)"):
        out = run(ORCHARD, head + "\n2026-09-20,RENT,900.00,,100.00\n2026-09-28,ALDER HALL K-304,,88.00,188.00\n")[1]
        assert "4 invoices, 1 payment in, 1 line of money out left alone" in out and "Paid in full: 1." in out, (head, out)
    euro = "number,customer,date,due,amount,currency\nK-9,Alder Hall,2026-08-28,2026-09-27,88,EUR\n"
    assert "Paid in full: 0." in run(euro, "date,text,out_CHF,in_CHF\n2026-09-28,ALDER HALL K-9,,88.00\n")[1]


def test_nothing_in_a_file_steers_the_terminal():
    out = run("number,customer,due,amount\nK-1,\x1b[31mAlder\u202e Hall\x07,2026-09-01,70\n", OTHER)[1]
    assert "Alder" in out and not any(c in out for c in "\x1b\u202e\x07"), repr(out)


def test_many_invoices_cost_no_more_than_their_number_squared():
    import time

    def cost(n):
        inv = "number,customer,due,amount\n" + "".join(f"N{i},Firm {i},2026-10-01,{100 + i}\n" for i in range(1000, 1000 + n))
        bank = BANK + "".join(f"2026-10-05,FIRM {i} N{i},{100 + i}\n" for i in range(1000, 1000 + n))
        start = time.process_time()
        assert f"Paid in full: {n}." in run(inv, bank)[1]
        return time.process_time() - start
    assert min(cost(900), cost(900)) < 40 * max(cost(300), 0.05)  # nine times is the plain square, the fault made it over fifty


def test_a_dot_for_thousands_with_no_cents_is_not_a_decimal_point():
    bank = "Buchungstag;Verwendungszweck;Betrag\n01.10.2026;Miete;-1.200\n05.12.2026;Huber Bau RE-2026-101;1.500\n30.12.2026;Anders;77,00\n"
    code, out = run("Rechnungsnr;Kunde;Betrag;Fällig am;Status\nRE-2026-101;Huber Bau;2.500;01.12.2026;Mahnung 15.12.2026\n", bank)
    assert "1,500.00 of 2,500.00 came in" in out, out
    for other, coin in (("99.95", ""), ("0.500", ""), ("12.250", "KWD")):  # here the dot is a decimal point
        out = run(HEAD + f"INV-100,Company B,,2026-12-01,1.500,{coin},,,,\nINV-101,Company C,,2026-12-01,{other},{coin},,,,\n", OTHER)[1]
        assert f"Company B  1.50{' ' + coin if coin else ''}  30 days late" in out, out


def test_terms_with_a_discount_take_the_full_time():
    for terms in ("2/10 net 30", "14 Tage 2%, 30 Tage netto", "Net 30, 100% by transfer", "30"):
        code, out = run(f'number,customer,date,terms,amount\nINV-100,Company B,2026-12-10,"{terms}",1000\n', OTHER)
        assert "LATE: 0" in out and "Not due yet: 1,000.00" in out, (terms, out)


def test_a_card_payment_that_was_reversed_or_blocked_is_not_paid():
    for state in ("Reversed", "Blocked", "Incomplete", "Uncaptured", "requires_payment_method"):
        code, out = run(ONE, f"Date,Name,Gross,Status\n2026-10-01,Rent,-5,Completed\n2026-12-05,Company B INV-100,1000,{state}\n2026-12-30,Other,77.00,Completed\n")
        assert code == 1 and "Paid in full: 0" in out and "so it is not counted" in out, (state, out)


def test_a_currency_sign_is_the_same_as_its_code():
    for sign, code_ in (("£", "GBP"), ("€", "EUR"), ("₹", "INR"), ("$", "USD")):
        out = run(HEAD + f"INV-100,Company B,2026-11-01,2026-12-01,1000,{sign},,,,\n", f"Date,Description,Amount,Currency\n2026-12-05,COMPANY B INV-100,1000.00,{code_}\n")[1]
        assert "Paid in full: 1" in out, out
