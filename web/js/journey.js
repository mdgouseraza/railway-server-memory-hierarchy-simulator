/* ============================================================
   Journey controller — scroll-driven station stops over the 3D
   scene. Station UIs are bespoke components in stations.js that
   call the live coa_sim API directly (no dashboard reparenting).
   ============================================================ */
(function () {
  const STATIONS = [
    ["dashboard",   "Journey Beginning",     "Dashboard & project intro",        "wide"],
    ["cache",       "Cache Simulator",       "Module 01 · Cache memory",         "side"],
    ["hierarchy",   "Memory Hierarchy",      "Module 02 · L1/L2/DRAM",           "elevated"],
    ["vm",          "Virtual Memory",        "Module 03 · VM & TLB",             "window"],
    ["fees",        "IEEE 754 Fares",        "Module 04 · Fare arithmetic",      "side"],
    ["io",          "I/O & DMA",             "Module 05 · Interfacing",          "low"],
    ["parallel",    "Parallel Booking",      "Module 06 · Concurrency",          "wheel"],
    ["experiments", "Experiments",           "Research results",                 "elevated"],
    ["hardware",    "Hardware Demos",        "CircuitVerse + LC-3",              "platform"],
  ];
  const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;

  const scroll = document.getElementById("journey-scroll");
  const dotsEl = document.getElementById("jn-dots");
  const overlay = document.getElementById("station-overlay");
  const closeBtn = document.getElementById("sp-close");
  const spKicker = document.getElementById("sp-kicker");
  const spTitle = document.getElementById("sp-title");
  const spSub = document.getElementById("sp-sub");
  const spBody = document.getElementById("sp-body");

  // build station sections + finale
  const frag = document.createDocumentFragment();
  STATIONS.forEach(([key, name, sub], i) => {
    const sec = document.createElement("section");
    sec.className = "jsec"; sec.dataset.station = String(i + 1); sec.dataset.page = key;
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
  finale.innerHTML = `<div class="jsec-card sj-finale" id="sj-finale">
    <span class="jsec-tag">FINAL DESTINATION</span>
    <h2>Journey complete.<br><span class="amber">Thank you for riding.</span></h2>
    <div id="sj-finale-body"><p class="muted">Loading the final report…</p></div></div>`;
  frag.appendChild(finale);
  scroll.appendChild(frag);

  const sections = [...scroll.querySelectorAll(".jsec")];
  const dots = [...dotsEl.querySelectorAll(".jn-dot")];
  let openIdx = -1;

  /* finale content — real numbers from the stored experiment results */
  (async () => {
    const el = document.getElementById("sj-finale-body");
    try {
      const r = await fetch("/api/results/summary");
      if (!r.ok) throw new Error("API " + r.status);
      const s = await r.json();
      const pct = n => (n * 100).toFixed(1) + "%";
      const f = n => Math.round(n).toLocaleString("en-IN");
      el.innerHTML = `
        <p class="muted">Nine stations, one line: the memory architecture of a
        railway ticketing server, simulated end-to-end by <span class="sj-mono">coa_sim</span>.</p>
        <div class="sj-grid">
          <div class="sj-stat"><div class="sj-lbl">Normal AMAT</div><div class="sj-big">${f(s.dataset.normal.amat)}</div><div class="sj-sub">cycles/access · dataset · normal</div></div>
          <div class="sj-stat"><div class="sj-lbl">Peak AMAT</div><div class="sj-big">${f(s.dataset.peak.amat)}</div><div class="sj-sub">cycles/access · dataset · peak</div></div>
          <div class="sj-stat"><div class="sj-lbl">Peak TLB hit</div><div class="sj-big">${pct(s.dataset.peak.tlb_hit)}</div><div class="sj-sub">dataset trace · translation</div></div>
          <div class="sj-stat"><div class="sj-lbl">DMA cycles saved</div><div class="sj-big">${f(s.io.saved)}</div><div class="sj-sub">vs programmed I/O · 1 MiB model</div></div>
        </div>
        <h3>What we built &amp; learned</h3>
        <p class="muted" style="font-size:13px">A working simulation of a ticketing
        server's memory system: cache mapping &amp; replacement, L1/L2/DRAM hierarchy,
        virtual memory with TLB and page faults, IEEE-754 fare arithmetic, four I/O
        strategies, and multicore contention — all driven by real booking workloads.</p>
        <p class="muted" style="font-size:13px"><b>Key findings:</b> locality decides
        performance (peak AMAT is lower because hot trains stay cached); DMA removes
        ~1.07 M CPU cycles per MiB transfer; interrupt-driven I/O can cost
        <i>more</i> CPU than programmed I/O; and naive multicore sharing can be
        slower than a single core.</p>
        <p class="muted" style="font-size:13px"><b>Honest limitations:</b> timings are
        a mathematical model, not measured hardware; the dataset is synthetic events
        over a real train catalogue (no real passenger data); hardware demos are
        partial proofs, not complete chips; parallel model shows contention, not
        cache-coherence protocols.</p>
        <p class="muted" style="font-size:13px"><b>Future scope:</b> richer workloads,
        cache-coherence modelling, FPGA/real-hardware validation, and integration
        with an actual booking backend.</p>
        <h3>Project credits</h3>
        <p class="muted" style="font-size:13px">COA PBL — Simulation &amp; Evaluation of
        Cache-Memory Hierarchy and Interfacing for Indian Rail Ticketing Servers.
        Python simulator · FastAPI backend · Three.js cinematic frontend ·
        Rail-Island procedural rolling stock (CC0/MIT) · Poly Haven textures (CC0).
        CircuitVerse + LC-3 hardware evidence in <span class="sj-mono">docs/</span>.</p>
        <p class="muted" style="font-size:13px;margin-top:10px">Return to any station
        with the dots above, or open the <a href="index.html" style="color:#ffb347">classic dashboard</a>.</p>`;
    } catch (e) {
      el.innerHTML = `<p class="muted">Finale report unavailable (${esc(e.message)}).</p>`;
    }
  })();
  function esc(s) { return String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c])); }

  function openStation(i) {
    if (i === openIdx) return;
    openIdx = i;
    const [key, name, sub, shot] = STATIONS[i - 1];
    spKicker.textContent = `STATION ${String(i).padStart(2, "0")} · ${sub.toUpperCase()}`;
    spTitle.textContent = name;
    spSub.textContent = sub;
    spBody.dataset.key = key;   // lets async renderers detect stale writes
    overlay.hidden = false;
    requestAnimationFrame(() => overlay.classList.add("open"));
    // bespoke station UI — real API calls, no dashboard reparenting
    if (window.__STATIONS) window.__STATIONS.render(key, spBody);
    if (window.__TRAIN_CAM) window.__TRAIN_CAM.set(shot);
    // shareable URL without triggering app.js (it is not loaded here)
    if (("#" + key) !== location.hash) history.replaceState(null, "", "#" + key);
    dots.forEach((d, k) => {
      d.classList.toggle("active", k === i - 1);
      d.classList.toggle("done", k < i - 1);
    });
  }

  function closeStation() {
    if (openIdx < 0) return;
    openIdx = -1;
    overlay.classList.remove("open");
    setTimeout(() => { overlay.hidden = true; }, reduced ? 0 : 420);
    if (window.__TRAIN_CAM) window.__TRAIN_CAM.set("depart");
    dots.forEach(d => d.classList.remove("active"));
    if (location.hash) history.replaceState(null, "", location.pathname + location.search);
  }

  function goTo(i) {
    const sec = sections[Math.min(i, sections.length - 1)];
    sec.scrollIntoView({ behavior: reduced ? "auto" : "smooth", block: "center" });
  }

  // hash → station (direct nav / refresh / back-forward)
  function hashToStation() {
    const h = location.hash.slice(1);
    const idx = STATIONS.findIndex(s => s[0] === h);
    if (idx >= 0) { openIdx = -1; goTo(idx + 1); }
    else if (!h) goTo(0);
  }
  addEventListener("hashchange", hashToStation);

  // scroll spy: station opens when its section is centred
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
    if (next <= STATIONS.length) setTimeout(() => goTo(next), reduced ? 0 : 450);
  });

  // Esc closes the panel too
  addEventListener("keydown", e => {
    if (e.key === "Escape" && openIdx >= 0) closeStation();
  });

  /* scroll-linked speed + golden-hour → evening progression.
     Speed follows scroll velocity; stations override with a full stop.
     __TRAIN_TIME (0→1) drives sky/lighting in train.js. */
  const TOTAL = sections.length - 1;
  let lastY = window.scrollY, lastT = performance.now();
  (function loop() {
    const now = performance.now();
    const v = Math.abs(window.scrollY - lastY) / Math.max(1, now - lastT) * 1000;
    lastY = window.scrollY; lastT = now;
    const maxScroll = Math.max(1, document.documentElement.scrollHeight - innerHeight);
    const prog = Math.min(1, Math.max(0, window.scrollY / maxScroll));
    if (window.__TRAIN_CTRL) {
      const target = openIdx >= 0 ? 0
        : Math.min(70, Math.max(10, 14 + v * 0.06));
      const cur = window.__TRAIN_CTRL.speed;
      window.__TRAIN_CTRL.setSpeed(cur + (target - cur) * 0.06);
    }
    if (window.__TRAIN_TIME !== undefined) window.__TRAIN_TIME.value = prog;
    requestAnimationFrame(loop);
  })();

  // api badge
  (async () => {
    try {
      const r = await fetch("/api/health");
      if (r.ok) {
        const b = document.getElementById("api-status");
        if (b) { b.textContent = "API online"; b.className = "badge"; b.style.cssText = "position:fixed;bottom:12px;right:14px;z-index:60;background:rgba(14,159,138,.25);color:#4fd8b8"; }
      }
    } catch (_) { /* offline — station UIs will show errors */ }
  })();

  // restore station from URL hash after layout settles
  setTimeout(hashToStation, 300);
})();
