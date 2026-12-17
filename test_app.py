"""Use a disposable SQLite database and captured test mail."""

import base64, datetime, io, os, tempfile, unittest, shutil, time
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
from reportlab.pdfgen.canvas import Canvas
import pypdfium2 as pdf

temp = tempfile.TemporaryDirectory()
# Regression tests never contact a configured gateway.
for key in list(os.environ):
    if key.startswith("UC_RAZORPAY_"):
        del os.environ[key]
os.environ.update(UC_MODE="demo", UC_DATA=temp.name, UC_ORIGIN="http://127.0.0.1:8080")
import app, roster
from starlette.testclient import TestClient


def client():
    return TestClient(
        app.app, base_url=app.ORIGIN, headers={"Origin": app.ORIGIN, "X-UniCircle": "1"}
    )


def call(c, a, status=200, **d):
    r = c.post("/api/" + a, json=d)
    assert r.status_code == status, (a, r.status_code, r.text[:200])
    return r.json()


def state(c):
    return call(c, "state")


def create(c, fee=0, capacity=4):
    call(
        c,
        "event",
        title="Design Sprint",
        description="For students",
        venue="Lab",
        starts=int(time.time()) + 10000,
        capacity=capacity,
        fee=fee,
    )
    return next(e["id"] for e in state(c)["events"] if e["status"] == "pending")


def event(c, i):
    return next(e for e in state(c)["events"] if e["id"] == i)


