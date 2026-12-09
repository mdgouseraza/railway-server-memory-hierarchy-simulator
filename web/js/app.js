/* COA PBL dashboard — all data comes from the live coa_sim API.
   API base: same-origin by default; override with ?api=<url> or
   localStorage.apiBase for a separately-hosted backend. */

const params = new URLSearchParams(location.search);
const API = params.get("api") || localStorage.getItem("apiBase") || "";
if (params.get("api")) localStorage.setItem("apiBase", params.get("api"));

const $ = (s, el = document) => el.querySelector(s);
const esc = s => String(s).replace(/[&<>"]/g, c =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const fmt = n => (typeof n === "number" ? n.toLocaleString("en-IN",
  { maximumFractionDigits: 4 }) : esc(n));
const fmtInt = n => (typeof n === "number" ? Math.round(n).toLocaleString("en-IN") : "—");
const pct = n => (typeof n === "number" ? (n * 100).toFixed(2) + "%" : "—");

async function api(path, opts) {
  const r = await fetch(API + "/api" + path, {
    headers: { "Content-Type": "application/json" },
    ...opts,
  });
  if (!r.ok) {
    let msg = r.statusText;
    try { msg = (await r.json()).detail || msg; } catch (_) {}
    throw new Error(msg);
  }
  return r.json();
}
const post = (path, body) => api(path, { method: "POST", body: JSON.stringify(body) });

/* ---------- shared bits ---------- */

function statCard(label, value, sub = "") {
  return `<div class="card"><div class="lbl">${esc(label)}</div>
    <div class="big">${value}</div>${sub ? `<div class="muted" style="font-size:12px">${sub}</div>` : ""}</div>`;
}
function metricGrid(items) {
  return `<div class="grid cols-4 section-gap">${items.map(i => statCard(i[0], i[1], i[2] || "")).join("")}</div>`;
}
function table(headers, rows) {
  return `<table><thead><tr>${headers.map(h => `<th>${esc(h)}</th>`).join("")}</tr></thead>
    <tbody>${rows.map(r => `<tr>${r.map(c => `<td>${c}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
}
function stateBox(msg, isErr = false) {
  return `<div class="state-msg${isErr ? " error" : ""}">${isErr ? "⚠ " : ""}${esc(msg)}</div>`;
}
function loading() { return `<div class="state-msg"><span class="spin"></span>Running…</div>`; }

const charts = new Map();
function chart(id, cfg) {
  const old = charts.get(id);
  if (old) old.destroy();
  const c = new Chart(document.getElementById(id), cfg);
  charts.set(id, c);
  return c;
}

/* Form builder. fields: [{key,label,type,options,value,min,max,step,checked}]
   after(body): optional callback run after the result HTML is inserted —
   used to draw charts (canvas must exist in the DOM first). */
function form(fields, onSubmit, btnLabel = "Run simulation", after) {
  const wrap = document.createElement("div");
  wrap.className = "card";
  wrap.innerHTML = `<h3>Parameters</h3><div class="form-row">${fields.map(f => {
    if (f.type === "checkbox")
      return `<div class="check"><input type="checkbox" id="f_${f.key}" ${f.checked ? "checked" : ""}>
        <label for="f_${f.key}" style="margin:0;text-transform:none">${esc(f.label)}</label></div>`;
    const opts = f.type === "select"
      ? `<select id="f_${f.key}">${f.options.map(o =>
          `<option value="${esc(o)}" ${o === f.value ? "selected" : ""}>${esc(o)}</option>`).join("")}</select>`
      : `<input type="number" id="f_${f.key}" value="${f.value ?? ""}"
          ${f.min != null ? `min="${f.min}"` : ""} ${f.max != null ? `max="${f.max}"` : ""}
          ${f.step ? `step="${f.step}"` : ""}>`;
    return `<div><label for="f_${f.key}">${esc(f.label)}</label>${opts}</div>`;
  }).join("")}</div>
  <div style="margin-top:14px"><button id="runbtn">${esc(btnLabel)}</button>
  <span id="formstatus" class="muted" style="margin-left:10px"></span></div>
  <div id="formout" class="section-gap"></div>`;
  $("#runbtn", wrap).onclick = async () => {
    const body = {};
    for (const f of fields) {
      const node = $(`#f_${f.key}`, wrap);
      body[f.key] = f.type === "checkbox" ? node.checked
        : (f.type === "number" ? Number(node.value) : node.value);
    }
    const st = $("#formstatus", wrap), out = $("#formout", wrap);
    st.innerHTML = '<span class="spin"></span>running…';
    $("#runbtn", wrap).disabled = true;
    try {
      const html = await onSubmit(body);
      // Guard: user may have navigated away while the sim was running.
      if (!out.isConnected) return;
      out.innerHTML = html;
      if (after) setTimeout(() => { if (out.isConnected) after(body); }, 0);
    } catch (e) {
      if (out.isConnected) out.innerHTML = stateBox(e.message, true);
    }
    if (st.isConnected) st.textContent = "";
    $("#runbtn", wrap).disabled = false;
  };
  return wrap;
}

