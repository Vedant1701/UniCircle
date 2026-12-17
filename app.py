"""UniCircle server. All domain operations run with a freshly resolved identity."""

import base64, hashlib, hmac, json, os, re, secrets, smtplib, sqlite3, ssl, subprocess, sys, time
from email.message import EmailMessage
from urllib.parse import urlsplit
from contextlib import closing
from starlette.applications import Starlette
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import Response, JSONResponse, FileResponse
from starlette.routing import Route, Mount
from starlette.staticfiles import StaticFiles
from reportlab.graphics.barcode import qrencoder
import payments
from roster import db, DEMO, ROOT, DATA, protect, today, prn_hash, demo, init

ORIGIN = os.environ.get("UC_ORIGIN", "http://127.0.0.1:8080" if DEMO else "")
try:
    GATEWAY = payments.Razorpay.configured(DEMO)
except ValueError as exc:
    sys.exit(str(exc))
COOKIE = "uc_demo" if DEMO else "__Host-uc"


CATEGORIES = ("Event", "Guest lecture", "Competition", "Workshop")
MIN_LEAD, MAX_LEAD = 60, 366 * 86400


def now():
    return int(time.time())


def event_start(value):
    current = now()
    if type(value) is not int:
        raise Problem("Choose a valid start date and time in IST.", 400, "starts")
    if value < current + MIN_LEAD:
        raise Problem(
            "Choose a start time at least one minute from now (IST).", 400, "starts"
        )
    if value > current + MAX_LEAD:
        raise Problem(
            "Choose a start date within the next 366 days (IST).", 400, "starts"
        )
    return value


def token():
    return secrets.token_urlsafe(32)


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


class Problem(Exception):
    def __init__(self, msg="Access denied.", status=403, field=None):
        self.msg, self.status, self.field = msg, status, field


def require(ok, msg="Access denied.", status=403):
    if not ok:
        raise Problem(msg, status)


def field(d, k, size=100, optional=False):
    v = d.get(k, "")
    require(
        isinstance(v, str)
        and not re.search(r"[\ud800-\udfff]", v)
        and len(v.strip()) <= size
        and "\x00" not in v
        and (optional or v.strip()),
        f"Check {k} (maximum {size} characters).",
        400,
    )
    return v.strip()


def number(d, k, low=1, high=2**53 - 1):
    v = d.get(k)
    require(type(v) == int and low <= v <= high, f"Check {k}.", 400)
    return v


def one(c, q, *args):
    return c.execute(q, args).fetchone()


def allrows(c, q, *args):
    return [dict(x) for x in c.execute(q, args)]


def run(c, q, *args):
    return c.execute(q, args)


def deliver(email, code):
    if DEMO:
        print(f"Local demo inbox | {email} | {code}", flush=True)
        return
    msg = EmailMessage()
    msg["Subject"] = "UniCircle sign-in code"
    msg["From"] = os.environ["UC_FROM"]
    msg["To"] = email
    msg.set_content(
        f"Your UniCircle code is {code}. It expires in five minutes. Do not share it."
    )
    try:
        with smtplib.SMTP_SSL(
            os.environ["UC_SMTP"],
            int(os.getenv("UC_PORT", "465")),
            timeout=10,
            context=ssl.create_default_context(),
        ) as mail:
            mail.login(os.environ["UC_USER"], os.environ["UC_PASSWORD"])
            mail.send_message(msg)
    except (OSError, smtplib.SMTPException):
        print(
            "Email delivery failed. Check the configured mail server.", file=sys.stderr
        )


def throttle(c, key, cap, seconds):
    key = protect("limit:" + key)
    run(c, "DELETE FROM limits WHERE until<=?", now())
    run(
        c,
        "INSERT INTO limits VALUES(?,1,?) ON CONFLICT(k) DO UPDATE SET n=n+1",
        key,
        now() + seconds,
    )
    require(
        one(c, "SELECT n FROM limits WHERE k=?", key)[0] <= cap,
        "Too many requests. Please try again later.",
        429,
    )


