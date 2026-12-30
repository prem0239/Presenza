"""Local, explicitly labeled sample records for exploring the app without real people."""
import secrets
from . import core
from .core import database, now, uid
from .identity import password_hash, provision


def seed(org):
    if (not core.LOCAL and not core.PREVIEW) or core.PG:
        raise SystemExit("The sample workspace is available only in local SQLite mode.")
    password = secrets.token_urlsafe(17)
    if core.PREVIEW:
        with database(org, setup=True) as db:
            db.execute("INSERT INTO institution(id,name) VALUES (?,?)", (org, "Lakeview College"))
            db.execute("""INSERT INTO people(id,email,name,role,verified,created)
                          VALUES(?, 'admin@example.org', 'Demo Admin', 'admin', 1, ?)""", (uid(), now()))
    else:
        provision(org,"Demo · Lakeview College","admin@example.org","Demo Admin",password,"superadmin")
    with database(org,write=True) as db:
        pw = None if core.PREVIEW else password_hash(password)
        people = [uid() for _ in range(13)]
        for i,pid in enumerate(people):
            role = "student" if i else "teacher"
            addr = role if i<=1 else "learner"+str(i)
            db.execute("""INSERT INTO people(id,email,name,password,role,verified,created)
                          VALUES(?,?,?,?,?,1,?)""",
                       (pid,addr+"@example.org","Demo Teacher" if not i else f"Learner {i:02}",pw,role,now()))
        for k,subject in enumerate(["Machine Learning","Database Systems","Web Development"]):
            cid = uid()
            db.execute("INSERT INTO classes(id,name,subject,code,teacher,created) VALUES (?,?,?,?,?,?)",
                       (cid,"Computer Science · "+chr(65+k),subject,secrets.token_hex(5).upper(),people[0],now()))
            for pid in people[1:]:
                db.execute("INSERT INTO enrollment VALUES(?,?,'approved')",(cid,pid))
            for j in range(6):
                lid = uid()
                stamp = now()-((5-j)*3+k+1)*86400
                db.execute("INSERT INTO lectures VALUES(?,?,?,?,?,?,?,?,?)",
                           (lid,cid,f"Lecture {j+1}",stamp,stamp+2700,stamp+2700,"manual",people[0],uid()))
                for i,pid in enumerate(people[1:]):
                    db.execute("INSERT INTO roll VALUES(?,?)",(lid,pid))
                    status = "Absent" if (i*5+j*3+k)%9<=j%3 else "Present"
                    db.execute("INSERT INTO marks VALUES(?,?,?,?,?,?,1)",
                               (lid,pid,status,"demo",people[0],stamp))
            db.notify(people[1], "You joined "+subject+".")
    if core.PREVIEW:
        return
    print(f"Local sample workspace {org} • admin@example.org / teacher@example.org / student@example.org")
    print("Local passphrase for this sample only:",password)