/* ---------- engineering diagrams (illustrative; numbers are real) ---------- */

function flowDiagram(stages) {
  // stages: [{title, sub, hot?, cls?}]
  return `<div class="flow">${stages.map((s, i) => `
    ${i ? `<div class="arrow">›</div>` : ""}
    <div class="node${s.hot ? " hot" : ""}">
      <div class="n-title">${esc(s.title)}</div>
      <div class="n-sub">${esc(s.sub)}</div>
    </div>`).join("")}</div>`;
}

function bitfield32(hex) {
  // hex like "0x44106000" -> 32 cells: 1 sign | 8 exp | 23 frac
  const bits = parseInt(hex.slice(2), 16).toString(2).padStart(32, "0");
  const cells = [];
  for (let i = 0; i < 32; i++) {
    const cls = i === 0 ? "sign" : i < 9 ? "exp" : "frac";
    cells.push(`<div class="bit ${cls}">${bits[i]}</div>`);
  }
  return `<div class="bit-lbl"><span>S</span>${"<span></span>".repeat(7)}<span>E×8</span>${"<span></span>".repeat(22)}<span>F×23</span></div>
    <div class="bitfield">${cells.join("")}</div>`;
}

function coreGrid(cores, maxTp) {
  return `<div class="core-grid">${cores.map(c => `
    <div class="core-cell">
      <div class="cid">C${c.core}</div>
      <div class="csub">${fmtInt(c.accesses)} acc · ${fmtInt(c.cycles)} cyc</div>
      <div class="cbar"><i style="width:${Math.round(c.throughput / maxTp * 100)}%"></i></div>
      <div class="csub" style="margin-top:6px">${c.throughput} acc/cyc</div>
    </div>`).join("")}</div>`;
}

/* Last-run results, for chart callbacks. */
const LAST = {};

/* ---------- pages ---------- */

const PAGES = {};

PAGES.dashboard = async root => {
  root.innerHTML = `
    <div class="hero">
      <div class="hero-fallback"></div>
      <canvas id="train-canvas"></canvas>
      <div class="hero-vignette"></div>
      <div class="hero-tag">COA PBL · LIVE SIMULATION</div>
      <div class="hero-content">
        <div class="hero-kicker">Computer Organization &amp; Architecture</div>
        <h1 class="hero-title">The memory beneath<br>every <em>railway ticket</em>.</h1>
        <p class="hero-sub">A cycle-level simulation of the cache hierarchy,
        virtual memory, IEEE-754 fare arithmetic, I/O &amp; DMA and multicore
        contention inside a railway ticketing server — under
        <b>realistic railway ticketing workloads</b>. Every number is
        computed live by the Python simulator; this is a simulation,
        not a real IRCTC system.</p>
        <div class="hero-cta">
          <a class="btn" href="#cache" style="text-decoration:none;display:inline-block">Run a simulation</a>
          <a class="btn secondary" href="#experiments" style="text-decoration:none;display:inline-block">See results</a>
        </div>
      </div>
      <div class="scroll-cue"></div>
    </div>
    <div class="grid cols-2">
      <div class="card">
        <h3>About this project</h3>
        <p style="font-size:14px;line-height:1.65;color:#c6d0ee">
        Indian Railways' ticketing platform is one of the world's largest
        transaction engines. This PBL models its <b>memory subsystem</b>:
        an L1/L2/main-memory hierarchy, TLB-accelerated address
        translation, single-precision fare math, programmed/interrupt/DMA
        I/O, and a multicore contention model — under synthetic
        <b>normal</b> and <b>peak</b> booking loads derived from an
        OGD train catalogue (2,810 trains / 4,344 stations).</p>
        <p class="muted" style="font-size:13px">Nothing on this site is
        hardcoded — the dashboard calls the same <span class="mono">coa_sim</span>
        engine as the CLI, through a live FastAPI backend.</p>
      </div>
      <div class="card">
        <h3>Quick results <span class="badge badge-cyan" style="margin-left:8px">live API</span></h3>
        <div id="dashstats">${loading()}</div>
      </div>
    </div>
    <div class="grid cols-3 section-gap" id="dashcards"></div>`;
  try {
    const s = await api("/results/summary");
    $("#dashstats", root).innerHTML = metricGrid([
      ["Normal AMAT", fmt(s.dataset.normal.amat) + " cyc"],
      ["Peak AMAT", fmt(s.dataset.peak.amat) + " cyc"],
      ["Peak TLB hit", pct(s.dataset.peak.tlb_hit)],
      ["Peak page-fault", pct(s.dataset.peak.pf_rate)],
      ["PIO CPU cycles", fmtInt(s.io.pio_cpu)],
      ["DMA CPU cycles", fmtInt(s.io.dma_cpu)],
      ["Cycles saved by DMA", fmtInt(s.io.saved)],
      ["Fee mean |err| (f32)", s.fees.mean_abs_error.toExponential(2) + " INR"],
    ]);
    $("#dashcards", root).innerHTML = [
      ["Cache Simulator", "Configure mappings, associativity, replacement and write policy, then run a live trace."],
      ["Memory Hierarchy", "L1/L2/main-memory AMAT breakdown."],
      ["Virtual Memory", "Page table, TLB hits, page faults, FIFO/LRU replacement."],
      ["IEEE 754 Fees", "Fare + GST + Tatkal + refund in binary32 vs binary64."],
      ["I/O & DMA", "Programmed I/O vs interrupt I/O vs DMA cycle comparison."],
      ["Parallel Booking", "Multicore throughput under shared-L2 contention."],
      ["Experiments", "Normal-vs-peak dataset results and generated charts."],
      ["Hardware Demos", "CircuitVerse circuits + LC-3 verification status."],
    ].map(([t, d]) => `<div class="card"><h3>${t}</h3>
      <p class="muted" style="font-size:13px;margin:0">${d}</p></div>`).join("");
  } catch (e) { $("#dashstats", root).innerHTML = stateBox(e.message, true); }
};

