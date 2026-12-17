"use strict";
const find = (selector) => document.querySelector(selector);
const motion = matchMedia("(prefers-reduced-motion: reduce)");

// Draw the star field only on load and resize. No extra animation loop.
function stars() {
  const c = find("#stars"),
    ctx = c.getContext("2d");
  const w = c.clientWidth,
    h = c.clientHeight,
    dpr = Math.min(devicePixelRatio, 2);
  c.width = w * dpr;
  c.height = h * dpr;
  ctx.scale(dpr, dpr);
  let seed = 9877;
  const rand = () => {
    seed = (seed * 16807) % 2147483647;
    return seed / 2147483647;
  };
  for (let i = 0; i < (w * h) / 3050; i++) {
    const x = rand() * w,
      y = rand() * h;
    const t = rand(),
      size = t > 0.96 ? 1.35 : t > 0.8 ? 0.89 : 0.52;
    const opacity =
      (rand() * 0.68 + 0.16) *
      (x < w * 0.4 && y > h * 0.22 && y < h * 0.7 ? 0.25 : 1);
    ctx.fillStyle = `rgba(194,175,255,${opacity})`;
    ctx.beginPath();
    ctx.arc(x, y, size, 0, Math.PI * 2);
    ctx.fill();
    if (t > 0.96) {
      const g = ctx.createRadialGradient(x, y, 0, x, y, 9);
      g.addColorStop(0, "#a491ff44");
      g.addColorStop(1, "#9560ff00");
      ctx.fillStyle = g;
      ctx.fillRect(x - 9, y - 9, 18, 18);
    }
  }
  // A faint field of curved lines frames the lower edge.
  if (w > 800) {
    for (let i = 0; i < 32; i++) {
      const a = i / 31;
      ctx.beginPath();
      ctx.moveTo(-1, h * (0.85 + 0.12 * a));
      ctx.bezierCurveTo(
        w * 0.23,
        h * (0.68 + 0.1 * a),
        w * 0.5,
        h * (1.17 - 0.18 * a),
        w * 0.71,
        h * (0.86 + 0.04 * a),
      );
      ctx.bezierCurveTo(
        w * 0.88,
        h * (0.66 + 0.25 * a),
        w * 0.93,
        h * (0.72 + 0.15 * a),
        w * 1.02,
        h * (0.56 + 0.26 * a),
      );
      ctx.strokeStyle = `rgba(149,111,255,${0.038 + 0.075 * Math.sin(a * Math.PI)})`;
      ctx.lineWidth = 0.75;
      ctx.stroke();
    }
  }
}
new ResizeObserver(stars).observe(find(".space"));
const header = find("header"),
  menu = find(".mobile"),
  navLinks = [...document.querySelectorAll("nav a")];
function closeMenu() {
  header.classList.remove("open");
  menu.setAttribute("aria-expanded", "false");
}
menu.addEventListener("click", () =>
  menu.setAttribute("aria-expanded", header.classList.toggle("open")),
);
document.addEventListener("click", (e) => {
  if (!menu.contains(e.target)) closeMenu();
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && header.classList.contains("open")) {
    closeMenu();
    menu.focus();
  }
});
matchMedia("(max-width:800px)").addEventListener("change", closeMenu);
function highlight() {
  header.classList.toggle("solid", scrollY > 20);
  const current = navLinks
    .filter((a) => find(a.hash).getBoundingClientRect().top < innerHeight * 0.4)
    .pop();
  navLinks.forEach((a) => {
    if (a === current) a.setAttribute("aria-current", "location");
    else a.removeAttribute("aria-current");
  });
}
window.addEventListener("scroll", highlight, { passive: true });
window.addEventListener("resize", highlight);
highlight();

for (const button of document.querySelectorAll(".choice")) {
  button.addEventListener("click", () => {
    document.querySelectorAll(".choice").forEach((b) => {
      b.setAttribute("aria-pressed", b === button);
      document.getElementById(b.getAttribute("aria-controls")).hidden =
        b !== button;
    });
  });
}
for (const element of document.querySelectorAll(".exhibit, article")) {
  const preview = element.classList.contains("exhibit");
  element.addEventListener("pointermove", (e) => {
    if (motion.matches || e.pointerType !== "mouse") return;
    const r = element.getBoundingClientRect();
    const x = (e.clientX - r.left) / r.width - 0.5,
      y = (e.clientY - r.top) / r.height - 0.5;
    element.style.setProperty("--rx", (preview ? 8 : 0) - y * 10 + "deg");
    element.style.setProperty(
      "--ry",
      (preview ? -13 : 0) + x * (preview ? 22 : 10) + "deg",
    );
  });
  element.addEventListener("pointerleave", () => {
    element.style.removeProperty("--rx");
    element.style.removeProperty("--ry");
  });
}
const reveal = new IntersectionObserver(
  (entries) => {
    for (const entry of entries)
      if (entry.isIntersecting) {
        entry.target.classList.add("in");
        reveal.unobserve(entry.target);
      }
  },
  { rootMargin: "0px 0px -4% 0px" },
);
document.querySelectorAll(".reveal").forEach((el) => {
  if (!motion.matches && el.getBoundingClientRect().top > innerHeight)
    el.classList.add("ready");
  reveal.observe(el);
});

// Standalone copies link to the same local app as the Windows launcher.
if (
  location.protocol === "file:" ||
  document.documentElement.hasAttribute("data-preview")
) {
  const prompt = document.createElement("dialog");
  prompt.setAttribute("aria-label", "Open the student portal");
  prompt.innerHTML = `<h3>Open the student portal</h3>
    <p>This preview runs offline. To sign in, start the full UniCircle app with <code>Start-UniCircle.cmd</code> on Windows or <code>python demo.py</code> in your project environment.</p>
    <a class="btn main" href="http://127.0.0.1:8080/app">Open local app <svg><use href="#up"/></svg></a>
    <button class="btn quiet" type="button">Close</button>`;
  document.body.append(prompt);
  prompt
    .querySelector("button")
    .addEventListener("click", () => prompt.close());
  document.querySelectorAll('a[href="/app"]').forEach((a) => {
    a.addEventListener("click", (e) => {
      e.preventDefault();
      prompt.showModal();
    });
    a.title = "Start UniCircle on your computer to sign in";
  });
}
function boot() {
  if (motion.matches) return;
  motion.removeEventListener("change", boot);
  try {
    mountScene(find("#sculpture"));
  } catch (error) {
    console.warn("Using the still version of the UniCircle sculpture.", error);
  }
}
if (motion.matches) motion.addEventListener("change", boot);
else boot();
