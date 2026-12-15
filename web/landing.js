"use strict";
const find = (selector) => document.querySelector(selector);
const motion = matchMedia("(prefers-reduced-motion: reduce)");

// A closed three-lobed strand. Each cross-section follows the curve's local
// frame, so its bevels and fine grooves stay attached while the mesh turns.
function makeLoop(T, modest) {
  const TAU = Math.PI * 2;
  const rows = modest ? 200 : 360,
    cols = modest ? 56 : 100;
  const vertices = [],
    indices = [],
    uv = [];
  const curve = (t) =>
    new T.Vector3(
      Math.sin(t) + 2 * Math.sin(2 * t),
      Math.cos(t) - 2 * Math.cos(2 * t),
      -1.05 * Math.sin(3 * t),
    );
  for (let i = 0; i <= rows; i++) {
    const t = (TAU * i) / rows;
    const p = curve(t);
    const tangent = curve(t + 0.0001)
      .sub(curve(t - 0.0001))
      .normalize();
    const across = new T.Vector3(-tangent.y, tangent.x, 0).normalize();
    const depth = new T.Vector3().crossVectors(tangent, across).normalize();
    const twist = 0.56 * Math.cos(3 * t + 0.65);
    across.applyAxisAngle(tangent, twist);
    depth.applyAxisAngle(tangent, twist);
    for (let j = 0; j <= cols; j++) {
      const a = (TAU * j) / cols;
      const cs = Math.cos(a),
        sn = Math.sin(a);
      const bevel = Math.pow(
        Math.pow(Math.abs(cs), 4.15) + Math.pow(Math.abs(sn), 4.15),
        -1 / 4.15,
      );
      const q = p
        .clone()
        .addScaledVector(across, 0.727 * cs * bevel)
        .addScaledVector(depth, 0.55 * sn * bevel);
      vertices.push(q.x, q.y, q.z);
      uv.push(i / rows, j / cols);
      const k = i * (cols + 1) + j;
      if (i < rows && j < cols)
        indices.push(k, k + 1, k + cols + 1, k + 1, k + cols + 2, k + cols + 1);
    }
  }
  const geom = new T.BufferGeometry();
  geom.setAttribute(
    "position",
    new T.BufferAttribute(new Float32Array(vertices), 3),
  );
  geom.setAttribute("uv", new T.BufferAttribute(new Float32Array(uv), 2));
  geom.setIndex(indices);
  geom.computeVertexNormals();
  // Average coincident normals at the two UV seams.
  const n = geom.attributes.normal;
  function weld(i, j) {
    const a = new T.Vector3().fromBufferAttribute(n, i);
    a.add(new T.Vector3().fromBufferAttribute(n, j)).normalize();
    n.setXYZ(i, a.x, a.y, a.z);
    n.setXYZ(j, a.x, a.y, a.z);
  }
  for (let i = 0; i <= rows; i++) weld(i * (cols + 1), i * (cols + 1) + cols);
  for (let j = 0; j <= cols; j++) weld(j, rows * (cols + 1) + j);
  return geom;
}

