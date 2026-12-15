"""Run from the project directory with Playwright Chromium installed."""

import tempfile, os, sys, subprocess, time, re, urllib.request
from playwright.sync_api import sync_playwright, expect
from pathlib import Path

url = "http://127.0.0.1:8080"


def test(p, proc, tmp):
    errors = []
    browser = p.chromium.launch(
        executable_path=os.getenv("UC_BROWSER") or None, args=["--disable-gpu"]
    )

    def sign(name="vedant", num=1, width=1360):
        t = browser.new_page(viewport={"width": width, "height": 820})
        t.set_default_timeout(4000)
        t.on("pageerror", lambda e: errors.append(str(e)))
        t.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        t.goto(url + "/app")
        t.locator("[name=email]").wait_for()

        def snap(n):
            if os.getenv("UC_SHOTS"):
                t.wait_for_timeout(300)
                t.screenshot(path=os.environ["UC_SHOTS"] + "/" + n + ".png")

        snap("login" + str(width))
        t.locator("[name=email]").fill(name + "@sppu.example")
        t.locator("[name=prn]").fill("2026000" + str(num))
        t.locator("#request .primary").click()
        t.locator("[name=code]").wait_for()
        code = proc.stdout.readline().strip().split()[-1]
        t.locator("[name=code]").fill(code)
        t.locator("#verify .primary").click()
        t.locator("#cards").wait_for()
        snap("notes" + str(width))
        assert t.evaluate("document.documentElement.scrollWidth<=innerWidth")
        return t

    t = sign()
    m = sign("anaya", 2, 390)
    a = sign("meera", 4, 1120)

    def click(t, name):
        t.get_by_role("button", name=name, exact=True).first.click()

    def fill(t, k, val):
        t.locator("[name=" + k + "]").last.fill(val)

    def wait(t, text):
        t.get_by_text(text, exact=True).first.wait_for()

    def nav(t, name):
        click(t, name)
        t.locator("nav .active").get_by_text(name, exact=True).wait_for()

    def close(t):
        click(t, "Close")

    for page in [m, a, t]:
        page.on("dialog", lambda d: d.accept())
    from reportlab.pdfgen.canvas import Canvas

    path = str(Path(tmp) / "sample.pdf")
    doc = Canvas(path)
    doc.drawString(100, 120, "Sets")
    doc.save()
    click(t, "Add note")
    fill(t, "title", "Finite sets")
    fill(t, "subject", "Discrete Maths")
    fill(t, "body", "Two elements {A,B} <text>")
    t.locator("input[type=file]").set_input_files(path)
    click(t, "Share with SPPU")
    wait(t, "Finite sets")
    t.locator("#search").fill("finite")
    expect(t.locator(".note")).to_have_count(1)
    t.locator("#subject").select_option(label="Discrete Maths")
    click(t, "Save note")
    t.locator(".saved").wait_for()
    click(t, "Saved")
    click(t, "Finite sets")
    with t.expect_download() as info:
        t.get_by_text("Download PDF").click()
    assert Path(info.value.path()).read_bytes().startswith(b"%PDF")
    with t.expect_download() as info:
        t.get_by_text("Download text").click()
    assert "Two elements" in Path(info.value.path()).read_text()
    click(t, "Edit")
    fill(t, "title", "Set theory")
    click(t, "Save changes")
    wait(t, "Set theory")
    m.reload()
    click(m, "Set theory")
    assert not m.locator("dialog").get_by_text("Edit").count()
    click(m, "Report")
    fill(m, "reason", "Please check")
    click(m, "Submit report")
    m.locator("dialog").wait_for(state="hidden")
    nav(a, "Admin")
    wait(a, "Reason — Please check")
    click(a, "Dismiss")
    wait(a, "No open reports.")
    click(t, "Set theory")
    click(t, "Delete")
    t.locator("dialog").wait_for(state="hidden")
    expect(t.locator("#cards")).not_to_contain_text("Set theory")
    print(
        "Notes, downloads, search, saved, edit, report, moderation, delete passed",
        flush=True,
    )
    nav(t, "Community")
    click(t, "New post")
    fill(t, "body", "Study group")
    click(t, "Publish post")
    wait(t, "Study group")
    click(t, "Upvote")
    t.locator(".saved").wait_for()
    t.locator("input[name=body]").first.fill("Join tomorrow")
    click(t, "Reply")
    t.locator(".reply").filter(has_text="Join tomorrow").wait_for()
    click(t, "Intercollege")
    t.get_by_text("Looking for teammates", exact=False).wait_for()
    nav(t, "Messages")
    t.locator(".person").filter(has_text="Anaya").get_by_text("Request chat").click()
    wait(t, "Sent")
    nav(m, "Messages")
    click(m, "Accept")
    m.locator("#view .active").filter(has_text="Vedant").wait_for()
    fill(m, "body", "Hello from mobile")
    click(m, "Send")
    wait(m, "Hello from mobile")
    t.reload()
    nav(t, "Messages")
    wait(t, "Hello from mobile")
    fill(t, "body", "Hello from desktop")
    click(t, "Send")
    m.get_by_text("Hello from desktop").wait_for(timeout=8500)
    print("Feed, vote, comment, invitations and two-way messages passed", flush=True)
    nav(t, "Events")
    click(t, "Propose event")
    fill(t, "title", "Math marathon")
    fill(t, "venue", "Hall B")
    import datetime

    fill(
        t,
        "starts",
        (datetime.datetime.now() + datetime.timedelta(days=5)).strftime(
            "%Y-%m-%dT15:30"
        ),
    )
    fill(t, "description", "Solve team puzzles.")
    click(t, "Submit for approval")
    wait(t, "pending")
    a.reload()
    nav(a, "Admin")
    wait(a, "Math marathon")
    click(a, "Approve")
    wait(a, "No proposals awaiting your review.")
    nav(m, "Events")
    ev = m.locator("article").filter(has_text="Math marathon")
    ev.get_by_text("Register", exact=True).click()
    click(m, "My ticket")
    code = m.locator("dialog code").inner_text()
    if os.getenv("UC_SHOTS"):
        m.locator("canvas").screenshot(path=os.environ["UC_SHOTS"] + "/ticket.png")
        (Path(os.environ["UC_SHOTS"]) / "ticket.txt").write_text(code)
    close(m)
    click(m, "Event room")
    fill(m, "body", "Ready for the event")
    click(m, "Send")
    wait(m, "Ready for the event")
    t.reload()
    nav(t, "Events")
    click(t, "Attendance")
    fill(t, "code", code)
    click(t, "Check in")
    t.locator(".person").filter(has_text="Checked in").wait_for()
    close(t)
    click(t, "Event room")
    wait(t, "Ready for the event")
    nav(t, "Events")
    click(t, "Propose event")
    fill(t, "title", "Campus workshop")
    fill(t, "venue", "Lab B")
    fill(
        t,
        "starts",
        (datetime.datetime.now() + datetime.timedelta(days=6)).strftime(
            "%Y-%m-%dT15:30"
        ),
    )
    fill(t, "description", "Learn interface design.")
    fill(t, "fee", "150")
    click(t, "Submit for approval")
    wait(t, "pending")
    a.reload()
    nav(a, "Admin")
    wait(a, "Campus workshop")
    click(a, "Approve")
    wait(a, "No proposals awaiting your review.")
    nav(m, "Events")
    workshop = m.locator("article").filter(has_text="Campus workshop")
    workshop.get_by_text("Reserve · pay at college").click()
    wait(m, "Awaiting fee confirmation")
    nav(a, "Events")
    a.locator("article").filter(has_text="Campus workshop").get_by_text(
        "Attendance"
    ).click()
    click(a, "Confirm fee")
    wait(a, "Ticket issued")
    m.reload()
    nav(m, "Events")
    workshop.get_by_text("My ticket").click()
    m.locator("dialog canvas").wait_for()
    close(m)
    print("Offline fee confirmation and ticket release passed", flush=True)

    click(t, "My profile")
    t.locator("dialog").get_by_text("Sign out").click()
    t.locator("#request").wait_for()
    t.reload()
    t.locator("#request").wait_for()
    print(
        "Proposal, review, registration, QR ticket, check-in, room and logout passed",
        flush=True,
    )
    browser.close()
    assert not errors, errors
    print("Browser checks passed")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        proc = subprocess.Popen(
            [sys.executable, "-u", "demo.py"],
            env={**os.environ, "UC_DATA": tmp, "PYTHONUTF8": "1"},
            stdout=subprocess.PIPE,
            text=True,
            encoding="utf8",
        )
        try:
            for _ in range(50):
                if proc.poll() != None:
                    raise RuntimeError("Could not start isolated test server")
                try:
                    urllib.request.urlopen(url + "/mode", timeout=1).close()
                    break
                except OSError:
                    time.sleep(0.1)
            with sync_playwright() as pl:
                test(pl, proc, tmp)
        finally:
            proc.terminate()
            proc.wait(timeout=5)
