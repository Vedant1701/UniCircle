"""Trusted, offline enrollment administration. Import a complete snapshot."""

import csv, datetime, hashlib, hmac, os, re, secrets, sqlite3, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEMO = os.getenv("UC_MODE", "live") == "demo"
DATA = Path(os.getenv("UC_DATA", ROOT / "private")).resolve() / (
    "demo" if DEMO else "live"
)


def db():
    con = sqlite3.connect(DATA / "campus.sqlite", timeout=8)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    return con


def protect(val):
    return hmac.new(
        (DATA / "secret").read_bytes(), val.encode(), hashlib.sha256
    ).hexdigest()


def init():
    DATA.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not (DATA / "secret").exists():
        if (DATA / "campus.sqlite").exists():
            raise RuntimeError("Restore the data key from backup")
        with (DATA / "secret").open("xb") as f:
            f.write(secrets.token_bytes(32))
    with db() as con:
        con.execute("PRAGMA journal_mode=WAL")
        con.executescript((ROOT / "schema.sql").read_text())
    con.close()


def prn_hash(uni, prn):
    return protect("prn|" + uni + "|" + prn.strip().upper())


def today():
    return datetime.datetime.now(
        datetime.timezone(datetime.timedelta(hours=5, minutes=30))
    ).date()


def replace(con, rows, allowed):
    rows = list(rows)
    if not rows:
        raise ValueError("Empty roster")
    seen = set()
    con.execute("UPDATE people SET active=0")
    con.execute("DELETE FROM sessions")
    con.execute("DELETE FROM challenges")
    for r in rows:
        email, prn, name, uni, college, cohort, role, until = (
            r[k].strip()
            for k in (
                "email",
                "prn",
                "name",
                "uni",
                "college",
                "cohort",
                "role",
                "until",
            )
        )
        email = email.lower()
        if not re.fullmatch(r"[a-z0-9._+%-]+@[a-z0-9.-]+", email) or email.split("@")[
            1
        ] not in allowed.get(uni, set()):
            raise ValueError("Email domain not approved for this university")
        if email in seen or not re.fullmatch(r"[A-Za-z0-9-]{4,40}", prn):
            raise ValueError("Duplicate student or invalid PRN")
        seen.add(email)
        if (
            cohort not in ("junior", "adult")
            or role not in ("student", "admin")
            or not all([name, uni, college])
        ):
            raise ValueError("Invalid cohort, role or identity")
        if (
            not today()
            <= datetime.date.fromisoformat(until)
            <= today() + datetime.timedelta(days=366)
        ):
            raise ValueError("Use an active enrollment end date within one year")
        digest = prn_hash(uni, prn)
        prior = con.execute("SELECT * FROM people WHERE email=?", (email,)).fetchone()
        if prior and (
            prior["uni"],
            prior["prn"],
            prior["college"],
            prior["cohort"],
        ) != (uni, digest, college, cohort):
            raise ValueError("Identity or scope change needs a reviewed migration")
        con.execute(
            """INSERT INTO people(email,prn,name,uni,college,cohort,role,until) VALUES(?,?,?,?,?,?,?,?)
          ON CONFLICT(email) DO UPDATE SET name=excluded.name,role=excluded.role,until=excluded.until,active=1""",
            (email, digest, name, uni, college, cohort, role, until),
        )


