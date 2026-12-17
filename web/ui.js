"use strict";
const paths = {
  mail: "M3 5h18v14H3zM3 6l9 7 9-7",
  key: "M4 8h16M4 16h16M10 3L7 21M17 3l-3 18",
  arrow: "M4 12h16m-6-6 6 6-6 6",
  back: "M20 12H4m6-6-6 6 6 6",
  shield: "M12 22C5 19 4 15 4 5l8-3 8 3c0 10-1 14-8 17zM9 12l2 2 4-4",
  notes: "M12 6Q6 3 2 5v14q4-2 10 1 6-3 10-1V5q-4-2-10 1v14",
  community:
    "M14 21v-2a5 5 0 00-5-5H7a5 5 0 00-5 5v2M12 7a4 4 0 11-8 0 4 4 0 018 0M16 4q6 3 0 7M17 14q5 1 5 7",
  events: "M3 5h18v16H3zM7 3v4m10-4v4M3 10h18M7 14h2m4 0h2m-8 3h2",
  messages: "M21 11a9 9 0 01-12 9l-6 1 1-6a9 9 0 1117-4M8 10h8m-8 4h5",
  admin: "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
  logout: "M10 4H4v16h6m-1-8h12m-5-5 5 5-5 5",
  plus: "M12 4v16M4 12h16",
  search: "M17 10a7 7 0 11-14 0 7 7 0 0114 0m-2 5 6 6",
  save: "M6 3h12v18l-6-4-6 4z",
  close: "M6 6l12 12M18 6 6 18",
  file: "M5 3h9l5 5v13H5zM14 3v6h5M9 13h6M9 17h4",
  cap: "M2 9l10-5 10 5-10 5zM6 12v5q6 4 12 0v-5M22 9v7",
  building: "M2 8l10-6 10 6zM3 21h18M5 11v7m5-7v7m4-7v7m5-7v7",
  flag: "M5 22V4q4-2 8 0t7 0v10q-3 2-7 0t-8 0",
  up: "M5 15l7-7 7 7",
  down: "M5 9l7 7 7-7",
  eye: "M2 12Q12-3 22 12 12 27 2 12M15 12a3 3 0 11-6 0 3 3 0 016 0",
  hide: "M3 3l18 18M3 12q1-3 5-5m4-2q6 0 10 7l-3 4M3 12q6 9 13 6",
  code: "M7 6l-6 6 6 6M17 6l6 6-6 6M14 4l-4 16",
  database:
    "M4 6a8 3 0 1016 0 8 3 0 10-16 0v12a8 3 0 0016 0V6M4 12a8 3 0 0016 0",
  network: "M9 3h6v5H9zM3 16h6v5H3zM15 16h6v5h-6zM12 8v4M6 16v-4h12v4",
  chip: "M5 5h14v14H5zM9 9h6v6H9zM9 2v3m6-3v3m-6 14v3m6-3v3M2 9h3m-3 6h3m14-6h3m-3 6h3",
  lock: "M5 10h14v11H5zM8 10V7a4 4 0 018 0v3M12 14v3",
  check: "M4 12l5 5L20 6",
};
const $ = (s) => document.querySelector(s),
  root = $("#app"),
  dlg = $("#dialog");
const esc = (s) =>
  String(s ?? "").replace(
    /[&<>"']/g,
    (k) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        k
      ],
  );
const icon = (k) =>
  `<svg class="ico" aria-hidden="true" viewBox="0 0 24 24"><path d="${paths[k]}"/></svg>`;
const brand = `<div class="brand"><img src="/static/logo.svg" alt="">UniCircle</div>`;
const btn = (a, label, id = "", cls = "plain", title = "") =>
  `<button type="button" class="${cls}" data-a="${a}" data-id="${id}" ${title ? `title="${esc(title)}" aria-label="${esc(title)}"` : ""}>${label}</button>`;
const input = (name, label, type = "text", value = "", attrs = "") =>
  `<label>${label}<input type="${type}" name="${name}" value="${esc(value)}" required ${attrs}></label>`;