PAGES.cache = async root => {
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
  root.appendChild(form(fields, async body => {
    const m = await post("/cache", body);
    LAST.cache = m;
    const l1 = m.l1, c = m.l1_config;
    return `
      <div class="note">L1: ${esc(c.mapping)}-mapped, ${fmt(c.associativity)}-way,
        ${fmt(c.num_sets)} sets, ${esc(c.replacement)} / ${esc(c.write_policy)} ·
        ${esc(m.workload.profile)} workload, ${fmtInt(m.workload.num_requests)} requests</div>
      <div class="card" style="margin-bottom:14px"><h3>Address decomposition — ${esc(c.mapping)} mapping</h3>
        <div class="bit-lbl">
          <span style="flex:${Math.max(1, 32 - Math.log2(c.block_size))}">TAG</span>
          <span style="flex:${c.mapping === "direct" ? 0 : Math.max(1, Math.log2(c.num_sets) - (c.mapping === "fully" ? 99 : 0))}">INDEX</span>
          <span style="flex:${Math.log2(c.block_size)}">OFFSET</span>
        </div>
        <div class="bitfield" style="gap:2px">
          <div class="bit exp" style="flex:${Math.max(1, 32 - Math.log2(c.block_size))};min-width:40px">tag</div>
          <div class="bit sign" style="flex:${c.mapping === "fully" ? 0.001 : Math.max(0.001, Math.log2(c.num_sets))};min-width:${c.mapping === "fully" ? 0 : 30}px">${c.mapping === "fully" ? "" : "set"}</div>
          <div class="bit frac" style="flex:${Math.log2(c.block_size)};min-width:30px">offset</div>
        </div>
        <p class="muted" style="font-size:12px;margin:8px 0 0">${fmt(c.num_sets)} sets ·
        ${fmt(c.associativity)}-way · block ${fmt(c.block_size)} B — the same split the
        simulator applies to every address.</p>
      </div>
      ${metricGrid([
        ["L1 hit ratio", pct(l1.hit_ratio)], ["L1 misses", fmtInt(l1.misses)],
        ["L1 hits", fmtInt(l1.hits)], ["AMAT", fmt(m.amat_cycles) + " cyc"],
        ["Total cycles", fmtInt(m.total_cycles)], ["CPI/req", fmt(m.cpi_per_request)],
        ["L2 hit ratio", pct(m.l2.hit_ratio)], ["Main-mem accesses", fmtInt(m.main_memory_accesses)],
      ])}
      <div class="grid cols-2 section-gap">
        <div class="card"><h3>L1 hits vs misses</h3><div class="chart-box"><canvas id="ch_l1"></canvas></div></div>
        <div class="card"><h3>Hit ratio per level</h3><div class="chart-box"><canvas id="ch_hit"></canvas></div></div>
      </div>`
    }, "Run simulation", () => {
      const m = LAST.cache; if (!m) return;
      chart("ch_l1", { type: "doughnut",
        data: { labels: ["hits", "misses"],
          datasets: [{ data: [m.l1.hits, m.l1.misses],
            backgroundColor: ["#0e9f8a", "#c0392b"] }] },
        options: { plugins: { legend: { position: "bottom" } } } });
      chart("ch_hit", { type: "bar",
        data: { labels: ["L1", "L2"],
          datasets: [{ label: "hit ratio", data: [m.l1.hit_ratio, m.l2.hit_ratio],
            backgroundColor: ["#2456c8", "#0e9f8a"] }] },
        options: { scales: { y: { min: 0, max: 1 } } } });
    }));
};

