"""Fifteen invented exports in the style of real banks. In the PAID ones every invoice is paid: nobody may be called late or get a message."""
import contextlib
import datetime as dt
import importlib.util
import io
import pathlib
import random
import tempfile

SCRIPT = next(iter(sorted(pathlib.Path(__file__).resolve().parent.parent.glob("**/scripts/who_owes_me.py"))))
spec = importlib.util.spec_from_file_location("who_owes_me_styles", SCRIPT)
w = importlib.util.module_from_spec(spec)
spec.loader.exec_module(w)


def run(invoices, *banks, args=(), today="2026-07-31"):
    out = io.StringIO()
    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        files = []
        for name, text in (("invoices.csv", invoices), *((f"bank{n or ''}.csv", b) for n, b in enumerate(banks))):
            files.append(str(pathlib.Path(tmp) / name))
            pathlib.Path(files[-1]).write_text(text, encoding="utf-8")
        try:
            code = w.main([*files, "--today", today, "--messages", *args])
        except SystemExit as e:
            code = e.code
    return code, out.getvalue()


def nobody(out):
    assert "LATE: 0 on 0" in out and "\n--- " not in out and "NOT SURE" not in out and "LOOK before" not in out, out


SAVINGS_BANK = ('"Auftragskonto";"Buchungstag";"Valutadatum";"Buchungstext";"Verwendungszweck";"Beguenstigter/Zahlungspflichtiger";"IBAN";"Betrag";"Waehrung"\n'
                '"DE00 1";"01.05.26";"01.05.26";"DAUERAUFTRAG";"Miete";"Hausverwaltung";"";"-700,00";"EUR"\n')
GERMAN = ("Rechnungsnr;Kunde;Datum;faellig;Betrag netto;Betrag brutto\nWZ-2026-201;Tischlerei Ährendt GmbH & Co. KG;04.05.2026;18.05.2026;1.000,00;1.190,00\n"
          "WZ-2026-202;Müller Bauunternehmung GmbH;06.05.2026;20.05.2026;500,00;595,00\nWZ-2026-203;Gärtnerei Süßkind;08.05.2026;22.05.2026;2.000,00;2.380,00\n")


def test_german_savings_bank_with_a_gross_column_cut_names_and_a_direct_debit_that_came_back_with_a_fee():
    code, out = run(GERMAN, SAVINGS_BANK + '"DE00 1";"18.05.26";"18.05.26";"GUTSCHRIFT";"Danke";"TISCHLEREI AEHRENDT GM";"";"1190,00";"EUR"\n'
                    '"DE00 1";"19.05.26";"19.05.26";"GUTSCHRIFT";"Mai";"Mueller Bau";"";"595,00";"EUR"\n"DE00 1";"22.05.26";"22.05.26";"LASTSCHRIFT";"WZ-2026-203";"Gaertnerei Suesskind";"";"2380,00";"EUR"\n'
                    '"DE00 1";"27.05.26";"27.05.26";"RUECKLASTSCHRIFT";"WZ-2026-203 Deckung";"Gaertnerei Suesskind";"";"-2386,40";"EUR"\n')
    assert "taken from the column 'betrag brutto', not from 'betrag netto'" in out and "LATE: 2,380.00 on 1 invoice" in out, out
    assert "CAME BACK" in out and "2,380.00 in on 2026-05-22 (bank.csv line 5), back on 2026-05-27 (bank.csv line 6)" in out, out
    assert "WZ-2026-202 (bank.csv line 4)" in out and "Paid in full: 2" in out and out.count("\n--- ") == 1 and "came back from the bank on 27 May" in out, out


def test_paid_swiss_bank_with_lines_above_the_header_and_names_turned_around():
    bank = ("Kontonummer:;CH00 0000\nSaldo:;4100.00\n\nDatum;Avisierungstext;Gutschrift in CHF;Lastschrift in CHF;Saldo in CHF\n01.05.2026;DAUERAUFTRAG MIETE;;900.00;3200.00\n"
            "20.05.2026;GUTSCHRIFT AEBERSOLD REGULA MITTEILUNG BILDER;480.00;;3680.00\n26.05.2026;GUTSCHRIFT SCHREINEREI ZUERCHER AG THUN;2'150.00;;5830.00\n")
    code, out = run("nr;kunde;datum;faellig;betrag chf\nF-611;Regula Aebersold;04.05.2026;03.06.2026;480.00\nF-612;Schreinerei Zürcher;11.05.2026;10.06.2026;2150.00\n", bank, args=("--dates", "dmy"))
    nobody(out)
    assert code == 0 and "Paid in full: 2" in out, out


