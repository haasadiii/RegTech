"""Evidence upload security, integrity hashing, versions, review SoD and audit-chain tamper detection."""

import io
import sqlite3
import zipfile
from datetime import date

import pytest

from regtech.v3.evidence_store import EvidenceStore, UploadRejected, safe_display_name, validate_upload
from regtech.v3.schemas import EvidenceMetadata, ReviewDecision
from regtech.v3.service import ServiceError

MB = 1024 * 1024


def ooxml(kind="xlsx", extra=None, big=None):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("xl/workbook.xml" if kind == "xlsx" else "word/document.xml", "<x/>")
        for n, d in (extra or {}).items():
            z.writestr(n, d)
        if big:
            z.writestr("xl/big.bin", b"\0" * big)
    return buf.getvalue()


@pytest.mark.parametrize(
    "name,data,msg",
    [
        ("evil.exe", b"MZ\x90\x00", "not allowed"),
        ("report.pdf.exe", b"MZ", "not allowed"),
        ("invoice.exe.pdf", b"%PDF-1.7", "not allowed"),  # dangerous suffix anywhere in the name
        ("page.html", b"<script>alert(1)</script>", "not allowed"),
        ("image.svg", b"<svg onload=alert(1)>", "not allowed"),
        ("noext", b"hello", "no extension"),
        ("empty.txt", b"", "empty"),
        ("fake.pdf", b"\x89PNG\r\n\x1a\nxxxx", "does not match"),
        ("fake.png", b"%PDF-1.4", "does not match"),
        ("active.pdf", b"%PDF-1.7\n1 0 obj << /OpenAction 2 0 R /JS (app.alert(1)) >>", "active content"),
        ("nul.txt", b"abc\x00def", "binary content"),
        ("latin.csv", "caf\u00e9".encode("latin-1"), "UTF-8"),
        ("bad.json", b"{not json", "invalid JSON"),
        ("macro.xlsx", ooxml(extra={"xl/vbaProject.bin": b"x"}), "macro"),
        ("slip.docx", ooxml("docx", extra={"../../evil.txt": b"x"}), "unsafe paths"),
        ("bomb.xlsx", ooxml(big=20 * MB), "zip bomb"),
        ("mismatch.docx", ooxml("xlsx"), "does not match"),
        ("notzip.xlsx", b"PK\x03\x04garbage", "corrupt"),
    ],
)
def test_dangerous_or_malformed_uploads_rejected(name, data, msg):
    with pytest.raises(UploadRejected, match=msg):
        validate_upload(name, data, 5 * MB)


def test_size_limit_enforced():
    with pytest.raises(UploadRejected, match="limit"):
        validate_upload("big.txt", b"a" * (5 * MB + 1), 5 * MB)
    assert validate_upload("ok.txt", b"a" * (5 * MB), 5 * MB).sha256


@pytest.mark.parametrize(
    "raw", ["../../etc/passwd.txt", "..\\..\\windows\\x.txt", "/abs/path/x.txt", "a/b/../../c.txt", "C:\\x\\y.txt"]
)
def test_path_traversal_names_are_neutralised(tmp_path, raw):
    assert (
        "/" not in safe_display_name(raw)
        and "\\" not in safe_display_name(raw)
        and not safe_display_name(raw).startswith(".")
    )
    store = EvidenceStore(tmp_path / "evidence", 5 * MB)
    vf, stored = store.save("EVD-101", 1, raw, b"synthetic")
    p = store.path_for(stored)
    assert p.resolve().is_relative_to((tmp_path / "evidence").resolve())
    with pytest.raises(UploadRejected):
        store.path_for("../../outside.txt")
    with pytest.raises(UploadRejected):
        store.save("../EVD-101", 1, "x.txt", b"x")


def _meta(**kw):
    base = dict(
        control_id="CTL-IAM-03",
        title="PIM export (SYNTHETIC)",
        evidence_type="Configuration export",
        classification="Internal",
        owner="CISO",
        evidence_date=date(2026, 12, 10),
        synthetic_confirmation=True,
    )
    base.update(kw)
    return EvidenceMetadata(**base)


def test_synthetic_confirmation_required():
    with pytest.raises(ValueError):
        _meta(synthetic_confirmation=False)