def login(c, action, d, ip, cookie):
    run(c, "DELETE FROM sessions WHERE expires<=?", now())
    run(c, "DELETE FROM challenges WHERE expires<=?", now())
    if action == "request":
        email = field(d, "email", 254).lower()
        prn = field(d, "prn", 40)
        throttle(c, "request" + ip, 50, 600)
        throttle(c, "student" + email, 5, 600)
        p = one(
            c,
            "SELECT * FROM people WHERE email=? AND active=1 AND until>=?",
            email,
            str(today()),
        )
        match = hmac.compare_digest(
            prn_hash(p["uni"] if p else "", prn), p["prn"] if p else "0" * 64
        )
        challenge = token()
        task = None
        if p and match:
            code = f"{secrets.randbelow(1000000):06}"
            run(c, "DELETE FROM challenges WHERE uid=?", p["id"])
            run(
                c,
                "INSERT INTO challenges VALUES(?,?,?,?,5)",
                digest(challenge),
                p["id"],
                protect(challenge + code),
                now() + 300,
            )
            task = BackgroundTask(deliver, p["email"], code)
        return JSONResponse({"challenge": challenge}, background=task)
    throttle(c, "verify" + ip, 70, 600)
    key = field(d, "challenge")
    code = field(d, "code", 6)
    row = one(
        c,
        """SELECT ch.* FROM challenges ch JOIN people p ON p.id=ch.uid WHERE ch.id=?
        AND ch.tries>0 AND ch.expires>? AND p.active=1 AND p.until>=?""",
        digest(key),
        now(),
        str(today()),
    )
    if not row or not hmac.compare_digest(row["otp"], protect(key + code)):
        run(c, "UPDATE challenges SET tries=tries-1 WHERE id=?", digest(key))
        return JSONResponse(
            {
                "error": "Invalid or expired code. Check your details or request a new code."
            },
            status_code=401,
        )
    run(c, "DELETE FROM challenges WHERE uid=?", row["uid"])
    run(c, "DELETE FROM sessions WHERE token=?", digest(cookie))
    session = token()
    run(
        c,
        "INSERT INTO sessions VALUES(?,?,?)",
        digest(session),
        row["uid"],
        now() + 28800,
    )
    res = JSONResponse({"ok": True})
    res.set_cookie(
        COOKIE,
        session,
        httponly=True,
        secure=not DEMO,
        samesite="strict",
        max_age=28800,
        path="/",
    )
    return res


def convert_pdf(data):
    try:
        raw = base64.b64decode(data, validate=True)
        valid_size = 0 < len(raw) <= 5000000
        require(valid_size, "PDF must be under 5 MB.", 400)
        env = {
            k: v
            for k, v in os.environ.items()
            if k.upper() in ("SYSTEMROOT", "PATH", "TEMP", "TMP")
        }
        result = subprocess.run(
            [sys.executable, "-I", str(ROOT / "pdf_worker.py")],
            input=raw,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=14,
            env=env,
            check=True,
        )
        return result.stdout
    except (ValueError, subprocess.SubprocessError):
        raise Problem("Use a readable, unlocked PDF of up to 30 pages.", 400)


def qr(code):
    q = qrencoder.QRCode(None, qrencoder.QRErrorCorrectLevel.M)
    q.addData(code)
    q.make()
    return [
        "".join("1" if q.isDark(i, j) else "0" for j in range(q.getModuleCount()))
        for i in range(q.getModuleCount())
    ]