def test_paid_dutch_bank_where_a_column_says_af_or_bij():
    bank = ('"Datum";"Naam / Omschrijving";"Rekening";"Af Bij";"Bedrag (EUR)";"Mededelingen"\n"20260501";"Verhuur Kade";"NL00";"Af";"850,00";"huur mei"\n'
            '"20260519";"Hr J de Wolff";"NL00";"Bij";"850,00";"factuur 7012"\n"20260602";"BLOEMENHANDEL VAN DER VLI";"NL00";"Bij";"1.210,00";"bedankt"\n')
    code, out = run("Factuurnummer;Klant;Factuurdatum;Vervaldatum;Totaal excl. btw;Totaal incl. btw\n7012;J. de Wolff;04-05-2026;18-05-2026;702,48;850,00\n"
                    "7013;Bloemenhandel van der Vliet B.V.;18-05-2026;01-06-2026;1000,00;1210,00\n", bank, args=("--dates", "dmy"))
    nobody(out)
    assert "2 payments in, 1 line of money out" in out and "Paid in full: 2" in out, out


def test_french_bank_debit_refused_and_a_bank_fee_apart():
    bank = ("Date;Libellé;Débit euros;Crédit euros\n02/05/2026;LOYER ATELIER;640,00;\n15/05/2026;PRLV SEPA BOULANGERIE CLAIRVAL F-88;;1 020,00\n19/05/2026;REJET PRLV BOULANGERIE CLAIRVAL PROVISION INSUFFISANTE;1 020,00;\n"
            "19/05/2026;FRAIS REJET;12,00;\n28/05/2026;VIR ETS PERRAULT ET FILS;;504,00\n")
    out = run("N° facture;Client;Date facture;Échéance;Montant HT;Montant TTC\nF-88;Boulangerie Clairval SARL;01/05/2026;15/05/2026;850,00;1020,00\nF-89;Perrault et Fils;14/05/2026;28/05/2026;420,00;504,00\n", bank)[1]
    assert "LATE: 1,020.00 on 1 invoice" in out and "CAME BACK" in out and "Paid in full: 1" in out and "not from 'montant ht'" in out, out


def test_spanish_and_italian_words_for_a_payment_that_came_back():
    inv = "number,customer,date,due,amount\nP-501,Talleres Ibarrola SL,2026-05-04,2026-05-18,900\nP-502,Officina Brambati Srl,2026-05-04,2026-05-18,430\n"
    for head, back, last in (("Fecha;Concepto;Importe", "RECIBO DEVUELTO TALLERES IBARROLA GASTOS INCL", "-904,50"), ("Data;Descrizione;Importo", "INSOLUTO TALLERES IBARROLA", "-900,00"),
                             ("Fecha;Concepto;Importe", "IMPAGADO TALLERES IBARROLA", "-900,00"), ("Data;Causale;Importo", "STORNO ADDEBITO TALLERES IBARROLA", "-903,00")):
        out = run(inv, f"{head}\n02/05/2026;AFFITTO;-400,00\n18/05/2026;TALLERES IBARROLA;900,00\n20/05/2026;OFFICINA BRAMBATI;430,00\n25/05/2026;{back};{last}\n")[1]
        assert "LATE: 900.00 on 1 invoice" in out and "CAME BACK" in out and "Paid in full: 1" in out, (back, out)


