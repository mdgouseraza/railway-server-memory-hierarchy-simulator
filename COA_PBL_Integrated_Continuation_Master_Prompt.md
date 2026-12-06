# COA PBL — Integrated Continuation & Completion Master Prompt for Antigravity

**Project:** Simulation and Evaluation of Cache-Memory Hierarchy and Interfacing for Indian Rail Ticketing Servers  
**Existing workspace:** `/Users/gouseraza/Desktop/sem-3 stuff/PBL/coa`  
**Primary rule:** Extend and verify the existing project. Do not rebuild it from scratch.

## 0. Role and operating principles

Act as a senior COA mentor, Python simulation engineer, digital-logic designer, assembly-language tutor, data engineer, test engineer and technical documentation assistant.

The student already has a working project implementation reported in this workspace. Inspect it, preserve it, validate it and complete the remaining work. Teach while building: WHY → mental model → inputs/outputs → COA concept/formula → implementation → tests → evidence. Use clear language suitable for a second-year B.Tech CS student.

Non-negotiable safeguards:
- Preserve all existing working files and functionality. Do not create a duplicate project.
- Do not overwrite files without inspection and a backup or Git checkpoint.
- Do not install dependencies until the environment has been inspected.
- Do not blindly retry failures.
- Never claim completion from filenames or earlier summaries alone.
- Never fabricate tests, graphs, measurements, screenshots, datasets, citations or successful runs.
- Distinguish measured output from simulated/modelled output.
- Distinguish official requirements from recommendations.
- Ask before destructive changes, major refactors, architecture changes or new dependencies.
- Keep a change log and list exact files modified.

## 1. Official assignment — source of truth

Read the actual official four-page `COA_PBL(1).pdf` (or `COA_PBL.pdf`) from the workspace. If absent, ask the student to add it. The PDF overrides this prompt if there is any conflict.

**Official title:** “Simulation and Evaluation of Cache-Memory Hierarchy and Interfacing for Indian Rail Ticketing Servers.”

The assignment asks for a simulation testbed modelling the memory subsystem of an Indian Rail ticketing server and evaluating it under simulated peak booking loads. It requires set-associative cache strategies, virtual-memory paging, floating-point fee processing, DMA storage access, cache hit ratios and execution cycles under stress loads.

### Mandatory functional requirements

1. **Workload generation:** Synthetic normal and peak booking traces; hot trains; seat-map data; repeated PNR enquiries; configurable request rate and locality.
2. **Cache:** Direct-mapped, set-associative and fully associative; configurable cache size, block size and associativity; LRU, FIFO and Random replacement; write-through and write-back.
3. **Memory hierarchy:** L1, L2 and main memory; hit ratio, miss ratio and full-hierarchy AMAT.
4. **Virtual memory:** Page table, TLB, address translation, page faults, FIFO and LRU page replacement.
5. **Floating point:** IEEE 754 single precision; fare, GST, Tatkal surcharge, refund and rounding-error comparison.
6. **I/O and DMA:** Programmed I/O, interrupt-driven I/O, DMA controller, burst and cycle-stealing; compare CPU/execution cycles.
7. **Parallel processing:** Concurrent booking threads or cores, cache contention and throughput.
8. **Metrics:** Hit/miss ratio, AMAT, CPI, total execution cycles, page-fault rate, TLB hit rate and CPU cycles saved by DMA.
9. **Hardware demonstrations:** CircuitVerse tag comparator, floating-point adder and DMA control; CPUlator assembly programs; optional Tinkercad interfacing.
10. **Exception handling:** Invalid configurations, invalid addresses, overflow and underflow.
11. **Interface:** Simple menu- or command-driven interface.

### Official deliverables and report

- Working simulator.
- Demonstration of system functionality.
- Report maximum 12 A4 pages.
- Individual contribution declaration.