// The reflection map is analytic. Bright softbox strips and a pair of rim
// lights replace a large HDR download and expensive per-frame reflections.
function finish(T, uniforms) {
  return new T.ShaderMaterial({
    uniforms,
    vertexShader: `
      varying vec3 N, P;
      varying vec2 vUv;
      void main() {
        vUv=uv;
        N=normalMatrix*normal;
        vec4 p=modelViewMatrix*vec4(position,1.);
        P=p.xyz;
        gl_Position=projectionMatrix*p;
      }`,
    fragmentShader: `
      varying vec3 N, P;
      varying vec2 vUv;
      uniform float shift;
      
      float band(float k, float c, float w) {
        float d=(k-c)/w;
        return exp2(-d*d);
      }
      void main() {
        vec3 n=normalize(N), v=normalize(-P);
        vec3 r=reflect(-v,n);
        float fres=pow(1.-clamp(dot(n,v),0.,1.),2.);
        float k=dot(r,normalize(vec3(-.41+shift,.87,.44)));
        float j=dot(r,normalize(vec3(.92,.27,-.36+shift)));
        float h=dot(r,normalize(vec3(.44,-.64,.62)));
        float f=vUv.y*6.2831853;
        float hue=.5+.5*sin(2.7*r.x+1.*n.y+.67*P.x+.38*P.y+shift*3.);
        vec3 violet=vec3(.35,.22,.91);
        vec3 lilac=vec3(.68,.59,1.);
        vec3 pink=vec3(.89,.39,1.);
        vec3 ice=vec3(.16,.53,1.);
        vec3 tint=mix(ice,pink,hue);
        vec3 body=mix(vec3(.027,.014,.106),vec3(.14,.048,.44),.5+.5*n.y);
        body+=violet*(.39*band(k,.35,.35)+.32*band(j,-.2,.36));
        body+=tint*(.25*band(k,-.55,.24)+.38*band(h,.86,.24));
        body+=mix(lilac,tint,.68)*(.7*band(k,.79,.16)+.7*band(j,-.91,.15));
        body+=violet*(.45*band(h,-.7,.24)+.2*band(k,-.44,.12));
        vec3 soft=vec3(.9,.89,1.)*band(k,.82,.06);
        soft+=tint*(.8*band(j,.64,.10)+.35*band(h,.46,.08));
        soft+=lilac*(.24*band(j,-.24,.02)+.23*band(h,-.25,.05));
        vec3 glint=vec3(.78,.90,1.)*(.95*band(k,-.70,.038)+.82*band(j,.67,.024)+.7*band(h,.89,.04));
        glint+=tint*(.49*band(k,.59,.014)+.65*band(h,-.92,.032));
        float occ=smoothstep(-2.2,.8,P.z+13.);
        float inner=smoothstep(.55,2.9,length(P.xy));
        body*=.45+.36*occ+.22*inner;
        vec3 color=body+(soft+glint)*(.08+.84*occ)*(.53+.47*inner);
        // Fine brushed channels and three bright cut lines along each edge.
        float grain=sin(f*111.)*.5+.5;
        float mask=smoothstep(.42,.72,abs(cos(f)));
        float alias=1.-smoothstep(.012,.035,fwidth(f));
        color+=alias*mask*(grain-.48)*(.15+.16*color);
        float edge=abs(sin(f));
        float track=band(edge,.61,.014)+.52*band(edge,.67,.007)+.32*band(edge,.73,.006);
        color+=track*(.43+.52*hue)*tint*occ*(1.-smoothstep(.01,.05,fwidth(edge)));
        color=mix(color, tint*1.25+vec3(.20,.21,.27),fres*.82);
        color+=pow(fres,2.)*vec3(.28,.22,.47);
        color=pow(max(color,vec3(.0)),vec3(1.66,1.58,1.54));
        color=1.-exp(-color*1.22);
        color+=.16*glint+.215*soft;
        color+=vec3(.77,.78,1.)*(band(k,.76,.011)+.69*band(h,.42,.009)+.5*band(k,-.54,.008))*(.12+.88*occ);
        color+=vec3(.9,.8,1.)*pow(fres,4.)*.48;
        gl_FragColor=vec4(color,1.);
      }`,
  });
}
function mountScene(canvas) {
  const T = window.UC3D;
  const gl =
    T &&
    canvas.getContext("webgl2", {
      alpha: true,
      antialias: true,
      powerPreference: "low-power",
    });
  if (!gl) return;
  const scene = new T.Scene();
  const camera = new T.PerspectiveCamera(38, 1, 0.1, 50);
  const renderer = new T.WebGLRenderer({
    canvas,
    context: gl,
    alpha: true,
    antialias: true,
  });
  renderer.setClearColor(0, 0);
  const modest = innerWidth < 720 || navigator.hardwareConcurrency <= 4;
  const shift = { value: 0 };
  const main = new T.Mesh(makeLoop(T, modest), finish(T, { shift }));
  scene.add(main);

  const tools = find(".scene-tools"),
    toggle = find("#toggle"),
    stage = find(".art");
  const satellites = find(".satellites");
  let visible = true,
    paused = false,
    lost = false,
    frame = 0,
    time = 0,
    last = 0;
  let px = 0,
    py = 0,
    rot = 0,
    dx = 0,
    dy = 0,
    x = 0,
    y = 0,
    angle = 0,
    scroll = 0,
    grip = null;
  let quality = modest ? 1.25 : 1.6,
    slow = 0;
  // Cap the drawing buffer on high-DPI and large screens.
  function resize() {
    const size = Math.max(
      1,
      Math.min(
        1280,
        Math.round(canvas.clientWidth * Math.min(devicePixelRatio, quality)),
      ),
    );
    renderer.setSize(size, size, false);
    if (paused) render(0);
  }
  function render(dt) {
    time += dt;
    const smooth = 1 - Math.exp(-7 * dt);
    x += (px - x) * smooth;
    y += (py - y) * smooth;
    angle += (rot - angle) * smooth;
    scroll += (Math.min(window.scrollY / innerHeight, 1) - scroll) * smooth;
    camera.position.z = 13 - scroll * 0.99;
    camera.position.y = scroll * 0.65;
    main.rotation.set(
      -0.16 + 0.095 * Math.sin(time * 0.52) + y * 0.16 + dy,
      0.14 + 0.15 * Math.sin(time * 0.42) + x * 0.23 + dx,
      0.58 + time * 0.077 + angle + scroll * 1.35,
    );
    main.position.y = 0.055 * Math.sin(time * 0.94);
    shift.value = scroll * 0.31 + Math.sin(0.46 * time) * 0.055 + x * 0.09;
    satellites.style.transform = `translate3d(${-12 * x}px,${-10 * y + Math.sin(time) * 5 - scroll * 48}px,0)`;
    renderer.render(scene, camera);
  }
  function tick(stamp) {
    frame = 0;
    if (!visible || document.hidden || paused || lost || motion.matches) return;
    const elapsed = last ? stamp - last : 0;
    if (!last || elapsed >= (modest ? 31 : 15)) {
      // Slow GPUs drop resolution after consecutive long frames.
      slow = elapsed > 47 && elapsed < 420 ? slow + 1 : Math.max(0, slow - 1);
      if (slow > 12 && quality > 0.85) {
        quality = Math.max(0.85, quality - 0.28);
        resize();
        slow = 0;
      }
      render(Math.min(elapsed / 1000, 0.05));
      last = stamp;
    }
    frame = requestAnimationFrame(tick);
  }
  function wake() {
    if (!frame) {
      last = 0;
      frame = requestAnimationFrame(tick);
    }
  }
  function pointer(e) {
    const r = stage.getBoundingClientRect();
    return {
      x: (2 * (e.clientX - r.left)) / r.width - 1,
      y: (2 * (e.clientY - r.top)) / r.height - 1,
    };
  }
  window.addEventListener(
    "pointermove",
    (e) => {
      if (!visible || paused || motion.matches) return;
      if (grip && e.pointerId === grip.id) {
        const p = pointer(e);
        rot = grip.angle + (p.x - grip.x) * 1.65;
        dx = Math.sin(rot) * 0.23;
        dy = Math.max(-0.9, Math.min(0.9, grip.dy + 1.6 * (p.y - grip.y)));
      } else if (e.pointerType === "mouse") {
        px = (e.clientX / innerWidth) * 2 - 1;
        py = (e.clientY / innerHeight) * 2 - 1;
      }
    },
    { passive: true },
  );
  canvas.addEventListener("pointerdown", (e) => {
    if (paused || motion.matches || !e.isPrimary) return;
    canvas.setPointerCapture(e.pointerId);
    grip = { ...pointer(e), id: e.pointerId, angle: rot, dy };
  });
  canvas.addEventListener("lostpointercapture", () => (grip = null));
  canvas.addEventListener("webglcontextlost", (e) => {
    e.preventDefault();
    lost = true;
    tools.hidden = true;
    stage.classList.remove("live");
  });
  canvas.addEventListener("webglcontextrestored", () => {
    lost = false;
    sync();
    wake();
  });
  function sync() {
    const active = !lost && !motion.matches;
    if (active) render(0);
    stage.classList.toggle("live", active);
    tools.hidden = !active;
    wake();
  }
  toggle.addEventListener("click", () => {
    paused = !paused;
    document.body.classList.toggle("paused", paused);
    toggle.setAttribute(
      "aria-label",
      paused ? "Play animation" : "Pause animation",
    );
    toggle
      .querySelector("use")
      .setAttribute("href", paused ? "#play" : "#pause");
    if (!paused) wake();
  });
  new ResizeObserver(resize).observe(stage);
  new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    if (visible) wake();
  }).observe(stage);
  document.addEventListener("visibilitychange", wake);
  motion.addEventListener("change", sync);
  resize();
  sync();
}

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