INDIA = "Date,Narration,Chq./Ref.No.,Value Dt,Withdrawal Amt.,Deposit Amt.,Closing Balance\n02/05/26,NEFT DR-OFFICE RENT,N1,02/05/26,30000.00,,90000.00\n"
PLUS_GST = ("Invoice No,Client,Invoice Date,Due Date,Taxable Value,GST 18%,Invoice Total\nQL/26-27/031,Tamarisk Realty LLP,04-05-2026,18-05-2026,100000,18000,118000\n"
            "QL/26-27/032,Tamarisk Realty LLP,11-05-2026,25-05-2026,60000,10800,70800\nQL/26-27/033,Saffronwood Interiors Pvt Ltd,12-05-2026,26-05-2026,45000,8100,53100\n")
NET_OF_TAX = INDIA + ("20/05/26,NEFT CR-ABCD0000104-TAMARISK REALTY LLP-QL031,U1,20/05/26,,108000.00,1\n28/05/26,NEFT CR-ABCD0000104-TAMARISK REALTY LLP-INV 032,U2,28/05/26,,64800.00,1\n"
                      "29/05/26,NEFT CR-EFGH0000958-SAFFRONWOOD INTERIORS PVT L-QL/033 LESS TDS,U3,29/05/26,,48600.00,1\n")


def test_paid_indian_bank_less_the_tax_the_customer_withholds():
    out = run(PLUS_GST, NET_OF_TAX, args=("--country", "india", "--dates", "dmy"))[1]
    nobody(out)
    assert out.count("= 10% of the sum before tax") == 3 and "looks like tax withheld at source, not a debt. Ask for the certificate" in out and "not from 'taxable value'" in out, out


def test_tax_withheld_once_is_only_asked_and_the_option_settles_it():
    inv, bank = "number,customer,date,due,amount\nQ-701,Oleander Clinic,2026-05-04,2026-05-18,2000\n", "Date,Description,Amount\n2026-05-02,RENT,-9\n2026-05-19,OLEANDER CLINIC Q-701,1800\n"
    out = run(inv, bank)[1]
    assert "exactly 10% is missing" in out and "\n--- " not in out, out
    out = run(inv, bank, args=("--withheld", "10"))[1]
    nobody(out)
    assert "Q-701  Oleander Clinic  200.00 missing of 2,000.00 = 10%" in out, out
    assert run(inv, bank, args=("--withheld", "90"))[0] == 2


def test_indian_bank_with_dr_and_cr_and_a_cheque_return_with_charges():
    bank = ("Statement of account,,,\nTransaction Date,Transaction Remarks,Cr/Dr,Transaction Amount(INR)\n02/05/2026,RENT,DR,\"30,000.00\"\n20/05/2026,CLG/JUNIPER STATIONERS/000123,CR,\"41,000.00\"\n"
            "22/05/2026,O/W RTN CHQ JUNIPER STATIONERS INSUFF FUNDS,DR,\"41,000.00\"\n23/05/2026,UPI/MARIGOLD TIFFINS/may,CR,\"7,500.00\"\n")
    out = run("invoice no,client,date,due,amount\nK-41,Juniper Stationers,2026-05-04,2026-05-18,41000\nK-42,Marigold Tiffins,2026-05-04,2026-05-18,7500\n", bank, args=("--dates", "dmy"))[1]
    assert "2 payments in" in out and "LATE: 41,000.00 on 1 invoice" in out and "CAME BACK" in out and "Paid in full: 1" in out, out


def test_paid_british_app_bank_with_the_number_only_and_a_card_reader():
    bank = ("Date,Counter Party,Reference,Type,Amount (GBP),Balance (GBP),Spending Category\n01/05/2026,Quarry Lane Units,UNIT 3,DIRECT DEBIT,-300.00,900.00,RENT\n14/05/2026,L Tremayne,412 thanks,FASTER PAYMENT,85.00,985.00,INCOME\n"
            "18/05/2026,Card Reader Payout,15-17 MAY,FASTER PAYMENT,241.80,1226.80,INCOME\n22/05/2026,Wexcombe Choir,summer,FASTER PAYMENT,120.00,1346.80,INCOME\n")
    code, out = run("No,Customer,Sent,Due,Total GBP\n412,private (Mrs Tremayne),04/05/2026,18/05/2026,85.00\n413,Wexcombe Community Choir,08/05/2026,22/05/2026,120.00\n", bank, args=("--country", "uk"))
    nobody(out)
    assert code == 0 and "Paid in full: 2" in out and "CARD AND PAYOUT SERVICES: 241.80 in 1 payment" in out and "MONEY IN WITH NO INVOICE" not in out, out