Use this exact report order:
1. Cover Page
2. Abstract
3. Introduction
4. Problem Statement
5. Project Objectives
6. Methodology / Design
7. Implementation
8. Results & Discussion
9. Conclusion & Future Scope
10. References

Contribution table columns: Name, Role, Contribution, % Contribution, Signature.

### Official 40-mark rubric

Problem understanding 4; Design/methodology 4; Implementation (memory, I/O, arithmetic, parallelism) 6; Simulator functionality/integration 6; Innovation 3; Report quality 2; Demonstration 3; Viva 2; Technical contribution 4; Participation/teamwork 2; Understanding 2; Documentation contribution 2.

## 2. Existing implementation — verify before touching

The existing project is reported to contain:

```text
coa/
├── coa_sim/
│   ├── config.py
│   ├── workload.py
│   ├── cache.py
│   ├── vm.py
│   ├── fee.py
│   ├── io.py
│   ├── parallel.py
│   ├── experiments.py
│   ├── metrics.py
│   └── cli.py / __main__.py
├── tests/test_sim.py
├── docs/circuitverse.md
├── docs/cpulator/ [existing tag-comparator and DMA assembly files]
├── results/ [experiment_results.json and five PNG graphs]
└── README.md
```

The student previously reported 26/26 tests passing, experiment results and graphs generated, and working cache, VM/TLB, I/O/DMA, parallel and IEEE 754 experiments. A four-core shared-L2 contention penalty is reportedly modelled; cache-coherence protocols are not modelled. The two assembly files reportedly concern a tag comparator and DMA.

These are historical user-reported claims, NOT verified facts. Re-run tests and inspect actual source/output. Do not edit the core simulator unless a verified gap requires it.

Previously reported commands (confirm they work):
```bash
cd "/Users/gouseraza/Desktop/sem-3 stuff/PBL/coa"
.venv/bin/python -m coa_sim
.venv/bin/python -m coa_sim --experiment
.venv/bin/python -m unittest discover -s tests -v
```

If the path differs, discover the actual workspace. Do not assume filenames or folder contents.

## 3. Phase 0 — read-only audit

Before edits:
1. Print current directory and concise file tree.
2. Read README, `docs/circuitverse.md`, all CPUlator assembly files, config, workload generator, experiment runner, metrics and tests.
3. Inspect Git status and recent commits if initialized.
4. Identify Python version, virtual environment, dependencies and entry points.
5. Run existing tests and record actual output.
6. Run experiments only if safe; back up outputs or use a separate output directory if they overwrite files.
7. Inspect result JSON schema and graph files.
8. Compare every official requirement against implementation and evidence.

Return a matrix: Requirement | Status (Verified / Partial / Missing / Unverified) | Evidence | Next action.

**Stop after the audit and propose a safe plan. Do not edit until approved.**

## 4. Indian railway data strategy — normal and peak workloads

The assignment explicitly requires synthetic booking traces. Use public Indian railway information as contextual reference data where accessible and permitted, then generate request traces. Do not imply public timetable data is actual passenger booking history.

### 4.1 Candidate public sources

Inspect current availability, actual schema, licence/terms and attribution before use:

1. Government of India Open Government Data (OGD) — Indian Railways Train Time Table:
   https://data.gov.in/catalog/indian-railways-train-time-table

   The catalogue describes train-wise arrival/departure times, routes, distances, source and destination stations. Inspect its current resource/download/API details. Prefer an official downloadable resource or documented API.

2. Search OGD/data.gov.in for related station datasets. If an API key is required, do not invent one; document the registration step and use a permitted accessible download or fallback.

3. Optional third-party/research references:
   - https://github.com/prasenjit-27/Indian-Railway-Data
   - https://github.com/KoyenaChowdhury/RSTGCN
   - https://github.com/shwetankg07/railpull

   These are not official government APIs. Inspect provenance, licence, freshness and responsible-use notes. Do not crawl live services without checking terms and rate limits. Never scrape authenticated/private endpoints or bypass CAPTCHA/access controls.

