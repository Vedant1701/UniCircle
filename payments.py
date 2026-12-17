"""Razorpay Standard Checkout adapter for isolated UniCircle test data.

The only network destination is the provider's HTTPS API. No redirect handling,
client-supplied prices, SDK credentials in HTML or plaintext payment logs.
"""

import base64
import hashlib
import hmac
from http.client import HTTPSConnection, HTTPException
import json
import os
import re
import secrets


class PaymentError(Exception):
    def __init__(self, msg, status=409):
        super().__init__(msg)
        self.msg, self.status, self.field = msg, status, None


def check(ok, message="Payment details could not be verified.", status=409):
    if not ok:
        raise PaymentError(message, status)


def identifier(value, prefix):
    return isinstance(value, str) and re.fullmatch(
        prefix + r"_[a-zA-Z0-9]{1,64}", value
    )


def signature_ok(secret, raw, supplied):
    if (
        not secret
        or not isinstance(supplied, str)
        or not re.fullmatch("[0-9a-f]{64}", supplied)
    ):
        return False
    expected = hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, supplied)


class Razorpay:
    def __init__(self, key, secret, webhook=""):
        if not re.fullmatch(r"rzp_test_[a-zA-Z0-9]+", key) or not secret.strip():
            raise ValueError("Use a Razorpay TEST key pair. Live keys are disabled.")
        if webhook and webhook == secret:
            raise ValueError("Use a separate webhook secret.")
        self.key, self.secret, self.webhook = key, secret, webhook

    @classmethod
    def configured(cls, demo):
        key = os.getenv("UC_RAZORPAY_KEY_ID", "")
        secret = os.getenv("UC_RAZORPAY_KEY_SECRET", "")
        webhook = os.getenv("UC_RAZORPAY_WEBHOOK_SECRET", "")
        if not (key or secret or webhook):
            return None
        if not demo:
            raise ValueError(
                "Test payments are restricted to the isolated demo database."
            )
        return cls(key, secret, webhook)

    def request(self, path, payload=None):
        auth = base64.b64encode(f"{self.key}:{self.secret}".encode()).decode("ascii")
        conn = HTTPSConnection("api.razorpay.com", timeout=8)
        try:
            conn.request(
                "POST" if payload is not None else "GET",
                "/v1/" + path,
                body=json.dumps(payload).encode() if payload is not None else None,
                headers={
                    "Authorization": "Basic " + auth,
                    "Content-Type": "application/json",
                },
            )
            response = conn.getresponse()
            if not 200 <= response.status < 300:
                raise PaymentError(
                    "Razorpay could not complete this request. Check the test configuration or try again.",
                    502,
                )
            data = json.loads(response.read(262144))
            check(isinstance(data, dict), "Unexpected Razorpay response.", 502)
            return data
        except (OSError, HTTPException, ValueError, RecursionError):
            raise PaymentError(
                "Razorpay is unavailable. Check payment status before trying again.",
                502,
            ) from None
        finally:
            conn.close()

    def create_order(self, amount, receipt):
        order = self.request(
            "orders",
            {
                "amount": amount,
                "currency": "INR",
                "receipt": receipt,
                "partial_payment": False,
            },
        )
        check(
            identifier(order.get("id"), "order")
            and order.get("currency") == "INR"
            and order.get("receipt") == receipt
            and order.get("amount") == amount
            and order.get("status") == "created",
            "Unexpected Razorpay order.",
            502,
        )
        return order["id"]

    def verify_checkout(self, order_id, data):
        payment_id = data.get("razorpay_payment_id")
        # The order ID in the signed message always comes from our own DB.
        check(
            data.get("razorpay_order_id") == order_id
            and identifier(payment_id, "pay")
            and signature_ok(
                self.secret,
                f"{order_id}|{payment_id}".encode(),
                data.get("razorpay_signature"),
            ),
            "Invalid checkout signature.",
            403,
        )
        return payment_id

    def fetch(self, payment_id):
        check(identifier(payment_id, "pay"))
        data = self.request("payments/" + payment_id)
        check(data.get("id") == payment_id)
        return data

    def reconcile(self, order_id):
        """Recover when a browser closed before returning the checkout result."""
        check(identifier(order_id, "order"))
        result = self.request(f"orders/{order_id}/payments")
        rows = result.get("items")
        check(
            isinstance(rows, list)
            and all(
                isinstance(p, dict) and p.get("order_id") == order_id for p in rows
            ),
            "Unexpected Razorpay response.",
            502,
        )
        for status in ("captured", "authorized", "refunded", "failed"):
            for payment in rows:
                if payment.get("status") == status:
                    return payment
        return None


