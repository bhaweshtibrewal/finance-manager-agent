import datetime as dt
import importlib.util
import pathlib
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("ledger_check", ROOT / "skills/finance-manager-agent/scripts/ledger_check.py")
lc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lc)
TODAY = dt.date(2026, 1, 10)


def one(**row):
    base = {"vendor": "v", "limit": "", "usage": "", "read_on": "2026-01-05"}
    base.update(row)
    return lc.check_rows([base], TODAY)[0]


def test_usage_over_80_percent_is_flagged():
    _, flags, notes = one(limit="5,000", usage="4,100")
    assert any(f.startswith("USAGE 82%") for f in flags) and "room left 18%" in notes


def test_usage_under_80_percent_is_ok():
    _, flags, _ = one(limit="1000", usage="500")
    assert flags == []


def test_stale_and_missing_read_date():
    assert any(f.startswith("STALE read 40 days") for f in one(read_on="2025-12-01")[1])
    assert any("no read date" in f for f in one(read_on="")[1])


def test_renewal_inside_30_days():
    assert any(f.startswith("RENEWS in 10 days") for f in one(renews="2026-01-20")[1])
    assert one(renews="2026-03-20")[1] == []


def test_annual_and_seats():
    flags = one(monthly_price="15", annual_price="144", months_used="8", paid_seats="3", active_users="2")[1]
    assert "ANNUAL saves 108.00 a year" in flags and "SEATS 1 unused" in flags
    assert one(monthly_price="15", annual_price="144", months_used="4")[1] == []


def test_unknown_is_not_guessed():
    _, flags, notes = one(limit="unknown", usage="300")
    assert "room left unknown" in notes and flags == ["UNKNOWN limit"]


def test_cli_on_template_and_missing_columns():
    template = ROOT / "skills/finance-manager-agent/references/ledger-template.csv"
    assert lc.main([str(template), "--today", "2026-01-10"]) == 1
    bad = pathlib.Path(tempfile.mkdtemp()) / "bad.csv"
    bad.write_text("vendor,usage\nx,1\n")
    assert lc.main([str(bad)]) == 2



# --- crew profile (.crew/) -------------------------------------------------------------------------------
def _load_fresh(rel, name):
    import importlib.util as _iu
    import pathlib as _pl
    root = _pl.Path(__file__).resolve().parents[1]
    sp = _iu.spec_from_file_location(name + "_profile_test", root / rel)
    mod = _iu.module_from_spec(sp)
    sp.loader.exec_module(mod)
    return mod


def _in_temp_dir(fn):
    import os as _os
    import tempfile as _tf
    old = _os.getcwd()
    with _tf.TemporaryDirectory() as tmp:
        _os.chdir(tmp)
        try:
            return fn(tmp)
        finally:
            _os.chdir(old)

REL = "skills/finance-manager-agent/scripts/ledger_check.py"


def test_runs_with_no_crew_folder_and_reads_profile():
    import os
    mod = _load_fresh(REL, "ledger_check")
    def body(tmp):
        assert mod.load_profile(".crew/profile.md") == {}
        import contextlib, io
        with open("ledger.csv", "w") as fh:
            fh.write("vendor,limit,usage,read_on\nExample mail,5000,4100,2026-01-02\n")
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            assert mod.main(["ledger.csv", "--today", "2026-01-05"]) in (0, 1), "runs with no .crew/ folder"
        os.makedirs(".crew")
        with open(".crew/finance-manager-agent.md", "w") as fh:
            fh.write("budget_warn_percent: 70\n")
        assert mod._pick(None, mod.load_profile(".crew/profile.md"), "budget_warn_percent", float, 80.0) == 70.0
        with open(".crew/finance-manager-agent.md", "w") as fh:
            fh.write("budget_warn_percent: 70%\n")
        assert mod._pick(None, mod.load_profile(".crew/profile.md"), "budget_warn_percent", mod.percent, 80.0) == 70.0
        assert mod._pick(90.0, mod.load_profile(".crew/profile.md"), "budget_warn_percent", float, 80.0) == 90.0
    _in_temp_dir(body)


def test_annual_saving_counts_every_paid_seat():
    _, flags, _ = one(monthly_price="15", annual_price="144", months_used="8", paid_seats="3", active_users="2")
    assert "ANNUAL saves 108.00 a year" in flags
    _, flags, _ = one(monthly_price="15", annual_price="144", months_used="8")
    assert "ANNUAL saves 36.00 a year" in flags


# --- hard inputs that used to give a false "ok" ------------------------------------------------------------
def run(data, *args):
    import contextlib
    import io
    out = io.StringIO()
    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        p = pathlib.Path(tmp) / "ledger.csv"
        p.write_bytes(data if isinstance(data, bytes) else data.encode())
        code = lc.main([str(p), "--today", "2026-01-15", "--profile", "", *args])
    return code, out.getvalue()


def test_a_renewal_date_that_passed_is_flagged():
    code, out = run("vendor,limit,usage,read_on,renews\nPast,1000,100,2026-01-14,2026-01-10\n")
    assert code == 1 and "OVERDUE renewal date 2026-01-10 passed 5 days ago" in out, out


def test_limit_zero_or_unknown_is_never_ok():
    for limit, usage in (("0", "5"), ("0", "0"), ("unknown", "unknown"), ("", "300"), ("1000", ""), ("1000", "Unknown")):
        flags = one(limit=limit, usage=usage)[1]
        assert flags and flags[0].split()[0] in ("USAGE", "UNKNOWN"), (limit, usage, flags)
    assert one(limit="", usage="")[1] == [] and one(limit="n/a", usage="300")[1] == []  # sold without a limit


def test_a_decimal_comma_is_refused_and_thousands_are_read():
    for bad in ("1,5", "1.234,56", "12,34", "nan", "inf", "5 GB"):
        assert any(f.startswith("UNREADABLE limit") for f in one(limit=bad, usage="1.2")[1]), bad
    for good, value in (("1,200", 1200), ("$1,200.50", 1200.5), ("1 200 EUR", 1200), ("12,00,000", 1200000), ("Rs. 500", 500)):
        assert lc.num(good) == value, good


def test_an_unreadable_cell_does_not_hide_the_other_rows():
    code, out = run("vendor,limit,usage,read_on,renews\nA,1000,100,2026-01-14,soon\nB,100,99,2026-01-14,\n")
    assert code == 1 and "UNREADABLE renews 'soon'" in out and "USAGE 99%" in out, out


def test_a_read_date_in_the_future_is_flagged():
    assert any("in the future" in f for f in one(limit="10", usage="1", read_on="2027-01-10")[1])


def test_excel_files_with_a_mark_are_read():
    text = "vendor,limit,usage,read_on\nA,1000,100,2026-01-14\n"
    for data in (text.encode("utf-8-sig"), text.encode("utf-16")):
        code, out = run(data)
        assert code == 0 and "A: room left 90% | ok" in out, out


def test_a_ledger_with_no_rows_is_not_ok():
    for data in ("vendor,limit,usage,read_on\n", "vendor,limit,usage,read_on\n,,,\n", ""):
        code, out = run(data)
        assert code == 2 and "error" in out, out


def test_warn_at_reads_80_and_80_percent_and_a_fraction():
    row = "vendor,limit,usage,read_on\nA,1000,750,2026-01-14\n"
    for v in ("70", "70%", "0.7"):
        assert run(row, "--warn-at", v)[0] == 1
    assert run(row, "--warn-at", "80%")[0] == 0
