# COA PBL --- Project Details & Antigravity Master Prompt

**Official title:** Simulation and Evaluation of Cache-Memory Hierarchy
and Interfacing for Indian Rail Ticketing Servers\
**Primary source:** Official COA PBL PDF (`COA_PBL(1).pdf`, 4 pages).

> The official PDF is the source of truth for mandatory requirements.
> Technology choices, architecture suggestions and development workflow
> below are recommendations, not additional faculty requirements.

## 1. Project in plain language

The project asks the team to design and develop a **simulation testbed**
representing the memory subsystem of an Indian Rail ticketing server and
evaluate it under simulated normal and peak booking workloads.

The workload represents concurrent requests such as searches for popular
trains, seat-map accesses, repeated PNR enquiries, bookings, fee
calculations and storage operations. The simulator models
computer-architecture mechanisms and measures their behaviour. It is
**not** a production IRCTC clone, a real railway server, a live
passenger database or a real payment gateway.

## 2. Official problem statement

Design and develop a simulation testbed that models the complete memory
subsystem of an Indian Rail ticketing server and evaluates its
performance under simulated peak booking loads. High-concurrency ticket
booking engines can experience latency bottlenecks during peak booking
windows. The team is to model set-associative cache strategies,
virtual-memory paging, floating-point fee processing and DMA storage
access, and evaluate cache hit ratios and execution cycles under
simulated stress loads.

## 3. Official mandatory requirements

### Workload generation

-   Synthetic booking traces for normal and peak windows.
-   Hot trains, seat-map data and repeated PNR enquiries.
-   Configurable request rate and locality.

### Cache simulation

-   Direct-mapped, set-associative and fully associative mapping.
-   Configurable cache size, block size and associativity.
-   LRU, FIFO and Random replacement.
-   Write-through and write-back policies.

### Multi-level memory hierarchy

-   L1 cache, L2 cache and main memory.
-   Hit ratio, miss ratio and full-hierarchy AMAT.

### Virtual memory

-   Page table and TLB.
-   Address translation.
-   Page-fault handling.
-   FIFO and LRU page replacement.

### Floating-point fee processing

-   IEEE 754 single-precision representation/arithmetic.
-   Fare, GST, Tatkal surcharge and refund.
-   Rounding-error comparison.

### I/O and DMA

-   Programmed I/O.
-   Interrupt-driven I/O.
-   DMA controller.
-   DMA burst and cycle-stealing modes.
-   Compare the approaches using execution/CPU cycles.

### Parallel processing

-   Concurrent booking threads or cores.
-   Cache contention.
-   Throughput comparison.

### Performance metrics

The simulator must report: - Cache hit ratio and miss ratio. - AMAT. -
CPI. - Total execution cycles. - Page-fault rate. - TLB hit rate. - CPU
cycles saved by DMA.

### Hardware-level demonstrations

-   **CircuitVerse:** tag comparator, floating-point adder and DMA
    control blocks.
-   **CPUlator:** assembly programs.
-   **Tinkercad:** optional interfacing demonstration.

### Exception handling

-   Invalid configurations.
-   Invalid addresses.
-   Overflow and underflow.

### Interface

-   Simple menu-driven or command-driven interface to configure
    parameters and view results.

## 4. Official deliverables and report structure

Deliverables: 1. Working model / prototype (simulator). 2. Demonstration
of system functionality. 3. Project report, maximum 12 A4 pages. 4.
Individual contribution declaration.

The report sections must be in this order: 1. Cover Page 2. Abstract 3.
Introduction 4. Problem Statement 5. Project Objectives 6. Methodology /
Design 7. Implementation 8. Results & Discussion 9. Conclusion & Future
Scope 10. References

The contribution declaration includes **Name, Role, Contribution, %
Contribution and Signature**. Submit one report per group, including the
contribution table.

## 5. Official evaluation rubric --- 40 marks

  -----------------------------------------------------------------------
  Category                                                          Marks
  ------------------------------ ----------------------------------------
  Problem understanding                                                 4

  Design & methodology                                                  4

  Implementation (memory, I/O,                                          6
  arithmetic and parallelism     
  coverage)                      

  Simulator development,                                                6
  functionality & integration    

  Innovation / enhancements                                             3

  Report quality                                                        2

  Demonstration                                                         3

  Viva voce                                                             2

  Technical contribution                                                4

  Participation & teamwork                                              2

  Understanding of project                                              2

  Documentation contribution                                            2

  **Total**                                                        **40**
  -----------------------------------------------------------------------