class Campus:
    def __init__(self, c, p):
        self.c = c
        self.uid = p["id"]
        self.p = p
        self.uni, self.col, self.age = p["uni"], p["college"], p["cohort"]
        self.admin = p["role"] == "admin"
        self.blocked = {
            x[0]
            for x in c.execute(
                """SELECT target FROM blocks WHERE uid=? UNION SELECT uid FROM blocks WHERE target=?""",
                (self.uid, self.uid),
            )
        }

    def person(self, id):
        p = one(
            self.c,
            "SELECT * FROM people WHERE id=? AND active=1 AND until>=? AND cohort=?",
            id,
            str(today()),
            self.age,
        )
        require(p and p["uni"] == self.uni and p["college"] == self.col)
        return p

    def peers(self):
        return [
            p
            for p in allrows(
                self.c,
                """SELECT id,name FROM people WHERE active=1 AND until>=? AND uni=? AND college=?
                 AND cohort=? AND id<>? ORDER BY name""",
                str(today()),
                self.uni,
                self.col,
                self.age,
                self.uid,
            )
            if p["id"] not in self.blocked
        ]

    def item(self, kind, id):
        tables = {
            "note": "notes",
            "post": "posts",
            "comment": "comments",
            "event": "events",
            "message": "messages",
        }
        require(kind in tables)
        row = one(
            self.c,
            f"""SELECT t.*,p.name,p.uni,p.college,p.cohort FROM {tables[kind]} t JOIN people p ON t.uid=p.id
                WHERE t.id=? AND p.cohort=?""",
            id,
            self.age,
        )
        require(row and row["uid"] not in self.blocked)
        same = row["uni"] == self.uni and row["college"] == self.col
        if kind == "note":
            require(row["uni"] == self.uni)
        if kind == "post":
            require(same or row["scope"] == "network")
        if kind == "comment":
            self.item("post", row["post"])
        if kind == "event":
            require(
                same
                and (
                    row["status"] == "approved" or self.admin or row["uid"] == self.uid
                )
            )
        if kind == "message":
            self.room(row["room"])
        return row

    def room(self, name):
        require(re.fullmatch(r"[de][1-9][0-9]{0,12}", name))
        i = int(name[1:])
        if name[0] == "e":
            e = self.item("event", i)
            require(
                e["status"] == "approved"
                and (
                    e["uid"] == self.uid
                    or one(
                        self.c,
                        "SELECT 1 FROM tickets WHERE uid=? AND event=? AND code IS NOT NULL",
                        self.uid,
                        i,
                    )
                )
            )
        else:
            link = one(
                self.c,
                "SELECT * FROM connections WHERE id=? AND state='accepted' AND ? IN (uid,recipient)",
                i,
                self.uid,
            )
            require(link)
            peer = link["uid"] if link["recipient"] == self.uid else link["recipient"]
            require(peer not in self.blocked)
            self.person(peer)

    def state(self, section=None):
        # The original API (no section) stays available to older clients.
        # Section selection changes payload size only. Membership and role
        # always come from the current server session.
        require(
            section
            in (
                None,
                "Notes",
                "Community",
                "Events",
                "My college",
                "Admin",
                "Messages",
            ),
            "Unknown section.",
            400,
        )
        if section == "Admin":
            require(self.admin)
        c, u = self.c, self.uid
        out = {
            "me": {
                k: self.p[k] for k in ("id", "name", "uni", "college", "role", "until")
            },
            "peers": self.peers() if section in (None, "Messages") else [],
            "notes": [],
            "posts": [],
            "events": [],
            "testCheckout": bool(GATEWAY),
            "schedule": {
                "now": now(),
                "min": MIN_LEAD,
                "max": MAX_LEAD,
                "categories": CATEGORIES,
            },
        }
        if section in (None, "Notes"):
            out["subjects"] = allrows(
                c,
                "SELECT id,name FROM subjects s WHERE uni=? AND cohort=? AND EXISTS (SELECT 1 FROM notes WHERE subject=s.id) ORDER BY name",
                self.uni,
                self.age,
            )

        def visible(rows):
            return [row for row in rows if row["uid"] not in self.blocked]

        if section in (None, "Notes"):
            out["notes"] = visible(
                allrows(
                    c,
                    """SELECT n.id,n.title,n.body,n.uid,n.subject,n.created,n.pdf IS NOT NULL AS file,
                 p.name,s.name AS course,b.uid IS NOT NULL AS saved FROM notes n JOIN people p ON n.uid=p.id
                 JOIN subjects s ON s.id=n.subject LEFT JOIN saved b ON b.note=n.id AND b.uid=?
                 WHERE s.uni=? AND s.cohort=? ORDER BY n.id DESC""",
                    u,
                    self.uni,
                    self.age,
                )
            )
        if section in (None, "Community", "My college"):
            out["posts"] = visible(
                allrows(
                    c,
                    """SELECT t.*,p.name,p.uni,p.college,
                (SELECT COALESCE(sum(value),0) FROM votes WHERE post=t.id) score,
                (SELECT value FROM votes WHERE post=t.id AND uid=?) vote
                FROM posts t JOIN people p ON p.id=t.uid WHERE p.cohort=? AND
                ((t.scope='network' AND ?) OR (t.scope='college' AND p.uni=? AND p.college=?)) ORDER BY t.id DESC""",
                    u,
                    self.age,
                    section != "My college",
                    self.uni,
                    self.col,
                )
            )

        # Bind only parent IDs already authorized for this viewer. Batch the
        # lookups so a feed of 100 posts does not need 100 comment queries.
        def attach(parents, key, child_key, query, hide_blocked=False):
            by_id = {row["id"]: row for row in parents}
            for row in parents:
                row[key] = []
            ids = list(by_id)
            for pos in range(0, len(ids), 500):
                batch = ids[pos : pos + 500]
                children = allrows(
                    c, query.format(",".join("?" for _ in batch)), *batch
                )
                for child in visible(children) if hide_blocked else children:
                    by_id[child.pop(child_key)][key].append(child)

        attach(
            out["posts"],
            "replies",
            "post",
            "SELECT t.*,p.name FROM comments t JOIN people p ON t.uid=p.id WHERE post IN ({}) ORDER BY t.id",
            True,
        )
        if section == "Community":
            out["events"] = visible(
                allrows(
                    c,
                    """SELECT e.id,e.uid,e.title,e.category,e.venue,e.starts,e.status
                FROM events e JOIN people p ON p.id=e.uid WHERE p.uni=? AND p.college=? AND p.cohort=?
                AND e.status='approved' AND e.starts>? ORDER BY e.starts""",
                    self.uni,
                    self.col,
                    self.age,
                    now(),
                )
            )
        elif section == "Messages":
            out["events"] = visible(
                allrows(
                    c,
                    """SELECT e.id,e.uid,e.title,e.status,t.code IS NOT NULL AS code
                FROM events e JOIN people p ON p.id=e.uid LEFT JOIN tickets t ON t.event=e.id AND t.uid=?
                WHERE p.uni=? AND p.college=? AND p.cohort=? AND e.status='approved'
                AND (e.uid=? OR t.code IS NOT NULL) ORDER BY e.starts""",
                    u,
                    self.uni,
                    self.col,
                    self.age,
                    u,
                )
            )
        elif section == "Admin":
            out["events"] = visible(
                allrows(
                    c,
                    """SELECT e.*,p.name FROM events e JOIN people p ON p.id=e.uid
                WHERE p.uni=? AND p.college=? AND p.cohort=? AND e.status='pending' AND e.uid<>? ORDER BY e.starts""",
                    self.uni,
                    self.col,
                    self.age,
                    u,
                )
            )
        elif section != "Notes":
            out["events"] = visible(
                allrows(
                    c,
                    """SELECT e.*,p.name,(SELECT count(*) FROM tickets WHERE event=e.id) AS taken,
              t.uid IS NOT NULL AS registered,t.code,t.checked,o.state AS checkout FROM events e JOIN people p ON p.id=e.uid
              LEFT JOIN tickets t ON t.event=e.id AND t.uid=?
              LEFT JOIN payment_orders o ON o.event=t.event AND o.uid=t.uid AND o.state IN ('creating','open','paid')
              WHERE p.uni=? AND p.college=? AND p.cohort=?
              AND (e.status='approved' OR e.uid=? OR ?) AND (? OR (e.status='approved' AND e.starts>?)) ORDER BY e.starts""",
                    u,
                    self.uni,
                    self.col,
                    self.age,
                    u,
                    self.admin,
                    section != "My college",
                    now(),
                )
            )
        if section in (None, "Events", "My college"):
            for e in out["events"]:
                if e["code"]:
                    e["qr"] = qr(e["code"])
            attach(
                [e for e in out["events"] if e["uid"] == u or self.admin],
                "roster",
                "event",
                """SELECT t.event,t.uid,p.name,t.checked,t.code IS NOT NULL AS confirmed,o.state AS checkout FROM tickets t
                JOIN people p ON p.id=t.uid LEFT JOIN payment_orders o ON o.event=t.event AND o.uid=t.uid
                AND o.state IN ('creating','open','paid') WHERE t.event IN ({})""",
            )
        if section in (None, "Messages"):
            peer_ids = {p["id"] for p in out["peers"]}
            out["connections"] = [
                r
                for r in allrows(
                    c, "SELECT * FROM connections WHERE ? IN (uid,recipient)", u
                )
                if (r["uid"] if r["recipient"] == u else r["recipient"]) in peer_ids
            ]
        out["blocks"] = allrows(
            c,
            "SELECT p.name,p.id FROM blocks b JOIN people p ON p.id=b.target WHERE b.uid=?",
            u,
        )
        if self.admin and section in (None, "Admin"):
            out["reports"] = allrows(
                c,
                """SELECT r.id,r.kind,r.target,r.reason,r.summary,p.name FROM reports r JOIN people p ON r.owner=p.id
                WHERE p.uni=? AND p.college=? AND p.cohort=? AND r.state='open' AND r.owner<>?""",
                self.uni,
                self.col,
                self.age,
                u,
            )
        return out

    def act(self, a, d, attachment=None):
        c, u = self.c, self.uid
        if a == "state":
            return self.state(d.get("section"))
        if a == "note":
            id = number(d, "id", 0)
            old = self.item("note", id) if id else None
            if old:
                require(old["uid"] == u)
            title = field(d, "title", 110)
            body = field(d, "body", 30000, True)
            pdf = attachment or (old["pdf"] if old and not d.get("remove") else None)
            require(body or pdf, "Add note text or a PDF.", 400)
            subject = " ".join(field(d, "subject", 85).split())
            run(
                c,
                "INSERT OR IGNORE INTO subjects(uni,cohort,name) VALUES(?,?,?)",
                self.uni,
                self.age,
                subject,
            )
            sid = one(
                c,
                "SELECT id FROM subjects WHERE uni=? AND cohort=? AND name=?",
                self.uni,
                self.age,
                subject,
            )[0]
            if old:
                run(
                    c,
                    "UPDATE notes SET title=?,body=?,subject=?,pdf=? WHERE id=?",
                    title,
                    body,
                    sid,
                    pdf,
                    id,
                )
            else:
                run(
                    c,
                    "INSERT INTO notes(uid,title,body,subject,pdf,created) VALUES(?,?,?,?,?,?)",
                    u,
                    title,
                    body,
                    sid,
                    pdf,
                    now(),
                )
        elif a == "save":
            id = number(d, "id")
            self.item("note", id)
            if not run(c, "DELETE FROM saved WHERE note=? AND uid=?", id, u).rowcount:
                run(c, "INSERT INTO saved VALUES(?,?)", u, id)
        elif a == "post":
            scope = field(d, "scope")
            require(scope in ("college", "network"))
            run(
                c,
                "INSERT INTO posts(uid,scope,body,created) VALUES(?,?,?,?)",
                u,
                scope,
                field(d, "body", 3000),
                now(),
            )
        elif a in ("comment", "vote"):
            id = number(d, "id")
            self.item("post", id)
            if a == "comment":
                run(
                    c,
                    "INSERT INTO comments(post,uid,body,created) VALUES(?,?,?,?)",
                    id,
                    u,
                    field(d, "body", 1000),
                    now(),
                )
            else:
                v = number(d, "value", -1, 1)
                run(
                    c,
                    "INSERT INTO votes VALUES(?,?,?) ON CONFLICT(uid,post) DO UPDATE SET value=excluded.value",
                    u,
                    id,
                    v,
                )
        elif a == "delete":
            kind, id = field(d, "kind"), number(d, "id")
            row = self.item(kind, id)
            require(row["uid"] == u)
            self.remove(kind, id)
        elif a == "event":
            category = d.get("category", "Event")
            require(category in CATEGORIES, "Choose a valid event type.", 400)
            run(
                c,
                "INSERT INTO events(uid,title,venue,starts,capacity,fee,description,category) VALUES(?,?,?,?,?,?,?,?)",
                u,
                field(d, "title"),
                field(d, "venue"),
                event_start(d.get("starts")),
                number(d, "capacity", 1, 10000),
                number(d, "fee", 0, 100000),
                field(d, "description", 2000),
                category,
            )
        elif a in ("review", "register", "cancel", "confirm", "checkin"):
            self.event(a, d)
        elif a == "invite":
            peer = number(d, "id")
            require(peer != u and peer not in self.blocked)
            self.person(peer)
            require(
                not one(
                    c, "SELECT 1 FROM connections WHERE uid=? AND recipient=?", peer, u
                ),
                "A request already exists.",
                409,
            )
            run(c, "INSERT INTO connections(uid,recipient) VALUES(?,?)", u, peer)
        elif a == "respond":
            decision = field(d, "decision")
            require(decision in ("accepted", "declined"))
            require(
                run(
                    c,
                    "UPDATE connections SET state=? WHERE id=? AND recipient=? AND state='pending'",
                    decision,
                    number(d, "id"),
                    u,
                ).rowcount
            )
        elif a == "unblock":
            run(c, "DELETE FROM blocks WHERE uid=? AND target=?", u, number(d, "id"))
        elif a == "block":
            id = number(d, "id")
            require(
                id != u
                and one(c, "SELECT 1 FROM people WHERE id=? AND cohort=?", id, self.age)
            )
            run(c, "INSERT OR IGNORE INTO blocks VALUES(?,?)", u, id)
        elif a in ("messages", "send"):
            room = field(d, "room")
            self.room(room)
            if a == "send":
                run(
                    c,
                    "INSERT INTO messages(uid,room,body,created) VALUES(?,?,?,?)",
                    u,
                    room,
                    field(d, "body", 2000),
                    now(),
                )
            return [
                m
                for m in reversed(
                    allrows(
                        c,
                        "SELECT m.*,p.name FROM messages m JOIN people p ON m.uid=p.id WHERE room=? ORDER BY m.id DESC LIMIT 150",
                        room,
                    )
                )
                if m["uid"] not in self.blocked
            ]
        elif a == "report":
            kind, id = field(d, "kind"), number(d, "id")
            row = self.item(kind, id)
            require(row["uid"] != u)
            summary = (
                (row["title"] + " — " + row["description"])
                if kind == "event"
                else (row["title"] + " — " if kind == "note" else "") + row["body"]
            )
            run(
                c,
                "INSERT INTO reports(uid,kind,target,owner,reason,summary,created) VALUES(?,?,?,?,?,?,?)",
                u,
                kind,
                id,
                row["uid"],
                field(d, "reason", 500),
                summary[:3000],
                now(),
            )
        elif a == "resolve":
            require(self.admin)
            row = one(
                c,
                """SELECT r.* FROM reports r JOIN people p ON r.owner=p.id WHERE r.id=? AND p.uni=? AND p.college=?
                AND p.cohort=? AND r.state='open'""",
                number(d, "id"),
                self.uni,
                self.col,
                self.age,
            )
            require(row and row["owner"] != u)
            if d.get("remove") is True:
                self.remove(row["kind"], row["target"])
            run(c, "UPDATE reports SET state='closed' WHERE id=?", row["id"])
        else:
            raise Problem("Unknown operation.", 404)
        return {"ok": True}

    def remove(self, kind, id):
        tables = {
            "note": "notes",
            "post": "posts",
            "comment": "comments",
            "message": "messages",
        }
        if kind == "event":
            require(self.admin)
            run(self.c, "UPDATE events SET status='withdrawn' WHERE id=?", id)
        else:
            require(kind in tables)
            run(self.c, f"DELETE FROM {tables[kind]} WHERE id=?", id)

    def event(self, a, d):
        c, u = self.c, self.uid
        id = number(d, "id")
        e = self.item("event", id)
        if a == "review":
            require(self.admin and e["uid"] != u and e["status"] == "pending")
            decision = field(d, "decision")
            require(decision in ("approved", "rejected"))
            require(
                decision != "approved" or e["starts"] > now(),
                "This start time has passed. Ask the organizer to submit a new date.",
                409,
            )
            run(c, "UPDATE events SET status=? WHERE id=?", decision, id)
            return
        require(e["status"] == "approved")
        if a == "checkin":
            require(e["uid"] == u or self.admin)
            require(
                run(
                    c,
                    "UPDATE tickets SET checked=1 WHERE code=? AND event=? AND checked=0",
                    field(d, "code").upper(),
                    id,
                ).rowcount,
                "Invalid or already used ticket.",
                409,
            )
            return
        require(e["starts"] > now(), "Registration has closed.", 409)
        if a == "register":
            require(e["uid"] != u)
            require(
                one(c, "SELECT count(*) FROM tickets WHERE event=?", id)[0]
                < e["capacity"],
                "This event is full.",
                409,
            )
            run(
                c,
                "INSERT INTO tickets(event,uid,code) VALUES(?,?,?)",
                id,
                u,
                None if e["fee"] else secrets.token_hex(12).upper(),
            )
        elif a == "confirm":
            require(
                self.admin and e["uid"] != u and number(d, "student") != u and e["fee"]
            )
            require(
                not payments.current(c, id, d["student"]),
                "Online reservations require gateway confirmation.",
                409,
            )
            require(
                run(
                    c,
                    "UPDATE tickets SET code=? WHERE event=? AND uid=? AND code IS NULL",
                    secrets.token_hex(12).upper(),
                    id,
                    d["student"],
                ).rowcount
            )
        elif a == "cancel":
            require(
                not payments.current(c, id, u),
                "Online seat holds expire automatically.",
                409,
            )
            require(
                run(
                    c,
                    "DELETE FROM tickets WHERE event=? AND uid=? AND checked=0 AND (code IS NULL OR ?=0)",
                    id,
                    u,
                    e["fee"],
                ).rowcount
            )


