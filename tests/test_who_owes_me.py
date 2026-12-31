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
            code = w.main([str(a), str(b), "--today", today, *args])
        except SystemExit as e:
            code = e.code
    return code, out.getvalue()


ONE = HEAD + "INV-100,Company B,2026-11-01,2026-12-01,1000,GBP,uk,,,\n"
OTHER = BANK + "2026-12-30,SOMETHING ELSE,77.00\n"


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
    text = run(inv, BANK + "2026-12-14,INV-100,600\n", "--messages")[1].split("---")[-1]
    assert "INV-100: 600.00 GBP of 1,200.00 is still open, due 30 November 2026. 600.00 came in on 14 December 2026, thank you." in text, text
    assert "cannot see the rest yet" in text and "cannot see the payment" not in text, text
    text = run(inv, BANK + "2026-12-14,INV-100,600\n2026-12-20,INV-100,100.50\n", "--messages")[1].split("---")[-1]
    assert "499.50 GBP of 1,200.00 is still open" in text and "700.50 came in, the last of it on 20 December 2026, thank you." in text, text
    last = inv.replace("2026-11-30", "2026-10-31").replace("uk,,,", "uk,,,3")
    assert "If the rest is not here" in run(last, BANK + "2026-12-14,INV-100,600\n", "--messages")[1]


def test_a_message_without_a_part_payment_stays_the_same():
    text = run(ONE, OTHER, "--messages")[1]
    assert "INV-100: 1,000.00 GBP, due 1 December 2026\n" in text and "I cannot see the payment yet" in text, text
    two = ONE + "INV-101,Company B,2026-11-01,2026-12-01,500,GBP,uk,,,\n"
    text = run(two, BANK + "2026-12-14,INV-101,200\n", "--messages")[1].split("---")[-1]
    assert "INV-100: 1,000.00 GBP, due 1 December 2026\n" in text and "200.00 came in" in text and "cannot see the rest" in text, text