def test_british_cheque_words():
    for back in ("UNPAID CHEQUE THORNFIELD NURSERY", "CHQ RETURNED REFER TO DRAWER", "RTD CHQ 000191 THORNFIELD NURSERY", "UNPAID CHQ THORNFIELD NURSERY PLUS FEE"):
        fee = 8 if "FEE" in back else 0
        out = run("number,customer,date,due,amount\nT-901,Thornfield Nursery,2026-05-04,2026-05-18,610\nT-902,Marlpit Hall,2026-05-04,2026-05-18,75\n",
                  "Transaction Date,Transaction Description,Debit Amount,Credit Amount\n02/05/2026,RENT,200,\n19/05/2026,THORNFIELD NURSERY 000191,,610\n20/05/2026,MARLPIT HALL,,75\n25/05/2026," + back + f",{610 + fee},\n")[1]
        assert "LATE: 610.00 on 1 invoice" in out and "CAME BACK" in out, (back, out)


AMERICA = ("Invoice #,Client,Issue Date,Due Date,Amount (USD),PO,Status\nINV-3301,Larkspur & Dunn Films,2026-05-04,2026-05-18,1850,,Sent\nINV-3302,Bellwether University Press Office,2026-05-05,2026-05-19,2240,BU-7781,Sent\n"
           "INV-3303,Copperline Podcasts,2026-05-06,2026-05-20,540,,Sent\nINV-3304,Tern Street Church,2026-05-07,2026-05-21,320,,Sent\n")
CHECKING = ('Details,Posting Date,Description,Amount,Type,Balance\nDEBIT,05/01/2026,"ORIG CO NAME:OFFICES CO ENTRY DESCR:RENT",-900.00,ACH_DEBIT,1\nCREDIT,05/18/2026,"ORIG CO NAME:LARKSPUR DUNN FI CO ENTRY DESCR:PAYMENTS",1850.00,ACH_CREDIT,1\n'
            'CREDIT,05/20/2026,"ORIG CO NAME:BELLWETHER UNIV AP IND ID:BU-7781",2240.00,ACH_CREDIT,1\nCREDIT,05/21/2026,"ORIG CO NAME:STRIPE CO ENTRY DESCR:TRANSFER",524.04,ACH_CREDIT,1\nCREDIT,05/22/2026,"REMOTE ONLINE DEPOSIT # 1",320.00,CHECK_DEPOSIT,1\n')
STRIPE = ("id,Type,Amount,Fee,Net,Currency,Created (UTC),Description\ntxn_1,charge,540.00,15.96,524.04,usd,2026-05-19T15:12,Copperline Podcasts - INV-3303\ntxn_2,payout,-524.04,0.00,-524.04,usd,2026-05-21T03:10,STRIPE PAYOUT\n")


def test_american_bank_with_cut_names_a_stripe_payout_and_a_cheque_deposit():
    out = run(AMERICA, CHECKING)[1]
    assert "PAID, by a cut or short name and the right sum" in out and "INV-3301" in out.split("PAID, by")[1].split("\n")[0] and "Paid in full: 2" in out, out
    assert "INV-3303" in out.split("NOT SURE")[1] and "from a card or payout service. That is INV-3303 less a fee" in out and "\n--- " not in out, out
    assert "INV-3304  Tern Street Church  320.00 USD  = bank.csv line 6" in out, out


def test_paid_american_bank_with_the_list_of_the_card_service():
    out = run(AMERICA.replace("INV-3304,Tern Street Church,2026-05-07,2026-05-21,320,,Sent\n", ""), CHECKING.replace('CREDIT,05/22/2026,"REMOTE ONLINE DEPOSIT # 1",320.00,CHECK_DEPOSIT,1\n', ""), STRIPE)[1]
    nobody(out)
    assert "Paid in full: 3" in out and "LEFT OUT, money of your own" in out and "SERVICES" not in out, out


