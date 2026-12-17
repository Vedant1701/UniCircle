"""Gateway contract and integration checks with a disposable college database."""

import base64
import hashlib
import hmac
import json
import os
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

import payments
import test_app as campus
from test_app import app, roster, call, event, state

# No real credentials or gateway traffic. The application code still verifies
# signatures against its own stored order and asks the adapter for capture.
KEY = "rzp_test_LocalFixture"
SECRET = "only-for-automated-tests"
WEBHOOK = "local-fixture-webhook-signing-key"


def sign(secret, payload):
    return hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()


class FixtureGateway(payments.Razorpay):
    def __init__(self):
        super().__init__(KEY, SECRET, WEBHOOK)
        self.orders = []
        self.payment = None
        self.calls = []

    def request(self, path, payload=None):
        self.calls.append(path)
        if path == "orders":
            result = dict(
                payload, id="order_Fixture" + str(len(self.orders)), status="created"
            )
            self.orders.append(result)
            return result
        if path.startswith("orders/"):
            return {"items": [self.payment] if self.payment else []}
        if path.startswith("payments/") and self.payment:
            return self.payment
        raise AssertionError("Unexpected gateway call")


def captured(oid, pid="pay_Fixture01", amount=15000):
    return dict(
        id=pid,
        order_id=oid,
        amount=amount,
        currency="INR",
        status="captured",
        captured=True,
        amount_refunded=0,
        refund_status=None,
    )


def callback(oid, pid="pay_Fixture01"):
    return dict(
        razorpay_payment_id=pid,
        razorpay_order_id=oid,
        razorpay_signature=sign(SECRET, f"{oid}|{pid}".encode()),
    )


