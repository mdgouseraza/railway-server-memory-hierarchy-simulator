/* ============================================================
   Journey station UIs — bespoke components for the cinematic
   journey. Every control calls the same live coa_sim API as the
   classic dashboard (backend/main.py); no mock data.
   ============================================================ */
(function () {
  const API = new URLSearchParams(location.search).get("api")
    || localStorage.getItem("apiBase") || "";

  const $ = (s, el = document) => el.querySelector(s);
  const esc = s => String(s).replace(/[&<>"]/g, c =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const fmt = n => (typeof n === "number" ? n.toLocaleString("en-IN",
    { maximumFractionDigits: 4 }) : esc(n));
  const fmtInt = n => (typeof n === "number" ? Math.round(n).toLocaleString("en-IN") : "—");
  const pct = n => (typeof n === "number" ? (n * 100).toFixed(2) + "%" : "—");

  async function api(path, opts) {
    const r = await fetch(API + "/api" + path, {
      headers: { "Content-Type": "application/json" }, ...opts });
    if (!r.ok) {
      let msg = r.statusText;
      try { msg = (await r.json()).detail || msg; } catch (_) {}
      throw new Error(msg);
    }
    return r.json();
  }
  const post = (p, b) => api(p, { method: "POST", body: JSON.stringify(b) });

  /* ---------- shared UI bits ---------- */
  const charts = new Map();
  function chart(id, cfg) {
    const old = charts.get(id);
    if (old) old.destroy();
    if (typeof Chart === "undefined") return;
    const c = new Chart(document.getElementById(id), cfg);
    charts.set(id, c);
  }
  const stat = (l, v, s = "") =>
    `<div class="sj-stat"><div class="sj-lbl">${esc(l)}</div>
     <div class="sj-big">${v}</div>${s ? `<div class="sj-sub">${s}</div>` : ""}</div>`;
  const grid = items => `<div class="sj-grid">${items.map(i => stat(i[0], i[1], i[2] || "")).join("")}</div>`;
  const tbl = (hs, rows) =>
    `<div class="sj-tablewrap"><table class="sj-table"><thead><tr>${hs.map(h => `<th>${esc(h)}</th>`).join("")}</tr></thead>
     <tbody>${rows.map(r => `<tr>${r.map(c => `<td>${c}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
  const flow = stages =>
    `<div class="sj-flow">${stages.map((s, i) => `${i ? '<div class="sj-arrow">›</div>' : ""}
      <div class="sj-node${s.hot ? " hot" : ""}"><div class="sj-nt">${esc(s.title)}</div>
      <div class="sj-ns">${esc(s.sub)}</div></div>`).join("")}</div>`;
  const note = m => `<div class="sj-note">${m}</div>`;
  /* Beginner-friendly collapsible explainer: [term, html] pairs. */
  const explain = (title, items) =>
    `<details class="sj-explain"><summary>Understand this — ${esc(title)}</summary>
     <dl class="sj-exp">${items.map(([k, v]) =>
       `<dt>${esc(k)}</dt><dd>${v}</dd>`).join("")}</dl></details>`;
  const err = m => `<div class="sj-err">⚠ ${esc(m)}</div>`;
  const loading = () => `<div class="sj-note"><span class="sj-spin"></span>Contacting the simulator…</div>`;

  /* Form builder — same field contract as the dashboard. */
  function form(fields, onSubmit, btnLabel) {
    const wrap = document.createElement("div");
    wrap.className = "sj-form";
    wrap.innerHTML = `<div class="sj-fields">${fields.map(f => {
      if (f.type === "checkbox")
        return `<label class="sj-check"><input type="checkbox" id="f_${f.key}" ${f.checked ? "checked" : ""}>
          <span>${esc(f.label)}</span></label>`;
      const opts = f.type === "select"
        ? `<select id="f_${f.key}">${f.options.map(o =>
            `<option value="${esc(o)}" ${o === f.value ? "selected" : ""}>${esc(o)}</option>`).join("")}</select>`
        : `<input type="number" id="f_${f.key}" value="${f.value ?? ""}"
            ${f.min != null ? `min="${f.min}"` : ""} ${f.max != null ? `max="${f.max}"` : ""}
            ${f.step ? `step="${f.step}"` : ""}>`;
      return `<div class="sj-field"><label for="f_${f.key}">${esc(f.label)}</label>${opts}</div>`;
    }).join("")}</div>
    <div class="sj-actions"><button class="sj-run" id="runbtn">${esc(btnLabel || "Run simulation")}</button>
    <span class="sj-status" id="formstatus"></span></div>
    <div class="sj-out" id="formout"></div>`;
    $("#runbtn", wrap).addEventListener("click", async () => {
      const body = {};
      for (const f of fields) {
        const n = $(`#f_${f.key}`, wrap);
        body[f.key] = f.type === "checkbox" ? n.checked
          : (f.type === "number" ? Number(n.value) : n.value);
      }
      const st = $("#formstatus", wrap), out = $("#formout", wrap);
      st.innerHTML = '<span class="sj-spin"></span>running…';
      $("#runbtn", wrap).disabled = true;
      try {
        const html = await onSubmit(body);
        if (!out.isConnected) return;   // station changed mid-run
        out.innerHTML = html;
        if (typeof out._after === "function") { const a = out._after; out._after = null; setTimeout(a, 0); }
      } catch (e) {
        if (out.isConnected) out.innerHTML = err(e.message);
      }
      st.textContent = "";
      $("#runbtn", wrap).disabled = false;
    });
    return wrap;
  }

  function bitfield32(hex) {
    const bits = parseInt(hex.slice(2), 16).toString(2).padStart(32, "0");
    const cells = [];
    for (let i = 0; i < 32; i++)
      cells.push(`<div class="sj-bit ${i === 0 ? "sign" : i < 9 ? "exp" : "frac"}">${bits[i]}</div>`);
    return `<div class="sj-bitrow"><span>S</span>${"<span></span>".repeat(7)}<span>E×8</span>${"<span></span>".repeat(22)}<span>F×23</span></div>
      <div class="sj-bitfield">${cells.join("")}</div>`;
  }
  function coreGrid(cores, maxTp) {
    return `<div class="sj-cores">${cores.map(c => `
      <div class="sj-core"><div class="sj-cid">C${c.core}</div>
      <div class="sj-csub">${fmtInt(c.accesses)} acc · ${fmtInt(c.cycles)} cyc</div>
      <div class="sj-cbar"><i style="width:${Math.round(c.throughput / maxTp * 100)}%"></i></div>
      <div class="sj-csub">${c.throughput} acc/cyc</div></div>`).join("")}</div>`;
  }

  const LAST = {};
  const REG = {};

  /* True while `key` is still the station shown in the panel — async
     renderers must check this before writing so a slow API response
     can't clobber a newer station. */
  const active = key => {
    const b = document.getElementById("sp-body");
    return !!b && b.dataset.key === key;
  };

  /* GET-only station data is cached — stations re-render on every pass and
     the hierarchy endpoint runs a full experiment suite server-side. */
  const DATA = {};
  const cached = (key, fn) => DATA[key] || (DATA[key] = fn());

  /* ================= STATION 1 — JOURNEY BEGINNING ================= */
  REG.dashboard = async root => {
    root.innerHTML = `<div class="sj-intro">
      <p class="sj-lede"><b>The problem:</b> an Indian Railways ticketing server
      must answer thousands of simultaneous requests — train searches, seat
      maps, PNR lookups, bookings, fare calculations. Every request makes the
      CPU reach into memory, and <i>how</i> that memory is organised decides
      whether the server feels instant or stalls.</p>
      <p class="sj-lede"><b>Our solution:</b> a simulation that models the
      server's memory system — cache hierarchy, virtual memory, IEEE-754 fare
      arithmetic, I/O &amp; DMA and multicore contention — under realistic
      booking workloads built from an OGD train catalogue
      (2,810 trains / 4,344 stations).</p>
      <div class="sj-flow" style="margin:14px 0">
        <div class="sj-node"><div class="sj-nt">Booking requests</div><div class="sj-ns">search · seat · PNR · fare</div></div>
        <div class="sj-arrow">›</div>
        <div class="sj-node"><div class="sj-nt">CPU</div><div class="sj-ns">executes instructions</div></div>
        <div class="sj-arrow">›</div>
        <div class="sj-node hot"><div class="sj-nt">Cache → Memory</div><div class="sj-ns">L1 → L2 → DRAM</div></div>
        <div class="sj-arrow">›</div>
        <div class="sj-node"><div class="sj-nt">Results</div><div class="sj-ns">cycles · hits · errors</div></div>
      </div>
      ${explain("The big picture", [
        ["What is this?", "A <b>simulator</b>, not a real booking system. It reproduces how a computer's memory behaves — in simulated cycles — so we can measure and compare designs without real hardware."],
        ["Why railway ticketing?", "It is a realistic, easy-to-explain workload: millions of small requests hitting the same hot trains and PNRs — perfect for studying cache locality."],
        ["What is real vs simulated?", "The <b>workload data</b> (train catalogue, booking events) is real-derived; the <b>timing</b> (cycles, hit rates) is a mathematical model, not measured hardware latency."],
        ["How to use it?", "Scroll the journey: each station is one module of the memory system. Change a setting, press Run, read the live numbers."]])}
      <p class="sj-muted">Every number ahead is computed live by the Python
      <span class="sj-mono">coa_sim</span> engine through the FastAPI backend.
      This is a simulation, not a real IRCTC system.</p>
      <div id="sj-dash" class="sj-dash">${loading()}</div></div>`;
    try {
      const s = await cached("summary", () => api("/results/summary"));
      const d = $("#sj-dash", root);
      if (!d || !d.isConnected || !active("dashboard")) return;
      d.innerHTML = grid([
        ["Normal AMAT", fmt(s.dataset.normal.amat) + " cyc", "dataset · normal booking events"],
        ["Peak AMAT", fmt(s.dataset.peak.amat) + " cyc", "dataset · peak booking events"],
        ["Peak TLB hit", pct(s.dataset.peak.tlb_hit), "dataset trace · translation"],
        ["Peak page-fault", pct(s.dataset.peak.pf_rate), "dataset trace"],
        ["PIO CPU cycles", fmtInt(s.io.pio_cpu), "I/O model · 1 MiB transfer"],
        ["DMA CPU cycles", fmtInt(s.io.dma_cpu), "I/O model · DMA burst"],
        ["Cycles saved by DMA", fmtInt(s.io.saved), "vs programmed I/O"],
        ["Fee mean |err| (f32)", s.fees.mean_abs_error.toExponential(2) + " ₹", "synthetic fare batch"],
      ]) + explain("Reading these numbers", [
        ["AMAT", "<b>Average Memory Access Time</b> — average simulated cycles per memory access. Lower is better."],
        ["Dataset vs synthetic", "AMAT/TLB/page-fault cards use the <b>booking-event dataset</b>; station simulators use a <b>synthetic trace</b> — same engine, different inputs, so values can differ (e.g. TLB 78% here vs ~83% at the VM station)."],
        ["Why peak AMAT is lower", "Peak requests cluster on hot trains (strong locality) → more cache hits → fewer slow memory trips. It measures memory efficiency, <b>not</b> overall server speed."]]);
    } catch (e) {
      const d = $("#sj-dash", root);
      if (d && d.isConnected && active("dashboard")) d.innerHTML = err(e.message);
    }
  };

  /* ================= STATION 2 — CACHE SIMULATOR =================== */
  REG.cache = async root => {
    root.innerHTML = "";
    const fields = [
      { key: "mapping", label: "Mapping", type: "select",
        options: ["direct", "set", "fully"], value: "set" },
      { key: "associativity", label: "Associativity (ways)", type: "number", value: 8, min: 1, max: 512 },
      { key: "cache_size_kb", label: "L1 size (KB)", type: "number", value: 32, min: 1, max: 4096 },
      { key: "block_size", label: "Block size (B)", type: "number", value: 64, min: 16, max: 1024 },
      { key: "replacement", label: "Replacement", type: "select",
        options: ["lru", "fifo", "random"], value: "lru" },
      { key: "write_policy", label: "Write policy", type: "select",
        options: ["write-back", "write-through"], value: "write-back" },
      { key: "profile", label: "Workload", type: "select",
        options: ["peak", "normal"], value: "peak" },
      { key: "num_requests", label: "Requests", type: "number", value: 20000, min: 100, max: 100000 },
      { key: "seed", label: "Seed", type: "number", value: 42, min: 0, max: 9999 },
    ];
    const expWrap = document.createElement("div");
    expWrap.innerHTML = explain("Cache memory", [
      ["What is it?", "A small, fast memory sitting between the CPU and main memory — like a station master's desk holding the tickets for today's popular trains."],
      ["Why needed?", "Main memory (DRAM) is far slower than the CPU. Cache keeps frequently-used data close, like keeping hot-train info on the desk instead of fetching files from the records room."],
      ["How does it work?", "Each memory address is split into <b>TAG | INDEX/SET | OFFSET</b>. The index picks a set; the tag confirms it's the right data. A match = <b>hit</b> (fast); a miss fetches from L2/main memory (slow)."],
      ["What can I change?", "Mapping (direct/set/fully), associativity (ways per set), size, block size, replacement policy (LRU/FIFO/random) and write policy."]]);
    root.appendChild(expWrap.firstElementChild);
    const formEl = form(fields, async body => {
      const m = await post("/cache", body);
      LAST.cache = m;
      const l1 = m.l1, c = m.l1_config;
      const tagBits = Math.max(1, 32 - Math.log2(c.block_size));
      const setBits = c.mapping === "fully" ? 0
        : Math.max(0.001, Math.log2(c.num_sets));
      return `
        ${note(`L1: ${esc(c.mapping)}-mapped, ${fmt(c.associativity)}-way,
          ${fmt(c.num_sets)} sets, ${esc(c.replacement)} / ${esc(c.write_policy)} ·
          ${esc(m.workload.profile)} workload, ${fmtInt(m.workload.num_requests)} requests`)}
        ${note(`<b>${fmtInt(m.total_accesses)} memory accesses</b> came from
          ${fmtInt(m.workload.num_requests)} booking requests — each request touches
          several locations (train info, seat map, PNR, fare), like one booking
          needing a platform ticket <i>and</i> a reservation slip <i>and</i> a chart entry.`)}
        <p class="sj-muted" style="margin:-4px 0 8px">This is the
          <b>synthetic trace</b> AMAT — different from the dataset AMAT on the
          intro card (same engine, different workload).</p>
        <div class="sj-card"><h4>Address decomposition — ${esc(c.mapping)} mapping</h4>
          <div class="sj-bitrow">
            <span style="flex:${tagBits}">TAG</span>
            <span style="flex:${setBits}">INDEX</span>
            <span style="flex:${Math.log2(c.block_size)}">OFFSET</span></div>
          <div class="sj-bitfield" style="gap:2px">
            <div class="sj-bit exp" style="flex:${tagBits};min-width:40px">tag</div>
            <div class="sj-bit sign" style="flex:${setBits};min-width:${c.mapping === "fully" ? 0 : 30}px">${c.mapping === "fully" ? "" : "set"}</div>
            <div class="sj-bit frac" style="flex:${Math.log2(c.block_size)};min-width:30px">offset</div>
          </div>
          <p class="sj-muted">${fmt(c.num_sets)} sets · ${fmt(c.associativity)}-way ·
          block ${fmt(c.block_size)} B — the same split the simulator applies to every address.</p>
        </div>
        ${grid([
          ["L1 hit ratio", pct(l1.hit_ratio)], ["L1 misses", fmtInt(l1.misses)],
          ["L1 hits", fmtInt(l1.hits)], ["AMAT", fmt(m.amat_cycles) + " cyc"],
          ["Total cycles", fmtInt(m.total_cycles)], ["CPI/req", fmt(m.cpi_per_request)],
          ["L2 hit ratio", pct(m.l2.hit_ratio)], ["Main-mem accesses", fmtInt(m.main_memory_accesses)],
        ])}
        <div class="sj-grid2">
          <div class="sj-card"><h4>L1 hits vs misses</h4><div class="sj-chart"><canvas id="sj_ch_l1"></canvas></div></div>
          <div class="sj-card"><h4>Hit ratio per level</h4><div class="sj-chart"><canvas id="sj_ch_hit"></canvas></div></div>
        </div>`;
    }, "Run simulation");
    root.appendChild(formEl);
    // hook chart draw after result insert
    const mo = new MutationObserver(() => {
      const m = LAST.cache;
      if (!m || !$("#sj_ch_l1", root)) return;
      mo.disconnect();
      chart("sj_ch_l1", { type: "doughnut",
        data: { labels: ["hits", "misses"],
          datasets: [{ data: [m.l1.hits, m.l1.misses],
            backgroundColor: ["#0e9f8a", "#e0654f"] }] },
        options: { plugins: { legend: { position: "bottom" } } } });
      chart("sj_ch_hit", { type: "bar",
        data: { labels: ["L1", "L2"],
          datasets: [{ label: "hit ratio", data: [m.l1.hit_ratio, m.l2.hit_ratio],
            backgroundColor: ["#4f8cff", "#0e9f8a"] }] },
        options: { scales: { y: { min: 0, max: 1 } } } });
    });
    mo.observe(root, { childList: true, subtree: true });
  };

  /* ================= STATION 3 — MEMORY HIERARCHY ================== */
  REG.hierarchy = async root => {
    root.innerHTML = `<div class="sj-card">${loading()}</div>`;
    try {
      const m = await cached("hierarchy", () => api("/hierarchy"));
      if (!active("hierarchy")) return;
      const l1 = m.l1, l2 = m.l2;
      root.innerHTML = `
        ${explain("Memory hierarchy", [
          ["What is it?", "A pyramid of memories: small & fast on top (L1, L2 cache), large & slow at the bottom (main memory / DRAM). Like a station: podium desk → enquiry office → central records."],
          ["Why needed?", "Speed and size can't both win — fast memory is expensive per byte, big memory is slow. The hierarchy gives speed where it's needed and capacity where it's needed."],
          ["How does it work?", "CPU asks L1 first (1-cycle hit). On a miss it tries L2 (~10 cycles), then main memory (~120 cycles). Most requests stop at L1 — that's why AMAT stays low."],
          ["AMAT", "<b>Average Memory Access Time</b> = weighted average cycles per access across all levels. Here it's the <b>synthetic peak</b> trace — compare with dataset AMATs on the intro card."]])}
        ${grid([
          ["AMAT (synthetic peak)", fmt(m.amat_cycles) + " cycles", "this trace, not the dataset"],
          ["L1 hit ratio", pct(l1.hit_ratio)],
          ["L2 hit ratio", pct(l2.hit_ratio)],
          ["Main-mem accesses", fmtInt(m.main_memory_accesses)],
          ["Total cycles", fmtInt(m.total_cycles)],
          ["CPI/request", fmt(m.cpi_per_request)],
          ["Dirty writebacks L1", fmtInt(l1.dirty_writebacks)],
          ["Dirty writebacks L2", fmtInt(l2.dirty_writebacks)],
        ])}
        <div class="sj-card"><h4>Access path — live counts</h4>
          ${flow([
            { title: "CPU request", sub: fmtInt(m.total_accesses) + " accesses" },
            { title: "L1 cache", sub: pct(l1.hit_ratio) + " hit · " + fmtInt(l1.cycles) + " cyc", hot: l1.hit_ratio > 0.5 },
            { title: "L2 cache", sub: pct(l2.hit_ratio) + " hit · " + fmtInt(l2.cycles) + " cyc" },
            { title: "Main memory", sub: fmtInt(m.main_memory_accesses) + " accesses" },
          ])}
          <p class="sj-muted">AMAT = h₁·c₁ + (1−h₁)·[h₂·c₂ + (1−h₂)·c<sub>mem</sub>] =
          <b>${fmt(m.amat_cycles)}</b> cycles.</p>
        </div>
        <div class="sj-grid2">
          <div class="sj-card"><h4>Hit ratios per level</h4><div class="sj-chart"><canvas id="sj_ch_hier"></canvas></div></div>
          <div class="sj-card"><h4>Level detail</h4>${tbl(
            ["Level", "Accesses", "Hits", "Misses", "Hit %", "Cycles"],
            [["L1", fmtInt(l1.accesses), fmtInt(l1.hits), fmtInt(l1.misses), pct(l1.hit_ratio), fmtInt(l1.cycles)],
             ["L2", fmtInt(l2.accesses), fmtInt(l2.hits), fmtInt(l2.misses), pct(l2.hit_ratio), fmtInt(l2.cycles)],
             ["Main mem", fmtInt(m.main_memory_accesses), "—", "—", "—", "—"]])}</div>
        </div>`;
      chart("sj_ch_hier", { type: "bar",
        data: { labels: ["L1", "L2"],
          datasets: [{ label: "hit ratio", data: [l1.hit_ratio, l2.hit_ratio],
            backgroundColor: ["#4f8cff", "#0e9f8a"] }] },
        options: { scales: { y: { min: 0, max: 1 } } } });
    } catch (e) { if (active("hierarchy")) root.innerHTML = err(e.message); }
  };

  /* ================= STATION 4 — VIRTUAL MEMORY ==================== */
  REG.vm = async root => {
    root.innerHTML = "";
    const expWrap = document.createElement("div");
    expWrap.innerHTML = explain("Virtual memory & TLB", [
      ["What is it?", "Every program sees its own private address space (virtual addresses). The OS maps them to real physical frames — like giving each passenger a seat number that the booking chart translates to an actual berth."],
      ["Why needed?", "Programs are bigger than physical RAM and must be isolated from each other. Virtual memory gives each process the illusion of a huge, private memory."],
      ["How does it work?", "Address → <b>TLB</b> (tiny fast cache of recent translations) → miss → <b>page table walk</b> → if page not in RAM, a <b>page fault</b> loads it from disk (very expensive)."],
      ["What do the numbers mean?", "TLB hit rate = translations answered by the fast cache. Page-fault rate = how often data had to come from 'disk'. The TLB % here (~83%) is the <b>synthetic trace</b> — the intro card's 78% is the <b>dataset trace</b>."]]);
    root.appendChild(expWrap.firstElementChild);
    const fields = [
      { key: "page_size", label: "Page size (B)", type: "number", value: 4096, min: 256, max: 65536 },
      { key: "num_frames", label: "Physical frames", type: "number", value: 256, min: 16, max: 4096 },
      { key: "tlb_entries", label: "TLB entries", type: "number", value: 64, min: 4, max: 512 },
      { key: "tlb_replacement", label: "TLB replacement", type: "select", options: ["lru", "fifo"], value: "lru" },
      { key: "page_replacement", label: "Page replacement", type: "select", options: ["lru", "fifo"], value: "lru" },
      { key: "profile", label: "Workload", type: "select", options: ["peak", "normal"], value: "peak" },
      { key: "num_requests", label: "Requests", type: "number", value: 20000, min: 100, max: 100000 },
      { key: "seed", label: "Seed", type: "number", value: 42, min: 0, max: 9999 },
    ];
    root.appendChild(form(fields, async body => {
      const m = await post("/vm", body);
      LAST.vm = m;
      return `
        ${grid([
          ["TLB hit rate", pct(m.tlb_hit_rate)], ["Page-fault rate", pct(m.page_fault_rate)],
          ["TLB hits", fmtInt(m.tlb_hits)], ["TLB misses", fmtInt(m.tlb_misses)],
          ["Page faults", fmtInt(m.page_faults)], ["Page replacements", fmtInt(m.page_replacements)],
          ["Avg translation", fmt(m.avg_translation_cycles) + " cyc"],
          ["VM cycles", fmtInt(m.vm_cycles)],
        ])}
        <div class="sj-card"><h4>Translation pipeline — live outcome counts</h4>
          ${flow([
            { title: "Virtual address", sub: fmtInt(m.total_accesses) + " lookups" },
            { title: "TLB", sub: pct(m.tlb_hit_rate) + " hit · " + fmtInt(m.tlb_hits) + " hits" },
            { title: "Page table", sub: fmtInt(m.tlb_misses) + " walks" },
            { title: "Physical frame", sub: fmtInt(m.page_faults) + " faults · " + fmtInt(m.page_replacements) + " repl." },
          ])}
          <p class="sj-muted">TLB hit skips the page-table walk; a page fault adds the
          configured disk penalty — the fault <i>rate</i>, not TLB size, dominates cost.</p>
        </div>
        <div class="sj-grid2">
          <div class="sj-card"><h4>Translation outcomes</h4><div class="sj-chart"><canvas id="sj_ch_vm"></canvas></div></div>
          <div class="sj-card"><h4>TLB / faults</h4>${tbl(
            ["Metric", "Value"],
            [["TLB hits", fmtInt(m.tlb_hits)], ["TLB misses", fmtInt(m.tlb_misses)],
             ["Page faults", fmtInt(m.page_faults)], ["Page-table walks", fmtInt(m.tlb_misses)],
             ["Replacements", fmtInt(m.page_replacements)]])}</div>
        </div>`;
    }, "Run simulation"));
    const mo = new MutationObserver(() => {
      const m = LAST.vm;
      if (!m || !$("#sj_ch_vm", root)) return;
      mo.disconnect();
      chart("sj_ch_vm", { type: "doughnut",
        data: { labels: ["TLB hit", "TLB miss (page-table walk)", "Page fault"],
          datasets: [{ data: [m.tlb_hits, m.tlb_misses, m.page_faults],
            backgroundColor: ["#0e9f8a", "#4f8cff", "#e0654f"] }] },
        options: { plugins: { legend: { position: "bottom" } } } });
    });
    mo.observe(root, { childList: true, subtree: true });
  };

  /* ================= STATION 5 — IEEE 754 FARES ===================== */
  REG.fees = async root => {
    root.innerHTML = `<div class="sj-grid2" style="margin-top:10px">
      <div class="sj-card" id="sj-feequote"></div>
      <div class="sj-card" id="sj-feebatch"></div></div>`;
    root.appendChild(Object.assign(document.createElement("div"),
      { innerHTML: explain("IEEE 754 floating point", [
        ["What is it?", "How computers store decimal numbers. <b>binary32 (f32)</b> = 1 sign bit + 8 exponent bits + 23 fraction bits — compact but lossy."],
        ["Why does it matter here?", "Every ticket price is computed in f32, like a real server's float unit. Rounding errors of ~1e-5 ₹ per ticket are invisible alone — but across millions of bookings they must be <i>measured</i>, not assumed."],
        ["What does the quote show?", "The exact bit pattern of the paid amount (S|E×8|F×23) and the f32-vs-f64 difference — the same comparison a hardware FP unit performs."],
        ["What does the batch show?", "Rounding-error statistics over many tickets: mean/max |error|, and <b>underflows</b> (results too small for f32's normal range) / overflows (too large)."]]) }).firstElementChild);
    const quoteFields = [
      { key: "base_fare", label: "Base fare (₹)", type: "number", value: 500, min: 1, max: 10000000 },
      { key: "tatkal", label: "Tatkal ticket", type: "checkbox", checked: false },
      { key: "gst_percent", label: "GST %", type: "number", value: 5, min: 0, max: 100 },
      { key: "tatkal_percent", label: "Tatkal surcharge %", type: "number", value: 10, min: 0, max: 100 },
      { key: "cancellation_percent", label: "Cancellation fee %", type: "number", value: 10, min: 0, max: 100 },
    ];
    $("#sj-feequote", root).appendChild(form(quoteFields, async body => {
      const r = await post("/fee/quote", body);
      const s = r.steps_f32, ref = r.reference_f64;
      return `
        ${note(`paid(f32) = <b>₹${fmt(s.paid)}</b> · paid(f64) = ₹${fmt(ref.paid)}
          · |Δ| = ₹${r.abs_error_paid.toExponential(3)} · f32 bits: <span class="sj-mono">${esc(r.paid_f32_hex)}</span>`)}
        <h4>IEEE-754 binary32 layout — paid amount</h4>
        ${bitfield32(r.paid_f32_hex)}
        ${tbl(["Step", "binary32 value", "binary64 reference"],
          [["Base fare", fmt(s.base_fare), fmt(body.base_fare)],
           ["Tatkal surcharge", fmt(s.tatkal_surcharge), "—"],
           ["Subtotal", fmt(s.subtotal), "—"],
           ["GST", fmt(s.gst_amount), "—"],
           ["Paid", `<b>${fmt(s.paid)}</b>`, `<b>${fmt(ref.paid)}</b>`],
           ["Cancellation fee", fmt(s.cancellation_fee), "—"],
           ["Refund", fmt(s.refund), fmt(ref.refund)]])}`;
    }, "Compute quote"));

    const bFields = [
      { key: "base_fare", label: "Base fare (₹)", type: "number", value: 500, min: 1, max: 10000000 },
      { key: "gst_percent", label: "GST %", type: "number", value: 5, min: 0, max: 100 },
      { key: "tatkal_percent", label: "Tatkal %", type: "number", value: 10, min: 0, max: 100 },
      { key: "cancellation_percent", label: "Cancellation %", type: "number", value: 10, min: 0, max: 100 },
      { key: "num_samples", label: "Tickets", type: "number", value: 1000, min: 10, max: 20000 },
      { key: "seed", label: "Seed", type: "number", value: 7, min: 0, max: 9999 },
    ];
    $("#sj-feebatch", root).appendChild(form(bFields, async body => {
      const r = await post("/fee", body);
      LAST.fee = r;
      return `
        ${grid([
          ["Samples", fmtInt(r.samples)], ["Overflows", fmtInt(r.overflows)],
          ["Underflows", fmtInt(r.underflows)], ["Max |err|", r.max_abs_error.toExponential(3) + " ₹"],
          ["Mean |err|", r.mean_abs_error.toExponential(3) + " ₹"]])}
        <h4 style="margin-top:10px">Absolute error distribution</h4>
        <div class="sj-chart"><canvas id="sj_ch_fee"></canvas></div>
        ${tbl(["#", "Tatkal", "Paid (f32)", "Refund (f32)", "|err|", "Status"],
          r.results.slice(0, 8).map(x => [x.ticket, x.tatkal ? "yes" : "no",
            "₹" + fmt(x.paid), "₹" + fmt(x.refund),
            x.abs_error.toExponential(2), x.status]))}`;
    }, "Run batch"));
    const mo = new MutationObserver(() => {
      const r = LAST.fee;
      if (!r || !$("#sj_ch_fee", root)) return;
      mo.disconnect();
      const errs = r.results.map(x => x.abs_error);
      const max = Math.max(...errs, 1e-12);
      const bins = 30, counts = new Array(bins).fill(0);
      errs.forEach(e => counts[Math.min(bins - 1, Math.floor(e / max * bins))]++);
      chart("sj_ch_fee", { type: "bar",
        data: { labels: counts.map((_, i) => (i / bins * max).toExponential(1)),
          datasets: [{ label: "count", data: counts, backgroundColor: "#f0a04a" }] },
        options: { scales: { x: { title: { display: true, text: "|paid_f32 − paid_f64| (₹)" } } } } });
    });
    mo.observe(root, { childList: true, subtree: true });
  };

  /* ================= STATION 6 — I/O & DMA ========================== */
  REG.io = async root => {
    root.innerHTML = "";
    const expWrap = document.createElement("div");
    expWrap.innerHTML = explain("I/O & DMA", [
      ["What is it?", "How the CPU moves data to/from devices (like a chart-update file written to disk). Four strategies trade <b>CPU effort</b> against <b>wall-clock time</b>."],
      ["The four modes", "<b>Programmed I/O</b>: CPU polls and copies every byte itself. <b>Interrupt I/O</b>: device interrupts per block; CPU runs a handler. <b>DMA burst</b>: a DMA controller grabs the whole bus per burst. <b>DMA cycle-stealing</b>: DMA borrows one bus cycle at a time, stalling the CPU."],
      ["Why negative 'CPU saved'?", "If a mode's CPU cycles exceed programmed I/O's, savings show as <b>+N</b> (a cost, not a saving). Interrupt-driven I/O can lose here because its per-block handler copies every byte — more CPU work than PIO's direct move."],
      ["Railway example", "Programmed I/O = the clerk personally carries every file to the records room. DMA = a dedicated messenger does the carrying while the clerk keeps working."]]);
    root.appendChild(expWrap.firstElementChild);
    const fields = [
      { key: "transfer_bytes", label: "Transfer size (bytes)", type: "number", value: 1048576, min: 1024, max: 67108864 },
      { key: "io_block_size", label: "I/O block size (B)", type: "number", value: 512, min: 16, max: 65536 },
      { key: "dma_mode", label: "DMA mode", type: "select", options: ["burst", "cycle-stealing"], value: "burst" },
      { key: "cpu_other_work_cycles", label: "CPU work during DMA", type: "number", value: 0, min: 0, max: 10000000 },
    ];
    root.appendChild(form(fields, async body => {
      // client-side validation mirroring backend bounds — clear messages, no request
      const bad = [];
      if (!(body.transfer_bytes >= 1024 && body.transfer_bytes <= 67108864))
        bad.push("transfer size must be 1 KB – 64 MB");
      if (!(body.io_block_size >= 16 && body.io_block_size <= 65536))
        bad.push("I/O block size must be 16 B – 64 KB");
      if (!(body.cpu_other_work_cycles >= 0 && body.cpu_other_work_cycles <= 10000000))
        bad.push("CPU work must be 0 – 10,000,000 cycles");
      if (bad.length) throw new Error("Invalid parameters: " + bad.join("; "));

      const m = await post("/io", body);
      LAST.io = m;
      const MODES = [
        ["programmed_io", "Programmed I/O"],
        ["interrupt_io", "Interrupt-driven I/O"],
        ["dma_burst", "DMA burst"],
        ["dma_cycle_stealing", "DMA cycle stealing"],
      ];
      const pio = m.programmed_io.cpu_cycles;
      // per-mode comparison rows — every number from the API response
      const rows = MODES.map(([k, label]) => {
        const d = m[k];
        const saved = pio - d.cpu_cycles;
        return [label, fmtInt(d.cpu_cycles), fmtInt(d.elapsed_cycles),
          fmtInt(d.bus_cycles), fmtInt(d.blocks),
          saved > 0 ? `−${fmtInt(saved)}` : (saved < 0 ? `+${fmtInt(-saved)}` : "—"),
          esc(d.notes || "")];
      });
      return `
        ${grid([
          ["CPU cycles saved by DMA", fmtInt(m.cpu_cycles_saved_by_dma.cpu_cycles)],
          ["CPU cycles saved by IRQ", fmtInt(m.cpu_cycles_saved_by_irq.cpu_cycles)],
          ["Transfer", fmtInt(m.transfer_bytes) + " B"],
          ["DMA mode", m.dma_mode]])}
        <div class="sj-card"><h4>I/O mode comparison — live timing model</h4>
          ${tbl(["Approach", "CPU cycles", "Elapsed cycles", "Bus cycles",
                 "Blocks", "CPU saved vs PIO", "Notes"], rows)}
          <p class="sj-muted">“CPU saved vs PIO” = programmed-I/O CPU cycles minus
          this mode's CPU cycles — shown as <b>−N saved</b> or <b>+N extra cost</b>
          (negative savings mean the method uses <i>more</i> CPU than PIO).
          DMA here is a <b>timing model</b>, not physical DMA hardware.</p>
        </div>
        <div class="sj-card"><h4>Data-path flow — illustrative</h4>
          ${flow([
            { title: "Programmed I/O", sub: fmtInt(m.programmed_io.cpu_cycles) + " CPU cyc — CPU moves every byte" },
            { title: "Interrupt I/O", sub: fmtInt(m.interrupt_io.cpu_cycles) + " CPU cyc — handler per block" },
            { title: "DMA burst", sub: fmtInt(m.dma_burst.cpu_cycles) + " CPU cyc — bus granted in bursts", hot: true },
            { title: "DMA cycle-steal", sub: fmtInt(m.dma_cycle_stealing.cpu_cycles) + " CPU cyc — steals bus cycles" },
          ])}
        </div>
        <div class="sj-grid2">
          <div class="sj-card"><h4>CPU cycles per approach</h4><div class="sj-chart"><canvas id="sj_ch_io"></canvas></div></div>
          <div class="sj-card"><h4>Detail</h4>${tbl(
            ["Approach", "CPU cycles", "Elapsed", "Bus cycles", "Blocks"],
            Object.keys(m).filter(k => typeof m[k] === "object" && m[k].cpu_cycles !== undefined)
              .map(k => [k, fmtInt(m[k].cpu_cycles), fmtInt(m[k].elapsed_cycles),
                         fmtInt(m[k].bus_cycles), fmtInt(m[k].blocks)]))}</div>
        </div>`;
    }, "Compare modes"));
    const mo = new MutationObserver(() => {
      const m = LAST.io;
      if (!m || !$("#sj_ch_io", root)) return;
      mo.disconnect();
      const keys = ["programmed_io", "interrupt_io", "dma_burst", "dma_cycle_stealing"];
      chart("sj_ch_io", { type: "bar",
        data: { labels: keys.map(k => k.replace(/_/g, " ")),
          datasets: [{ label: "CPU cycles", data: keys.map(k => m[k].cpu_cycles),
            backgroundColor: ["#e0654f", "#f0a04a", "#0e9f8a", "#4f8cff"] }] },
        options: { scales: { y: { type: "logarithmic" } } } });
    });
    mo.observe(root, { childList: true, subtree: true });
  };

  /* ================= STATION 7 — PARALLEL BOOKING =================== */
  REG.parallel = async root => {
    root.innerHTML = "";
    const expWrap = document.createElement("div");
    expWrap.innerHTML = explain("Parallel booking & contention", [
      ["What is it?", "Multiple CPU cores booking tickets at once. Each core has a private L1 cache, but all share <b>one L2 cache</b> and main memory."],
      ["Why needed?", "More cores should mean more bookings per second — but only if they don't trip over each other accessing shared memory."],
      ["How does it work?", "Cores take turns (round-robin). Whenever two cores need the shared L2 back-to-back, a <b>contention penalty</b> is added — modelling bus/lock arbitration, not full cache-coherence hardware."],
      ["Why speedup below 1×?", "Genuine result: contention stalls + L2 capacity misses from the combined working set can make 4 cores <i>slower</i> than 1. Real multicore systems solve this with coherence protocols; our model shows the problem they solve."]]);
    root.appendChild(expWrap.firstElementChild);
    const fields = [
      { key: "num_cores", label: "Cores", type: "number", value: 4, min: 1, max: 16 },
      { key: "requests_per_core", label: "Requests/core", type: "number", value: 5000, min: 100, max: 100000 },
      { key: "shared_l2_size_kb", label: "Shared L2 (KB)", type: "number", value: 1024, min: 64, max: 65536 },
      { key: "l1_size_kb", label: "L1 per core (KB)", type: "number", value: 32, min: 8, max: 512 },
      { key: "contention_penalty_cycles", label: "Contention penalty (cyc)", type: "number", value: 5, min: 0, max: 100 },
      { key: "seed", label: "Seed", type: "number", value: 99, min: 0, max: 9999 },
    ];
    root.appendChild(form(fields, async body => {
      const m = await post("/parallel", body);
      LAST.par = m;
      return `
        ${grid([
          ["Aggregate throughput", m.aggregate_throughput + " acc/cyc"],
          ["Contention stalls", fmtInt(m.contention_stalls)],
          ["Speedup vs 1 core", fmt(m.speedup_vs_single_core) + "×"],
          ["L2 hit ratio", pct(m.l2_hit_ratio)],
          ["Total accesses", fmtInt(m.total_accesses)],
          ["Total cycles", fmtInt(m.total_cycles)]])}
        <div class="sj-card"><h4>Cores sharing one L2 — live per-core throughput</h4>
          ${coreGrid(m.per_core, Math.max(...m.per_core.map(c => c.throughput)))}
          <p class="sj-muted">Speedup ${fmt(m.speedup_vs_single_core)}× — values below
          1× are real: shared-L2 contention can make multicore <i>slower</i>.
          This is a contention model, not cache coherence.</p>
        </div>
        <div class="sj-grid2">
          <div class="sj-card"><h4>Per-core throughput</h4><div class="sj-chart"><canvas id="sj_ch_par"></canvas></div></div>
          <div class="sj-card"><h4>Per-core detail</h4>${tbl(
            ["Core", "Accesses", "Cycles", "Throughput"],
            m.per_core.map(c => [c.core, fmtInt(c.accesses), fmtInt(c.cycles), c.throughput]))}</div>
        </div>
        ${note(esc(m.note))}`;
    }, "Run simulation"));
    const mo = new MutationObserver(() => {
      const m = LAST.par;
      if (!m || !$("#sj_ch_par", root)) return;
      mo.disconnect();
      chart("sj_ch_par", { type: "bar",
        data: { labels: m.per_core.map(c => "core " + c.core),
          datasets: [{ label: "throughput (acc/cycle)",
            data: m.per_core.map(c => c.throughput), backgroundColor: "#f0a04a" }] } });
    });
    mo.observe(root, { childList: true, subtree: true });
  };

  /* ================= STATION 8 — EXPERIMENTS & RESULTS ============== */
  REG.experiments = async root => {
    root.innerHTML = `<div class="sj-card">${loading()}</div>`;
    try {
      const [sum, ds] = await Promise.all([
        cached("summary", () => api("/results/summary")), api("/dataset")]);
      if (!active("experiments")) return;
      const d = sum.dataset;
      root.innerHTML = `
        ${explain("Experiments & results", [
          ["What is this?", "The stored output of the full experiment suite — every chart and number was produced by an actual simulator run and saved to <span class='sj-mono'>results/</span>."],
          ["Dataset vs synthetic", "The <b>normal/peak comparison</b> uses real booking-event files. The <b>stored summary</b> below mixes experiments: cache/VM cards are the <b>synthetic peak</b> trace, so their AMAT (~70) differs from the dataset AMATs (~130–169) — different inputs, same engine."],
          ["How to read Δ", "Δ = peak − normal. Negative AMAT Δ means peak had <i>lower</i> average access time — better locality, not faster servers."]])}
        <div class="sj-card"><h4>Normal vs peak — dataset-driven experiment</h4>
          <p class="sj-muted">Same simulator config; workloads are schema-conformant
          synthetic booking events over an OGD-derived Indian Railways catalogue.</p>
          ${tbl(["Metric", "Normal", "Peak", "Δ (peak−normal)"], [
            ["AMAT (cycles)", fmt(d.normal.amat), fmt(d.peak.amat), fmt(d.deltas.amat)],
            ["L1 hit ratio", pct(d.normal.l1_hit), pct(d.peak.l1_hit), pct(d.deltas.l1_hit_ratio)],
            ["TLB hit rate", pct(d.normal.tlb_hit), pct(d.peak.tlb_hit), pct(d.deltas.tlb_hit_rate)],
            ["Page-fault rate", pct(d.normal.pf_rate), pct(d.peak.pf_rate), pct(d.deltas.page_fault_rate)],
            ["Total cycles", fmtInt(d.normal.cycles), fmtInt(d.peak.cycles), "—"],
          ])}
          ${note(`<b>Reading:</b> peak AMAT (${fmt(d.peak.amat)}) is <i>lower</i> than
          normal (${fmt(d.normal.amat)}) because stronger request locality shrinks the
          working set — higher volume does not imply higher AMAT.`)}
        </div>
        <div class="sj-imggrid">
          ${["normal_vs_peak.png", "assoc_sweep.png", "replacement_write.png",
             "io_comparison.png", "parallel.png", "fee_errors.png"].map(f => `
            <figure><img src="/results/${f}" alt="${f}" loading="lazy">
            <figcaption class="sj-mono">results/${f}</figcaption></figure>`).join("")}
        </div>
        <div class="sj-card"><h4>Stored results summary</h4>
          ${grid([
            ["Cache AMAT (peak)", fmt(sum.cache_peak.amat) + " cyc", "synthetic trace · cache only"],
            ["VM TLB hit", pct(sum.vm.tlb_hit), "synthetic trace · VM+cache"],
            ["VM page-fault", pct(sum.vm.pf_rate), "synthetic trace"],
            ["Fee mean |err|", sum.fees.mean_abs_error.toExponential(2) + " ₹"],
            ["Parallel cores", sum.parallel.cores],
            ["Contention stalls", fmtInt(sum.parallel.stalls)],
          ])}
          <h4 style="margin-top:16px">Workload files</h4>
          ${tbl(["File", "Events"], Object.entries(ds.workloads || {})
            .map(([k, v]) => [`<span class="sj-mono">${esc(k)}</span>`, fmtInt(v.events)]))}
        </div>`;
    } catch (e) { if (active("experiments")) root.innerHTML = err(e.message); }
  };

  /* ================= STATION 9 — HARDWARE DEMOS ===================== */
  REG.hardware = async root => {
    root.innerHTML = `<div class="sj-card">${loading()}</div>`;
    try {
      const meta = await cached("meta", () => api("/meta"));
      if (!active("hardware")) return;
      root.innerHTML = `
        ${explain("Hardware demonstrations", [
          ["What are these?", "Small hardware-level proofs that the concepts in this project exist in real silicon: a cache <b>tag comparator</b>, an <b>IEEE-754 adder</b> block, a <b>DMA controller FSM</b>, and LC-3 assembly versions of the comparator and DMA logic."],
          ["What they prove", "The logic is correct: the comparator matches tags as a real cache does; the adder follows IEEE-754 rules; the FSM walks IDLE→REQ→XFER→DONE."],
          ["What they do NOT prove", "The FP adder is a <b>partial</b> datapath, not a complete unit. The DMA FSM is a <b>state machine only</b> — no physical bus mastering. The LC-3 DMA program uses a simulator stub — it does not move real data. None of these is a fabricated 'complete hardware chip'."],
          ["Where's the evidence?", "CircuitVerse links below (public projects), plus verification logs in <span class='sj-mono'>docs/circuitverse/evidence/</span> and <span class='sj-mono'>docs/cpulator/evidence/</span>."]])}
        <div class="sj-card"><h4>CircuitVerse projects (published, Public)</h4>
          <div class="sj-links">${meta.circuitverse.map(c =>
            `<p><b>${esc(c.name)}</b> —
             <a href="${esc(c.url)}" target="_blank" rel="noopener">${esc(c.url)}</a></p>`).join("")}
          </div>
          <p class="sj-muted">Tag comparator: 5/5 test vectors. FP adder: partial
          datapath verified. DMA controller: FSM IDLE→REQ→XFER→DONE→IDLE verified.</p>
        </div>
        <div class="sj-card"><h4>LC-3 assembly verification</h4>
          <p><span class="sj-badge ok">VERIFIED</span>
          <b>${esc(meta.cpulator.status)}</b></p>
          <ul class="sj-list">
            <li><span class="sj-mono">tag_comparator.s</span> — serial tag-table search.</li>
            <li><span class="sj-mono">dma_control.s</span> — DMA register programming + DONE polling.</li>
          </ul>
          <p class="sj-muted">Evidence transcripts: <span class="sj-mono">docs/cpulator/evidence/*.log</span></p>
        </div>
        <div class="sj-card"><h4>Evidence in this repo</h4>
          ${tbl(["Item", "Location", "Status"], [
            ["CircuitVerse canvas PNGs", '<span class="sj-mono">docs/circuitverse/evidence/</span>', '<span class="sj-badge ok">VERIFIED</span>'],
            ["LC-3 session logs", '<span class="sj-mono">docs/cpulator/evidence/</span>', '<span class="sj-badge ok">VERIFIED</span>'],
            ["Experiment charts", '<span class="sj-mono">results/*.png</span>', '<span class="sj-badge ok">VERIFIED</span>'],
            ["Full verification matrix", '<span class="sj-mono">docs/FINAL_VERIFICATION_REPORT.md</span>', '<span class="sj-badge ok">VERIFIED</span>'],
          ])}
        </div>`;
    } catch (e) { if (active("hardware")) root.innerHTML = err(e.message); }
  };

  /* ---------- public ---------- */
  window.__STATIONS = {
    render(key, rootEl) {
      const fn = REG[key];
      rootEl.innerHTML = "";
      if (fn) return fn(rootEl);
      rootEl.innerHTML = err("Unknown station: " + key);
      return Promise.resolve();
    },
  };
})();
