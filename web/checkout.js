"use strict";
// Only this page loads the provider SDK. The server, never the success dialog,
// decides whether a seat has a confirmed ticket.
const id = Number(location.pathname.split("/").pop());
const el = (name) => document.getElementById(name);
let info,
  busy = false,
  deadline = 0,
  timer,
  finished = false;

async function request(action, data = {}) {
  const response = await fetch("/api/payment_" + action, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-UniCircle": "1" },
    body: JSON.stringify({ id, ...data }),
  });
  if (response.status === 401) {
    location.replace("/app#events");
    throw new Error("Sign in to continue.");
  }
  const body = await response.json().catch(() => null);
  if (!response.ok || !body)
    throw new Error(
      body?.error || "Unable to check your payment. Please try again.",
    );
  return body;
}
function show(message, actions = []) {
  el("status").textContent = message;
  for (const key of ["pay", "check", "result", "retry"])
    el(key).hidden = !actions.includes(key);
}
function countdown(order) {
  if (!order.expires) return;
  deadline = performance.now() + 1000 * (order.expires - order.now);
  clearInterval(timer);
  const tick = () => {
    const remaining = Math.max(
      0,
      Math.floor((deadline - performance.now()) / 1000),
    );
    el("hold").hidden = !remaining;
    el("hold").textContent =
      `Seat held for ${Math.floor(remaining / 60)}:${String(remaining % 60).padStart(2, "0")}`;
    if (!remaining) {
      clearInterval(timer);
      if (!busy && !finished) display("expired");
    }
  };
  tick();
  timer = setInterval(tick, 1000);
}
function display(state) {
  if (finished) return;
  switch (state) {
    case "paid":
      clearInterval(timer);
      finished = true;
      el("hold").hidden = true;
      el("subtitle").textContent = "Your test ticket is ready";
      show(
        "Razorpay confirmed the test payment. Your QR ticket is in My events.",
        ["result"],
      );
      break;
    case "review":
      clearInterval(timer);
      el("hold").hidden = true;
      show(
        "Payment received after the reservation became unavailable. Contact the organizer for review. Do not retry.",
        ["retry"],
      );
      break;
    case "expired":
      clearInterval(timer);
      el("hold").hidden = true;
      show(
        "This seat hold has ended. Check My events before making another reservation.",
        ["retry"],
      );
      break;
    case "pending":
    case "creating":
      show(
        "Confirmation is still pending. Check again before retrying a payment.",
        ["check"],
      );
      break;
    case "failed":
      show("The payment failed. You can retry with the same reservation.", [
        "pay",
        "check",
      ]);
      break;
    case "open":
      show(
        "Your seat is reserved temporarily. Continue checkout or check the latest status.",
        ["pay", "check"],
      );
      break;
    default:
      show(
        "We’ll hold your seat for up to 15 minutes while you complete the test payment.",
        ["pay"],
      );
  }
}
async function sync() {
  if (busy || finished) return;
  busy = true;
  show("Checking your reservation with Razorpay…");
  try {
    display((await request("sync")).state);
  } catch (error) {
    show(error.message, ["check", "retry"]);
  } finally {
    busy = false;
  }
}
function loadCheckout() {
  if (window.Razorpay) return Promise.resolve();
  return new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = "https://checkout.razorpay.com/v1/checkout.js";
    script.onload = () => (window.Razorpay ? resolve() : script.onerror());
    script.onerror = () => {
      script.remove();
      reject(
        new Error(
          "Razorpay could not load. Check your connection and try again.",
        ),
      );
    };
    document.head.append(script);
  });
}
async function pay() {
  if (busy || finished) return;
  if (deadline && performance.now() >= deadline) return display("expired");
  busy = true;
  show("Preparing secure test checkout…");
  let ordered = false;
  try {
    await loadCheckout();
    const order = await request("order");
    if (order.state !== "open") {
      busy = false;
      display(order.state);
      return;
    }
    ordered = true;
    countdown(order);
    if (
      order.amount !== info.amount ||
      order.currency !== "INR" ||
      !order.key?.startsWith("rzp_test_")
    )
      throw new Error(
        "The order has changed. Return to Events to review the details.",
      );
    let resolved = false;
    const checkout = new window.Razorpay({
      key: order.key,
      amount: order.amount,
      currency: order.currency,
      order_id: order.order_id,
      name: "UniCircle",
      description: "Campus event • Test booking",
      theme: { color: "#734bd7" },
      timeout: Math.max(1, order.expires - order.now),
      modal: {
        ondismiss: () => {
          if (resolved) return;
          resolved = true;
          busy = false;
          sync();
        },
      },
      handler: async ({
        razorpay_payment_id,
        razorpay_order_id,
        razorpay_signature,
      }) => {
        if (resolved) return;
        resolved = true;
        show("Verifying the test payment…");
        try {
          const result = await request("verify", {
            razorpay_payment_id,
            razorpay_order_id,
            razorpay_signature,
          });
          display(result.state);
        } catch (error) {
          show(error.message + " Check status before paying again.", [
            "check",
            "retry",
          ]);
        } finally {
          busy = false;
        }
      },
    });
    checkout.on("payment.failed", () => {
      if (!resolved)
        show(
          "Payment failed. Retry in Razorpay or close it to check your reservation.",
        );
    });
    checkout.open();
  } catch (error) {
    busy = false;
    show(
      error.message,
      ordered || deadline ? ["check", "retry"] : ["pay", "retry"],
    );
  }
}
async function init() {
  try {
    info = await request("info");
    el("title").textContent = info.title;
    el("where").textContent = info.venue;
    el("when").textContent =
      new Date(info.starts * 1000).toLocaleString("en-IN", {
        dateStyle: "medium",
        timeStyle: "short",
        timeZone: "Asia/Kolkata",
      }) + " IST";
    const price = new Intl.NumberFormat("en-IN", {
      style: "currency",
      currency: "INR",
      maximumFractionDigits: 0,
    }).format(info.amount / 100);
    el("fee").textContent = price;
    el("summary").hidden = false;
    el("pay").textContent = "Pay " + price + " · Test";
    if (info.state === "paid") {
      display("paid");
      return;
    }
    if (info.starts <= info.now) {
      display("expired");
      return;
    }
    if (!info.enabled) {
      el("subtitle").textContent = "Checkout preview";
      el("help").hidden = false;
      show(
        "Razorpay test keys are missing. This preview does not reserve a seat.",
        ["retry"],
      );
      return;
    }
    if (info.expires) countdown(info);
    if (info.state === "open" || info.state === "creating") await sync();
    else display(info.state);
  } catch (error) {
    show(error.message, ["retry"]);
  }
}
el("check").addEventListener("click", sync);
el("pay").addEventListener("click", pay);
// A restored history entry may contain an outdated payment button.
window.addEventListener("pageshow", (event) => {
  if (event.persisted) location.reload();
});
init();