def identity(c, cookie):
    p = one(
        c,
        """SELECT p.* FROM sessions s JOIN people p ON p.id=s.uid
        WHERE s.token=? AND s.expires>? AND p.active=1 AND p.until>=?""",
        digest(cookie),
        now(),
        str(today()),
    )
    require(p, "Sign in with your university account.", 401)
    return p


def payment_action(c, action, data, cookie):
    """Only an enrolled participant may start or inspect their own checkout."""
    require(DEMO, "Test checkout is disabled.", 404)
    with c:
        c.execute("BEGIN IMMEDIATE")
        user = identity(c, cookie)
        event_id = number(data, "id")
        uid = user["id"]
        throttle(c, "checkout" + str(uid), 45, 60)
        payments.expire(c, now())
        campus = Campus(c, user)
        event = campus.item("event", event_id)
        require(
            event["status"] == "approved" and event["fee"] > 0 and event["uid"] != uid
        )
        order = payments.current(c, event_id, uid)
        ticket = one(
            c, "SELECT code FROM tickets WHERE event=? AND uid=?", event_id, uid
        )
        if action == "payment_info":
            require(
                not ticket or order,
                "This reservation uses the college payment desk.",
                409,
            )
            return {
                "title": event["title"],
                "venue": event["venue"],
                "starts": event["starts"],
                "amount": event["fee"] * 100,
                "currency": "INR",
                "enabled": bool(GATEWAY),
                "state": order["state"] if order else "new",
                "expires": order["expires"] if order else None,
                "now": now(),
            }
        require(GATEWAY, "Razorpay test keys are not configured.", 503)
        if action == "payment_order":
            require(event["starts"] > now(), "Registration has closed.", 409)
            require(
                not ticket or order,
                "This seat is already reserved at the college desk.",
                409,
            )
            if not order:
                # Use the existing registration rules and capacity check.
                campus.event("register", {"id": event_id})
                order = payments.reserve(c, event, uid, now())
                create = True
            else:
                require(
                    order["state"] != "creating",
                    "Your order is being prepared. Check again shortly.",
                    409,
                )
                require(
                    order["amount"] == event["fee"] * 100,
                    "The fee has changed. Please contact the organizer.",
                    409,
                )
                create = False
        elif action == "payment_verify":
            order = one(
                c,
                "SELECT * FROM payment_orders WHERE event=? AND uid=? AND order_id=?",
                event_id,
                uid,
                field(data, "razorpay_order_id"),
            )
            require(order)
            payment_id = GATEWAY.verify_checkout(order["order_id"], data)
        if not order:
            return {"state": "expired"}
        if order["state"] == "paid":
            require(action != "payment_verify" or order["payment_id"] == payment_id)
            return {"state": "paid"}
        if order["state"] == "review":
            return {"state": "review"}
        if action == "payment_sync" and order["state"] == "creating":
            return {"state": "creating"}

    if action == "payment_order":
        order_id = (
            payments.create(c, GATEWAY, order, now) if create else order["order_id"]
        )
        # Recheck the session and event after network I/O.
        with c:
            c.execute("BEGIN")
            user = identity(c, cookie)
            require(user["id"] == uid)
            fresh = Campus(c, user).item("event", event_id)
            require(
                fresh["status"] == "approved"
                and fresh["starts"] > now()
                and fresh["fee"] * 100 == order["amount"]
                and order["expires"] > now(),
                "Checkout is no longer available.",
                409,
            )
            return {
                "state": "open",
                "order_id": order_id,
                "amount": order["amount"],
                "currency": "INR",
                "key": GATEWAY.key,
                "expires": order["expires"],
                "now": now(),
            }
    payment = (
        GATEWAY.fetch(payment_id)
        if action == "payment_verify"
        else GATEWAY.reconcile(order["order_id"])
    )
    return {"state": payments.settle(c, order["order_id"], payment, now())}