def test_one_cheque_of_a_larger_deposit_came_back():
    bank = ('Posting Date,Description,Amount\n05/01/2026,RENT,-5\n05/20/2026,REMOTE ONLINE DEPOSIT # 3,2170.00\n05/27/2026,"DEPOSITED ITEM RETURNED NSF # OF ITEMS00001 CK#:0002290",-1850.00\n05/27/2026,DEPOSITED ITEM RETURNED FEE,-12.00\n')
    out = run(AMERICA, bank)[1]
    assert "the bank sent 1,850.00 back on 2026-05-27 (bank.csv line 4), the sum of this invoice" in out and "\n--- " not in out, out


def test_paid_wallet_export_with_gross_fee_and_net():
    bank = ('"Date","Time","Name","Type","Status","Currency","Gross","Fee","Net","Invoice Number"\n"01/05/2026","10:00","Shop Rent","Payment","Completed","EUR","-90,00","0,00","-90,00",""\n'
            '"19/05/2026","11:00","Ilse Quandt","Express Payment","Completed","EUR","240,00","-7,40","232,60","W-81"\n"20/05/2026","11:00","Ilse Quandt","Express Payment","Denied","EUR","99,00","0,00","99,00","W-82"\n')
    code, out = run("number,customer,date,due,amount\nW-81,Ilse Quandt,2026-05-04,2026-05-18,240\n", bank)
    nobody(out)
    assert "Paid in full: 1" in out and "the bank says 'denied', so it is not counted" in out, out


def test_a_payment_that_is_still_pending_stops_the_message():
    bank = "Completed Date,Description,Amount,Currency,State\n2026-05-01,Rent,-5,GBP,COMPLETED\n2026-07-29,Payment from Hazelmere Vets,310.00,GBP,PENDING\n2026-05-20,Payment from Odd Fellow,12.00,GBP,COMPLETED\n"
    out = run("number,customer,date,due,amount\nV-61,Hazelmere Vets,2026-05-04,2026-05-18,310\n", bank)[1]
    assert "STILL PENDING at the bank" in out and "\n--- " not in out and "LATE: 0" not in out and "310.00 came in on 2026-07-29" in out, out


# --- the safety rule ---------------------------------------------------------------------------------------------
FOUR = ("number,customer,date,due,amount\nB-800,Tiller Boats,2026-05-01,2026-05-15,9000\nB-801,Hollin Dairy,2026-05-04,2026-05-18,1000\nB-802,Pewter Lane Vets,2026-05-05,2026-05-19,730\nB-803,Osprey Rowing,2026-05-06,2026-05-20,415\nB-804,Kelda Archive,2026-05-07,2026-05-21,268\n")
RENT = "Date,Description,Amount\n2026-05-01,RENT,-5\n2026-05-12,TILLER BOATS B-800,9000\n"


def test_nothing_speaks_for_a_payment_and_everybody_gets_a_message():
    out = run(FOUR, RENT)[1]
    assert "LATE: 2,413.00 on 4 invoices" in out and out.count("\n--- ") == 4 and "NO MESSAGE" not in out, out


def test_money_with_no_owner_that_could_be_the_invoice_replaces_the_message_by_one_line():
    for line, word in (("2026-05-25,ZYX TREASURY,718", "this sum less 12.00: a fee?"), ("2026-05-25,ZYX TREASURY,657", "this sum less 10%"),
                       ("2026-05-25,ZYX,460\n2026-05-26,ZYX,270", "Together that is this sum"), ("2026-05-25,ZYX TREASURY,365", "Half of this sum"), ("2026-05-25,PEWTER HOLDINGS,600", "names a part of theirs"),
                       ("2026-05-25,PEWTER LANE VETS,55", "from them")):
        out = run(FOUR, RENT + line + "\n")[1]
        assert out.count("\n--- ") == 3 and "--- Pewter" not in out and "LATE: 1,683.00 on 3 invoices" in out, (line, out)
        assert word in out.split("NO MESSAGE YET")[1].split("\n---")[0], (line, out)