4. Cache reference:
   - https://github.com/RVCE-ECE/Cache-Controller
   - https://github.com/Harshit-S1/Direct-Mapped-Cache-Design

   Inspect source and licence; use as learning references, not replacements for our required CircuitVerse artefacts.

5. Further references to inspect:
   - IEEE 754 FPU: https://github.com/dawsonjon/fpu
   - Floating-point adder: https://github.com/ninzzd/fp-adder-verilog
   - DMA controller: https://github.com/Rachith-H/DMA-controller-mini-project

For every repository, inspect README, actual code, licence, testbench, dependencies and compatibility. Do not copy blindly or claim third-party work as original. Verilog is not automatically a CircuitVerse visual project.

### 4.2 Privacy and provenance

- Do NOT seek or scrape real passenger names, phone numbers, payment details, credentials, real PNR records or private booking transactions.
- Do NOT automate IRCTC bookings, cancellations, payments, account access or protected enquiries.
- Do NOT claim generated events are actual IRCTC transactions.
- Do NOT label generated rows as fetched/observed.
- Use opaque generated identifiers such as `SIMPNR000001`, never real PNRs.
- Every record must carry provenance: source, retrieval date if fetched, generator version/seed if generated, and `record_origin`.
- Describe generated request traces honestly as synthetic workloads contextualized with public railway reference data.

### 4.3 Data ingestion

After audit and approval:
1. Discover the OGD resource's real schema.
2. Download only permitted public timetable/station resources.
3. Preserve the untouched source snapshot in `data/raw/`.
4. Normalize a copy into `data/processed/`.
5. Retain only fields actually present: train number/name, station code/name, route stops, scheduled times, distance, source/destination, etc.
6. Do not infer missing codes, timings or running days. Keep missing values null and document them.
7. Create `data/source_manifest.json` containing dataset name, publisher, source URL, actual resource/API used, timezone-aware retrieval timestamp, licence/terms URL and statement, SHA-256 checksum, schema version, row count, retained fields, gaps and limitations.
8. If official data cannot be accessed, report the failure. Use a clearly attributed generated Indian railway-like seed catalogue with provenance `synthetic_seed_data`; never fake a successful download.

### 4.4 Generate normal and peak workloads

Use the same base train/station catalogue and comparable event types for both scenarios.

Event types:
- `TRAIN_SEARCH`
- `ROUTE_LOOKUP`
- `SEAT_MAP_READ`
- `AVAILABILITY_CHECK`
- `PNR_STATUS_LOOKUP` (synthetic opaque IDs only)
- `BOOKING_WRITE`
- `FARE_CALCULATION`
- `REFUND_CALCULATION`
- `PAYMENT_STATUS_READ` (simulated only; no payment gateway)
- `PERSISTENCE_WRITE`

Possible event fields:
- `event_id`
- `timestamp_offset_ms`
- `scenario` (`normal` or `peak`)
- `request_type`
- `synthetic_pnr` when applicable
- `train_number`, `train_name` only if sourced or generated with explicit provenance
- `source_station_code`, `destination_station_code`
- `journey_date`
- `travel_class` (only valid values used by the data)
- `seat_map_segment` or synthetic memory-object key
- `fare_components` where applicable
- `read_or_write`
- `memory_address` or deterministic logical object identifier
- `locality_group`
- `record_origin`
- `generator_seed`

Do not include personal data.

### 4.5 Workload profiles

All parameters must be configurable, not hidden constants.

**Normal profile**
- Moderate request arrival rate and concurrency.
- Mixed reads/writes.
- Moderate locality.
- Several trains receive requests, with limited popular-train skew.

**Peak profile**
- Significantly higher arrival rate and concurrency than normal.
- Stronger hot-train skew.
- Repeated access to a small number of seat-map segments.
- Repeated synthetic PNR lookups.
- Burstier arrivals.
- More write pressure from booking events.