class PaymentTests(unittest.TestCase):
    sign = campus.TestCampus.sign

    def setUp(self):
        campus.TestCampus.setUp(self)
        self.gateway = FixtureGateway()
        mock = patch.object(app, "GATEWAY", self.gateway)
        mock.start()
        self.addCleanup(mock.stop)
        self.student = self.sign(1)
        self.e = next(
            x["id"]
            for x in state(self.student)["events"]
            if x["title"].startswith("Studio sessions")
        )
        self.admin = self.sign(4)

    def order(self, **kwargs):
        return call(self.student, "payment_order", id=self.e, **kwargs)

    def begin(self):
        oid = self.order()["order_id"]
        self.gateway.payment = captured(oid)
        return oid

    def webhook(self, signature=None, client=None, oid=None):
        payment = self.gateway.payment
        payload = {
            "event": "payment.captured",
            "payload": {
                "payment": {
                    "entity": {
                        "id": payment["id"],
                        "order_id": oid or payment["order_id"],
                    }
                }
            },
        }
        body = json.dumps(payload, indent=2).encode()
        return (client or campus.client()).post(
            "/webhooks/razorpay",
            content=body,
            headers={"X-Razorpay-Signature": signature or sign(WEBHOOK, body)},
        )

    def test_credential_guards_and_preview(self):
        with self.assertRaises(ValueError):
            payments.Razorpay("rzp_live_Invalid", "invalid")
        with patch.dict(
            os.environ, UC_RAZORPAY_KEY_ID=KEY, UC_RAZORPAY_KEY_SECRET=SECRET
        ):
            with self.assertRaises(ValueError):
                payments.Razorpay.configured(False)
        with patch.object(app, "GATEWAY", None):
            info = call(self.student, "payment_info", id=self.e)
            self.assertFalse(info["enabled"])
            call(self.student, "payment_order", 503, id=self.e)
            self.assertFalse(event(self.student, self.e)["registered"])
        with patch.object(app, "DEMO", False):
            call(self.student, "payment_order", 404, id=self.e)
        self.assertEqual(
            campus.client().get("/checkout/" + str(self.e)).status_code, 401
        )

    def test_server_amount_and_single_ticket(self):
        order = self.order(amount=1, currency="USD", student=4, fee=1)
        self.assertEqual(order["amount"], 15000)
        self.assertEqual(order["currency"], "INR")
        self.assertNotIn(SECRET, str(order))
        self.assertEqual(order["order_id"], self.order()["order_id"])
        self.assertEqual(len(self.gateway.orders), 1)
        self.assertEqual(event(self.student, self.e)["taken"], 1)
        self.assertFalse(event(self.student, self.e)["code"])
        call(self.student, "messages", 403, room="e" + str(self.e))
        call(self.admin, "confirm", 409, id=self.e, student=1)
        call(self.student, "cancel", 409, id=self.e)
        oid = order["order_id"]
        self.gateway.payment = captured(oid)
        first = None
        for _ in range(2):
            result = call(self.student, "payment_verify", id=self.e, **callback(oid))
            self.assertEqual(result["state"], "paid")
            current = event(self.student, self.e)
            self.assertTrue(current["qr"])
            self.assertEqual(current["taken"], 1)
            if first is not None:
                self.assertEqual(current["code"], first)
            first = current["code"]
        self.assertEqual(self.order()["state"], "paid")
        self.assertEqual(len(self.gateway.orders), 1)
        call(self.student, "messages", room="e" + str(self.e))
        call(self.admin, "checkin", id=self.e, code=first)
        call(self.admin, "checkin", 409, id=self.e, code=first)

    def test_scope_and_reservation_boundaries(self):
        for user in [self.sign(2), self.sign(3), self.sign(6)]:
            call(user, "payment_order", 403, id=self.e)
        call(self.student, "payment_order", 403, id=1)
        i = campus.create(self.student, fee=100)
        call(self.admin, "payment_order", 403, id=i)
        call(self.student, "register", id=self.e)
        call(self.student, "payment_order", 409, id=self.e)
        self.assertEqual(self.gateway.orders, [])
        call(self.admin, "confirm", id=self.e, student=1)
        self.assertTrue(event(self.student, self.e)["code"])

    def test_callback_integrity_and_ownership(self):
        oid = self.begin()
        for data in [
            dict(callback(oid), razorpay_signature="0" * 64),
            dict(callback(oid), razorpay_payment_id="pay_Changed"),
            callback("order_Unknown"),
        ]:
            call(self.student, "payment_verify", 403, id=self.e, **data)
        call(self.admin, "payment_verify", 403, id=self.e, **callback(oid))
        self.assertEqual(self.gateway.calls, ["orders"])
        self.assertIsNone(event(self.student, self.e)["code"])

    def test_amount_currency_refund_and_id_mismatch(self):
        oid = self.begin()
        for overrides in [
            dict(amount=1),
            dict(currency="USD"),
            dict(amount_refunded=1),
            dict(order_id="order_Changed"),
            dict(captured=False),
            dict(id="pay_Changed"),
            dict(status="refunded"),
            dict(refund_status="full"),
        ]:
            self.gateway.payment = dict(captured(oid), **overrides)
            call(self.student, "payment_verify", 409, id=self.e, **callback(oid))
            self.assertFalse(event(self.student, self.e)["code"])

    def test_recovery_after_authorization_or_dismissal(self):
        oid = self.order()["order_id"]
        self.assertEqual(call(self.student, "payment_sync", id=self.e)["state"], "open")
        for status, expected in [("failed", "failed"), ("authorized", "pending")]:
            self.gateway.payment = dict(captured(oid), status=status, captured=False)
            result = call(self.student, "payment_verify", id=self.e, **callback(oid))
            self.assertEqual(result["state"], expected)
            self.assertFalse(event(self.student, self.e)["code"])
        self.gateway.payment = captured(oid)
        self.assertEqual(call(self.student, "payment_sync", id=self.e)["state"], "paid")
        self.assertTrue(event(self.student, self.e)["code"])

    def test_webhook_signature_replay_and_race(self):
        oid = self.begin()
        self.assertEqual(self.webhook(signature="wrong").status_code, 403)
        self.assertFalse(event(self.student, self.e)["code"])
        # Even a signed notification must pass an independent status lookup.
        self.gateway.payment["amount"] = 1234
        self.assertEqual(self.webhook().status_code, 409)
        self.assertFalse(event(self.student, self.e)["code"])
        self.gateway.payment = captured(oid)
        with ThreadPoolExecutor(max_workers=2) as pool:
            notification = pool.submit(self.webhook)
            verification = pool.submit(
                call, self.student, "payment_verify", id=self.e, **callback(oid)
            )
            self.assertEqual(notification.result().status_code, 200)
            self.assertEqual(verification.result()["state"], "paid")
        code = event(self.student, self.e)["code"]
        self.assertTrue(code)
        self.assertEqual(self.webhook().status_code, 200)
        self.assertEqual(event(self.student, self.e)["code"], code)

    def test_late_capture_cannot_claim_new_seat(self):
        old = self.begin()
        with patch.object(app, "now", return_value=int(time.time()) + 901):
            self.assertEqual(event(self.student, self.e)["taken"], 0)
            new = self.order()["order_id"]
            self.assertNotEqual(old, new)
            self.assertEqual(self.webhook().status_code, 200)
            self.assertFalse(event(self.student, self.e)["code"])
            with roster.db() as c:
                self.assertEqual(
                    c.execute(
                        "SELECT state FROM payment_orders WHERE order_id=?", (old,)
                    ).fetchone()[0],
                    "review",
                )
            c.close()
            self.gateway.payment = captured(new, "pay_Second")
            self.assertEqual(
                call(self.student, "payment_sync", id=self.e)["state"], "paid"
            )

    def test_withdrawn_event_during_checkout(self):
        self.begin()
        with roster.db() as c:
            c.execute("UPDATE events SET status='withdrawn' WHERE id=?", (self.e,))
        c.close()
        self.assertEqual(self.webhook().status_code, 200)
        self.assertEqual(event(self.admin, self.e)["taken"], 0)
        with roster.db() as c:
            result = c.execute(
                "SELECT state FROM payment_orders WHERE event=?", (self.e,)
            ).fetchone()
            self.assertEqual(result["state"], "review")
        c.close()
        call(self.student, "payment_order", 403, id=self.e)

    def test_inconsistent_create_response_frees_seat(self):
        original = self.gateway.request

        def incorrect_amount(*args):
            return dict(original(*args), amount=1)

        with patch.object(self.gateway, "request", side_effect=incorrect_amount):
            call(self.student, "payment_order", 502, id=self.e)
        self.assertEqual(event(self.student, self.e)["taken"], 0)
        self.assertFalse(event(self.student, self.e)["code"])

    def test_revoked_student_not_fulfilled(self):
        self.begin()
        with roster.db() as c:
            c.execute("UPDATE people SET active=0 WHERE id=1")
        c.close()
        self.assertEqual(self.webhook().status_code, 200)
        self.assertEqual(event(self.admin, self.e)["taken"], 0)
        call(self.student, "payment_order", 401, id=self.e)

    def test_gateway_failure_releases_hold_and_retry_is_safe(self):
        with patch.object(
            self.gateway,
            "request",
            side_effect=payments.PaymentError("Unavailable", 502),
        ):
            call(self.student, "payment_order", 502, id=self.e)
        self.assertEqual(event(self.student, self.e)["taken"], 0)
        oid = self.begin()
        with patch.object(
            self.gateway,
            "request",
            side_effect=payments.PaymentError("Unavailable", 502),
        ):
            call(self.student, "payment_verify", 502, id=self.e, **callback(oid))
        self.assertFalse(event(self.student, self.e)["code"])
        self.assertEqual(call(self.student, "payment_sync", id=self.e)["state"], "paid")

    def test_double_click_last_seat_and_network_lock(self):
        started, release = threading.Event(), threading.Event()
        original = self.gateway.create_order

        def wait_for_network(*args):
            started.set()
            release.wait(6)
            return original(*args)

        with roster.db() as c:
            c.execute("UPDATE events SET capacity=1 WHERE id=?", (self.e,))
        c.close()
        with patch.object(self.gateway, "create_order", side_effect=wait_for_network):
            with ThreadPoolExecutor(max_workers=2) as pool:
                first = pool.submit(self.order)
                self.assertTrue(started.wait(3))
                try:
                    call(self.student, "payment_order", 409, id=self.e)
                    call(self.admin, "payment_order", 409, id=self.e)
                    self.assertFalse(first.done())
                finally:
                    release.set()
                self.assertEqual(first.result()["state"], "open")
        self.assertEqual(len(self.gateway.orders), 1)

    def test_https_contract_and_error_redaction(self):
        gateway = payments.Razorpay(KEY, SECRET)
        with patch.object(payments, "HTTPSConnection") as transport:
            conn = transport.return_value
            response = conn.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps(
                dict(
                    id="order_X",
                    currency="INR",
                    amount=15000,
                    receipt="uc_test",
                    status="created",
                )
            ).encode()
            self.assertEqual(gateway.create_order(15000, "uc_test"), "order_X")
            transport.assert_called_once_with("api.razorpay.com", timeout=8)
            args, kw = conn.request.call_args
            self.assertEqual(args, ("POST", "/v1/orders"))
            self.assertEqual(json.loads(kw["body"])["amount"], 15000)
            self.assertEqual(
                kw["headers"]["Authorization"],
                "Basic " + base64.b64encode(f"{KEY}:{SECRET}".encode()).decode(),
            )
            response.status = 401
            with self.assertRaises(payments.PaymentError) as error:
                gateway.fetch("pay_Test")
            self.assertNotIn(SECRET, str(error.exception))
            self.assertEqual(
                conn.request.call_args.args, ("GET", "/v1/payments/pay_Test")
            )
            conn.request.side_effect = TimeoutError
            with self.assertRaises(payments.PaymentError):
                gateway.reconcile("order_X")
            self.assertEqual(
                conn.request.call_args.args, ("GET", "/v1/orders/order_X/payments")
            )
