"""End-to-end browser check using a fresh sample tenant and temporary storage."""
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen

from PIL import Image
from playwright.sync_api import sync_playwright, expect

ORIGIN = "http://localhost:8000"


def run(password):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        errors = []

        def enter(role, width):
            page = browser.new_page(viewport={"width":width,"height":900})
            page.set_default_timeout(8000)
            page.on("pageerror", lambda err: errors.append(str(err)))
            page.goto(ORIGIN)
            page.locator("[name=org]").fill("campus")
            page.locator("[name=email]").fill(role+"@example.org")
            page.locator("[name=password]").fill(password)
            page.get_by_role("button", name="Sign in", exact=True).click()
            expect(page.locator("#content h1").first).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth<=window.innerWidth")
            return page

        # A virtual authenticator signs a live server challenge. No real device or credentials.
        demo = enter("admin",1366)
        session = demo.context.new_cdp_session(demo)
        session.send("WebAuthn.enable")
        session.send("WebAuthn.addVirtualAuthenticator", {"options": {
            "protocol":"ctap2", "transport":"internal","hasResidentKey":True,
            "hasUserVerification":True,"isUserVerified":True,"automaticPresenceSimulation":True}})
        demo.locator("nav [data-id=settings]").click()
        demo.get_by_text("Add passkey",exact=True).click()
        demo.locator("dialog [name=name]").fill("Presentation laptop")
        demo.locator("dialog [name=password]").fill(password)
        demo.get_by_text("Register passkey",exact=True).click()
        expect(demo.get_by_text("Presentation laptop",exact=True)).to_be_visible()
        demo.get_by_text("Sign out",exact=True).click()
        demo.get_by_text("Sign in with a passkey",exact=True).click()
        demo.locator("dialog [name=org]").fill("campus")
        demo.get_by_text("Use passkey",exact=True).click()
        expect(demo.locator("#content h1").first).to_be_visible()
        demo.locator("nav [data-id=settings]").click()
        demo.locator("button[data-act=removeKey]").click()
        demo.locator("dialog [name=password]").fill(password)
        demo.get_by_text("Confirm removal",exact=True).click()
        expect(demo.get_by_text("Passkey removed",exact=True)).to_be_visible()
        expect(demo.get_by_text("Presentation laptop",exact=True)).not_to_be_visible()
        demo.close()
        print("PASS: WebAuthn device verification, passwordless login and removal")
        teacher = enter("teacher",1366)
        teacher.get_by_label("Switch colour mode").click()
        expect(teacher.locator("html")).to_have_attribute("data-theme","dark")
        teacher.get_by_label("Switch colour mode").click()
        teacher.get_by_text("Start attendance",exact=True).click()
        teacher.locator("[name=title]").fill("Photo review lab")
        teacher.get_by_text("Create session",exact=True).click()
        teacher.get_by_text("Review photos",exact=True).click()
        buf = io.BytesIO()
        Image.new("RGB",(600,300),"green").save(buf,format="PNG")
        image = {"name":"synthetic.png","mimeType":"image/png","buffer":buf.getvalue()}
        teacher.locator("#add").set_input_files([image,image])
        teacher.get_by_role("button",name="Photo 2",exact=True).wait_for()
        for idx in (1,2):
            teacher.get_by_role("button",name=f"Photo {idx}",exact=True).click()
            teacher.locator("#preview img").click()
            teacher.locator("#tags select").select_option(index=1)
        expect(teacher.locator("#chosen")).to_contain_text("1 unique students")
        teacher.get_by_text("Apply to draft",exact=True).click()
        teacher.locator("[name=confirmed]").check()
        teacher.get_by_text("Save attendance",exact=True).click()
        expect(teacher.locator("dialog")).not_to_be_visible()
        teacher.locator("nav [data-id=reports]").click()
        with teacher.expect_download() as download:
            teacher.get_by_role("link",name="CSV",exact=True).click()
        assert "Photo review lab" in Path(download.value.path()).read_text()
        student = enter("student",390)
        expect(student.locator("#content tr").filter(has_text="Photo review lab")).to_contain_text("Present")
        student.get_by_label("Toggle navigation").click()
        student.locator("nav [data-id=reports]").click()
        student.locator("[name=future]").fill("3")
        student.locator("[name=missed]").fill("1")
        student.get_by_text("Apply",exact=True).click()
        expect(student.locator(".note")).to_contain_text("Projected rate")
        teacher.locator("nav [data-id=classes]").click()
        teacher.get_by_role("button",name="New class",exact=True).click()
        teacher.locator("dialog [name=name]").fill("CS elective")
        teacher.locator("dialog [name=subject]").fill("Geoinformatics")
        teacher.get_by_role("button",name="Create class").click()
        code=teacher.locator("#content code").inner_text()
        student.get_by_label("Toggle navigation").click()
        student.locator("nav [data-id=classes]").click()
        student.get_by_role("button",name="Join class").click()
        student.locator("dialog [name=code]").fill(code)
        student.get_by_role("button",name="Request access").click()
        expect(student.locator(".course").filter(has_text="Geoinformatics")).to_contain_text("pending")
        teacher.get_by_label("Refresh").click()
        teacher.get_by_role("button",name="Approve",exact=True).click()
        expect(teacher.locator("tbody tr").first).to_contain_text("approved")
        student.get_by_label("Refresh").click()
        expect(student.locator(".course").filter(has_text="Geoinformatics")).to_contain_text("approved")
        admin = enter("admin",1280)
        admin.locator("nav [data-id=admin]").click()
        expect(admin.get_by_text("Attendance decision",exact=True).first).to_be_visible()
        for view in ("classes","lectures","reports","inbox","settings","requests"):
            admin.locator(f"nav [data-id={view}]").click()
            expect(admin.locator("#content h2").first).to_be_visible()
        assert not errors,errors
        browser.close()
        print("PASS: desktop teacher, two-photo manual merge, CSV, mobile student, admin audit and navigation")