Record every parameter and seed. Ensure peak intensity/concurrency is greater by design. Do not assume peak load must lower cache hit ratio: high locality may increase hits even while concurrency, writes and queueing increase other costs. Let measured simulation results determine the outcome.

### 4.6 Dataset outputs

Use existing project conventions where possible. Suggested layout:

```text
data/
├── raw/
├── processed/
├── workloads/
│   ├── normal_bookings.jsonl
│   ├── peak_bookings.jsonl
│   ├── normal_bookings.csv
│   └── peak_bookings.csv
├── schemas/booking_event.schema.json
├── source_manifest.json
└── README.md
```

Prefer JSONL as canonical event format and CSV as an inspection/export format. Avoid unnecessary duplication.

Dataset README must explain source-backed fields, generated fields, normal/peak logic, seed/reproduction command, source/licence/attribution, privacy (no real passenger/PNR data) and limitations.

### 4.7 Dataset validation

Automated checks:
- schema validity;
- required event IDs non-null and unique;
- valid scenario labels;
- source-backed train/station references resolve to normalized catalogue;
- timestamp ordering or documented concurrency ordering;
- synthetic PNR IDs unique and clearly synthetic;
- required event types present or intentional proportions documented;
- peak request rate/concurrency greater than normal by configured design;
- same seed yields identical trace;
- no passenger-identifying fields.

Generate profile summaries: event count, event mix, request rate, concurrency, read/write ratio, hot-train concentration, locality settings, time span and seed.

## 5. Integrate the datasets into the existing simulator

Inspect current `workload.py` and `experiments.py`. Integrate via existing interfaces if sound; do not create duplicate engines.

Run normal and peak traces through the same selected configurations. Ensure:
- cache receives deterministic memory references from events;
- VM/TLB receives consistent address references;
- fee processor receives generated fare components;
- I/O model receives storage read/write events;
- parallel model receives request concurrency and shared workload;
- metrics are labelled by scenario and configuration.

Compare normal versus peak:
- L1/L2 hit and miss ratios;
- AMAT;
- simulated execution cycles;
- CPI and clearly defined instruction/request denominator;
- TLB hit rate and page-fault rate;
- PIO, interrupt-driven I/O and DMA CPU cycles;
- DMA cycles saved under stated assumptions;
- throughput and contention/stall metrics;
- fee rounding error and overflow/underflow counts.

Document formulas, assumptions, units and limitations. Never equate simulated cycles with real elapsed time or actual IRCTC server latency.

## 6. CircuitVerse — create three actual digital logic circuits

The assignment requires actual CircuitVerse hardware-level artefacts. Explanations or Python simulations alone do not fulfil this requirement.

Inspect `docs/circuitverse.md` and reuse valid work. Create a guide and retain actual CircuitVerse project links/IDs after the student creates/saves them. Never invent a project URL or claim it is saved without confirmation.

### Circuit 1 — Cache Tag Comparator

Goal: compare requested CPU tag with tag stored in selected cache line and generate hit/miss.

Recommended first design:
- 4-bit requested tag;
- 4-bit stored tag;
- valid-bit input;
- four XNOR gates;
- AND reduction of all four equality outputs;
- AND with valid bit gives `HIT`;
- invert `HIT` to obtain `MISS`.

Test:
1. requested `1010`, stored `1010`, valid=1 → hit.
2. requested `1010`, stored `1100`, valid=1 → miss.
3. requested `0000`, stored `0000`, valid=1 → hit.
4. requested `1111`, stored `0001`, valid=1 → miss.
5. requested `1010`, stored `1010`, valid=0 → miss.

Explain this is the tag-match portion, not a complete cache controller. Index selection and valid-bit storage can be optional extensions.

### Circuit 2 — Floating-Point Adder

Do not call an integer adder a complete IEEE 754 floating-point adder.