def demo():
    init()
    with db() as c:
        if c.execute("SELECT 1 FROM people").fetchone():
            return
        users = [
            ("vedant", "Vedant Mawale", "SPPU", "Pune Engineering College", "student"),
            ("anaya", "Anaya Patil", "SPPU", "Pune Engineering College", "student"),
            ("kabir", "Kabir Shah", "SPPU", "City College", "student"),
            ("meera", "Meera Joshi", "SPPU", "Pune Engineering College", "admin"),
            ("sam", "Sam Roy", "MU", "Coastal College", "student"),
            ("ira", "Ira Rao", "SPPU", "Pune Engineering College", "student"),
            ("riya", "Riya Kale", "SPPU", "City College", "admin"),
        ]
        rows = [
            dict(
                email=u + "@" + uni.lower() + ".example",
                prn="2026000" + str(i),
                name=n,
                uni=uni,
                college=col,
                cohort="junior" if u == "ira" else "adult",
                role=role,
                until=str(today() + datetime.timedelta(days=365)),
            )
            for i, (u, n, uni, col, role) in enumerate(users, 1)
        ]
        replace(c, rows, {"SPPU": {"sppu.example"}, "MU": {"mu.example"}})
        now = int(time.time())
        items = [
            (
                "Database Management Systems",
                "Normalization and normal forms",
                "Unit 3 • Relational design\n\n1NF requires atomic values. In 2NF every non-prime attribute depends on the whole of each candidate key. 3NF removes transitive dependencies of non-prime attributes on keys.\n\nExample: Move department names to a Department table keyed by department ID.",
            ),
            (
                "Computer Networks",
                "OSI model and TCP/IP layers",
                "Unit 1 • Network architecture\n\nThe seven OSI layers from bottom to top are physical, data link, network, transport, session, presentation and application. TCP/IP groups the upper three into the application layer.",
            ),
            (
                "Machine Learning",
                "Supervised learning essentials",
                "Unit 2 • Classification and regression\n\nClassification predicts a category. Regression predicts a continuous value. Keep test data separate during training and fit preprocessing on training data only.",
            ),
            (
                "Operating Systems",
                "CPU scheduling algorithms",
                "Unit 2 • Process management\n\nFCFS runs jobs in arrival order. Shortest job first prioritizes the smallest burst. Round robin shares CPU time using a fixed quantum.\n\nTurnaround = completion − arrival. Waiting = turnaround − CPU burst for a single CPU burst.",
            ),
            (
                "Web Technology",
                "DOM events and propagation",
                "Unit 1 • JavaScript\n\nThe capture phase travels from the root to the target, followed by the target phase. Bubbling events then travel up to ancestors. Use event delegation for dynamic lists.",
            ),
            (
                "Design and Analysis of Algorithms",
                "Time complexity cheat sheet",
                "Unit 1 • Analysis\n\nBinary search halves a sorted search interval each step, giving O(log n) time. Merge sort splits input and performs linear work at each of O(log n) levels.",
            ),
        ]
        for i, (sub, title, body) in enumerate(items, 1):
            c.execute(
                "INSERT INTO subjects(uni,cohort,name) VALUES('SPPU','adult',?)", (sub,)
            )
            c.execute(
                "INSERT INTO notes(uid,subject,title,body,created) VALUES(?,?,?,?,?)",
                ([2, 3, 1][(i - 1) % 3], i, title, body, now - i * i * 5900),
            )
        c.execute(
            "INSERT INTO posts(uid,scope,body,created) VALUES(2,'college',?,?)",
            (
                "Anyone revising database design this week? I shared my normalization notes in the library.",
                now - 8000,
            ),
        )
        c.execute(
            "INSERT INTO posts(uid,scope,body,created) VALUES(3,'network',?,?)",
            (
                "Looking for teammates for the intercollege design sprint. Which prototyping tools do you use?",
                now - 5000,
            ),
        )
        c.execute(
            """INSERT INTO events(uid,title,venue,starts,capacity,fee,description,status)
            VALUES(2,'Campus Code Sprint','Seminar Hall A',?,60,0,'Build a campus tool in teams of three. Open to students of our college.','approved')""",
            (now + 604800,),
        )
    c.close()


if __name__ == "__main__":
    if DEMO or len(sys.argv) != 3:
        sys.exit("Live import: python roster.py domains.csv students.csv")
    os.umask(0o077)
    init()
    domains = {}
    with open(sys.argv[1], encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            domains.setdefault(row["uni"].strip(), set()).add(
                row["domain"].strip().lower()
            )
    with db() as c, open(sys.argv[2], encoding="utf-8-sig") as f:
        replace(c, csv.DictReader(f), domains)
    print("Roster replaced. Existing sessions revoked.")