PAGES.hierarchy = async root => {
  root.innerHTML = `<div class="card"><h3>Default hierarchy (peak workload)</h3><div id="hout">${loading()}</div></div>`;
  try {
    const m = await api("/hierarchy");
    const l1 = m.l1, l2 = m.l2;
    $("#hout", root).innerHTML = `
      ${metricGrid([
        ["AMAT", fmt(m.amat_cycles) + " cycles"],
        ["L1 hit ratio", pct(l1.hit_ratio)],
        ["L2 hit ratio", pct(l2.hit_ratio)],
        ["Main-mem accesses", fmtInt(m.main_memory_accesses)],
        ["Total cycles", fmtInt(m.total_cycles)],
        ["CPI/request", fmt(m.cpi_per_request)],
        ["Dirty writebacks L1", fmtInt(l1.dirty_writebacks)],
        ["Dirty writebacks L2", fmtInt(l2.dirty_writebacks)],
      ])}
      <div class="card" style="margin-top:16px"><h3>Access path — illustrative flow, live counts</h3>
        ${flowDiagram([
          { title: "CPU request", sub: fmtInt(m.total_accesses) + " accesses" },
          { title: "L1 cache", sub: pct(l1.hit_ratio) + " hit · " + fmtInt(l1.cycles) + " cyc", hot: l1.hit_ratio > 0.5 },
          { title: "L2 cache", sub: pct(l2.hit_ratio) + " hit · " + fmtInt(l2.cycles) + " cyc" },
          { title: "Main memory", sub: fmtInt(m.main_memory_accesses) + " accesses" },
        ])}
        <p class="muted" style="font-size:12px;margin:8px 0 0">Animated dashes show the
        conceptual request flow; all numbers are the live simulation result.
        AMAT = h₁·c₁ + (1−h₁)·[h₂·c₂ + (1−h₂)·c<sub>mem</sub>] =
        <b>${fmt(m.amat_cycles)}</b> cycles.</p>
      </div>
      <div class="grid cols-2 section-gap">
        <div class="card"><h3>Hit ratios per level</h3><div class="chart-box"><canvas id="ch_hier"></canvas></div></div>
        <div class="card"><h3>Level detail</h3>${table(
          ["Level", "Accesses", "Hits", "Misses", "Hit %", "Cycles"],
          [["L1", fmtInt(l1.accesses), fmtInt(l1.hits), fmtInt(l1.misses), pct(l1.hit_ratio), fmtInt(l1.cycles)],
           ["L2", fmtInt(l2.accesses), fmtInt(l2.hits), fmtInt(l2.misses), pct(l2.hit_ratio), fmtInt(l2.cycles)],
           ["Main mem", fmtInt(m.main_memory_accesses), "—", "—", "—", "—"]])}</div>
      </div>
      <p class="muted" style="font-size:12px;margin-top:12px">
      AMAT is computed by the simulator from the configured per-level
      latencies and measured hit/miss counts — not hardcoded.</p>`;
    chart("ch_hier", { type: "bar",
      data: { labels: ["L1", "L2"],
        datasets: [{ label: "hit ratio", data: [l1.hit_ratio, l2.hit_ratio],
          backgroundColor: ["#2456c8", "#0e9f8a"] }] },
      options: { scales: { y: { min: 0, max: 1 } } } });
  } catch (e) { $("#hout", root).innerHTML = stateBox(e.message, true); }
};