def test_evidence_register_version_review_and_integrity(pf):
    eid = pf.svc.register_evidence(_meta(supersedes="EVD-016"), "pim.csv", b"role,count\nadmin,0\n", "Uploader U")
    item = next(e for e in pf.svc.workspace_evidence() if e["id"] == eid)
    assert item["review_status"] == "Pending review"
    reg = {r["Evidence ID"]: r for r in pf.svc.evidence_register()}
    assert reg[eid]["Used in conclusions"].startswith("No")  # pending evidence never counts
    with pytest.raises(ServiceError, match="differ"):
        pf.svc.review_evidence(eid, ReviewDecision(decision="Approve", reviewer="Uploader U"))
    with pytest.raises(ServiceError, match="differ"):
        pf.svc.review_evidence(eid, ReviewDecision(decision="Approve", reviewer="CISO"))  # owner cannot self-accept
    pf.svc.review_evidence(eid, ReviewDecision(decision="Approve", reviewer="Reviewer R"))
    reg = {r["Evidence ID"]: r for r in pf.svc.evidence_register()}
    assert (
        reg[eid]["Used in conclusions"] == "Yes" and reg["EVD-016"]["Engine status (as of assessment)"] == "Superseded"
    )
    v = pf.svc.add_evidence_version(eid, "pim_v2.csv", b"role,count\nadmin,0\nreader,3\n", "Uploader U")
    assert v == 2
    assert next(e for e in pf.svc.workspace_evidence() if e["id"] == eid)["review_status"] == "Pending review"
    assert all(r["Integrity"] == "OK" for r in pf.svc.verify_evidence_integrity())
    vers = pf.svc.evidence_versions(eid)
    pf.svc.store.path_for(vers[0]["stored_name"]).write_bytes(b"tampered")
    assert [r["Integrity"] for r in pf.svc.verify_evidence_integrity()].count("MISMATCH / MISSING") == 1


def test_rejected_upload_is_audited_and_not_stored(pf):
    with pytest.raises(ServiceError, match="upload rejected"):
        pf.svc.register_evidence(_meta(), "x.pdf.exe", b"MZ", "Uploader U")
    log = pf.svc.ws.rows("audit_log")
    assert log[-1]["action"] == "evidence:upload_rejected"
    assert pf.svc.workspace_evidence() == []


def test_supersede_rules(pf):
    with pytest.raises(ServiceError, match="same control"):
        pf.svc.register_evidence(_meta(supersedes="EVD-001"), "a.txt", b"x", "U")
    with pytest.raises(ServiceError, match="unknown evidence"):
        pf.svc.register_evidence(_meta(supersedes="EVD-999"), "a.txt", b"x", "U")


def test_audit_chain_detects_tampering_and_deletion(pf):
    for i in range(3):
        pf.svc.register_evidence(_meta(title=f"Item {i} (SYNTHETIC)"), f"e{i}.txt", b"synthetic", "U")
    assert pf.svc.ws.verify_audit_chain()["ok"]
    db = pf.svc.settings.workspace_db
    con = sqlite3.connect(db)
    con.execute("UPDATE audit_log SET actor='Mallory' WHERE seq=2")
    con.commit()
    r = pf.svc.ws.verify_audit_chain()
    assert not r["ok"] and r["first_broken_seq"] == 2
    con.execute("UPDATE audit_log SET actor='U' WHERE seq=2")
    con.execute("DELETE FROM audit_log WHERE seq=2")
    con.commit()
    con.close()
    assert not pf.svc.ws.verify_audit_chain()["ok"]


@pytest.mark.parametrize(
    "where", ["1=1; DROP TABLE audit_log", "id = 1 OR 1=1 --", "actor = 'x' UNION SELECT * FROM settings"]
)
def test_workspace_query_helper_rejects_injection(pf, where):
    with pytest.raises(ValueError):
        pf.svc.ws.rows("audit_log", where)
    with pytest.raises(ValueError):
        pf.svc.ws.rows("sqlite_master")


def test_user_text_is_stored_as_data_not_sql(pf):
    evil = "x'); DROP TABLE evidence_items; --"
    eid = pf.svc.register_evidence(_meta(title=evil), "a.txt", b"x", "U")
    assert next(e for e in pf.svc.workspace_evidence() if e["id"] == eid)["title"] == evil