const area = (v = "", label = "Message", size = 2000, optional = false) =>
  `<label>${label}<textarea name="body" maxlength="${size}" ${optional ? "" : "required"}>${esc(v)}</textarea></label>`;
const submit = (t) => `<button class="primary">${t}</button>`;
const date = (n) =>
  new Date(n * 1000).toLocaleDateString("en-IN", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
const eventTime = (n) =>
  new Date(n * 1000).toLocaleString("en-IN", {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: "Asia/Kolkata",
  }) + " IST";
const initials = (n) =>
  esc(
    n
      .split(" ")
      .map((a) => a[0])
      .join("")
      .slice(0, 2),
  );
const avatar = (n) => `<span class="avatar">${initials(n)}</span>`;
const empty = (s) =>
  `<div class="empty">${icon(page === "Notes" ? "notes" : page === "Community" ? "community" : page === "Messages" ? "messages" : "events")}${s}</div>`;
let timer;
function toast(s) {
  const t = $("#toast");
  t.textContent = s;
  t.hidden = false;
  clearTimeout(timer);
  timer = setTimeout(() => (t.hidden = true), 4000);
}
function modal(title, body) {
  dlg.innerHTML = `<div class="row"><h2>${esc(title)}</h2>${btn("close", icon("close"), "", "square", "Close")}</div>${body}`;
  if (!dlg.open) dlg.showModal();
}
function signIn(verify = false) {
  document.title = "UniCircle • Student sign in";
  root.innerHTML = `<div class="login">
 <a href="/" aria-label="UniCircle home">${brand}</a>
 <div class="scene" aria-hidden="true"><img src="/static/knot.webp" alt=""></div>
 <section class="signin"><div class="entry">
 <div class="badge">${icon(verify ? "mail" : "cap")}</div>
 <h2>${verify ? (demo ? "Check your terminal" : "Check your inbox") : "Student sign in"}</h2>
 <p>${verify ? (demo ? "If your details match, enter the six-digit code from your local server terminal within five minutes." : "If your details match the enrollment roster, a six-digit code will arrive at " + esc(email) + ". It expires in 5 minutes.") : "Use your university credentials to continue."}</p>
 ${
   verify
     ? `<form id="verify">${input("code", "Verification code", "text", "", 'pattern="[0-9]{6}" inputmode="numeric" autocomplete="one-time-code" maxlength="6" placeholder="000000"')}
 ${submit("Verify and sign in " + icon("arrow"))}${btn("back", icon("back") + " Back to sign in")}</form>`
     : `<form id="request"><label>University email<div class="field">${icon("mail")}<input required type="email" name="email" autocomplete="username" placeholder="you@university.edu" maxlength="254"></div></label>
 <label>PRN number<div class="field">${icon("key")}<input required type="password" autocomplete="off" name="prn" minlength="4" maxlength="40" placeholder="Enter your PRN">${btn("eye", icon("eye"), "", "square", "Show PRN")}</div></label>
 ${submit("Send verification code " + icon("arrow"))}</form>`
 }
 <p class="security">${icon("shield")}Only verified students can access UniCircle.</p>
 <details><summary>${demo ? "Local demo access" : "Need help signing in?"}</summary><p>${demo ? "Use <b>vedant@sppu.example</b> and PRN <b>20260001</b>. The one-time code appears in the server terminal." : "Your Permanent Registration Number (PRN) and email must match the records supplied by your college. Contact the enrollment office if your details have changed."}</p></details>
 </div></section></div>`;
}
function shell() {
  const me = S.me;
  const nav = [
    "Community",
    "Events",
    "My college",
    "Messages",
    "Notes",
    ...(me.role === "admin" ? ["Admin"] : []),
  ];
  document.title = "UniCircle • " + page;
  root.innerHTML = `<div class="shell"><aside><a href="/" aria-label="UniCircle home">${brand}</a><nav>${nav.map((n) => btn("nav", icon(n === "My college" ? "building" : n.toLowerCase()) + "<span>" + n + "</span>", n, n === page ? "active" : "")).join("")}</nav>
 <div class="bottom">${btn("profile", avatar(me.name) + `<span>${esc(me.name)}<small>${me.role === "admin" ? "College admin" : "Verified student"}</small></span>`, "", "profile", "My profile")}
 ${btn("logout", icon("logout"), "", "square", "Sign out")}</div></aside>
 <section class="work"><header><div class="row">${icon("building")}<b>${esc(me.uni)}</b><span class="college">/　${esc(me.college)}</span></div>
 <div class="verified">${icon("shield")} Verified</div></header><div id="view"></div></section></div>`;
  view();
}
function view() {
  $("#view").innerHTML = {
    Notes: notes,
    Community: community,
    Events: events,
    "My college": college,
    Messages: messages,
    Admin: admin,
  }[page]();
  if (page === "My college") campusModel();
  if (page === "Messages" && room) loadMessages();
}
const heading = (name, sub, action = "") =>
  `<div class="row heading"><div><h1>${name}</h1><p>${esc(sub)}</p></div>${action}</div>`;
function notes() {
  return (
    heading(
      "Notes library",
      `Study materials shared by students at ${S.me.uni}.`,
      btn("add", icon("plus") + " Add note", "", "primary"),
    ) +
    `<div class="filters"><div class="field">${icon("search")}<input type="search" id="search" aria-label="Search notes" placeholder="Search by title, subject or author" value="${esc(search)}"></div>
 <select id="subject" aria-label="Filter by subject"><option value="">All subjects</option>${S.subjects.map((s) => `<option value="${s.id}" ${subject == s.id ? "selected" : ""}>${esc(s.name)}</option>`).join("")}</select></div>
 <div class="tabs">${["All notes", "My notes", "Saved"].map((n) => btn("tab", n, n, n === tab ? "chosen" : "")).join("")}</div>
 <div id="cards">${cards()}</div>`
  );
}
function cards() {
  const rows = S.notes.filter(
    (n) =>
      (tab === "All notes" ||
        (tab === "Saved" ? n.saved : n.uid === S.me.id)) &&
      (!subject || subject == n.subject) &&
      [n.title, n.course, n.name, n.body]
        .join(" ")
        .toLowerCase()
        .includes(search.trim().toLowerCase()),
  );
  return (
    rows
      .map(
        (
          n,
        ) => `<article class="note"><div class="tile t${n.subject % 6}">${icon(n.file ? "file" : "notes")}</div>
 <div><button class="title" data-a="read" data-id="${n.id}">${esc(n.title)}</button><small>${esc(n.course)} · ${esc(n.name)} · ${date(n.created)}</small></div>
 <span class="tag">${n.file ? "PDF" : "Text"}</span>
 ${btn("save", icon("save"), n.id, n.saved ? "saved square" : "square", n.saved ? "Unsave note" : "Save note")}</article>`,
      )
      .join("") ||
    empty("No notes here yet. Try another filter or add the first note.")
  );
}
function editor(n = {}) {
  modal(
    n.id ? "Edit note" : "Add note",
    `<form id="note" data-id="${n.id || 0}">
 ${input("subject", "Subject", "text", n.course || "", 'list="courses" maxlength="85" placeholder="Choose or type a subject"')}
 <datalist id="courses">${S.subjects.map((s) => `<option value="${esc(s.name)}"></option>`).join("")}</datalist>
 ${input("title", "Title", "text", n.title, 'maxlength="110"') + area(n.body, "Notes", 30000, true)}
 <label>${n.file ? "Replace" : "Attach"} PDF (optional)<input type="file" name="file" accept="application/pdf"></label>
 ${n.file ? '<label><input type="checkbox" name="remove"> Remove existing PDF</label>' : ""}
 <small>Up to 5 MB and 30 pages. PDFs are shared as image-only copies. Share only materials you have permission to distribute.</small>
 ${submit(n.id ? "Save changes" : "Share with " + esc(S.me.uni))}</form>`,
  );
}
function actions(kind, n) {
  return n.uid === S.me.id
    ? btn("delete", "Delete", kind + "-" + n.id, "danger")
    : btn("report", "Report", kind + "-" + n.id);
}
function read(n) {
  modal(
    n.title,
    `<p>${esc(n.course)} · ${esc(n.name)}</p><div class="body">${esc(n.body)}</div><div class="tools">
 ${n.file ? `<a class="primary" href="/pdf/${n.id}" download>Download PDF</a>` : ""}
 ${n.body ? btn("text", "Download text", n.id, "secondary") : ""}${n.uid === S.me.id ? btn("edit", "Edit", n.id) : ""}${actions("note", n)}</div>`,
  );
}
const author = (n) =>
  `<div class="author">${avatar(n.name)}<div>${esc(n.name)}<small>${date(n.created)}</small></div></div>`;
const scheduleNow = () =>
  S.schedule.now + (performance.now() - S.received) / 1000;
const upcoming = () =>
  S.events.filter((e) => e.status === "approved" && e.starts > scheduleNow());
const happening = () => S.posts.filter((p) => p.scope === "college");
const postButton = () =>
  btn("createPost", icon("plus") + " New post", "", "primary");
const proposeButton = () =>
  btn("propose", icon("plus") + " Propose event", "", "primary");
function dayBadge(e) {
  const dt = new Date(e.starts * 1000);
  const part = (format) =>
    dt.toLocaleString("en-IN", { ...format, timeZone: "Asia/Kolkata" });
  return `<span class="calendar">${part({ month: "short" })}<b>${part({ day: "numeric" })}</b></span>`;
}
function agenda() {
  return `<section class="agenda"><div class="row"><h2>Up next</h2>${btn("nav", "All events " + icon("arrow"), "Events")}</div>
 ${
   upcoming()
     .slice(0, 3)
     .map((e) =>
       btn(
         "jump",
         dayBadge(e) +
           `<span><small>${esc(e.category)}</small>${esc(e.title)}<small>${esc(e.venue)}</small></span>`,
         e.id,
         "nextEvent",
       ),
     )
     .join("") || "<p>No upcoming events yet.</p>"
 }
 ${btn("propose", icon("plus") + " Propose event", "", "secondary")}</section>`;
}
function community() {
  return `<section class="cover" id="community">
 <div class="overline">${icon("community")} Community</div>
 <h1>What’s on<br>campus<span>?</span></h1>
 <div class="tools">${postButton()}${btn("nav", "Explore events " + icon("arrow"), "Events", "glass")}</div>
 </section>
 <div class="stream"><section><div class="tabs">${["Campus feed", "Intercollege"].map((v, i) => btn("feed", v, i, i === feed ? "chosen" : "")).join("")}</div>
 ${posts(feed ? S.posts.filter((p) => p.scope === "network") : happening())}</section>
 <div class="side">${agenda()}${btn("nav", `${icon("building")}<span><small>My college</small>${esc(S.me.college)}</span>${icon("arrow")}`, "My college", "collegeLink")}</div></div>`;
}
function posts(rows) {
  return `<div class="stack posts">${
    rows
      .map(
        (
          n,
        ) => `<article><div class="row">${author(n)}<small class="scope">${n.scope === "college" ? icon("lock") : ""}${esc(n.college)}</small></div>
 <div class="body">${esc(n.body)}</div><div class="tools social"><div class="votes">${btn("up", icon("up"), n.id, n.vote === 1 ? "saved" : "", "Upvote")}${n.score}${btn("down", icon("down"), n.id, n.vote === -1 ? "saved" : "", "Downvote")}</div>
 ${btn("comment", icon("messages") + " " + n.replies.length, n.id, "plain", "Write a comment")}<span class="spacer"></span>${actions("post", n)} ${n.uid === S.me.id ? "" : btn("block", "Block", n.uid)}</div>
 ${n.replies.map((r) => `<div class="reply"><b>${esc(r.name)}</b> ${esc(r.body)} ${actions("comment", r)}</div>`).join("")}
 <form class="inline" id="reply${n.id}" data-id="${n.id}"><input name="body" aria-label="Comment" maxlength="1000" placeholder="Write a comment" required>${submit("Reply")}</form>
 </article>`,
      )
      .join("") || empty("Start the first discussion.")
  }</div>`;
}
// Load Three.js only on the calendar. Retain one canvas across navigation
// so applying filters and registering never allocate duplicate render loops.
let model, modelReady;
function loadAsset(src) {
  return new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = src;
    script.onload = resolve;
    script.onerror = reject;
    document.head.append(script);
  });
}
async function campusModel() {
  if (!model) {
    model = document.createElement("div");
    model.className = "art";
    model.innerHTML = `<img src="/static/knot.webp" alt=""><canvas aria-hidden="true"></canvas><div class="scene-tools" hidden><button id="toggle" type="button" aria-label="Pause animation"><svg class="ico" aria-hidden="true" viewBox="0 0 24 24"><path d="M8 5v14M16 5v14"/><path d="M6 4v16l14-8z"/></svg></button></div>`;
  }
  $(".campus").append(model);
  if (modelReady || matchMedia("(prefers-reduced-motion: reduce)").matches)
    return;
  modelReady = true;
  try {
    await Promise.all([
      loadAsset("/static/three.min.js"),
      loadAsset("/static/sculpture.js"),
    ]);
    if (!model.isConnected) {
      modelReady = false;
      return;
    }
    mountScene(model.querySelector("canvas"));
  } catch {
    /* The local still stays visible if WebGL or a script is unavailable. */
  }
}
function college() {
  return `<section class="cover campus"><div class="overline">${icon("lock")} My college · ${esc(S.me.uni)}</div>
 <h1>${esc(S.me.college)}</h1>
 <p>Only verified students from your college can see this space.</p>
 <div class="tools">${proposeButton()}${btn("createPost", "New post", "", "glass")}</div></section>
 <div class="row sectionTitle"><h2>Campus calendar</h2><small>${upcoming().length} upcoming · IST</small></div>
 ${eventFilters()}<div id="list">${eventList()}</div>
 <div class="row sectionTitle"><h2>College posts</h2>${postButton()}</div>${posts(happening())}`;
}
function eventFilters() {
  return `<div class="eventFilters"><div class="pills">${["All", ...S.schedule.categories].map((k) => btn("category", k === "All" ? "All types" : k === "Event" ? "General" : k + "s", k, k === category ? "chosen" : "")).join("")}</div>
 <div class="field">${icon("search")}<input id="eventSearch" type="search" aria-label="Search events" placeholder="Search events" value="${esc(eventSearch)}"></div></div>`;
}
function events() {
  return (
    heading("Events", S.me.college + " · All times in IST", proposeButton()) +
    `<div class="tabs">${["Upcoming", "My events", "Past"].map((k) => btn("eventTab", k, k, k === eventTab ? "chosen" : "")).join("")}</div>
 ${eventFilters()}<div id="list">${eventList()}</div>`
  );
}
function eventList() {
  const mine = page === "Events" && eventTab === "My events";
  const past = page === "Events" && eventTab === "Past";
  const rows = mine
    ? S.events
        .filter((e) => e.uid === S.me.id || e.registered)
        .sort(
          (a, b) =>
            Number(b.status === "pending") - Number(a.status === "pending") ||
            b.id - a.id,
        )
    : past
      ? S.events
          .filter((e) => e.status === "approved" && e.starts <= scheduleNow())
          .reverse()
      : upcoming();
  const matches = rows.filter(
    (e) =>
      (category === "All" || e.category === category) &&
      [e.title, e.venue, e.name, e.category, e.description]
        .join(" ")
        .toLowerCase()
        .includes(eventSearch.trim().toLowerCase()),
  );
  return `<div class="eventList">${matches.map(eventCard).join("") || empty(eventSearch || category !== "All" ? "No matching events. Try another title or type." : mine ? "Events you propose or join will appear here." : past ? "No past events." : "No upcoming events yet.")}</div>`;
}
function bookingActions(e, open, host, full) {
  if (e.code) return btn("ticket", "My ticket", e.id, "primary");
  if (e.checkout) {
    return open ? btn("checkout", "Resume test checkout", e.id, "primary") : "";
  }
  if (e.registered) return "<strong>Awaiting fee confirmation</strong>";
  if (!open || host || full) return "";
  if (!e.fee) return btn("register", "Register", e.id, "primary");
  const online = demo
    ? btn(
        "checkout",
        S.testCheckout ? "Pay online · Test" : "Preview checkout",
        e.id,
        S.testCheckout ? "primary" : "secondary",
      )
    : "";
  return (
    online +
    btn(
      "register",
      "Reserve · pay at college",
      e.id,
      S.testCheckout ? "secondary" : "primary",
    )
  );
}
function eventCard(e) {
  const open = e.starts > scheduleNow(),
    host = e.uid === S.me.id,
    approved = e.status === "approved",
    full = e.taken >= e.capacity;
  const status = approved
    ? e.checked
      ? "Checked in"
      : e.code
        ? "Registered"
        : host
          ? "Hosting"
          : !open
            ? "Closed"
            : full
              ? "Full"
              : ""
    : e.status === "pending"
      ? "Pending approval"
      : e.status;
  return `<article id="event-${e.id}" tabindex="-1" class="eventCard type${S.schedule.categories.indexOf(e.category)}">
 <div class="eventInfo">${dayBadge(e)}<div><span class="eventType">${esc(e.category)}</span><h2>${esc(e.title)}</h2></div><b class="price">${e.fee ? "₹" + e.fee : "Free"}</b></div>
 <div class="where">${icon("events")} ${eventTime(e.starts)}</div><div class="where">${icon("building")} ${esc(e.venue)} · ${esc(e.name)}</div>
 <div class="body">${esc(e.description)}</div>
 <div class="row places"><small>${e.taken} / ${e.capacity} places reserved</small>${status ? `<span class="tag">${esc(status)}</span>` : ""}</div>
 <progress value="${e.taken}" max="${e.capacity}" aria-label="Places reserved"></progress>
 ${
   approved
     ? `<div class="tools">
 ${bookingActions(e, open, host, full)}
 ${e.code || host ? btn("room", "Event room", "e" + e.id, "secondary") : ""}
 ${e.registered && !e.checkout && !e.checked && (!e.code || !e.fee) && open ? btn("cancel", "Cancel reservation", e.id) : ""}
 ${e.roster ? btn("manage", "Attendance", e.id) : ""}
 ${!host ? actions("event", e) : ""}</div>`
     : ""
 }</article>`;
}
// datetime-local exposes a wall clock without an offset. Apply IST once,
// independent of the laptop's timezone and daylight saving settings.
const IST_SECONDS = 330 * 60;
const istInput = (epoch) =>
  new Date((epoch + IST_SECONDS) * 1000).toISOString().slice(0, 16);