PAGES.vm = async root => {
  root.innerHTML = "";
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
      ${metricGrid([
        ["TLB hit rate", pct(m.tlb_hit_rate)], ["Page-fault rate", pct(m.page_fault_rate)],
        ["TLB hits", fmtInt(m.tlb_hits)], ["TLB misses", fmtInt(m.tlb_misses)],
        ["Page faults", fmtInt(m.page_faults)], ["Page replacements", fmtInt(m.page_replacements)],
        ["Avg translation", fmt(m.avg_translation_cycles) + " cyc"],
        ["VM cycles", fmtInt(m.vm_cycles)],
      ])}
      <div class="card" style="margin-top:16px"><h3>Translation pipeline — live outcome counts</h3>
        ${flowDiagram([
          { title: "Virtual address", sub: fmtInt(m.total_accesses) + " lookups" },
          { title: "TLB", sub: pct(m.tlb_hit_rate) + " hit · " + fmtInt(m.tlb_hits) + " hits" },
          { title: "Page table", sub: fmtInt(m.tlb_misses) + " walks" },
          { title: "Physical frame", sub: fmtInt(m.page_faults) + " faults · " + fmtInt(m.page_replacements) + " repl." },
        ])}
        <p class="muted" style="font-size:12px;margin:8px 0 0">TLB hit skips the
        page-table walk; a page fault adds the configured disk penalty
        (default 100,000 cycles) — which is why the fault <i>rate</i>, not
        TLB size, dominates translation cost.</p>
      </div>
      <div class="grid cols-2 section-gap">
        <div class="card"><h3>Translation outcomes</h3><div class="chart-box"><canvas id="ch_vm"></canvas></div></div>
        <div class="card"><h3>TLB / faults</h3>${table(
          ["Metric", "Value"],
          [["TLB hits", fmtInt(m.tlb_hits)], ["TLB misses", fmtInt(m.tlb_misses)],
           ["Page faults", fmtInt(m.page_faults)], ["Page-table walks", fmtInt(m.tlb_misses)],
           ["Replacements", fmtInt(m.page_replacements)]])}</div>
      </div>`
    }, "Run simulation", () => {
      const m = LAST.vm; if (!m) return;
      chart("ch_vm", { type: "doughnut",
        data: { labels: ["TLB hit", "TLB miss (page-table walk)", "Page fault"],
          datasets: [{ data: [m.tlb_hits, m.tlb_misses, m.page_faults],
            backgroundColor: ["#0e9f8a", "#2456c8", "#c0392b"] }] },
        options: { plugins: { legend: { position: "bottom" } } } });
    }));
};

PAGES.fees = async root => {
  root.innerHTML = `<div class="grid cols-2">
    <div class="card" id="feequote"></div>
    <div class="card" id="feebatch"></div></div>`;
  const quoteFields = [
    { key: "base_fare", label: "Base fare (₹)", type: "number", value: 500, min: 1, max: 10000000 },
    { key: "tatkal", label: "Tatkal ticket", type: "checkbox", checked: false },
    { key: "gst_percent", label: "GST %", type: "number", value: 5, min: 0, max: 100 },
    { key: "tatkal_percent", label: "Tatkal surcharge %", type: "number", value: 10, min: 0, max: 100 },
    { key: "cancellation_percent", label: "Cancellation fee %", type: "number", value: 10, min: 0, max: 100 },
  ];
  $("#feequote", root).appendChild(form(quoteFields, async body => {
    const r = await post("/fee/quote", body);
    const s = r.steps_f32, ref = r.reference_f64;
    return `
      <div class="note">paid(f32) = <b>₹${fmt(s.paid)}</b> · paid(f64) = ₹${fmt(ref.paid)}
        · |Δ| = ₹${r.abs_error_paid.toExponential(3)} · f32 bits: <span class="mono">${esc(r.paid_f32_hex)}</span></div>
      <div class="card" style="margin-bottom:14px"><h3>IEEE-754 binary32 layout — paid amount</h3>
        ${bitfield32(r.paid_f32_hex)}
        <p class="muted" style="font-size:12px;margin:8px 0 0">Sign (1b) · Exponent (8b,
        bias 127) · Fraction (23b). This is the exact bit pattern the simulator
        produced via <span class="mono">struct.pack("&gt;f")</span>.</p>
      </div>
      ${table(["Step", "binary32 value", "binary64 reference"],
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
  $("#feebatch", root).appendChild(form(bFields, async body => {
    const r = await post("/fee", body);
    LAST.fee = r;
    return `${metricGrid([
        ["Samples", fmtInt(r.samples)], ["Overflows", fmtInt(r.overflows)],
        ["Underflows", fmtInt(r.underflows)], ["Max |err|", r.max_abs_error.toExponential(3) + " ₹"],
        ["Mean |err|", r.mean_abs_error.toExponential(3) + " ₹"]])}
      <div class="grid cols-2 section-gap">
        <div class="card"><h3>Absolute error distribution</h3><div class="chart-box"><canvas id="ch_fee"></canvas></div></div>
        <div class="card"><h3>Sample tickets</h3>${table(
          ["#", "Tatkal", "Paid (f32)", "Refund (f32)", "|err|", "Status"],
          r.results.slice(0, 8).map(x => [x.ticket, x.tatkal ? "yes" : "no",
            "₹" + fmt(x.paid), "₹" + fmt(x.refund),
            x.abs_error.toExponential(2), x.status]))}</div>
      </div>`;
  }, "Run batch", () => {
    const r = LAST.fee; if (!r) return;
    const errs = r.results.map(x => x.abs_error);
    const max = Math.max(...errs, 1e-12);
    const bins = 30, counts = new Array(bins).fill(0);
    errs.forEach(e => counts[Math.min(bins - 1, Math.floor(e / max * bins))]++);
    chart("ch_fee", { type: "bar",
      data: { labels: counts.map((_, i) => (i / bins * max).toExponential(1)),
        datasets: [{ label: "count", data: counts, backgroundColor: "#2456c8" }] },
      options: { scales: { x: { title: { display: true, text: "|paid_f32 − paid_f64| (₹)" } } } } });
  }));
};

PAGES.io = async root => {
  root.innerHTML = "";
  const fields = [
    { key: "transfer_bytes", label: "Transfer size (bytes)", type: "number", value: 1048576, min: 1024, max: 67108864 },
    { key: "io_block_size", label: "I/O block size (B)", type: "number", value: 512, min: 16, max: 65536 },
    { key: "dma_mode", label: "DMA mode", type: "select", options: ["burst", "cycle-stealing"], value: "burst" },
    { key: "cpu_other_work_cycles", label: "CPU work during DMA", type: "number", value: 0, min: 0, max: 10000000 },
  ];
  root.appendChild(form(fields, async body => {
    const m = await post("/io", body);
    LAST.io = m;
    return `${metricGrid([
        ["CPU cycles saved by DMA", fmtInt(m.cpu_cycles_saved_by_dma.cpu_cycles)],
        ["CPU cycles saved by IRQ", fmtInt(m.cpu_cycles_saved_by_irq.cpu_cycles)],
        ["Transfer", fmtInt(m.transfer_bytes) + " B"],
        ["DMA mode", m.dma_mode]])}
      <div class="card" style="margin-top:16px"><h3>Data-path comparison — illustrative</h3>
        ${flowDiagram([
          { title: "Programmed I/O", sub: fmtInt(m.programmed_io.cpu_cycles) + " CPU cyc — CPU moves every byte" },
          { title: "Interrupt I/O", sub: fmtInt(m.interrupt_io.cpu_cycles) + " CPU cyc — handler per block" },
          { title: "DMA burst", sub: fmtInt(m.dma_burst.cpu_cycles) + " CPU cyc — bus granted in bursts", hot: true },
          { title: "DMA cycle-steal", sub: fmtInt(m.dma_cycle_stealing.cpu_cycles) + " CPU cyc — steals bus cycles" },
        ])}
        <p class="muted" style="font-size:12px;margin:8px 0 0">Arrows are conceptual;
        cycle counts are the live timing-model output. DMA here is a
        <b>timing model</b>, not physical DMA hardware.</p>
      </div>
      <div class="grid cols-2 section-gap">
        <div class="card"><h3>CPU cycles per approach</h3><div class="chart-box"><canvas id="ch_io"></canvas></div></div>
        <div class="card"><h3>Detail</h3>${table(
          ["Approach", "CPU cycles", "Elapsed", "Bus cycles", "Blocks"],
          Object.keys(m).filter(k => typeof m[k] === "object" && m[k].cpu_cycles !== undefined)
            .map(k => [k, fmtInt(m[k].cpu_cycles), fmtInt(m[k].elapsed_cycles),
                       fmtInt(m[k].bus_cycles), fmtInt(m[k].blocks)]))}</div>
      </div>
      <p class="note">DMA here is a <b>timing model</b>, not physical DMA hardware —
      matches the CircuitVerse controller-FSM demo scope.</p>`;
  }, "Compare modes", () => {
    const m = LAST.io; if (!m) return;
    const keys = ["programmed_io", "interrupt_io", "dma_burst", "dma_cycle_stealing"];
    chart("ch_io", { type: "bar",
      data: { labels: keys.map(k => k.replace(/_/g, " ")),
        datasets: [{ label: "CPU cycles", data: keys.map(k => m[k].cpu_cycles),
          backgroundColor: ["#c0392b", "#b45309", "#0e9f8a", "#2456c8"] }] },
      options: { scales: { y: { type: "logarithmic" } } } });
  }));
};

PAGES.parallel = async root => {
  root.innerHTML = "";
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
    return `${metricGrid([
        ["Aggregate throughput", m.aggregate_throughput + " acc/cyc"],
        ["Contention stalls", fmtInt(m.contention_stalls)],
        ["Speedup vs 1 core", fmt(m.speedup_vs_single_core) + "×"],
        ["L2 hit ratio", pct(m.l2_hit_ratio)],
        ["Total accesses", fmtInt(m.total_accesses)],
        ["Total cycles", fmtInt(m.total_cycles)]])}
      <div class="card" style="margin-top:16px"><h3>Cores sharing one L2 — live per-core throughput</h3>
        ${coreGrid(m.per_core, Math.max(...m.per_core.map(c => c.throughput)))}
        <p class="muted" style="font-size:12px;margin:10px 0 0">Bar length ∝ throughput.
        Speedup vs single core: <b>${fmt(m.speedup_vs_single_core)}×</b> —
        values below 1× are real: shared-L2 contention can make multicore
        <i>slower</i>. This is a contention model, not cache coherence.</p>
      </div>
      <div class="grid cols-2 section-gap">
        <div class="card"><h3>Per-core throughput</h3><div class="chart-box"><canvas id="ch_par"></canvas></div></div>
        <div class="card"><h3>Per-core detail</h3>${table(
          ["Core", "Accesses", "Cycles", "Throughput"],
          m.per_core.map(c => [c.core, fmtInt(c.accesses), fmtInt(c.cycles), c.throughput]))}</div>
      </div>
      <p class="note">${esc(m.note)}</p>`;
  }, "Run simulation", () => {
    const m = LAST.par; if (!m) return;
    chart("ch_par", { type: "bar",
      data: { labels: m.per_core.map(c => "core " + c.core),
        datasets: [{ label: "throughput (acc/cycle)",
          data: m.per_core.map(c => c.throughput), backgroundColor: "#2456c8" }] } });
  }));
};

