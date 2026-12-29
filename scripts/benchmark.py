"""Disposable, deterministic load fixture. Run in a dedicated process."""
import os
import json
import platform
import secrets
import tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter

os.environ.update(PRESENZA_ENV="local", PRESENZA_DATABASE_URL="", PRESENZA_VISION="off",
                  PRESENZA_ORIGIN="http://127.0.0.1:8000",PRESENZA_SMTP_HOST="",PRESENZA_KEY="")
import numpy as np
from fastapi.testclient import TestClient
from ai_engine.vision import scores,assign,unit
from backend import core
from backend.identity import provision
from backend.main import app


def summary(seconds):
    return {name:round(float(t*1000),3) for name,t in zip(("p50","p95","p99"),np.percentile(seconds,[50,95,99]))}


def timed(fn,repeats):
    fn()
    durations=[]
    for _ in range(repeats):
        start=perf_counter()
        fn()
        durations.append(perf_counter()-start)
    return summary(durations)


def matrix():
    rng = np.random.default_rng(108)
    timings={}
    for size in [10,30,50,100,200]:
        refs={str(i):unit(rng.normal(size=(3,128))) for i in range(size)}
        probes=unit(rng.normal(size=(size,128)))
        def run():
            assign(scores(probes,refs),list(refs),{"threshold":.5,"margin":.1})
        timings[size]=timed(run,60)
    return timings


def client():
    return TestClient(app,base_url=core.ORIGIN,headers={"origin":core.ORIGIN,"x-presenza":"1"})


def bench():
    report={"python":platform.python_version(),"os":platform.system(),"synthetic_assignment_ms":matrix()}
    with tempfile.TemporaryDirectory() as tmp:
        core.DATA=Path(tmp)
        pw=secrets.token_urlsafe(22)
        provision("load","Synthetic","test@example.org","Operator",pw)
        c=client()
        c.post("/api/login",json=dict(org="load",email="test@example.org",password=pw)).raise_for_status()
        report["registered"]={}
        previous=0
        for count in [100,1000,10000,100000]:
            with core.database("load",write=True) as db:
                db.conn.executemany("""INSERT INTO people(id,email,name,role,created,verified)
                    VALUES (?,?,?,'student',?,1)""",
                    ((str(i),f"s{i}@example.org",f"Student {i}",core.now()) for i in range(previous,count)))
                query=lambda:db.one("SELECT id FROM people WHERE email=?",(f"s{count-1}@example.org",))
                point={"lookup_ms":timed(query,500)}
            point["admin_page_ms"]=timed(lambda:c.get("/api/admin").raise_for_status(),30)
            report["registered"][count]=point
            previous=count
        with core.database("load",write=True) as db:
            owner=db.one("SELECT id FROM people WHERE role='admin'")["id"]
            tokens=[secrets.token_urlsafe(32) for _ in range(100)]
            t=core.now()
            db.conn.executemany("INSERT INTO credentials VALUES (?,?, 'session',?,?, 'test')",
                                ((core.digest(token),str(i),t+600,t) for i,token in enumerate(tokens)))
            for i in [0,1]:
                db.execute("INSERT INTO classes(id,name,subject,code,teacher,created) VALUES(?,?,?,?,?,?)",
                           (str(i),"Synthetic","Example",str(i),owner,t))
                db.execute("INSERT INTO lectures VALUES (?,?,?,?,?,NULL,'review',?,?)",
                           (str(i),str(i),"Day",t,t+600,owner,str(i)))
                for j in range(i,100,2):
                    db.execute("INSERT INTO enrollment VALUES(?,?,'approved')",(str(i),str(j)))
                    db.execute("INSERT INTO roll VALUES(?,?)",(str(i),str(j)))
        def send(i):
            cl=client()
            cl.cookies.set("presenza","load."+tokens[i])
            start=perf_counter()
            cl.post(f"/api/lectures/{i%2}/checkin",json={}).raise_for_status()
            elapsed=perf_counter()-start
            cl.close()
            return elapsed
        start=perf_counter()
        with ThreadPoolExecutor(12) as pool:
            times=list(pool.map(send,range(100)))
        report["checkin_ms"]=summary(times)
        report["checkins_per_second"]=round(100/(perf_counter()-start),1)
        with core.database("load") as db:
            assert db.one("SELECT count(*) AS n FROM marks")["n"]==100
        if platform.system()=="Linux":
            import resource
            report["peak_process_mib"]=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,1)
    return report


if __name__=="__main__":
    print(json.dumps(bench(),indent=2))
