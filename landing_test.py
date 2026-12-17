"""Exercise landing, standalone and login handoff in Chromium, including a WebGL pass."""

import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import urlopen
from playwright.sync_api import sync_playwright, expect
from export_landing import export

URL = "http://127.0.0.1:8080"


def snap(page, name):
    if target := os.getenv("UC_SHOTS"):
        page.screenshot(path=str(Path(target) / f"{name}.png"))


def exercise(p, root):
    errors = []

    def watch(t):
        t.set_default_timeout(12000)
        t.on("pageerror", lambda e: errors.append(str(e)))
        t.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)

    chrome = os.getenv("UC_BROWSER") or None
    # Software WebGL makes this usable on headless CI machines without a GPU.
    b = p.chromium.launch(
        executable_path=chrome,
        args=[
            "--use-gl=angle",
            "--use-angle=swiftshader",
            "--enable-unsafe-swiftshader",
            "--in-process-gpu",
            "--enable-webgl",
            "--disable-gpu-compositing",
        ],
    )
    t = b.new_page(viewport={"width": 1366, "height": 810})
    watch(t)
    t.goto(URL)
    t.locator(".art.live").wait_for()
    t.evaluate("document.fonts.ready")
    t.get_by_role("button", name="Pause animation").click()
    expect(t.get_by_role("button", name="Play animation")).to_be_visible()
    snap(t, "home")
    c = t.locator("#sculpture")
    first = c.screenshot()
    assert first == c.screenshot(), "Paused geometry changed."
    t.get_by_role("button", name="Play animation").click()
    box = c.bounding_box()
    x = box["x"] + box["width"] * 0.45
    y = box["y"] + box["height"] * 0.5
    t.mouse.move(x, y)
    t.mouse.down()
    t.mouse.move(x + 144, y + 40, steps=4)
    t.mouse.up()
    t.wait_for_timeout(400)
    assert c.screenshot() != first, "No movement on the canvas"
    initial = c.bounding_box()["y"]
    t.evaluate("window.scrollTo({top:200,behavior:'instant'})")
    assert (
        abs(initial - c.bounding_box()["y"]) < 2
    ), "Camera stage did not stay centered during swipe"
    t.locator("header.solid").wait_for()
    t.set_viewport_size({"width": 390, "height": 844})
    t.evaluate("window.scrollTo({top:0,behavior:'instant'})")
    expect(c).to_have_attribute("width", re.compile(r"^[1-5][0-9]{2}$"))
    t.get_by_role("button", name="Pause animation").click()
    snap(t, "phone")
    t.emulate_media(reduced_motion="reduce")
    t.locator(".art:not(.live)").wait_for()
    expect(t.locator("#toggle")).not_to_be_visible()
    print(
        "WebGL2, pause/resume, drag, scroll, resize and reduced motion passed",
        flush=True,
    )
    t.locator(".mobile").click()
    t.get_by_role("link", name="Features", exact=True).click()
    expect(t.locator(".mobile")).to_have_attribute("aria-expanded", "false")
    t.wait_for_url(URL + "/#features")
    for i in ["events", "messages", "college", "notes", "community"]:
        t.locator(f'.choice[aria-controls="{i}"]').click()
        expect(t.locator("#" + i)).to_be_visible()
        expect(t.locator(".sample:visible")).to_have_count(1)
    t.locator("#features").scroll_into_view_if_needed()
    snap(t, "phonefeatures")
    t.locator(".mobile").click()
    t.get_by_role("link", name="FAQ", exact=True).click()
    for item in t.locator("summary").all():
        item.click()
        expect(item.locator("..")).to_have_attribute("open", "")
        item.click()
    t.get_by_role("link", name="Enter UniCircle").click()
    t.wait_for_url(URL + "/app")
    t.locator('input[name="email"]').wait_for()
    t.locator(".login a").click()
    t.wait_for_url(URL + "/")
    t.evaluate("document.fonts.ready")
    for w in [320, 360, 390, 540, 768, 800, 810, 960, 1024, 1280, 1440, 1920]:
        t.set_viewport_size({"width": w, "height": 860})
        assert t.evaluate("document.documentElement.scrollWidth<=innerWidth"), w
        assert t.evaluate(
            "document.querySelector('h1').clientHeight < parseFloat(getComputedStyle(document.querySelector('h1')).fontSize)*2.5"
        ), w
        assert t.evaluate("""()=>{
             const rect=s=>document.querySelector(s).getBoundingClientRect();
             const r=rect('.art'),mid=r.left+r.width/2;
             if(Math.abs(mid-innerWidth/2)>1) return false;
             if(innerWidth<=800) return rect('h1').bottom<=r.top;
             return rect('h1 strong').right < r.left+0.10*r.width && rect('h1 span').left>r.right-0.10*r.width;
        }"""), w
        if w == 810:
            snap(t, "small")
    t.set_viewport_size({"width": 1440, "height": 900})
    snap(t, "quiet")
    t.locator(".quiet").click()
    t.wait_for_url(URL + "/#features")
    snap(t, "showcase")
    t.locator('nav a[href="#how"]').click()
    expect(t.locator(".steps")).to_have_css("opacity", "1")
    snap(t, "steps")
    t.locator('nav a[href="#faq"]').click()
    snap(t, "faq")
    t.locator(".sign").click()
    t.locator("#request").wait_for()
    print(
        "12 widths, feature tabs, mobile menu, FAQ, navigation and sign-in passed",
        flush=True,
    )
    # Repeat with a local copy, without network access.
    offline = Path(root) / "offline.html"
    export(offline)
    t.context.set_offline(True)
    t.emulate_media(reduced_motion="no-preference")
    t.set_viewport_size({"width": 800, "height": 760})
    t.goto(offline.as_uri())
    t.locator(".art.live").wait_for()
    t.get_by_role("button", name="Pause animation").click()
    assert t.locator("#sculpture").evaluate("c=>c.width>300")
    print("Interactive standalone HTML passed", flush=True)
    b.close()
    b = p.chromium.launch(executable_path=chrome, args=["--disable-webgl"])
    t = b.new_page()
    watch(t)
    t.goto(URL)
    expect(t.locator(".art.live")).to_have_count(0)
    assert t.locator(".still").evaluate("i=>i.naturalWidth>500")
    t.get_by_role("link", name="Get started").click()
    t.locator("#request").wait_for()
    standalone = Path(root) / "index.html"
    export(standalone)
    t.context.set_offline(True)
    t.goto(standalone.as_uri())
    t.evaluate("document.fonts.ready")
    assert t.locator(".still").evaluate("i=>i.naturalWidth>500")
    t.locator('[aria-controls="messages"]').click()
    expect(t.locator("#messages")).to_be_visible()
    t.locator(".sign").click()
    expect(t.locator("dialog")).to_be_visible()
    t.locator("dialog button").click()
    expect(t.locator("dialog")).not_to_be_visible()
    print("WebGL fallback and offline HTML passed", flush=True)
    b.close()
    assert not errors, errors


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        proc = subprocess.Popen(
            [sys.executable, "demo.py"], env=dict(os.environ, UC_DATA=tmp)
        )
        try:
            for _ in range(100):
                if proc.poll() is not None:
                    raise RuntimeError("Port 8080 unavailable")
                try:
                    urlopen(URL + "/mode", timeout=1).close()
                    break
                except OSError:
                    time.sleep(0.1)
            with sync_playwright() as p:
                exercise(p, tmp)
        finally:
            proc.terminate()
            proc.wait(timeout=5)