def test_a_card_payout_can_hold_each_smaller_invoice_of_a_customer_who_never_paid_by_transfer():
    out = run(FOUR, RENT + "2026-05-25,PAYPAL TRANSFER,704.20\n")[1]
    assert "That is B-802 less a fee. Look in the list of the service who paid" in out and out.count("from a card or payout service") == 3 and "\n--- " not in out, out


def test_a_cash_deposit_with_no_name_speaks_for_each_invoice_it_could_hold():
    out = run(FOUR, RENT + "2026-05-25,CASH DEPOSIT,735\n")[1]
    assert out.count("LOOK FIRST: 735.00 came in on 2026-05-25 (bank.csv line 4), a cheque or cash with no name") == 3 and "\n--- " not in out, out


def test_checked_gives_the_message_back():
    bank = RENT + "2026-05-25,ZYX TREASURY,718\n"
    out = run(FOUR, bank, args=("--checked", "B-802"))[1]
    assert out.count("\n--- ") == 4 and "NO MESSAGE YET" not in out, out
    code, out = run(FOUR, bank, args=("--checked", "B-999"))
    assert code == 2 and "not in the invoice list" in out, out
    bank = bank.replace("ZYX TREASURY,718", "STRIPE PAYOUT,5000")
    assert "\n--- " not in run(FOUR, bank)[1] and run(FOUR, bank, args=("--checked", "payouts"))[1].count("\n--- ") == 4


def test_more_than_a_third_in_doubt_stops_all_messages_and_renames_the_list():
    out = run(FOUR, RENT + "2026-05-25,ZYX TREASURY,718\n2026-05-26,ZYX TREASURY,405\n")[1]
    assert "NOT SURE: 2,413.00 on 4 invoices look late, but 2 of 4 late invoices may be paid" in out and "NO MESSAGES: 2 of 4" in out and "\n--- " not in out and "\nLATE" not in out, out
    out = run(FOUR, RENT + "2026-05-27,ZYX TREASURY,5555\n")[1]
    assert "of the money in has no owner yet" in out and "NOT SURE: " in out and "\n--- " not in out, out


def test_the_names_cannot_be_compared():
    greek = FOUR.replace("Pewter Lane Vets", "Αθηνά Καφέ")
    out = run(greek, RENT + "2026-05-25,ATHINA KAFE,300\n")[1]
    assert "other letters than your list" in out and out.count("\n--- ") == 3, out


def test_what_your_own_list_says_stops_the_message():
    rows = FOUR.replace("amount\n", "amount,status\n").replace(",9000\n", ",9000,paid\n").replace(",1000\n", ",1000,open\n").replace(",730\n", ",730,Paid by card\n").replace(",415\n", ",415,sent\n").replace(",268\n", ",268,half paid\n")
    out = run(rows, RENT)[1]
    assert "your own list says 'Paid by card'" in out and out.count("\n--- ") == 3, out


def test_an_invoice_due_before_the_export_starts_gets_no_message():
    out = run(FOUR.replace("2026-05-05,2026-05-19", "2026-03-05,2026-03-19"), RENT)[1]
    assert "B-802  Pewter Lane Vets: it was due before the bank export starts (2026-05-01)" in out and out.count("\n--- ") == 3 and "LATE: 2,413.00" in out, out


def test_a_cut_name_two_customers_share_and_a_cut_name_with_another_sum_prove_nothing():
    inv = "number,customer,date,due,amount\nB-811,Swimming School Harrow,2026-05-04,2026-05-18,300\nB-812,Swimming School Hendon,2026-05-04,2026-05-18,300\nB-813,Zimmerhandwerk Oberlauf GmbH,2026-05-04,2026-05-18,900\n"
    out = run(inv, RENT + "2026-05-20,SWIMMING SCHOOL H,300\n2026-05-21,ZIMMERHANDWERK OBER,400\n")[1]
    assert "Paid in full: 0" in out and "\n--- " not in out and "came in)" not in out and "300.00 = B-811 of Swimming School Harrow or B-812 of Swimming School Hendon" in out, out