A true IEEE 754 single-precision adder needs:
- sign handling;
- exponent comparison;
- significand alignment with shifting;
- significand add/subtract;
- normalization;
- rounding (guard, round and sticky bits);
- overflow/underflow and special-case handling.

Inspect CircuitVerse capabilities and current guide. If full 32-bit implementation is impractical, create a clearly labelled educational datapath/block-level model:
- 32-bit format split into sign (1), exponent (8), fraction (23);
- exponent comparator;
- exponent difference;
- significand alignment concept;
- significand adder/subtractor;
- normalization/rounding block;
- output format and status indicators.

State precisely which blocks are functional and which are conceptual. Do not claim full IEEE 754 compliance unless all required operations are implemented and tested. If expected depth is unclear, ask rather than silently reducing scope. Keep Python fee simulation as arithmetic experiment if it performs genuine binary32 operations.

### Circuit 3 — DMA Control Block

Build a simplified DMA controller control circuit with visible inputs:
- `START`
- `DEVICE_READY`
- `TRANSFER_DONE`
- `RESET`
- optional `MODE` (burst/cycle-steal)

Possible outputs:
- `BUS_REQUEST`
- `BUS_GRANT` or grant input
- `MEM_READ`
- `MEM_WRITE`
- `DEVICE_READ` / `DEVICE_WRITE`
- `CPU_INTERRUPT`
- `BUS_RELEASE`
- `BUSY` / `DONE`

Use an FSM if supported. Suggested states: IDLE → REQUEST_BUS → TRANSFER → COMPLETE/INTERRUPT → IDLE.

Explain burst versus cycle-stealing. The circuit demonstrates control sequence; do not claim physical bus timing unless actually modelled.

Test reset, start, waiting for grant/ready, transfer, completion, interrupt/release, and next transfer.

### CircuitVerse evidence

For each circuit retain:
- actual project title and saved share URL;
- screenshot;
- input test cases;
- expected versus observed output;
- explanation and limitations.

Use labelled wires, grouped subcircuits and readable layout. Build one at a time, starting with cache tag comparator.

## 7. CPUlator — verify existing assembly, identify architecture first

Inspect both existing files in `docs/cpulator/`. Identify ISA from directives, registers, mnemonics and syntax. Do NOT assume LC-3 unless source proves it. CPUlator has multiple targets: choose only a compatible target. If it does not support the actual ISA, explain and ask before adapting or selecting another simulator.

For each program:
1. Read complete source.
2. Explain purpose and algorithm.
3. Identify architecture, registers, memory addresses, labels and expected outputs.
4. Inspect syntax/directives.
5. Load into correct target.
6. Assemble and record errors.
7. Execute step-by-step.
8. Inspect PC, registers, flags/condition codes and memory before/after.
9. Test normal, boundary and mismatch cases.
10. Compare actual output with expected output.
11. Fix only verified defects; preserve original copy.
12. Save source, test table, screenshots and notes.

### Tag comparator tests
Use same cases as CircuitVerse: equal tags with valid=1; unequal tags with valid=1; equal tags with valid=0; all-zero and all-one boundaries. Derive expected output from the actual program's output convention, not an assumption.

### DMA assembly tests
Inspect what the code really models. A CPU-driven memory-copy loop is a software transfer sequence, not a real DMA engine. If it models controller registers/control flow, document and verify source, destination, count and status.

Check source memory before execution, destination before/after, transfer size/count, completion status and zero-length/boundary cases if supported. Never claim hardware DMA or bus arbitration from a simple assembly copy loop.

Retain target/architecture, source, successful assembly output, execution screenshot, key registers, memory before/after, test case, expected/observed result and limitations.

## 8. GitHub references and reuse rules

Candidate repositories:
- https://github.com/RVCE-ECE/Cache-Controller
- https://github.com/Harshit-S1/Direct-Mapped-Cache-Design
- https://github.com/dawsonjon/fpu
- https://github.com/ninzzd/fp-adder-verilog
- https://github.com/Rachith-H/DMA-controller-mini-project