def presentation():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        errors = []
        page = browser.new_page(viewport={"width": 390, "height": 880})
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.set_default_timeout(12000)
        page.goto(ORIGIN)
        page.locator("button.choice[data-id=teacher]").click()
        page.get_by_text("Run QR demo", exact=True).click()
        expect(page.get_by_alt_text("Current attendance QR")).to_be_visible()
        page.get_by_text("Try as student", exact=True).click()
        page.locator("dialog [type=submit]").click()
        expect(page.locator("#content tr").filter(has_text="Machine learning lab")).to_contain_text("Present")
        assert page.evaluate("document.documentElement.scrollWidth<=window.innerWidth")
        page.get_by_text("AI lab",exact=True).click()
        expect(page.locator("dialog")).to_contain_text("2 unique matches")
        page.locator("[name=threshold]").fill("95")
        page.get_by_text("Recalculate",exact=True).click()
        expect(page.locator("dialog")).to_contain_text("0 unique matches")
        page.keyboard.press("Escape")
        page.set_viewport_size({"width":1366,"height":900})
        page.locator(".demo-bar [data-id=teacher]").click()
        expect(page.locator("#content tr").filter(has_text="Machine learning lab")).to_contain_text("1 / 12")
        page.locator(".demo-bar [data-id=admin]").click()
        page.get_by_text("View audit history",exact=True).click()
        expect(page.get_by_text("Student check-in",exact=True)).to_be_visible()
        assert page.locator("[data-act=invite]").count() == 0
        page.on("dialog",lambda d:d.accept())
        page.locator(".demo-bar [data-act=logout]").click()
        expect(page.get_by_role("heading",name="Choose a role")).to_be_visible()
        assert not errors,errors
        browser.close()
        print("PASS: mobile classroom, QR, role handoff, AI lab, admin audit and reset")
    with tempfile.TemporaryDirectory() as folder, sync_playwright() as playwright:
        from scripts.offline import build
        artifact = Path(folder).resolve() / "Presenza_Offline.html"
        build(artifact)
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width":1280,"height":900})
        page.set_default_timeout(8000)
        page.context.set_offline(True)
        errors=[]
        page.on("pageerror",lambda exc:errors.append(str(exc)))
        page.goto(artifact.as_uri())
        page.get_by_text("Start attendance",exact=True).click()
        expect(page.locator("#digits")).to_have_text(__import__("re").compile(r"[0-9]{8}"))
        page.get_by_text("Try as Learner 01").click()
        page.get_by_text("Check in",exact=True).click()
        expect(page.locator(".attended")).to_contain_text("Present")
        page.get_by_text("See the teacher register").click()
        page.locator("[data-row='1']").select_option("Absent")
        page.get_by_text("AI lab",exact=True).click()
        expect(page.locator(".note")).to_contain_text("2 unique")
        page.locator("#threshold").select_option("95")
        expect(page.locator(".note")).to_contain_text("0 unique")
        page.get_by_text("Reports",exact=True).click()
        with page.expect_download() as download:
            page.get_by_text("Download CSV").click()
        assert "Learner 01,Present,QR" in Path(download.value.path()).read_text()
        page.get_by_text("Administrator",exact=True).click()
        expect(page.locator("tbody")).to_contain_text("QR check-in accepted")
        assert not errors,errors
        browser.close()
        print("PASS: offline file, QR transfer, roster edits, matching lab, CSV and event log")


def main():
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ,PRESENZA_DATA=tmp,PRESENZA_ENV="local",PRESENZA_DATABASE_URL="",
                   PRESENZA_SMTP_HOST="",PRESENZA_ORIGIN=ORIGIN,PRESENZA_VISION="off",PRESENZA_KEY="")
        preview = "--preview" in sys.argv
        if preview:
            env.update(PRESENZA_ENV="preview",PRESENZA_FROM="",PRESENZA_MIGRATE_URL="")
        else:
            setup = subprocess.check_output([sys.executable,"-m","backend.manage","demo"],env=env,text=True)
            password = setup.splitlines()[1].split()[-1]
        proc = subprocess.Popen([sys.executable,"-m","uvicorn","backend.main:app","--no-access-log",
                                 "--log-level","warning"],env=env)
        try:
            for _ in range(80):
                if proc.poll() is not None:
                    raise RuntimeError("Server exited. Check port 8000.")
                try:
                    with urlopen(ORIGIN+"/health",timeout=1) as response:
                        if response.status == 200:
                            break
                except OSError:
                    time.sleep(.2)
            if preview:
                presentation()
            else:
                run(password)
        finally:
            proc.terminate()
            proc.wait(timeout=10)


if __name__ == "__main__":
    main()
