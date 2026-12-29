CREATE TABLE institution (
 id TEXT PRIMARY KEY, name TEXT NOT NULL, target INTEGER NOT NULL DEFAULT 75 CHECK(target BETWEEN 1 AND 100),
 zone TEXT NOT NULL DEFAULT 'Asia/Kolkata', retention INTEGER NOT NULL DEFAULT 90 CHECK(retention BETWEEN 1 AND 365),
 biometrics INTEGER NOT NULL DEFAULT 0 CHECK(biometrics IN (0,1))
);
CREATE TABLE people (
 id TEXT PRIMARY KEY, email TEXT NOT NULL UNIQUE, name TEXT NOT NULL, password TEXT,
 role TEXT NOT NULL CHECK(role IN ('admin','teacher','student','head','superadmin')),
 verified INTEGER NOT NULL DEFAULT 0, active INTEGER NOT NULL DEFAULT 1, created BIGINT NOT NULL,
 failed INTEGER NOT NULL DEFAULT 0, locked BIGINT NOT NULL DEFAULT 0,
 mfa TEXT, mfa_last BIGINT NOT NULL DEFAULT 0
);
CREATE TABLE credentials (
 digest TEXT PRIMARY KEY, person TEXT NOT NULL REFERENCES people, purpose TEXT NOT NULL,
 expires BIGINT NOT NULL, created BIGINT NOT NULL, device TEXT NOT NULL DEFAULT ''
);
CREATE INDEX token_owner ON credentials(person,purpose);
CREATE INDEX token_expiry ON credentials(expires);
CREATE TABLE catalog (
 id TEXT PRIMARY KEY, kind TEXT NOT NULL CHECK(kind IN ('department','course','semester','year','subject','room','holiday')),
 name TEXT NOT NULL, UNIQUE(kind,name)
);
CREATE TABLE classes (
 id TEXT PRIMARY KEY, name TEXT NOT NULL, subject TEXT NOT NULL, code TEXT NOT NULL UNIQUE,
 teacher TEXT NOT NULL REFERENCES people, created BIGINT NOT NULL, archived INTEGER NOT NULL DEFAULT 0,
 department TEXT REFERENCES catalog, course TEXT REFERENCES catalog, semester TEXT REFERENCES catalog,
 year TEXT REFERENCES catalog, room TEXT REFERENCES catalog
);
CREATE INDEX teaching ON classes(teacher,archived);
CREATE TABLE enrollment (
 class_id TEXT NOT NULL REFERENCES classes, student TEXT NOT NULL REFERENCES people,
 status TEXT NOT NULL CHECK(status IN ('pending','approved','declined')), PRIMARY KEY(class_id,student)
);
CREATE INDEX enrolled ON enrollment(student,status);
CREATE TABLE lectures (
 id TEXT PRIMARY KEY, class_id TEXT NOT NULL REFERENCES classes, title TEXT NOT NULL,
 starts BIGINT NOT NULL, ends BIGINT NOT NULL, closed BIGINT,
 method TEXT NOT NULL CHECK(method IN ('manual','qr','review')), created_by TEXT NOT NULL REFERENCES people,
 request_id TEXT NOT NULL, UNIQUE(created_by,request_id), UNIQUE(class_id,starts), CHECK(ends>starts)
);
CREATE INDEX agenda ON lectures(class_id,starts);
CREATE TABLE roll (
 lecture TEXT NOT NULL REFERENCES lectures, student TEXT NOT NULL REFERENCES people,
 PRIMARY KEY(lecture,student)
);
CREATE INDEX student_roll ON roll(student,lecture);
CREATE TABLE marks (
 lecture TEXT NOT NULL, student TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN
 ('Present','Absent','Late','Excused','On leave','Pending verification','Requires review')),
 method TEXT NOT NULL, actor TEXT NOT NULL REFERENCES people, changed BIGINT NOT NULL, revision INTEGER NOT NULL,
 PRIMARY KEY(lecture,student), FOREIGN KEY(lecture,student) REFERENCES roll(lecture,student)
);
CREATE INDEX history ON marks(student,changed);
CREATE TABLE requests (
 id TEXT PRIMARY KEY, lecture TEXT NOT NULL, student TEXT NOT NULL, kind TEXT NOT NULL,
 reason TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'pending', created BIGINT NOT NULL,
 FOREIGN KEY(lecture,student) REFERENCES roll(lecture,student)
);
CREATE UNIQUE INDEX open_request ON requests(lecture,student,kind) WHERE state='pending';
CREATE TABLE notifications (
 id TEXT PRIMARY KEY, person TEXT NOT NULL REFERENCES people, body TEXT NOT NULL, created BIGINT NOT NULL,
 seen INTEGER DEFAULT 0
);
CREATE INDEX inbox ON notifications(person,created);
CREATE TABLE audit (
 id TEXT PRIMARY KEY, actor TEXT REFERENCES people, event TEXT NOT NULL, object_id TEXT NOT NULL,
 details TEXT NOT NULL, created BIGINT NOT NULL
);
CREATE INDEX audit_when ON audit(created);
CREATE INDEX login_history ON audit(actor,event,created);
CREATE TABLE consent (
 id TEXT PRIMARY KEY, person TEXT NOT NULL REFERENCES people, kind TEXT NOT NULL,
 granted BIGINT NOT NULL, revoked BIGINT, expires BIGINT NOT NULL, notice TEXT NOT NULL
);
CREATE TABLE templates (
 person TEXT NOT NULL REFERENCES people, kind TEXT NOT NULL, consent_id TEXT NOT NULL REFERENCES consent,
 model TEXT NOT NULL, ciphertext TEXT NOT NULL, approved INTEGER DEFAULT 0, PRIMARY KEY(person,kind)
);
CREATE TABLE recognition (
 id TEXT PRIMARY KEY, lecture TEXT NOT NULL REFERENCES lectures, model TEXT NOT NULL,
 category TEXT NOT NULL, quantity INTEGER NOT NULL, elapsed INTEGER NOT NULL, created BIGINT NOT NULL
);
CREATE TABLE challenges (
 id TEXT PRIMARY KEY, person TEXT NOT NULL REFERENCES people, lecture TEXT NOT NULL REFERENCES lectures,
 action TEXT NOT NULL, expires BIGINT NOT NULL
);