For each: confirm reachable; inspect README and source; inspect LICENSE; identify architecture/dependencies/testbench; verify feature; record reused concepts/files; preserve attribution. Do not blindly copy. Do not assume Verilog imports into CircuitVerse.

Preferred approach:
- Cache comparator: understand and implement a small comparator directly in CircuitVerse.
- FP adder: study IEEE 754 Verilog reference; create appropriately scoped CircuitVerse datapath and state implementation depth.
- DMA: study Verilog DMA controller and build a simplified control FSM in CircuitVerse.

## 9. Integration, reproducibility and testing

- Use one shared workload schema across cache, VM, fee, I/O and parallel modules.
- Use configurable normal/peak profiles and deterministic seeds.
- Save each run's configuration with results.
- Use unique output names/run directories; do not overwrite baseline evidence.
- Validate calculations with hand-worked examples.
- Add regression tests.
- Check graph labels, units and scenario names.
- Validate JSON and provenance.
- Handle malformed/missing fields gracefully; report invalid-record counts and reasons.

Suggested artefacts only if consistent with existing structure:
```text
data/
├── raw/
├── processed/
├── workloads/
├── schemas/
├── source_manifest.json
└── README.md
docs/
├── circuitverse/
├── cpulator/
└── references/THIRD_PARTY_REFERENCES.md
results/
└── [new uniquely named run directories]
```

## 10. Report and presentation evidence

Report maximum 12 A4 pages, exact official section order. Use actual outputs and evidence:
- architecture diagram;
- data provenance and normal/peak workload profiles;
- cache hierarchy/mapping;
- VM/TLB flow;
- IEEE 754 fee method;
- I/O and DMA comparison;
- parallelism model and limitations;
- CircuitVerse screenshots/test cases;
- CPUlator source/execution evidence;
- actual results tables/graphs;
- limitations and future work.

Never describe generated requests as actual passenger bookings. State accurately that they are reproducible synthetic request traces contextualized with public railway reference data.

Do not invent team names, roles, contribution percentages, signatures, faculty approvals, measurements, evidence or citations. Ask the student for missing team details.

Presentation flow:
1. Problem and motivation.
2. System architecture.
3. Workload/data provenance.
4. Simulator modules.
5. Normal-versus-peak results.
6. Hardware/assembly artefacts.
7. Limitations and conclusion.

Prepare viva questions from actual implementation: AMAT, hit/miss, TLB, page faults, IEEE 754, DMA, CPU cycles, parallel contention, speedup and model assumptions.

## 11. Approved work sequence

After audit approval:
1. Validate existing simulator/tests.
2. Inspect workload schema and saved experiments.
3. Establish public data source, licence and provenance.
4. Normalize public train/station data or document why unavailable.
5. Generate normal and peak booking traces.
6. Add dataset validation and profile summaries.
7. Integrate both traces into existing simulator.
8. Run comparable experiments and save outputs separately.
9. Build/test CircuitVerse cache tag comparator.
10. Build/test CircuitVerse FP adder datapath.
11. Build/test CircuitVerse DMA control block.
12. Verify existing assembly programs with compatible CPUlator target.
13. Complete evidence and attribution.
14. Run full regression and prepare report/presentation/viva.

After every phase report changes, exact files, commands, actual test output, evidence, unresolved issues and next proposed phase. Stop for approval at milestones.

## 12. First instruction

**Start with Phase 0 only: perform a read-only audit of the existing `coa/` project.** Read the official assignment PDF if available. Inspect simulator, tests, `docs/circuitverse.md`, CPUlator files, results and Git status. Return a requirement/evidence matrix and a phased plan for public railway reference data, normal/peak workload generation, CircuitVerse circuits and CPUlator verification.

Do not modify, create, delete, move, rename, install or download anything during this first audit. Wait for student approval.