PAGES.experiments = async root => {
  root.innerHTML = `<div id="exp">${loading()}</div>`;
  try {
    const [sum, ds] = await Promise.all([api("/results/summary"), api("/dataset")]);
    const d = sum.dataset;
    $("#exp", root).innerHTML = `
      <div class="card"><h3>Normal vs peak — dataset-driven experiment</h3>
        <p class="muted" style="font-size:13px">Same simulator config; workloads are
        schema-conformant synthetic booking events over an OGD-derived Indian
        Railways catalogue (2,810 trains / 4,344 stations, ~2016 snapshot).</p>
        ${table(["Metric", "Normal", "Peak", "Δ (peak−normal)"], [
          ["AMAT (cycles)", fmt(d.normal.amat), fmt(d.peak.amat), fmt(d.deltas.amat)],
          ["L1 hit ratio", pct(d.normal.l1_hit), pct(d.peak.l1_hit), pct(d.deltas.l1_hit_ratio)],
          ["TLB hit rate", pct(d.normal.tlb_hit), pct(d.peak.tlb_hit), pct(d.deltas.tlb_hit_rate)],
          ["Page-fault rate", pct(d.normal.pf_rate), pct(d.peak.pf_rate), pct(d.deltas.page_fault_rate)],
          ["Total cycles", fmtInt(d.normal.cycles), fmtInt(d.peak.cycles), "—"],
        ])}
        <p class="note"><b>Reading:</b> peak AMAT (${fmt(d.peak.amat)}) is <i>lower</i>
        than normal (${fmt(d.normal.amat)}) because stronger request locality
        shrinks the working set and raises hit rates — higher volume does not
        imply higher AMAT. Lower AMAT still does not mean the server is
        faster overall under peak: queueing and contention grow with load.</p>
      </div>
      <div class="img-grid section-gap">
        ${["normal_vs_peak.png", "assoc_sweep.png", "replacement_write.png",
           "io_comparison.png", "parallel.png", "fee_errors.png"].map(f => `
          <figure><img src="/results/${f}" alt="${f}" loading="lazy">
          <figcaption class="mono">results/${f} — generated by the simulator</figcaption></figure>`).join("")}
      </div>
      <div class="card section-gap"><h3>Stored results summary</h3>
        ${metricGrid([
          ["Cache AMAT (peak)", fmt(sum.cache_peak.amat) + " cyc"],
          ["VM TLB hit", pct(sum.vm.tlb_hit)],
          ["VM page-fault", pct(sum.vm.pf_rate)],
          ["Fee mean |err|", sum.fees.mean_abs_error.toExponential(2) + " ₹"],
          ["Parallel cores", sum.parallel.cores],
          ["Contention stalls", fmtInt(sum.parallel.stalls)],
        ])}
        <h3 style="margin-top:18px">Workload files</h3>
        ${table(["File", "Events"], Object.entries(ds.workloads || {})
          .map(([k, v]) => [`<span class="mono">${esc(k)}</span>`, fmtInt(v.events)]))}
      </div>`;
  } catch (e) { $("#exp", root).innerHTML = stateBox(e.message, true); }
};