class TestCampus(unittest.TestCase):
    def setUp(self):
        self.assertEqual(roster.DATA.parent.resolve(), roster.Path(temp.name).resolve())
        shutil.rmtree(roster.DATA, ignore_errors=True)
        roster.demo()
        self.inbox = {}
        mock = patch.object(app, "deliver", self.inbox.__setitem__)
        mock.start()
        self.addCleanup(mock.stop)

    def sign(self, i):
        email = [
            "",
            "vedant@sppu",
            "anaya@sppu",
            "kabir@sppu",
            "meera@sppu",
            "sam@mu",
            "ira@sppu",
            "riya@sppu",
        ][i] + ".example"
        c = client()
        r = call(c, "request", email=email.upper(), prn="2026000" + str(i))
        self.assertEqual(set(r), {"challenge"})
        call(c, "verify", **r, code=self.inbox.pop(email))
        return c

    def test_guest_denied_on_all_private_actions(self):
        c = client()
        for (
            a
        ) in "state note save post comment vote delete event review register cancel confirm checkin invite respond block unblock messages send report resolve payment_info payment_order payment_sync payment_verify".split():
            call(c, a, 401)
        self.assertEqual(c.get("/pdf/1").status_code, 401)
        self.assertEqual(c.get("/private/demo/secret").status_code, 404)
        self.assertIn("frame-ancestors", c.get("/").headers["content-security-policy"])

    def test_roster_match_and_expiry(self):
        c = client()
        for email in [
            "vedant@sppu.example",
            "other@sppu.example",
            "vedant@example.org",
        ]:
            ch = call(c, "request", email=email, prn="20260002")
            self.assertFalse(self.inbox)
            call(c, "verify", 401, **ch, code="123456")
        with roster.db() as db:
            db.execute("UPDATE people SET until='2000-01-01' WHERE id=1")
        call(c, "request", email="vedant@sppu.example", prn="20260001")
        self.assertFalse(self.inbox)

    def test_otp_replay_expiry_and_attempts(self):
        c = client()

        def request():
            d = call(c, "request", email="vedant@sppu.example", prn="20260001")
            return dict(d, code=self.inbox.pop("vedant@sppu.example"))

        d = request()
        with roster.db() as db:
            db.execute("UPDATE challenges SET expires=0")
        call(c, "verify", 401, **d)
        d = request()
        for i in range(5):
            call(c, "verify", 401, challenge=d["challenge"], code="x00000")
        call(c, "verify", 401, **d)
        old = request()
        d = request()
        call(c, "verify", 401, **old)
        call(c, "verify", **d)
        call(c, "verify", 401, **d)
        request()
        call(c, "request", 429, email="vedant@sppu.example", prn="20260001")

    def test_revocation_logout_origin(self):
        c = self.sign(1)
        for headers in [
            {"Origin": "https://other.example"},
            {"X-UniCircle": ""},
            {"content-type": "text/plain"},
        ]:
            self.assertEqual(
                c.post(
                    "/api/post", headers=headers, json={"body": "a", "scope": "college"}
                ).status_code,
                403,
            )
        old = c.cookies.get(app.COOKIE)
        call(c, "logout")
        c.cookies.set(app.COOKIE, old)
        call(c, "state", 401)
        c = self.sign(1)
        with roster.db() as db:
            db.execute("UPDATE people SET active=0 WHERE id=1")
        call(c, "state", 401)
        c = self.sign(2)
        with roster.db() as db:
            db.execute("UPDATE sessions SET expires=0")
        call(c, "state", 401)

    def test_notes_ownership_uni_and_age_scoping(self):
        c, b, k, other, junior = map(self.sign, (1, 2, 3, 5, 6))
        d = dict(subject="Discrete Maths", body="Set theory", title="Sets")
        call(c, "note", id=0, uid=3, uni="MU", role="admin", **d)
        item = state(k)["notes"][0]
        self.assertEqual(item["uid"], 1)
        self.assertEqual(state(c)["me"]["role"], "student")
        i = item["id"]
        for x in [other, junior]:
            self.assertFalse(state(x)["notes"])
            self.assertFalse(state(x)["subjects"])
            call(x, "save", 403, id=i)
        call(b, "save", id=i)
        self.assertTrue(state(b)["notes"][0]["saved"])
        self.assertFalse(state(c)["notes"][0]["saved"])
        call(b, "note", 403, id=i, **d)
        call(b, "delete", 403, id=i, kind="note")
        call(c, "note", id=i, **dict(d, body="Updated"))
        self.assertEqual(state(b)["notes"][0]["body"], "Updated")
        call(c, "delete", id=i, kind="note")
        self.assertNotIn(i, [e["id"] for e in state(c)["notes"]])

    def test_pdf_conversion_and_download(self):
        f = io.BytesIO()
        doc = Canvas(f)
        doc.drawString(80, 80, "Sample")
        doc.save()
        c = self.sign(1)
        d = dict(id=0, subject="New", title="PDF")
        for raw in ("not a document", base64.b64encode(b"%PDF-invalid").decode()):
            call(c, "note", 400, **d, pdf=raw)
        call(c, "note", **d, pdf=base64.b64encode(f.getvalue()).decode())
        i = state(c)["notes"][0]["id"]
        path = "/pdf/" + str(i)
        self.assertEqual(self.sign(5).get(path).status_code, 403)
        r = self.sign(3).get(path)
        self.assertEqual(r.status_code, 200)
        self.assertNotEqual(r.content, f.getvalue())
        self.assertEqual(len(pdf.PdfDocument(r.content)), 1)
        call(c, "note", **dict(d, id=i, body="Updated", remove=True))
        self.assertEqual(c.get(path).status_code, 404)

    def test_community_visibility_votes_replies(self):
        c, b, k, other, junior = map(self.sign, (1, 2, 3, 5, 6))
        call(c, "post", scope="college", body="Meet in class")
        i = state(c)["posts"][0]["id"]
        call(k, "comment", 403, id=i, body="Hello")
        call(other, "vote", 403, id=i, value=1)
        call(b, "vote", id=i, value=1)
        call(b, "vote", id=i, value=-1)
        call(b, "comment", id=i, body="Okay")
        post = state(c)["posts"][0]
        self.assertEqual(post["score"], -1)
        self.assertEqual(post["replies"][0]["body"], "Okay")
        call(c, "delete", 403, kind="comment", id=post["replies"][0]["id"])
        call(c, "post", scope="network", body="Hello world")
        self.assertEqual(state(other)["posts"][0]["body"], "Hello world")
        self.assertFalse(state(junior)["posts"])
        call(c, "delete", kind="post", id=i)

    def test_chat_consent_and_blocks(self):
        c, b, k = map(self.sign, (1, 2, 3))
        call(c, "invite", 403, id=3)
        call(c, "invite", id=2)
        i = state(b)["connections"][0]["id"]
        room = "d" + str(i)
        call(c, "send", 403, room=room, body="Hello")
        call(c, "respond", 403, id=i, decision="accepted")
        call(b, "respond", id=i, decision="accepted")
        call(c, "send", room=room, body="Hello")
        self.assertEqual(call(b, "messages", room=room)[0]["body"], "Hello")
        call(k, "messages", 403, room=room)
        call(b, "block", id=1)
        call(c, "send", 403, room=room, body="test")
        call(b, "unblock", id=1)
        self.assertTrue(call(b, "messages", room=room))
        call(c, "invite", id=4)
        call(
            self.sign(4),
            "respond",
            id=state(c)["connections"][-1]["id"],
            decision="declined",
        )

    def test_proposal_boundaries_and_feedback(self):
        c = self.sign(1)
        now = int(time.time())
        form = dict(
            title="Tournament",
            description="Teams of five",
            venue="Lab 2",
            capacity=20,
            fee=0,
            category="Competition",
        )
        with patch.object(app, "now", return_value=now):
            for invalid, message in [
                (None, "valid"),
                (True, "valid"),
                ("tomorrow", "valid"),
                (now - 1, "one minute"),
                (now + 59, "one minute"),
                (now + 366 * 86400 + 1, "366 days"),
            ]:
                r = call(c, "event", 400, starts=invalid, **form)
                self.assertEqual(r["field"], "starts")
                self.assertIn(message, r["error"])
            call(c, "event", 400, starts=now + 60, **dict(form, category="Unknown"))
            self.assertFalse(any(e["status"] == "pending" for e in state(c)["events"]))
            for start in [now + 60, now + 366 * 86400]:
                call(c, "event", starts=start, **form)
            pending = [e for e in state(c)["events"] if e["status"] == "pending"]
            self.assertEqual(
                [e["starts"] for e in pending], [now + 60, now + 366 * 86400]
            )
            self.assertEqual(pending[0]["category"], "Competition")
        admin = self.sign(4)
        with patch.object(app, "now", return_value=now + 61):
            call(admin, "review", 409, id=pending[0]["id"], decision="approved")
            call(admin, "review", id=pending[0]["id"], decision="rejected")
        self.assertEqual(event(c, pending[0]["id"])["status"], "rejected")

    def test_private_calendar_and_campus_posts(self):
        student, peer, other, admin, unrelated, junior, foreign_admin = map(
            self.sign, (1, 2, 3, 4, 5, 6, 7)
        )
        campus = state(student)
        self.assertEqual({e["category"] for e in campus["events"]}, set(app.CATEGORIES))
        self.assertIn(
            "City College Quiz Cup", [e["title"] for e in state(other)["events"]]
        )
        self.assertNotIn(
            "City College Quiz Cup", [e["title"] for e in campus["events"]]
        )
        call(
            student,
            "post",
            scope="college",
            body="Private reading club",
            college="City College",
        )
        post = state(student)["posts"][0]["id"]
        call(peer, "comment", id=post, body="Joining")
        e = create(student)
        self.assertNotIn(e, [row["id"] for row in state(peer)["events"]])
        call(admin, "review", id=e, decision="approved")
        self.assertEqual(event(peer, e)["category"], "Event")
        self.assertNotIn("roster", event(peer, e))
        for c in [other, foreign_admin, unrelated, junior]:
            filtered = call(
                c, "state", college=campus["me"]["college"], role="admin", uni="SPPU"
            )
            self.assertNotIn(e, [row["id"] for row in filtered["events"]])
            self.assertNotIn(post, [row["id"] for row in filtered["posts"]])
            call(c, "register", 403, id=e)
            call(c, "comment", 403, id=post, body="Hello")
            call(c, "vote", 403, id=post, value=1)
            call(c, "messages", 403, room="e" + str(e))
        self.assertEqual(len(state(student)["posts"][0]["replies"]), 1)

    def test_scoped_dashboard_payloads(self):
        student, other, admin = map(self.sign, (1, 3, 4))
        pending = create(student)
        call(student, "register", id=1)
        call(student, "state", 403, section="Admin")
        call(student, "state", 400, section="Other")
        self.assertEqual(
            call(admin, "state", section="Admin")["events"][0]["id"], pending
        )
        home = call(student, "state", section="Community")
        self.assertFalse(home["notes"] or home["peers"])
        self.assertTrue(home["posts"])
        self.assertNotIn("code", home["events"][0])
        self.assertNotIn("qr", home["events"][0])
        self.assertTrue(call(student, "state", section="Messages")["events"][0]["code"])
        calendar = call(student, "state", section="My college")
        self.assertTrue(all(p["scope"] == "college" for p in calendar["posts"]))
        self.assertTrue(all(e["status"] == "approved" for e in calendar["events"]))
        self.assertTrue(next(e for e in calendar["events"] if e["id"] == 1)["qr"])
        self.assertIn(
            pending,
            [e["id"] for e in call(student, "state", section="Events")["events"]],
        )
        for section in ("Community", "My college", "Events", "Messages"):
            rows = call(
                other, "state", section=section, college="Pune Engineering College"
            )
            self.assertNotIn(1, [e["id"] for e in rows["events"]])
        notes = call(student, "state", section="Notes")
        self.assertFalse(notes["events"] or notes["posts"] or notes["peers"])
        self.assertTrue(notes["notes"])

    def test_schema_upgrade_preserves_tickets_and_demo(self):
        student = self.sign(1)
        call(student, "register", id=1)
        code = event(student, 1)["code"]
        baseline = state(student)
        with roster.db() as c:
            c.execute("ALTER TABLE events DROP COLUMN category")
        c.close()
        roster.demo()
        roster.demo()
        self.assertEqual(event(student, 1)["code"], code)
        self.assertEqual(event(student, 1)["category"], "Event")
        self.assertEqual(len(state(student)["events"]), len(baseline["events"]))
        self.assertEqual(len(state(student)["posts"]), len(baseline["posts"]))

    def test_review_qr_attendance_rooms(self):
        c, b, k, admin, wrong = map(self.sign, (1, 2, 3, 4, 7))
        i = create(c, capacity=1)
        self.assertNotIn(i, [e["id"] for e in state(b)["events"]])
        for x in (c, b, wrong):
            call(x, "review", 403, id=i, decision="approved")
        call(admin, "review", id=i, decision="approved")
        room = "e" + str(i)
        call(k, "register", 403, id=i)
        call(b, "messages", 403, room=room)
        call(b, "register", id=i)
        call(admin, "register", 409, id=i)
        call(c, "send", room=room, body="Welcome")
        self.assertEqual(call(b, "messages", room=room)[0]["body"], "Welcome")
        e = event(b, i)
        self.assertTrue(e["qr"])
        self.assertNotIn(e["code"], str(state(c)))
        call(b, "checkin", 403, id=i, code=e["code"])
        call(c, "checkin", id=i, code=e["code"])
        call(c, "checkin", 409, id=i, code=e["code"])
        call(b, "cancel", 403, id=i)
        self.assertTrue(event(b, i)["checked"])
        j = create(admin)
        call(admin, "review", 403, id=j, decision="approved")

    def test_paid_registration_offline_confirmation(self):
        c, b, admin = map(self.sign, (1, 2, 4))
        i = create(c, fee=250)
        call(admin, "review", id=i, decision="approved")
        call(b, "register", id=i)
        call(b, "cancel", id=i)
        call(b, "register", id=i)
        call(b, "messages", 403, room="e" + str(i))
        call(c, "confirm", 403, id=i, student=2)
        call(b, "confirm", 403, id=i, student=2)
        call(admin, "confirm", id=i, student=2)
        self.assertTrue(event(b, i)["code"])
        call(admin, "confirm", 403, id=i, student=2)
        call(b, "cancel", 403, id=i)

    def test_last_seat_serialized(self):
        c, b, admin = map(self.sign, (1, 2, 4))
        i = create(c, capacity=1)
        call(admin, "review", id=i, decision="approved")
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(
                pool.map(
                    lambda cli: cli.post("/api/register", json={"id": i}).status_code,
                    [b, admin],
                )
            )
        self.assertEqual(sorted(results), [200, 409])

    def test_report_routing(self):
        c, b, admin, other = map(self.sign, (1, 2, 4, 7))
        call(c, "report", kind="note", id=1, reason="Incorrect facts")
        r = state(admin)["reports"][0]["id"]
        self.assertFalse(state(other)["reports"])
        for x in [c, b, other]:
            call(x, "resolve", 403, id=r, remove=True)
        call(admin, "resolve", id=r, remove=True)
        self.assertNotIn(1, [e["id"] for e in state(c)["notes"]])
        self.assertFalse(state(admin)["reports"])

    def test_invalid_submissions(self):
        c = self.sign(1)
        for a, d in [
            ("note", dict(id=0, title="X", subject="Y")),
            ("note", dict(id=0, title="X", subject="  ", body="text")),
            ("post", dict(scope="network", body=" ")),
            ("vote", dict(id=1, value=True)),
            (
                "event",
                dict(
                    title="a",
                    venue="b",
                    capacity=-1,
                    fee=0,
                    starts=int(time.time()) + 500,
                ),
            ),
        ]:
            call(c, a, 400, **d)
        call(c, "post", 403, scope="private", body="oops")
        call(c, "messages", 403, room="other")
        self.assertEqual(
            c.post(
                "/api/post", content="{", headers={"content-type": "application/json"}
            ).status_code,
            400,
        )

    def test_import_domain_revocation_and_keyed_prns(self):
        c = self.sign(1)
        rows = [
            dict(
                email="member@college.example",
                prn="PRN001",
                name="Student",
                college="Science",
                uni="U",
                role="student",
                cohort="adult",
                until=str(roster.today() + datetime.timedelta(days=10)),
            )
        ]
        with self.assertRaises(ValueError), roster.db() as db:
            roster.replace(db, rows, {"U": {"other.example"}})
        self.assertEqual(state(c)["me"]["id"], 1)
        with roster.db() as db:
            roster.replace(db, rows, {"U": {"college.example"}})
            self.assertNotEqual(
                db.execute("SELECT prn FROM people WHERE active=1").fetchone()[0],
                "PRN001",
            )
        call(c, "state", 401)


if __name__ == "__main__":
    unittest.main(verbosity=2)
