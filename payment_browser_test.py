"""Playwright test for the real checkout page and server using a local gateway fixture.

Nothing is sent to Razorpay. All fixtures are scoped to this test process.
"""

import os
import socket
import threading
import time
from pathlib import Path
from unittest.mock import patch

import uvicorn
from playwright.sync_api import sync_playwright, expect
from test_payments import (
    app,
    roster,
    FixtureGateway,
    callback,
    captured,
    SECRET,
    WEBHOOK,
    KEY,
)

SDK = """
window.Razorpay=class {
 constructor(options){this.options=options;}
 on(name,handler){this.message=handler;}
 open(){window.testCheckout=this;document.body.dataset.checkout="visible";}
};
"""


def exercise(p, url, gateway, inbox):
    browser = p.chromium.launch(
        executable_path=os.getenv("UC_BROWSER") or None, args=["--disable-webgl"]
    )
    page = browser.new_page(viewport={"width": 1280, "height": 800})
    page.set_default_timeout(10000)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on(
        "console",
        lambda message: (
            errors.append(message.text) if message.type == "error" else None
        ),
    )

    def route(req):
        if req.request.url.startswith(url + "/"):
            return req.continue_()
        if req.request.url == "https://checkout.razorpay.com/v1/checkout.js":
            return req.fulfill(
                status=200, body=SDK, content_type="application/javascript"
            )
        errors.append("Unexpected external request")
        req.abort()

    page.route("**/*", route)

    def snap(name):
        if folder := os.getenv("UC_SHOTS"):
            page.screenshot(path=str(Path(folder) / (name + ".png")))

    email = "vedant@sppu.example"
    response = page.goto(url + "/app")
    assert "razorpay" not in response.headers["content-security-policy"]
    page.locator("[name=email]").fill(email)
    page.locator("[name=prn]").fill("20260001")
    page.locator("#request .primary").click()
    page.locator("[name=code]").wait_for()
    for _ in range(60):
        if email in inbox:
            break
        time.sleep(0.05)
    page.locator("[name=code]").fill(inbox[email])
    page.locator("#verify .primary").click()
    page.get_by_role("button", name="Events", exact=True).click()
    event = page.locator(".eventCard").filter(has_text="Studio sessions")
    event.get_by_text("Pay online · Test").click()
    expect(page.locator("#fee")).to_have_text("₹150")
    expect(page.locator("#pay")).to_be_visible()
    snap("test-checkout")
    for w in (320, 390, 768, 1280, 390):
        page.set_viewport_size({"width": w, "height": 820})
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), w
    snap("checkout-mobile")
    page.locator("#pay").click()
    page.locator('body[data-checkout="visible"]').wait_for()
    order = page.evaluate(
        """()=>{const {key,amount,currency,order_id}=testCheckout.options;return {key,amount,currency,order_id}}"""
    )
    oid = order["order_id"]
    assert order == dict(amount=15000, currency="INR", key=KEY, order_id=oid)
    assert len(gateway.orders) == 1
    assert not any(v in page.content() for v in (SECRET, WEBHOOK, email, "20260001"))
    page.evaluate("testCheckout.options.modal.ondismiss()")
    expect(page.locator("#check")).to_be_visible()
    page.locator(".checkoutNav a").last.click()
    event.get_by_text("Resume test checkout").click()
    expect(page.locator("#check")).to_be_visible()
    page.locator("#pay").click()
    page.locator('body[data-checkout="visible"]').wait_for()
    assert len(gateway.orders) == 1
    gateway.payment = dict(captured(oid), status="failed", captured=False)
    page.evaluate("testCheckout.message({}); testCheckout.options.modal.ondismiss()")
    expect(page.locator("#status")).to_contain_text("failed")
    page.evaluate("delete document.body.dataset.checkout;window.testCheckout=null")
    page.locator("#pay").click()
    page.locator('body[data-checkout="visible"]').wait_for()
    gateway.payment = dict(captured(oid), status="authorized", captured=False)
    page.evaluate("data=>testCheckout.options.handler(data)", callback(oid))
    expect(page.locator("#status")).to_contain_text("pending")
    expect(page.locator("#result")).to_be_hidden()
    expect(page.locator("#pay")).to_be_hidden()
    gateway.payment = captured(oid)
    page.locator("#check").click()
    expect(page.locator("#result")).to_be_visible()
    snap("checkout-success")
    page.locator("#result").click()
    event.get_by_text("My ticket").click()
    expect(page.locator("dialog .testTicket")).to_be_visible()
    assert page.locator("dialog canvas").evaluate(
        "c=>c.width===c.height && c.width>100"
    )
    assert len(gateway.orders) == 1
    print(
        "Checkout, dismissal, resume, retry, delayed capture, My events and demo QR passed"
    )
    browser.close()
    assert not errors, errors


if __name__ == "__main__":
    # test_app created an isolated temporary demo database on import.
    roster.demo()
    gateway = FixtureGateway()
    inbox = {}
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        url = f"http://127.0.0.1:{port}"
        server = uvicorn.Server(
            uvicorn.Config(app.app, host="127.0.0.1", port=port, log_level="error")
        )
        with patch.object(app, "ORIGIN", url), patch.object(
            app, "GATEWAY", gateway
        ), patch.object(app, "deliver", inbox.__setitem__):
            thread = threading.Thread(
                target=server.run, kwargs={"sockets": [sock]}, daemon=True
            )
            thread.start()
            try:
                for _ in range(100):
                    if server.started:
                        break
                    time.sleep(0.05)
                assert server.started
                with sync_playwright() as p:
                    exercise(p, url, gateway, inbox)
            finally:
                server.should_exit = True
                thread.join(5)