PAGES.hardware = async root => {
  root.innerHTML = `<div id="hw">${loading()}</div>`;
  try {
    const meta = await api("/meta");
    $("#hw", root).innerHTML = `
      <div class="card"><h3>CircuitVerse projects (published, Public)</h3>
        <div class="links">${meta.circuitverse.map(c =>
          `<p style="margin:8px 0"><b>${esc(c.name)}</b> —
           <a href="${esc(c.url)}" target="_blank" rel="noopener">${esc(c.url)}</a></p>`).join("")}
        </div>
        <p class="muted" style="font-size:13px">All three were imported, functionally
        verified in the live simulator, and published. Tag comparator: 5/5 test
        vectors. FP adder: EXP_DIFF=253, FRAC_SUM=9, SIGN=1 (partial datapath —
        shifter/normalize/round are conceptual). DMA controller: FSM
        IDLE→REQ→XFER→DONE→IDLE verified.</p>
      </div>
      <div class="card section-gap"><h3>LC-3 assembly verification</h3>
        <p><span class="badge badge-ok">VERIFIED</span>
        <b>${esc(meta.cpulator.status)}</b></p>
        <ul style="font-size:14px;line-height:1.7">
          <li><span class="mono">tag_comparator.s</span> — serial tag-table search;
            prints matching index (<span class="mono">2</span>/<span class="mono">3</span>/<span class="mono">N</span>).</li>
          <li><span class="mono">dma_control.s</span> — DMA register programming +
            DONE polling sequence; prints <span class="mono">D</span>.</li>
        </ul>
        <p class="muted" style="font-size:13px">Evidence transcripts:
        <span class="mono">docs/cpulator/evidence/*.log</span></p>
      </div>
      <div class="card section-gap"><h3>Evidence in this repo</h3>
        ${table(["Item", "Location", "Status"], [
          ["CircuitVerse canvas PNGs", '<span class="mono">docs/circuitverse/evidence/</span>', '<span class="badge badge-ok">VERIFIED</span>'],
          ["LC-3 session logs", '<span class="mono">docs/cpulator/evidence/</span>', '<span class="badge badge-ok">VERIFIED</span>'],
          ["Experiment charts", '<span class="mono">results/*.png</span>', '<span class="badge badge-ok">VERIFIED</span>'],
          ["Full verification matrix", '<span class="mono">docs/FINAL_VERIFICATION_REPORT.md</span>', '<span class="badge badge-ok">VERIFIED</span>'],
        ])}
      </div>`;
  } catch (e) { $("#hw", root).innerHTML = stateBox(e.message, true); }
};