def process_webhook(order_id, payment_id):
    with closing(db()) as c:
        order = one(c, "SELECT * FROM payment_orders WHERE order_id=?", order_id)
        if not order or order["state"] in ("paid", "review"):
            return
        payment = GATEWAY.fetch(payment_id)
        payments.settle(c, order_id, payment, now())


async def payment_webhook(req):
    # No session cookie is used for a gateway notification. Authenticate the
    # unmodified bytes with a separate secret before parsing the event.
    require(DEMO and GATEWAY and GATEWAY.webhook, "Not found.", 404)
    raw = bytearray()
    async for chunk in req.stream():
        raw.extend(chunk)
        require(len(raw) <= 128000, "Webhook too large.", 413)
    require(
        payments.signature_ok(
            GATEWAY.webhook, raw, req.headers.get("x-razorpay-signature")
        )
    )
    try:
        message = json.loads(raw)
        if message["event"] not in ("payment.captured", "order.paid"):
            return JSONResponse({"ok": True})
        entity = message["payload"]["payment"]["entity"]
        oid, pid = entity["order_id"], entity["id"]
        require(
            payments.identifier(oid, "order") and payments.identifier(pid, "pay"),
            "Invalid notification.",
            400,
        )
    except (TypeError, KeyError, ValueError, RecursionError):
        raise Problem("Invalid notification.", 400)
    await run_in_threadpool(process_webhook, oid, pid)
    return JSONResponse({"ok": True})


