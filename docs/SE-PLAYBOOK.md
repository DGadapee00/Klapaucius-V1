# Klapaucius V1 — Systems Engineering Playbook

A one-page, student-sized version of the [NASA Systems Engineering Handbook](references/NASA_SP-2016-6105_Rev2_Systems_Engineering_Handbook.pdf). Work from this page; open the handbook only for the sections listed at the bottom.

## The job

Systems engineering owns three things: **requirements**, **budgets**, and **interfaces**. Subsystem leads own their designs. Most CubeSats fail at the seams between subsystems, not inside them.

## Phases and reviews

| Phase | Question | Ends with |
|---|---|---|
| Concept | What are we building, and is it feasible? | **SRR** — System Requirements Review |
| Preliminary design | Rough design of every subsystem; do the budgets close? | **PDR** — Preliminary Design Review |
| Final design and build | Detailed design, then fabrication | **CDR** — Critical Design Review |
| Integration and test | Put it together and prove it meets the requirements | **TRR** — Test Readiness Review |

A review passes when its "frozen" items below exist and the team agrees they are right.

## What gets frozen, and when

| Review | Frozen (baselined) |
|---|---|
| SRR | Mission objective, concept of operations, system requirements |
| PDR | Block diagram, interface documents (ICDs), mass / power / data / link budgets, risk list |
| CDR | Schematics, CAD, test plans, verification matrix |
| TRR | Built hardware, test procedures |

- **Draft** — anyone edits freely.
- **Frozen (baseline)** — changes need a change request.
- **Change control rule** — anything that touches a budget or an interface needs sign-off from the systems lead and every affected subsystem owner. Changes inside one subsystem are that owner's call.

## Core documents

1. **Mission objective and ConOps** — what the satellite must do, and a day in its life.
2. **Requirements** — each has an ID, a parent, one "shall" statement, and a verification method (test, analysis, inspection, or demonstration).
3. **Product breakdown** — subsystems and parts, each with one owner.
4. **Budgets** — mass, power, data, link; track allocation vs. current estimate, and hold margin (about 20–30% early, shrinking toward the end).
5. **Interfaces** — N² diagram plus one ICD per interface (connector, pinout, voltage, protocol, mounting), signed by both owners.
6. **Risk register** — likelihood × consequence (5×5), with an owner and a mitigation; review the top 5 weekly.
7. **Verification matrix** — every requirement mapped to how it is proven, with a link to the evidence.

## Day-to-day

- Every GitHub issue is tagged with the requirement ID or interface it serves.
- Weekly: subsystem status, budget changes, open interfaces, top risks.
- Build a **FlatSat** (all boards wired together on a bench, running real flight software) as early as possible.
- **Test like you fly** — test the configuration you would actually fly.
- Design as if it will fly: CubeSat Design Specification dimensions, inhibits, documentation.

## Handbook sections worth reading

Page numbers are the handbook's printed numbers; the PDF page is about 13 higher.

| Topic | Section | Page |
|---|---|---|
| Writing requirements | 4.2 Technical Requirements Definition | 63 |
| **Requirement checklist (best few pages in the book)** | Appendix C | 236 |
| Integration | 5.2 Product Integration | 97 |
| Verification | 5.3 Product Verification | 103 |
| Verification matrix template | Appendix D | 240 |
| Interfaces | 6.3 Interface Management | 156 |
| Interface document outline | Appendix L | 284 |
| Risk | 6.4 Technical Risk Management | 160 |
| Change control | 6.5 Configuration Management | 167 |
| ConOps outline | Appendix S | 301 |
| Cutting the process down to size | 3.11 Tailoring | 39 |

**Safe to skip:** 3.1–3.2 and 3.10 (program management and federal budgeting), 2.6–2.7, 6.6, and Appendices G, J, K, M, P, R. Use Appendices A and B (acronyms, glossary) only as a lookup.