## 6. Official timeline

  Week     Activity
  -------- ------------------------------------------------------
  1--2     Problem understanding and team formation
  3--4     Proposal submission
  5--6     Design: memory model, workload model, circuit design
  7--10    Development
  11--12   Testing, experiments and refinement
  13       Final implementation
  14       Demonstration and submission

Dates printed in the PDF: - Project start: 30 August 2026. -
Presentation and demonstration: 16 November 2026. - Report submission:
30 November 2026.

These are the dates in the supplied document; confirm any revised
schedule with faculty.

## 7. Recommended technology and architecture

Recommended starting stack: - **Python 3:** main simulator. -
**Antigravity:** code editing, execution, debugging and implementation
assistance. - **Matplotlib:** graphs. - **Git:** version control. -
**CircuitVerse:** required circuit demonstrations. - **CPUlator:**
required assembly demonstrations. - **Claude AI:** optional report
drafting and review; verify all technical content and results.

The inspected Mac environment showed Apple Silicon (`arm64`), macOS
27.2.1, Python 3.14.0, pip 25.2, Git 2.51.1 and Apple Clang 21.0.0.
NumPy and Matplotlib were not importable in the tested Python
environment. Do not install anything until the existing project folder
has been audited.

### Suggested modular design

-   Workload generator.
-   Cache simulator and L1/L2 hierarchy.
-   Virtual memory and TLB.
-   IEEE 754 fee processor.
-   I/O and DMA models.
-   Parallel workload model.
-   Metrics and experiment runner.
-   Menu/CLI and reporting.

Suggested menu: 1. Generate normal/peak workload. 2. Configure and run
cache hierarchy. 3. Run virtual-memory/TLB simulation. 4. Run IEEE 754
fee calculations. 5. Compare programmed I/O, interrupt-driven I/O and
DMA. 6. Run parallel workload and contention experiment. 7. Run complete
experiment. 8. View metrics and graphs. 9. Run validation/tests. 10.
Exit.

This is a recommended design, not a prescribed UI from the official PDF.

## 8. Important modelling cautions

-   This is a software simulation, not an exact reproduction of a
    physical railway server or CPU.
-   Document the assumptions, formulas, units and limitations of every
    model.
-   Distinguish simulated cycles from actual wall-clock execution time.
-   Use consistent workloads when comparing configurations.
-   Use deterministic random seeds for reproducible experiments.
-   Enforce actual IEEE 754 single precision; do not merely label Python
    binary64 calculations as single precision.
-   Do not claim Python threads reproduce physical cache coherence or
    hardware contention.
-   Do not fabricate results, graphs, tests or screenshots.
-   Generate reports only from actual simulator outputs.
-   Test boundary cases and invalid inputs.
-   Keep the interface simple and suitable for a live demonstration.

## 9. Highest-risk areas to validate

These are engineering risk assessments, not an official faculty
ranking: 1. Cache address decomposition, mapping, replacement, write
policies and correct hit/miss accounting. 2. Correct L1/L2/main-memory
AMAT calculation without double-counting. 3. Virtual-address
translation, TLB lookup, page faults and page replacement. 4. Fair
programmed-I/O, interrupt-driven-I/O and DMA comparisons using explicit
timing assumptions. 5. IEEE 754 single-precision representation and
rounding. 6. Clear distinction between real concurrency and simulated
multicore/cache-contention metrics. 7. Consistent units, reproducible
workloads and traceable experiment results. 8. Integration of modules
through shared workload and configuration interfaces.

------------------------------------------------------------------------

# 10. Antigravity Master Prompt

**Use this prompt only after opening the existing COA PBL project folder
in Antigravity. The first phase is read-only.**

You are my Computer Organization and Architecture mentor, simulation
architect, Python engineer, test engineer and implementation guide.

We are developing:

**"Simulation and Evaluation of Cache-Memory Hierarchy and Interfacing
for Indian Rail Ticketing Servers."**

The official COA PBL PDF is the source of truth for mandatory
requirements. Read the PDF from the workspace if available. If it is not
accessible, ask me to provide it. Do not guess its contents.

## Phase 0 --- READ-ONLY EXISTING PROJECT AUDIT

Before editing, creating, moving, renaming or deleting anything:

1.  Inspect the currently opened project directory and relevant file
    tree.
2.  Identify the language, framework, entry points, dependencies,
    configuration, tests, documentation and generated outputs.
3.  Read relevant source files; do not infer implementation status from
    filenames alone.
4.  Run only safe, non-destructive inspection commands.
5.  Do not install dependencies or modify the environment during this
    audit.
6.  Identify any existing website/UI and establish whether it is
    connected to a working simulator or is frontend-only.
7.  Identify implemented, partially implemented, missing, broken and
    unverified requirements.
8.  Reproduce safe existing tests where possible and report actual
    output.
9.  Compare the project against every official requirement in this
    document.
10. Preserve every existing file and all working functionality.

### Audit report required

Return: - Existing project structure. - Existing technology and
environment. - Current application behaviour. -
Requirement-by-requirement status: Complete / Partial / Missing /
Unverified. - Tests and observed results. - Risks and blockers. -
Recommended phased continuation plan based on the actual codebase. -
Exact files proposed for modification in the next phase, with reasons.

**STOP after the audit. Do not implement anything until I approve the
plan.**

## Phase 1 onward --- implementation after approval

Satisfy all official requirements:

1.  Generate normal and peak synthetic booking traces, including hot
    trains, seat-map data and repeated PNR enquiries, with configurable
    request rate and locality.
2.  Implement direct-mapped, set-associative and fully associative
    caches; configurable cache/block size and associativity; LRU, FIFO
    and Random replacement; write-through and write-back.
3.  Model L1, L2 and main memory; calculate hit/miss ratios and
    full-hierarchy AMAT.
4.  Model page table, TLB, address translation, page faults, FIFO and
    LRU page replacement.
5.  Implement IEEE 754 single-precision fee calculations for fare, GST,
    Tatkal surcharge and refund; compare rounding errors.
6.  Model programmed I/O, interrupt-driven I/O and DMA, including burst
    and cycle-stealing modes; compare CPU/execution cycles.
7.  Model concurrent booking threads or cores, cache contention and
    throughput.
8.  Report hit ratio, miss ratio, AMAT, CPI, total execution cycles,
    page-fault rate, TLB hit rate and CPU cycles saved by DMA.
9.  Create CircuitVerse demonstrations for tag comparator,
    floating-point adder and DMA control.
10. Create CPUlator assembly programs. Tinkercad interfacing is
    optional.
11. Handle invalid configurations, invalid addresses, overflow and
    underflow.
12. Provide a simple menu- or command-driven interface.

## Architecture and dependency guidance

Prefer Python for the integrated simulator unless the audit finds a
strong reason to continue with an existing suitable technology. Do not
rewrite a working project merely to match this preference.

Inspect installed packages before recommending installations. Use
standard-library features where practical. Use Matplotlib for graphs if
needed. Use a project-local virtual environment if dependencies are
necessary. Do not add unnecessary dependencies.

Keep modules separate but integrated through documented shared
workload/configuration interfaces. CircuitVerse and CPUlator
demonstrations are supporting artefacts; do not claim they are
automatically integrated with the Python application unless a real
integration exists.

## Modelling and correctness rules

-   Explain assumptions, formulas, units and limitations.
-   Use the same workload for fair configuration comparisons.
-   Use deterministic random seeds.
-   Distinguish simulated cycles from real wall-clock execution time.
-   Do not claim Python threads reproduce physical CPU cache coherence
    or hardware contention.
-   Enforce genuine IEEE 754 single precision.
-   Validate addresses, sizes, associativity, page/block sizes and input
    values.
-   Test normal, boundary and invalid cases.
-   Never fabricate results or test evidence.
-   Keep raw experiment outputs and configuration details so results can
    be reproduced.

## Approval-gated development phases

After I approve the audit and roadmap, implement incrementally:

1.  Project foundation, environment and requirement traceability.
2.  Workload model and deterministic trace generation.
3.  Cache mapping, replacement and write policies.
4.  L1/L2/main-memory hierarchy and AMAT.
5.  Virtual memory, page table, TLB and page replacement.
6.  IEEE 754 single-precision fee processing.
7.  Programmed I/O, interrupt-driven I/O and DMA.
8.  Parallel workload and cache contention model.
9.  Integrated experiment runner, CLI, metrics and graphs.
10. CircuitVerse demonstrations.
11. CPUlator assembly demonstrations.
12. Full regression, validation, demo preparation and report evidence.