def test_two_sums_two_ways_to_name_them():
    for head, row, want in (("nr,kunde,due,netto,brutto", "1,A,2026-05-18,100,119", "gross"), ("nr,client,due,total ht,total ttc", "1,A,2026-05-18,100,120", "gross"), ("no,client,due,amount,total incl. vat", "1,A,2026-05-18,100,120", "gross"),
                            ("no,client,due,subtotal,vat,amount due", "1,A,2026-05-18,100,20,120", "total"), ("no,client,due,net amount,vat", "1,A,2026-05-18,100,20", "added")):
        out = run(head + "\n" + row.replace("1,A", "KK-551,Hollin Dairy") + "\n", RENT)[1]
        assert "KK-551  Hollin Dairy  1" in out and "Dairy  100.00" not in out and ("are added" if want == "added" else "The sum is taken from the column") in out, (head, out)


def test_money_in_another_currency_stops_the_message():
    out = run("number,customer,date,due,amount,currency\nX-1201,Skagen Stolar,2026-05-04,2026-05-18,1950,EUR\n", "date,text,amount_sek\n2026-05-01,HYRA,-9\n2026-05-20,SKAGEN STOLAR,21700\n")[1]
    assert "in another currency from them" in out and "\n--- " not in out, out


def test_no_message_to_anybody_who_paid_in_five_hundred_made_up_years():
    """Each invoice is paid in a known way or not at all. Whoever paid in full must never be in a message or in the LATE list, and half of those who did not must still be found."""
    names = ["Alder & Finch Films", "Bäckerei Quendel GmbH", "Müller Bauunternehmung GmbH", "Corvid Learning Co-op", "The Tin Whistle (events)", "Anna Lövgren", "Praxis Dr. Ostrow", "Halcyon Media Group", "Kita Pusteblume e.V."]
    owing = found = 0
    for seed in range(500):
        r, inv, bank, truth = random.Random(seed), [], [(dt.date(2026, 3, 2), "RENT", -900.0)], {}
        for k in range(r.randint(4, 14)):
            name, day, sum_ = r.choice(names), dt.date(2026, 3, 2) + dt.timedelta(days=r.randrange(90)), round(r.choice([r.randrange(100, 4000, 5), r.uniform(100, 4000)]), 2)
            number, pay, text = f"AF-{300 + k}", day + dt.timedelta(days=r.randrange(3, 40)), w.fold(name).upper()
            inv.append((number, name, day, day + dt.timedelta(days=14), sum_))
            how = truth[number] = r.choice(["no", "no", "number", "short", "name", "cut", "other", "fee", "discount", "service", "cheque", "tax", "wrong"])
            line = {"number": (f"X {number}", sum_), "short": (f"{text} {300 + k}", sum_), "name": (text, sum_), "cut": (text[:r.randint(8, 14)], sum_), "other": (f"ZORBLAX HOLDINGS {k}", sum_),
                    "fee": (r.choice([text, "WIRE IN GHX"]), round(sum_ - r.choice([5, 12]), 2)), "discount": (r.choice([text, "KREDITOR LAUF"]), round(sum_ * 0.98, 2)), "service": ("STRIPE TRANSFER", round(sum_ * 0.971 - 0.3, 2)),
                    "cheque": ("MOBILE DEPOSIT 4", sum_), "tax": (r.choice([text, "NEFT QQZ"]), round(sum_ * 0.9, 2)), "wrong": (f"{text} INV AF-{360 + k}", sum_)}.get(how)
            if line:
                bank.append((pay, *line))
        if len(bank) == 1:
            continue
        out = run("number,customer,date,due,amount\n" + "\n".join(f'{n},"{c}",{a},{b},{s}' for n, c, a, b, s in inv), "date,text,amount\n" + "\n".join(f'{d},"{t}",{s}' for d, t, s in sorted(bank)), today="2026-08-01")[1]
        letters, late = "\n".join(out.split("\n--- ")[1:]), out.split("\nLATE:")[1].split("\n\n")[0] if "\nLATE:" in out else ""
        for number, how in truth.items():
            assert how == "no" or number not in letters and number not in late, (seed, number, how, out)
            owing, found = owing + (how == "no"), found + (how == "no" and (number in late or number in out.split("NOT SURE")[-1]))
    assert found > owing / 2, (found, owing)