def checkout_page(req):
    require(DEMO, "Not found.", 404)
    with closing(db()) as c:
        user = identity(c, req.cookies.get(COOKIE, ""))
        event_id = req.path_params["id"]
        require(event_id <= 2**53 - 1)
        event = Campus(c, user).item("event", event_id)
        require(
            event["status"] == "approved"
            and event["fee"] > 0
            and event["uid"] != user["id"]
        )
    return FileResponse(ROOT / "web" / "checkout.html")


def execute(a, d, ip, cookie):
    with closing(db()) as c:
        if a in ("payment_info", "payment_order", "payment_verify", "payment_sync"):
            return JSONResponse(payment_action(c, a, d, cookie))
        if a in ("state", "register", "confirm", "cancel") and one(
            c,
            "SELECT 1 FROM payment_orders WHERE state IN ('creating','open') AND expires<=?",
            now(),
        ):
            with c:
                c.execute("BEGIN IMMEDIATE")
                identity(c, cookie)
                payments.expire(c, now())
        attachment = None
        if a == "note" and d.get("pdf"):
            p = identity(c, cookie)
            with c:
                throttle(c, "pdf" + str(p["id"]), 10, 600)
            attachment = convert_pdf(field(d, "pdf", 6700000))
        with c:
            c.execute("BEGIN" if a in ("state", "messages") else "BEGIN IMMEDIATE")
            if a in ("request", "verify"):
                return login(c, a, d, ip, cookie)
            if a == "logout":
                run(c, "DELETE FROM sessions WHERE token=?", digest(cookie))
                res = JSONResponse({"ok": True})
                res.delete_cookie(
                    COOKIE, path="/", secure=not DEMO, httponly=True, samesite="strict"
                )
                return res
            p = identity(c, cookie)
            if a not in ("state", "messages"):
                throttle(c, "write" + str(p["id"]), 120, 60)
            result = Campus(c, p).act(a, d, attachment)
            return JSONResponse(result)


