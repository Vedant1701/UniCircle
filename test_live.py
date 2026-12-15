"""Live-mode wiring with disposable identities, a mock SMTP transport and real cookies."""

import csv, datetime, io, os, re, subprocess, sys, tempfile, unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch


class TestLive(unittest.TestCase):
    def test_live_flow(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            origin = "https://circle.example"
            env = dict(
                os.environ,
                UC_MODE="live",
                UC_ORIGIN=origin,
                UC_DATA=tmp,
                UC_SMTP="smtp.example",
                UC_USER="sender",
                UC_PASSWORD="test-only",
                UC_FROM="no-reply@circle.example",
            )
            domains = root / "domains.csv"
            students = root / "students.csv"
            domains.write_text("uni,domain\nTest University,students.example\n")
            end = datetime.date.today() + datetime.timedelta(days=30)
            students.write_text(
                "email,prn,name,uni,college,cohort,role,until\n"
                + f"test@students.example,PRN1234,Example Student,Test University,College A,adult,student,{end}\n"
            )
            subprocess.run(
                [sys.executable, "roster.py", str(domains), str(students)],
                env=env,
                check=True,
                capture_output=True,
            )
            result = subprocess.run(
                [sys.executable, "test_live.py", "check"],
                env=env,
                capture_output=True,
                timeout=15,
            )
            self.assertEqual(result.returncode, 0, result.stderr.decode())

    def test_refuses_unconfigured_start(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = {k: v for k, v in os.environ.items() if not k.startswith("UC_")}
            result = subprocess.run(
                [sys.executable, "app.py"],
                env=dict(env, UC_DATA=tmp),
                capture_output=True,
                timeout=6,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b"configure SMTP", result.stderr)


def check():
    from starlette.testclient import TestClient
    import app

    assert not app.DEMO
    headers = {"origin": app.ORIGIN, "x-unicircle": "1"}
    c = TestClient(app.app, base_url=app.ORIGIN, headers=headers)
    assert not c.get("/mode").json()["demo"]
    stdout = io.StringIO()
    with patch("smtplib.SMTP_SSL") as mail, redirect_stdout(stdout):
        c.post("/api/request", json={"email": "vedant@sppu.example", "prn": "20260001"})
        mail.assert_not_called()
        res = c.post(
            "/api/request", json={"email": "test@students.example", "prn": "PRN1234"}
        )
        sent = mail.return_value.__enter__.return_value.send_message
        sent.assert_called_once()
        msg = sent.call_args.args[0]
        assert msg["To"] == "test@students.example"
        code = re.search(r"\d{6}", msg.get_content())[0]
        assert "code" not in res.json() and not stdout.getvalue()
        r = c.post("/api/verify", json=dict(res.json(), code=code))
        assert r.status_code == 200
        cookie = r.headers["set-cookie"].lower()
        assert all(
            k in cookie
            for k in ("__host-uc=", "secure", "httponly", "samesite=strict", "path=/")
        )
        r = c.post("/api/state", json={})
        assert r.json()["me"]["uni"] == "Test University"
        assert r.json()["notes"] == []
        assert "strict-transport-security" in r.headers


if __name__ == "__main__":
    if sys.argv[1:] == ["check"]:
        check()
    else:
        unittest.main(verbosity=2)