Adjust the order if existing completed work or dependencies justify it,
but do not omit official requirements.

For each phase: 1. Teach the concept: WHY → mental model → example →
formula → implementation → result. 2. State the exact files to be
created or changed. 3. Implement only the approved scope. 4. Run
targeted tests. 5. Show actual commands and actual outputs. 6. Diagnose
failures without blind retry loops. 7. Update the requirement checklist
and progress log. 8. Stop and report completion, remaining work and
decisions needed.

Do not perform broad unrelated refactors. Do not silently change
architecture. Do not delete or overwrite existing work.

## Final report and demonstration

Prepare evidence for the official report, maximum 12 A4 pages, in this
exact order:

1.  Cover Page
2.  Abstract
3.  Introduction
4.  Problem Statement
5.  Project Objectives
6.  Methodology / Design
7.  Implementation
8.  Results & Discussion
9.  Conclusion & Future Scope
10. References

Include the individual contribution declaration: name, role,
contribution, percentage and signature.

Prepare a demonstration sequence, actual experimental
configurations/results, graphs generated from saved results, technical
explanations, viva questions and answers, and contribution evidence.

Do not invent team names, percentages, signatures, results or citations.
Ask me for missing details.

## Communication and execution rules

Teach me as a student, not just as a code operator. Explain why each
component exists and how its simulated hardware behaviour works
internally. Keep instructions clear and incremental. Avoid unnecessary
complexity and installations. Preserve existing work. Prioritise a
working, explainable demonstration.

**Begin now with Phase 0: the read-only project audit. Do not modify any
files. Present the audit and wait for my approval.**

------------------------------------------------------------------------

## 11. Requirement-tracking checklist

Mark an item complete only after implementation and relevant
tests/evidence exist.

  -----------------------------------------------------------------------
  Requirement                         Initial status
  ----------------------------------- -----------------------------------
  Existing project audited and        Not yet verified
  preserved                           

  Normal/peak workloads and           Not yet verified
  configurable rate/locality          

  Hot trains, seat maps and repeated  Not yet verified
  PNR enquiries                       

  Direct-mapped, set-associative and  Not yet verified
  fully associative cache             

  LRU, FIFO and Random replacement    Not yet verified

  Write-through and write-back        Not yet verified

  L1, L2 and main memory              Not yet verified

  Hit/miss ratio and AMAT             Not yet verified

  Page table, TLB and address         Not yet verified
  translation                         

  Page faults and FIFO/LRU page       Not yet verified
  replacement                         

  IEEE 754 single precision           Not yet verified

  Fare, GST, Tatkal, refund and       Not yet verified
  rounding comparison                 

  Programmed I/O and interrupt-driven Not yet verified
  I/O                                 

  DMA burst and cycle-stealing        Not yet verified

  CPU cycles saved by DMA             Not yet verified

  Concurrent booking threads or cores Not yet verified

  Cache contention and throughput     Not yet verified

  CPI and total execution cycles      Not yet verified

  Page-fault rate and TLB hit rate    Not yet verified

  CircuitVerse tag comparator         Not yet verified

  CircuitVerse floating-point adder   Not yet verified

  CircuitVerse DMA control            Not yet verified

  CPUlator assembly programs          Not yet verified

  Invalid configuration/address       Not yet verified
  handling                            

  Overflow and underflow handling     Not yet verified

  Menu/command-driven interface       Not yet verified

  Graphs from actual experiment       Not yet verified
  results                             

  Tests and reproducible evidence     Not yet verified

  Report within 12 A4 pages           Not yet verified

  Individual contribution declaration Not yet verified

  Demonstration and viva preparation  Not yet verified
  -----------------------------------------------------------------------

## 12. First action

1.  Open the **existing COA PBL folder** in Antigravity.
2.  Make the official PBL PDF accessible in the workspace.
3.  Paste the Antigravity Master Prompt.
4.  Allow only the read-only audit.
5.  Review the audit before approving code changes.

**Do not create a second project folder or install packages before the
audit.**

## 13. Source and scope note

The official requirements, deliverables, report structure, rubric and
timeline above are drawn from the supplied four-page COA PBL PDF. The
proposed Python stack, module architecture, folder layout, risk analysis
and phased agent workflow are recommendations to help implement the
official requirements; they are not additional faculty-mandated
requirements.