function propose() {
  const now = scheduleNow(),
    tomorrow = istInput(now + 86400).slice(0, 10) + "T16:00";
  const min = istInput(Math.ceil((now + S.schedule.min) / 60) * 60),
    max = istInput(now + S.schedule.max);
  modal(
    "Propose an event",
    `<form id="event">
 ${input("title", "Event title", "text", "", "maxlength=100")}
 <div class="pair">${input("venue", "Campus venue", "text", "", "maxlength=100")}
 <label>Event type<select name="category">${S.schedule.categories.map((c) => `<option>${esc(c)}</option>`).join("")}</select></label></div>
 <div>${input("starts", "Start date and time (IST)", "datetime-local", tomorrow, `min="${min}" max="${max}" aria-describedby="timeHelp timeError"`)}
 <small id="timeHelp">India time · At least one minute ahead, within 366 days.</small>
 <small id="timeError" class="error" role="alert"></small></div>
 <div class="pair">${input("capacity", "Capacity", "number", 50, 'min="1" max="10000"')}${input("fee", "Fee in ₹ (0 for free)", "number", 0, 'min="0" max="100000"')}</div>
 <small>${S.testCheckout ? "Test payments use Razorpay. College staff confirm offline fees." : "Fees are collected and confirmed by your college offline."}</small>
 <label>Description<textarea name="description" maxlength="2000" required></textarea></label>${submit("Submit for approval")}</form>`,
  );
  const field = $("#event [name=starts]");
  field.addEventListener("invalid", () =>
    timeError(
      field.validity.rangeUnderflow
        ? "Choose a start time at least one minute from now (IST)."
        : field.validity.rangeOverflow
          ? "Choose a date within the next 366 days (IST)."
          : "Choose a valid start date and time in IST.",
    ),
  );
  field.addEventListener("input", () => {
    field.removeAttribute("aria-invalid");
    $("#timeError").textContent = "";
  });
}
function timeError(message) {
  const field = $("#event [name=starts]");
  field.setAttribute("aria-invalid", "true");
  $("#timeError").textContent = message;
  field.focus();
}

