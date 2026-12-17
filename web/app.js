"use strict";
let revision = 0,
  S,
  email = "",
  challenge = "",
  demo = false,
  page = "Community",
  tab = "All notes",
  subject = "",
  search = "",
  feed = 0,
  eventSearch = "",
  category = "All",
  eventTab = "Upcoming",
  room = "",
  lastLog = "";
function reset() {
  revision++;
  S = null;
  email = challenge = subject = search = room = lastLog = "";
  page = "Community";
  tab = "All notes";
  feed = 0;
  resetEvents();
  dlg.close();
  signIn();
}
function resetEvents(tab = "Upcoming") {
  eventSearch = "";
  category = "All";
  eventTab = tab;
}
async function api(a, data = {}) {
  const res = await fetch("/api/" + a, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-UniCircle": "1" },
    body: JSON.stringify(data),
  });
  const result = await res
    .json()
    .catch(() => ({ error: "Server unavailable. Try again." }));
  if (!res.ok) {
    if (res.status === 401 && a !== "verify") reset();
    throw Object.assign(new Error(result.error || "Please try again."), {
      field: result.field,
    });
  }
  return result;
}
function error(e) {
  if (!dlg.open) return toast(e.message);
  let el = dlg.querySelector(".error");
  if (!el) {
    el = document.createElement("p");
    el.className = "error";
    el.setAttribute("role", "alert");
    dlg.append(el);
  }
  el.textContent = e.message;
  el.scrollIntoView({ block: "nearest" });
}
async function refresh() {
  // Ignore responses for a page the student has already left.
  const id = ++revision;
  const next = await api("state", { section: page });
  if (id !== revision) return;
  S = next;
  S.received = performance.now();
  shell();
}
async function change(a, d = {}, message = "") {
  await api(a, d);
  dlg.close();
  await refresh();
  if (message) toast(message);
}
function binary(f) {
  return new Promise((resolve, reject) => {
    let r = new FileReader();
    r.onload = () => resolve(r.result.split(",")[1]);
    r.onerror = () => reject(new Error("Cannot read file."));
    r.readAsDataURL(f);
  });
}
async function loadMessages() {
  const key = room,
    log = $("#log");
  if (!log) return;
  try {
    const list = await api("messages", { room: key });
    if (log !== $("#log") || key !== room) return;
    const html =
      list
        .map(
          (m) =>
            `<div class="bubble ${m.uid === S.me.id ? "mine" : ""}"><b>${esc(m.name)}</b><div>${esc(m.body)}</div>${actions("message", m)} ${m.uid !== S.me.id ? btn("block", "Block", m.uid) : ""}</div>`,
        )
        .join("") || "<small>Start a conversation.</small>";
    if (!log.innerHTML || lastLog !== html) {
      log.innerHTML = html;
      log.scrollTop = log.scrollHeight;
      lastLog = html;
    }
  } catch (e) {
    if (key === room) {
      room = "";
      if (S) await refresh().catch(error);
      error(e);
    }
  }
}
setInterval(() => {
  if (S && page === "Messages" && room && !document.hidden) loadMessages();
}, 4000);
document.addEventListener("input", (e) => {
  if (e.target.id === "eventSearch") {
    eventSearch = e.target.value;
    $("#list").innerHTML = eventList();
  }
  if (e.target.id === "search") {
    search = e.target.value;
    $("#cards").innerHTML = cards();
  }
});
document.addEventListener("change", (e) => {
  if (e.target.id === "subject") {
    subject = e.target.value;
    $("#cards").innerHTML = cards();
  }
});
document.addEventListener("submit", async (e) => {
  e.preventDefault();
  const f = e.target,
    b = f.querySelector("button.primary");
  if (b.disabled) return;
  b.disabled = true;
  const d = Object.fromEntries(new FormData(f)),
    id = Number(f.dataset.id);
  try {
    switch (f.id) {
      case "request":
        email = d.email;
        challenge = (await api("request", d)).challenge;
        signIn(true);
        $("[name=code]").focus();
        break;
      case "verify":
        await api("verify", { ...d, challenge });
        challenge = "";
        await refresh();
        break;
      case "note":
        if (d.file.size > 5000000) throw new Error("PDF exceeds 5 MB.");
        d.pdf = d.file.size ? await binary(d.file) : "";
        delete d.file;
        tab = "All notes";
        subject = search = "";
        await change(
          "note",
          { ...d, id },
          id ? "Changes saved" : "Note shared",
        );
        break;
      case "post":
        feed = d.scope === "network" ? 1 : 0;
        await change("post", d);
        break;
      case "event": {
        const starts = f.elements.starts.valueAsNumber / 1000 - IST_SECONDS;
        if (!Number.isInteger(starts))
          return timeError("Choose a valid start date and time in IST.");
        if (starts < scheduleNow() + S.schedule.min)
          return timeError(
            "Choose a start time at least one minute from now (IST).",
          );
        await api("event", {
          ...d,
          capacity: +d.capacity,
          fee: +d.fee,
          starts,
        });
        dlg.close();
        page = "Events";
        resetEvents("My events");
        await refresh();
        window.scrollTo(0, 0);
        toast("Submitted for college approval");
        break;
      }
      case "report":
        await change(
          "report",
          { ...d, id, kind: f.dataset.kind },
          "Report sent to the author’s college",
        );
        break;
      case "send":
        await api("send", { ...d, room });
        f.reset();
        await loadMessages();
        break;
      case "checkin":
        await change("checkin", { ...d, id }, "Attendance recorded");
        manage(S.events.find((x) => x.id === id));
        break;
      default:
        if (f.id.startsWith("reply")) await change("comment", { id, ...d });
    }
  } catch (e) {
    if (e.field === "starts" && dlg.open && $("#event")) timeError(e.message);
    else error(e);
  } finally {
    b.disabled = false;
  }
});
document.addEventListener("click", async (ev) => {
  const b = ev.target.closest("[data-a]");
  if (!b || b.disabled) return;
  const a = b.dataset.a,
    k = b.dataset.id,
    id = Number(k),
    [kind, num] = k.split("-");
  const n = S?.notes.find((n) => n.id === id),
    event = S?.events.find((e) => e.id === id);
  b.disabled = true;
  try {
    switch (a) {
      case "eye": {
        const p = $("[name=prn]");
        p.type = p.type === "text" ? "password" : "text";
        b.innerHTML = icon(p.type === "text" ? "hide" : "eye");
        b.title = p.type === "text" ? "Hide PRN" : "Show PRN";
        b.setAttribute("aria-label", b.title);
        break;
      }
      case "back":
        signIn();
        $("[name=email]").value = email;
        break;
      case "logout":
        await api("logout");
        reset();
        break;
      case "close":
        dlg.close();
        break;
      case "profile":
        modal(
          S.me.name,
          `<p>${esc(S.me.college)} · ${esc(S.me.uni)}</p><p>Enrollment through ${esc(S.me.until)}</p><h3>Blocked students</h3>${S.blocks.map((x) => `<div class="person">${esc(x.name)}${btn("unblock", "Unblock", x.id)}</div>`).join("") || "<p>No blocked students.</p>"}${btn("logout", "Sign out", "", "secondary")}`,
        );
        break;
      case "nav":
      case "jump":
        page = a === "jump" ? "Events" : k;
        resetEvents();
        await refresh();
        if (a === "jump" && $("#event-" + id)) {
          const card = $("#event-" + id);
          card.focus({ preventScroll: true });
          card.scrollIntoView({ block: "center" });
        } else window.scrollTo(0, 0);
        break;
      case "category":
        category = k;
        document
          .querySelectorAll(".pills button")
          .forEach((el) => el.classList.toggle("chosen", el === b));
        $("#list").innerHTML = eventList();
        break;
      case "eventTab":
        resetEvents(k);
        view();
        break;
      case "comment":
        $("#reply" + id + " input").focus();
        break;
      case "tab":
        tab = k;
        view();
        break;
      case "feed":
        feed = id;
        view();
        break;
      case "add":
        editor();
        break;
      case "read":
        read(n);
        break;
      case "text": {
        let link = document.createElement("a");
        link.href = URL.createObjectURL(
          new Blob([n.title + "\n\n" + n.body], { type: "text/plain" }),
        );
        link.download = "Note-" + id + ".txt";
        link.click();
        setTimeout(() => URL.revokeObjectURL(link.href), 2000);
        break;
      }
      case "edit":
        editor(n);
        break;
      case "delete":
        if (confirm("Delete this " + kind + "?"))
          await change(a, { kind, id: +num });
        break;
      case "report":
        modal(
          "Report " + kind,
          `<form id="report" data-kind="${kind}" data-id="${num}">${input("reason", "What should the moderator review?", "text", "", 'maxlength="500"') + submit("Submit report")}</form>`,
        );
        break;
      case "createPost":
        modal(
          "New post",
          `<form id="post"><label>Audience<select name="scope"><option value="college">My college</option>${page === "My college" ? "" : `<option value="network" ${feed ? "selected" : ""}>Intercollege</option>`}</select></label>${area("", "Discussion", 3000) + submit("Publish post")}</form>`,
        );
        break;
      case "up":
      case "down": {
        let v = a === "up" ? 1 : -1;
        await change("vote", {
          id,
          value: S.posts.find((p) => p.id === id).vote === v ? 0 : v,
        });
        break;
      }
      case "propose":
        propose();
        break;
      case "approve":
      case "reject":
        if (
          a === "reject" ||
          confirm("Have you verified the organizer and venue approval?")
        )
          await change("review", {
            id,
            decision: a === "approve" ? "approved" : "rejected",
          });
        break;
      case "checkout":
        location.assign("/checkout/" + id);
        break;
      case "register":
        if (
          !event.fee ||
          confirm(
            "Reserve a place and pay ₹" +
              event.fee +
              " at your college? Your ticket will be issued after confirmation.",
          )
        )
          await change(a, { id }, "Place reserved");
        break;
      case "ticket": {
        modal(
          "Entry ticket",
          `<div class="ticket"><h3>${esc(event.title)}</h3><p>${eventTime(event.starts)}</p><canvas aria-label="QR ticket"></canvas><code>${event.code}</code>${event.checkout ? '<strong class="testTicket">Test payment · Demo ticket</strong>' : ""}<p>${event.checked ? "Checked in" : "Show this code at the entrance."}</p></div>`,
        );
        const q = event.qr,
          canvas = dlg.querySelector("canvas"),
          ctx = canvas.getContext("2d");
        canvas.width = canvas.height = (q.length + 8) * 8;
        ctx.fillStyle = "white";
        ctx.fillRect(0, 0, canvas.width, canvas.height);
        ctx.fillStyle = "black";
        q.forEach((line, y) =>
          [...line].forEach((v, x) => {
            if (v === "1") ctx.fillRect((x + 4) * 8, (y + 4) * 8, 8, 8);
          }),
        );
        break;
      }
      case "manage":
        manage(event);
        break;
      case "confirm":
        if (confirm("Confirm that the college received this registration fee?"))
          await change(
            "confirm",
            { id: +kind, student: +num },
            "Ticket issued",
          );
        break;
      case "room":
        room = k;
        page = "Messages";
        await refresh();
        break;
      case "accept":
      case "decline":
        if (a === "accept") room = "d" + id;
        await change("respond", {
          id,
          decision: a === "accept" ? "accepted" : "declined",
        });
        break;
      case "remove":
      case "dismiss":
        if (
          confirm(
            "Close report" +
              (a === "remove" ? " and remove this content" : "") +
              "?",
          )
        )
          await change("resolve", { id, remove: a === "remove" });
        break;
      case "block":
        if (
          confirm(
            "Block this student? Their posts and messages will be hidden.",
          )
        )
          await change(a, { id });
        break;
      case "cancel":
        if (confirm("Cancel this reservation?")) await change(a, { id });
        break;
      case "save":
      case "invite":
      case "unblock":
        await change(a, { id });
        break;
    }
  } catch (e) {
    error(e);
  } finally {
    b.disabled = false;
  }
});
(async () => {
  try {
    const config = await (await fetch("/mode")).json();
    demo = config.demo;
    if (config.session && ["#my-events", "#events"].includes(location.hash)) {
      page = "Events";
      resetEvents(location.hash === "#my-events" ? "My events" : "Upcoming");
      history.replaceState(null, "", "/app");
    }
    if (config.session) await refresh();
    else signIn();
  } catch (e) {
    if (!$(".login")) {
      signIn();
      error(e);
    }
  }
})();