async def api(req: Request):
    require(
        req.headers.get("origin") == ORIGIN
        and req.headers.get("x-unicircle") == "1"
        and req.headers.get("content-type") == "application/json"
    )
    a = req.path_params["action"]
    body = bytearray()
    async for block in req.stream():
        body.extend(block)
        require(
            len(body) < (7000000 if a == "note" else 50000), "Request too large.", 413
        )
    try:
        data = json.loads(body)
    except (ValueError, RecursionError, UnicodeError):
        raise Problem("Invalid data.", 400)
    require(type(data) == dict, "Invalid data.", 400)
    try:
        return await run_in_threadpool(
            execute, a, data, req.client.host, req.cookies.get(COOKIE, "")
        )
    except sqlite3.IntegrityError:
        raise Problem("This record already exists.", 409)


def pdf(req):
    with closing(db()) as c:
        user = identity(c, req.cookies.get(COOKIE, ""))
        id = req.path_params["id"]
        require(id <= 2**53 - 1)
        data = Campus(c, user).item("note", id)["pdf"]
        require(data, "File unavailable.", 404)
        return Response(
            data,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="UniCircle-{id}.pdf"'
            },
        )


def landing(req):
    return FileResponse(ROOT / "web" / "landing.html")


def index(req):
    return FileResponse(ROOT / "web" / "index.html")