def current(c, event, uid):
    return c.execute(
        """SELECT * FROM payment_orders WHERE event=? AND uid=?
                       AND state IN ('creating','open','paid')""",
        (event, uid),
    ).fetchone()


def expire(c, now):
    """Run under the same write lock as reservation and capacity checks."""
    c.execute(
        """DELETE FROM tickets WHERE code IS NULL AND (event,uid) IN
               (SELECT event,uid FROM payment_orders
                WHERE state IN ('creating','open') AND expires<=?)""",
        (now,),
    )
    c.execute(
        """UPDATE payment_orders SET state='expired'
                 WHERE state IN ('creating','open') AND expires<=?""",
        (now,),
    )


def reserve(c, event, uid, now):
    receipt = "uc_" + secrets.token_hex(16)
    c.execute(
        """INSERT INTO payment_orders(receipt,event,uid,amount,state,created,expires)
              VALUES(?,?,?,?,'creating',?,?)""",
        (
            receipt,
            event["id"],
            uid,
            event["fee"] * 100,
            now,
            min(now + 900, event["starts"]),
        ),
    )
    return current(c, event["id"], uid)


def create(c, gateway, attempt, clock):
    # The short-lived creating record serializes double clicks. Do not hold
    # SQLite's write lock while waiting for a network round trip.
    try:
        order_id = gateway.create_order(attempt["amount"], attempt["receipt"])
    except PaymentError:
        with c:
            c.execute("BEGIN IMMEDIATE")
            c.execute(
                "UPDATE payment_orders SET expires=? WHERE receipt=? AND state='creating'",
                (clock(), attempt["receipt"]),
            )
            expire(c, clock())
        raise
    with c:
        c.execute("BEGIN IMMEDIATE")
        expire(c, clock())
        changed = c.execute(
            """UPDATE payment_orders SET order_id=?,state='open'
            WHERE receipt=? AND state='creating'""",
            (order_id, attempt["receipt"]),
        ).rowcount
    check(changed, "The seat hold expired. Return to Events.")
    return order_id


def settle(c, order_id, payment, now):
    """One transaction for callback, authenticated status check and webhook.

    Capture is necessary but not sufficient. A late capture or revoked
    enrollment must never take a new student's seat.
    """
    with c:
        c.execute("BEGIN IMMEDIATE")
        expire(c, now)
        order = c.execute(
            "SELECT * FROM payment_orders WHERE order_id=?", (order_id,)
        ).fetchone()
        check(order)
        if order["state"] in ("paid", "review"):
            if payment:
                check(payment.get("id") == order["payment_id"])
            return order["state"]
        if not payment:
            return order["state"]
        pid = payment.get("id")
        check(
            identifier(pid, "pay")
            and payment.get("order_id") == order_id
            and type(payment.get("amount")) is int
            and payment["amount"] == order["amount"]
            and payment.get("currency") == "INR"
        )
        status = payment.get("status")
        if status in ("failed", "authorized", "created"):
            return "pending" if status != "failed" else "failed"
        check(
            status == "captured"
            and payment.get("captured") is True
            and payment.get("amount_refunded") == 0
            and payment.get("refund_status") is None,
            "This payment is not eligible for a ticket. Contact the event organizer.",
        )
        check(
            not c.execute(
                "SELECT 1 FROM payment_orders WHERE payment_id=?", (pid,)
            ).fetchone()
        )
        eligible = c.execute(
            """SELECT 1 FROM events e JOIN people host ON host.id=e.uid
            JOIN people student ON student.id=?
            WHERE e.id=? AND e.status='approved' AND e.starts>? AND e.fee*100=?
              AND student.active=1 AND student.until>=date(?,'unixepoch','+330 minutes')
              AND student.college=host.college AND student.uni=host.uni AND student.cohort=host.cohort
              AND student.id<>host.id AND NOT EXISTS
              (SELECT 1 FROM blocks WHERE (uid=student.id AND target=host.id)
              OR (uid=host.id AND target=student.id))""",
            (order["uid"], order["event"], now, order["amount"], now),
        ).fetchone()
        state = "review"
        if order["state"] == "open" and eligible:
            issued = c.execute(
                """UPDATE tickets SET code=? WHERE event=? AND uid=?
                   AND code IS NULL AND checked=0""",
                (secrets.token_hex(12).upper(), order["event"], order["uid"]),
            ).rowcount
            if issued:
                state = "paid"
        if state == "review" and order["state"] == "open":
            c.execute(
                "DELETE FROM tickets WHERE event=? AND uid=? AND code IS NULL",
                (order["event"], order["uid"]),
            )
        c.execute(
            "UPDATE payment_orders SET state=?,payment_id=?,settled=? WHERE receipt=?",
            (state, pid, now, order["receipt"]),
        )
        return state
