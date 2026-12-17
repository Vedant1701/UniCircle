CREATE TABLE IF NOT EXISTS people(
 id INTEGER PRIMARY KEY, email TEXT UNIQUE, prn TEXT, name TEXT, uni TEXT, college TEXT,
 cohort TEXT, role TEXT, until TEXT, active INTEGER DEFAULT 1, UNIQUE(uni,prn)
);
CREATE TABLE IF NOT EXISTS sessions(
 token TEXT PRIMARY KEY, uid INTEGER REFERENCES people, expires INTEGER
);
CREATE TABLE IF NOT EXISTS challenges(
 id TEXT PRIMARY KEY, uid INTEGER REFERENCES people, otp TEXT, expires INTEGER, tries INTEGER
);
CREATE TABLE IF NOT EXISTS limits(k TEXT PRIMARY KEY, n INTEGER, until INTEGER);
CREATE TABLE IF NOT EXISTS subjects(
 id INTEGER PRIMARY KEY, uni TEXT, cohort TEXT, name TEXT COLLATE NOCASE, UNIQUE(uni,cohort,name)
);
CREATE TABLE IF NOT EXISTS notes(
 id INTEGER PRIMARY KEY AUTOINCREMENT, uid INTEGER REFERENCES people, subject INTEGER REFERENCES subjects,
 title TEXT, body TEXT, pdf BLOB, created INTEGER
);
CREATE TABLE IF NOT EXISTS saved(
 uid INTEGER, note INTEGER REFERENCES notes ON DELETE CASCADE, PRIMARY KEY(uid,note)
);
CREATE TABLE IF NOT EXISTS posts(
 id INTEGER PRIMARY KEY AUTOINCREMENT, uid INTEGER REFERENCES people, scope TEXT, body TEXT, created INTEGER
);
CREATE TABLE IF NOT EXISTS comments(
 id INTEGER PRIMARY KEY AUTOINCREMENT, post INTEGER REFERENCES posts ON DELETE CASCADE, uid INTEGER, body TEXT, created INTEGER
);
CREATE TABLE IF NOT EXISTS votes(
 uid INTEGER, post INTEGER REFERENCES posts ON DELETE CASCADE, value INTEGER, PRIMARY KEY(uid,post)
);
CREATE TABLE IF NOT EXISTS events(
 id INTEGER PRIMARY KEY AUTOINCREMENT, uid INTEGER REFERENCES people, title TEXT, venue TEXT, starts INTEGER,
 capacity INTEGER, fee INTEGER, description TEXT, category TEXT NOT NULL DEFAULT 'Event', status TEXT DEFAULT 'pending'
);
CREATE TABLE IF NOT EXISTS tickets(
 event INTEGER REFERENCES events, uid INTEGER, code TEXT UNIQUE, checked INTEGER DEFAULT 0, PRIMARY KEY(event,uid)
);
CREATE TABLE IF NOT EXISTS connections(
 id INTEGER PRIMARY KEY, uid INTEGER, recipient INTEGER, state TEXT DEFAULT 'pending', UNIQUE(uid,recipient)
);
CREATE TABLE IF NOT EXISTS blocks(uid INTEGER, target INTEGER, PRIMARY KEY(uid,target));
CREATE TABLE IF NOT EXISTS messages(
 id INTEGER PRIMARY KEY AUTOINCREMENT, uid INTEGER, room TEXT, body TEXT, created INTEGER
);
CREATE TABLE IF NOT EXISTS reports(
 id INTEGER PRIMARY KEY, uid INTEGER, kind TEXT, target INTEGER, owner INTEGER, reason TEXT, summary TEXT,
 created INTEGER, state TEXT DEFAULT 'open'
);

CREATE INDEX IF NOT EXISTS post_comments ON comments(post,id);
CREATE INDEX IF NOT EXISTS post_votes ON votes(post);
CREATE INDEX IF NOT EXISTS room_messages ON messages(room,id);
CREATE INDEX IF NOT EXISTS host_events ON events(uid,starts);

-- Never store card details, payment signatures or API secrets. Retain expired
-- attempts so a late notification cannot be applied to a newer reservation.
CREATE TABLE IF NOT EXISTS payment_orders(
 receipt TEXT PRIMARY KEY, event INTEGER NOT NULL REFERENCES events,
 uid INTEGER NOT NULL REFERENCES people, amount INTEGER NOT NULL CHECK(amount > 0),
 order_id TEXT UNIQUE, payment_id TEXT UNIQUE,
 state TEXT NOT NULL CHECK(state IN ('creating','open','paid','expired','review')),
 created INTEGER NOT NULL, expires INTEGER NOT NULL, settled INTEGER
);
CREATE UNIQUE INDEX IF NOT EXISTS one_active_order ON payment_orders(event,uid)
 WHERE state IN ('creating','open','paid');
CREATE INDEX IF NOT EXISTS pending_expiry ON payment_orders(expires)
 WHERE state IN ('creating','open');