def config(req):
    return JSONResponse({"demo": DEMO, "session": bool(req.cookies.get(COOKIE))})


async def handler(req, exc):
    return JSONResponse(
        {"error": exc.msg, **({"field": exc.field} if exc.field else {})},
        status_code=exc.status,
    )


app = Starlette(
    routes=[
        Route("/", landing),
        Route("/app", index),
        Route("/checkout/{id:int}", checkout_page),
        Route("/webhooks/razorpay", payment_webhook, methods=["POST"]),
        Route("/mode", config),
        Route("/api/{action}", api, methods=["POST"]),
        Route("/pdf/{id:int}", pdf),
        Mount("/static", StaticFiles(directory=ROOT / "web")),
    ],
    exception_handlers={Problem: handler, payments.PaymentError: handler},
)

from starlette.middleware.base import BaseHTTPMiddleware


async def secure(req, next_handler):
    if not ORIGIN or req.headers.get("host") != urlsplit(ORIGIN).netloc:
        return Response("Invalid host.", status_code=400)
    res = await next_handler(req)
    res.headers.update(
        {
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Cross-Origin-Resource-Policy": "same-origin",
            "Referrer-Policy": "no-referrer",
            "Cache-Control": "no-store",
            "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
            "Content-Security-Policy": "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
        }
    )
    # The third-party SDK is allowed on the dedicated checkout document only.
    if GATEWAY and req.url.path.startswith("/checkout/") and res.status_code == 200:
        res.headers["Content-Security-Policy"] += (
            "; script-src 'self' https://checkout.razorpay.com"
            "; frame-src https://*.razorpay.com"
            "; connect-src 'self' https://*.razorpay.com"
            "; style-src 'self' 'unsafe-inline'; img-src 'self' data: https://*.razorpay.com"
        )
    if not DEMO:
        res.headers["Strict-Transport-Security"] = "max-age=31536000"
    return res


app.add_middleware(BaseHTTPMiddleware, dispatch=secure)
if __name__ == "__main__":
    import uvicorn

    os.umask(0o077)
    if DEMO:
        if ORIGIN != "http://127.0.0.1:8080":
            sys.exit("Demo is loopback only")
        demo()
    elif (
        not re.fullmatch("https://[a-zA-Z0-9.-]+(:[0-9]+)?", ORIGIN)
        or not (DATA / "campus.sqlite").exists()
        or not all(
            os.getenv(x) for x in ("UC_SMTP", "UC_FROM", "UC_USER", "UC_PASSWORD")
        )
    ):
        sys.exit("Set live origin, import a roster and configure SMTP. See README.")
    else:
        init()
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=8080,
        proxy_headers=not DEMO,
        forwarded_allow_ips="127.0.0.1",
        access_log=False,
    )