/* ---------- router ---------- */

const TITLES = {
  dashboard: ["Dashboard", "Project overview and quick results", "Live simulation"],
  cache: ["Cache Memory Simulator", "Configure and run the cache hierarchy live", "Module 01 · Caches"],
  hierarchy: ["Memory Hierarchy", "L1 → L2 → main memory with AMAT", "Module 02 · Hierarchy"],
  vm: ["Virtual Memory", "Address translation, TLB and page faults", "Module 03 · Virtual Memory"],
  fees: ["IEEE 754 Fee Processing", "Single-precision fare/GST/Tatkal/refund", "Module 04 · Arithmetic"],
  io: ["I/O & DMA", "Programmed I/O vs interrupt I/O vs DMA", "Module 05 · Interfacing"],
  parallel: ["Parallel Booking Simulation", "Multicore contention model", "Module 06 · Concurrency"],
  experiments: ["Experiments & Results", "Normal vs peak datasets and charts", "Research output"],
  hardware: ["Hardware Demonstrations", "CircuitVerse + LC-3 evidence", "Physical layer"],
};

async function route() {
  const page = (location.hash.slice(1) || "dashboard").split("?")[0];
  const key = PAGES[page] ? page : "dashboard";
  document.querySelectorAll("#nav a").forEach(a =>
    a.classList.toggle("active", a.dataset.page === key));
  $("#page-title").textContent = TITLES[key][0];
  $("#page-sub").textContent = TITLES[key][1];
  $("#page-kicker").textContent = TITLES[key][2];
  const root = $("#page");
  root.innerHTML = loading();
  try { await PAGES[key](root); }
  catch (e) { root.innerHTML = stateBox("Failed to load: " + e.message, true); }
}

window.addEventListener("hashchange", route);

(async () => {
  const badge = $("#api-status");
  try {
    const h = await fetch(API + "/api/health");
    if (h.ok) { badge.textContent = "API: online"; badge.className = "badge badge-ok"; }
    else throw 0;
  } catch (_) {
    badge.textContent = "API: offline"; badge.className = "badge badge-bad";
    badge.title = "Start the backend: .venv/bin/uvicorn api.main:app --port 8000";
  }
})();

route();
