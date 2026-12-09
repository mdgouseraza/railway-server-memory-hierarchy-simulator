/* Journey controller — scroll-driven station stops over the 3D scene.
   Reuses app.js renderers: each station section maps to a dashboard page;
   opening a station reparents #page into the glass panel and sets the
   hash so app.js renders the real simulator module. */
(function () {
  const STATIONS = [
    ["dashboard",   "Journey Beginning", "Dashboard & project intro", "wide"],
    ["cache",       "Cache Simulator",   "Module 01 · Cache memory", "side"],
    ["hierarchy",   "Memory Hierarchy",  "Module 02 · Hierarchy", "elevated"],
    ["vm",          "Virtual Memory",    "Module 03 · VM & TLB", "front34"],
    ["fees",        "IEEE 754 Fares",    "Module 04 · Fare arithmetic", "side"],
    ["io",          "I/O & DMA",         "Module 05 · Interfacing", "low"],
    ["parallel",    "Parallel Booking",  "Module 06 · Concurrency", "wheel"],
    ["experiments", "Experiments",       "Research results", "elevated"],
    ["hardware",    "Hardware Demos",    "CircuitVerse + LC-3", "platform"],
  ];
  const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;

  const scroll = document.getElementById("journey-scroll");
  const dotsEl = document.getElementById("jn-dots");
  const overlay = document.getElementById("station-overlay");
  const closeBtn = document.getElementById("sp-close");
  const pageEl = document.getElementById("page");
  const panelBody = document.getElementById("station-body");

  // build sections: intro + stations + finale
  const frag = document.createDocumentFragment();
  STATIONS.forEach(([page, name, sub], i) => {
    const sec = document.createElement("section");
    sec.className = "jsec"; sec.dataset.station = String(i + 1); sec.dataset.page = page;
    sec.innerHTML = `<div class="jsec-card">
      <span class="jsec-tag">STATION ${String(i + 1).padStart(2, "0")} · NEXT STOP</span>
      <h2>${name}</h2><p class="muted">${sub}</p>
      <div class="jsec-hint">▼ approach — the train stops here</div></div>`;
    frag.appendChild(sec);

    const dot = document.createElement("button");
    dot.className = "jn-dot"; dot.title = name; dot.dataset.i = String(i + 1);
    dot.setAttribute("aria-label", "Go to " + name);
    dot.addEventListener("click", () => goTo(i + 1));
    dotsEl.appendChild(dot);
  });
  const finale = document.createElement("section");
  finale.className = "jsec"; finale.dataset.station = "finale";
  finale.innerHTML = `<div class="jsec-card">
    <span class="jsec-tag">FINAL DESTINATION</span>
    <h2>Journey complete.<br><span class="amber">Thank you for riding.</span></h2>
    <p class="muted">Every number on this line came from the live COA simulator — cache, hierarchy, VM, IEEE 754 fares, I/O &amp; DMA, parallel booking and the hardware demos. Explore any station again from the dots above, or return to the <a href="index.html" style="color:#ffb347">classic dashboard</a>.</p></div>`;
  frag.appendChild(finale);
  scroll.appendChild(frag);

  const sections = [...scroll.querySelectorAll(".jsec")];
  const dots = [...dotsEl.querySelectorAll(".jn-dot")];
  let openIdx = -1;

  function trainSpeed(v) {
    if (window.__TRAIN_CTRL) window.__TRAIN_CTRL.setSpeed(v);
  }

  function openStation(i) {
    if (i === openIdx) return;
    openIdx = i;
    const [page, , , shot] = STATIONS[i - 1];
    overlay.hidden = false;
    requestAnimationFrame(() => overlay.classList.add("open"));
    if (("#" + page) !== location.hash) location.hash = page; // app.js renders module
    // train dwells: speedLoop eases speed -> 0 for a natural station stop
    if (window.__TRAIN_CAM) window.__TRAIN_CAM.set(shot);
    dots.forEach((d, k) => {
      d.classList.toggle("active", k === i - 1);
      d.classList.toggle("done", k < i - 1);
    });
  }

  function closeStation() {
    if (openIdx < 0) return;
    openIdx = -1;
    overlay.classList.remove("open");
    setTimeout(() => { overlay.hidden = true; }, reduced ? 0 : 380);
    // departure: speedLoop eases back up to cruise — no jump
    if (window.__TRAIN_CAM) window.__TRAIN_CAM.set("side");
    dots.forEach(d => d.classList.remove("active"));
  }

  function goTo(i) {
    const sec = sections[Math.min(i, sections.length - 1)];
    sec.scrollIntoView({ behavior: reduced ? "auto" : "smooth", block: "center" });
  }

  // scroll spy: a station opens when its section is centred
  const io = new IntersectionObserver(entries => {
    for (const e of entries) {
      if (!e.isIntersecting) continue;
      const idx = Number(e.target.dataset.station);
      if (idx >= 1 && idx <= STATIONS.length) openStation(idx);
      else if (e.target.dataset.station === "finale") closeStation();
    }
  }, { rootMargin: "-42% 0px -42% 0px", threshold: 0 });
  sections.forEach(s => io.observe(s));

  closeBtn.addEventListener("click", () => {
    const next = openIdx + 1;
    closeStation();
    if (next <= STATIONS.length) setTimeout(() => goTo(next), reduced ? 0 : 420);
  });

  // hash changes outside the journey (e.g. classic dashboard links) — ignore;
  // station panels always reflect location.hash via app.js route().

  // scroll-linked speed: the train accelerates with scroll velocity and
  // settles to a slow crawl when idle; stations override with a full stop.
  let lastY = window.scrollY, lastT = performance.now();
  (function speedLoop() {
    const now = performance.now();
    const v = Math.abs(window.scrollY - lastY) / Math.max(1, now - lastT) * 1000;
    lastY = window.scrollY; lastT = now;
    if (window.__TRAIN_CTRL) {
      // dwell at stations -> 0; otherwise scroll-velocity target, eased
      const target = openIdx >= 0 ? 0
        : Math.min(70, Math.max(12, 14 + v * 0.06));
      const cur = window.__TRAIN_CTRL.speed;
      window.__TRAIN_CTRL.setSpeed(cur + (target - cur) * 0.06);
    }
    requestAnimationFrame(speedLoop);
  })();
})();