function manage(e) {
  modal(
    "Attendance",
    `<h3>${esc(e.title)}</h3><form id="checkin" data-id="${e.id}">${input("code", "Ticket code from QR scanner or ticket") + submit("Check in")}</form>
 ${e.roster.map((t) => `<div class="person">${esc(t.name)}${t.checked ? "Checked in" : t.confirmed ? (t.checkout ? "Test payment confirmed" : "Confirmed") : t.checkout ? "Online checkout pending" : S.me.role === "admin" && e.uid !== S.me.id && t.uid !== S.me.id ? btn("confirm", "Confirm fee", e.id + "-" + t.uid) : "Awaiting payment"}</div>`).join("")}`,
  );
}
function admin() {
  return (
    heading("Administration", "Review submissions for your college.") +
    `<div class="stack"><h2>Event proposals</h2>${
      S.events
        .filter((e) => e.status === "pending" && e.uid !== S.me.id)
        .map(
          (
            e,
          ) => `<article><h3>${esc(e.title)}</h3><p>${esc(e.name)} · ${esc(e.venue)} · ${eventTime(e.starts)}</p>
 <p>${esc(e.category)} · Capacity ${e.capacity} · ₹${e.fee}</p><div class="body">${esc(e.description)}</div><div class="tools">${btn("approve", "Approve", e.id, "primary") + btn("reject", "Reject", e.id)}</div></article>`,
        )
        .join("") || empty("No proposals awaiting your review.")
    }
 <h2>Reports</h2>${
   S.reports
     .map(
       (
         r,
       ) => `<article><b>${esc(r.name)} · ${r.kind}</b><div class="body">${esc(r.summary)}</div><p>Reason — ${esc(r.reason)}</p>
 <div class="tools">${btn("remove", "Remove content", r.id, "danger") + btn("dismiss", "Dismiss", r.id)}</div></article>`,
     )
     .join("") || empty("No open reports.")
 }</div>`
  );
}
function messages() {
  const rooms = S.events
    .filter((e) => e.status === "approved" && (e.uid === S.me.id || e.code))
    .map((e) => ["e" + e.id, e.title]);
  const peers = S.peers
    .map((p) => {
      const r = S.connections.find(
        (c) => c.uid === p.id || c.recipient === p.id,
      );
      if (r?.state === "accepted") {
        rooms.push(["d" + r.id, p.name]);
        return "";
      }
      return `<div class="person">${esc(p.name)}<div>${!r ? btn("invite", "Request chat", p.id) : r.state === "declined" ? "Closed" : r.uid === S.me.id ? "Sent" : btn("accept", "Accept", r.id) + btn("decline", "Decline", r.id)}</div></div>`;
    })
    .join("");
  if (!rooms.some((r) => r[0] === room)) room = rooms[0]?.[0] || "";
  return (
    heading(
      "Messages",
      "Private chats require consent. Event rooms are for registered participants.",
    ) +
    `<div class="chat"><article><h3>Conversations</h3>${rooms.map(([i, n]) => btn("room", esc(n), i, i === room ? "active" : "")).join("") || "<small>No conversations yet.</small>"}<h3>Classmates</h3>${peers}</article>
 <article>${room ? `<h3>${esc(rooms.find((r) => r[0] === room)[1])}</h3><div id="log"></div><form id="send" class="inline"><input name="body" required aria-label="Message" placeholder="Write a message" maxlength="2000">${submit("Send")}</form>` : empty("Request a chat or join an event to get started.")}</article></div>`
  );
}
