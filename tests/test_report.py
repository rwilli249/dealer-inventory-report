from inventory import history, report
from inventory.classify import classify
from inventory.model import IN_STOCK, IN_TRANSIT, Vehicle
from inventory.scrape import DealerResult, _assign_store

DEALER = {"name": "Test Chevy", "brand": "chevrolet", "label": "Test", "platform": "dealeron",
          "site": "https://x", "store": "Redford"}


def V(**kw):
    v = Vehicle(dealer="Test Chevy", **kw)
    classify(v)
    return v


def test_counts_only_this_store_and_new():
    vs = [
        V(condition="New", status=IN_STOCK, make="Chevrolet", model="Silverado 1500", engine="TurboMax engine"),
        V(condition="New", status=IN_TRANSIT, make="Chevrolet", model="Silverado 1500", engine="5.3L V8"),
        V(condition="Used", make="Chevrolet", model="Silverado 1500"),
        V(condition="Used", make="Toyota", model="RAV4", at_this_store="No"),
    ]
    c = report.counts_for("chevrolet", vs, "dealeron")
    assert c["Silverado All"] == 2 and c["Silverado 2.7"] == 1 and c["Silverado 5.3"] == 1
    assert c["Used"] == 1 and c["All New"] == 2 and c["New In Stock Now"] == 1


def test_store_assignment_marks_and_drops():
    raw = [Vehicle(vin="A", listed_at="Redford", condition="New"), Vehicle(vin="B", listed_at="Southfield", condition="Used")]
    rows, note = _assign_store(DEALER, raw)
    assert [r.at_this_store for r in rows] == ["Yes", "No"] and note is None
    rows, _ = _assign_store({**DEALER, "drop_other_stores": True}, raw)
    assert [r.vin for r in rows] == ["A"]
    rows, note = _assign_store({**DEALER, "store": "Nowhere", "drop_other_stores": True}, raw)
    assert len(rows) == 2 and "check the store setting" in note


def test_history_uses_last_good_run_per_dealer(tmp_path):
    history.save(tmp_path, "2026-12-01", {"A": {"Trax": 1}, "B": {"Trax": 5}})
    history.save(tmp_path, "2026-12-08", {"A": {"Trax": 2}})  # B failed that week
    prev = history.previous(tmp_path, "2026-12-15")
    assert prev["A"] == ("2026-12-08", {"Trax": 2}) and prev["B"] == ("2026-12-01", {"Trax": 5})


def test_failed_dealer_shows_failed_not_zero(tmp_path):
    from openpyxl import load_workbook
    ok = DealerResult(dealer=DEALER, vehicles=[V(condition="New", status=IN_STOCK, make="Chevrolet", model="Trax")], ok=True)
    bad = DealerResult(dealer={**DEALER, "name": "Broken", "label": "Broken"}, ok=False, error="Blocked")
    out = report.write([ok, bad], {"Test Chevy": ("2026-12-01", {"Trax": 3})}, "2026-12-08", tmp_path / "r.xlsx")
    ws = load_workbook(out)["Chevrolet Summary"]
    assert ws["C3"].value == 1 and ws["C4"].value == -2
    assert ws["C5"].value == "FAILED"


def test_email_skips_without_smtp(tmp_path, monkeypatch):
    from inventory import mailer
    monkeypatch.delenv("SMTP_HOST", raising=False)
    f = tmp_path / "r.xlsx"
    f.write_bytes(b"x")
    assert mailer.send({"email": {"enabled": True, "recipients": ["a@b.c"]}}, f, "2026-12-14", "hi", log=lambda *_: None) is False
    assert mailer.send({"email": {"enabled": False, "recipients": ["a@b.c"]}}, f, "2026-12-14", "hi", log=lambda *_: None) is False


def test_in_stock_blank_when_site_shows_no_status():
    from inventory.model import NOT_SHOWN
    vs = [V(condition="New", status=NOT_SHOWN, make="Chevrolet", model="Trax")]
    c = report.counts_for("chevrolet", vs, "dealerinspire")
    assert c["New In Stock Now"] is None and c["Trax"] == 1


def test_email_test_override_without_smtp(tmp_path, monkeypatch):
    from inventory import mailer
    monkeypatch.delenv("SMTP_HOST", raising=False)
    monkeypatch.setenv("EMAIL_TEST_TO", "t@x.y")
    logs = []
    f = tmp_path / "r.xlsx"
    f.write_bytes(b"x")
    assert mailer.send({"email": {"enabled": False, "recipients": ["a@b.c"]}}, f, "d", "s", log=logs.append) is False
    assert any("only to t@x.y" in m for m in logs) and any("SMTP_HOST" in m for m in logs)


def test_smtp_settings_forgive_paste_mistakes(monkeypatch):
    from inventory import mailer
    monkeypatch.setenv("SMTP_PORT", "SMTP_PORT=587")
    monkeypatch.setenv("SMTP_HOST", ' "smtp.gmail.com" ')
    assert mailer._port(lambda *_: None) == 587
    assert mailer._setting("SMTP_HOST") == "smtp.gmail.com"
    logs = []
    monkeypatch.setenv("SMTP_PORT", "five eight seven")
    assert mailer._port(logs.append) == 587 and "SMTP_PORT" in logs[0]


def test_email_failure_does_not_crash(monkeypatch, tmp_path):
    import smtplib
    from inventory import mailer

    class Refuse:
        def __init__(self, *a, **k): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def starttls(self): pass
        def login(self, u, p): raise smtplib.SMTPAuthenticationError(535, b"bad")

    monkeypatch.setattr(mailer.smtplib, "SMTP", Refuse)
    for k, v in {"SMTP_HOST": "smtp.gmail.com", "SMTP_PORT": "587", "SMTP_USER": "u@gmail.com",
                 "SMTP_PASSWORD": "abcd efgh ijkl mnop"}.items():
        monkeypatch.setenv(k, v)
    f = tmp_path / "r.xlsx"
    f.write_bytes(b"x")
    logs = []
    assert mailer.send({"email": {"enabled": True, "recipients": ["a@b.c"]}}, f, "d", "s", log=logs.append) is False
    assert any("app password" in m for m in logs)


def test_previous_prefers_a_run_about_a_week_old(tmp_path):
    import json
    from inventory import history
    for d, n in (("2026-12-14", 1), ("2026-12-21", 2), ("2026-12-22", 3)):
        (tmp_path / f"{d}.json").write_text(json.dumps({"A": {"All New": n}, **({"B": {"All New": n}} if d != "2026-12-21" else {})}))
    prev = history.previous(tmp_path, "2026-12-27")
    assert prev["A"][0] == "2026-12-21"      # 6 days old beats the 5-day-old test run
    assert prev["B"][0] == "2026-12-14"      # B failed on the 21st, so its last week-old run
    only_recent = history.previous(tmp_path, "2026-12-23")
    assert only_recent["A"][0] == "2026-12-14"
    (tmp_path / "2026-12-14.json").unlink()
    assert history.previous(tmp_path, "2026-12-23")["A"][0] == "2026-12-22"  # nothing old enough: newest
