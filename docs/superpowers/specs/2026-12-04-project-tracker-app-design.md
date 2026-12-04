# Klapaucius V1 Project Tracker App — Design

Date: 2026-12-04
Status: Draft for approval

## Intent

The team tracks the project in a Claude Sheet: the [Klapaucius V1 Project Tracker](https://claude.ai/artifact/R267hCXntkgy2kePJooYAJ), 13 tabs at revision 12. This app **replaces that Sheet**.

The reason, in the team's words: *"to help us track what we're doing and keep everything up to date when things go south or otherwise."*

The Sheet already recalculates numbers. What it can't do is say **what else a change affects**, or record **why** something changed. For example, the 18650 cell (P-07) is out of stock. If the team swaps it:

- Mass and cost totals update. The Sheet does this today.
- Nothing flags that EPS-1 (power to the torquers), the EPS→OBC and EPS→ADCS power interfaces (IF-01, IF-02), the battery-capacity input to the energy budget, or risk R-05 need a second look.
- Nothing records that the part changed, when, or why.

The app fixes this with three things, plus the rules from the [SE playbook](../../SE-PLAYBOOK.md) on top:

1. **Everything links.** Parts, requirements, interfaces, risks, budget inputs and verification evidence point at what they affect.
2. **Every change is logged:** what changed, when, by whom, and why.
3. **Changes ripple.** Editing an item flags every item linked to it as **needs review**. The flag stays on a review list until someone checks the item and clears it.

## Goals

- Replace all 13 Sheet tabs with no loss of data or calculations.
- Enforce the playbook's rules: lifecycle states, freeze at reviews, change control with sign-offs, and requirement-writing rules.
- Show the impact of any change: needs-review flags plus a "what does this affect" view on every item.
- Keep a full change history.
- Keep the repo's CSV snapshots up to date: `docs/requirements/requirements.csv` and `software-stack.csv`, in their existing column formats.

## Non-goals (for now)

- Hosting, logins and permissions. **One operator runs it locally.** A sign-off is a record of who approved and when, entered by the operator, not an authenticated approval.
- Storing CAD, schematics or test reports. The app holds **links** to them (Onshape, GitHub, Drive).
- Email or chat notifications, Gantt charts, purchasing integrations, mobile layout and Excel export.
- Teamcenter's vocabulary. The app uses the playbook's terms.

## Anti-goals (would make it a failure even if it works)

- **Slower than the Sheet for routine edits.** Updating a part's price or status must take about as long as editing a Sheet row.
- **Noisy flags.** If every edit flags half the project, people stop reading the list.
- **Blocking drafting.** Draft items are edited freely. Rules bite only on frozen items and at review gates.
- **Data the team can't get out.** The data must always be exportable to plain files in the repo.

## Constraints

- Python and Django, matching the team's Python tooling (Skyfield, Basilisk, link budgets). Python 3.12+ (this machine has 3.13).
- Runs on a laptop with `python manage.py runserver`. SQLite. No other services.
- The code lives in this repo under `tracker/`.
- The current Sheet values are the source of truth for the import (see Migration).

## Approaches considered

| Approach | Trade-off | Outcome |
|---|---|---|
| **Django + SQLite, local** | Rules live in the data model, so they apply on every screen. The admin gives free CRUD for maintenance. Real logins come built in if it's ever hosted. A few weeks of work. | **Chosen** |
| FastAPI + React | Slicker spreadsheet-like UI, but 2–3× the code and a JS toolchain to maintain. | Rejected |
| claude.ai artifact with a database | Nothing to install, but rules run only in browser code and the data lives outside the repo. | Rejected |
| CSV/Excel in GitHub, with CI checks and PR sign-offs | Cheapest, and gives real multi-person sign-off. But a PR per edit is friction for one operator, and ripple flags are awkward to build from CSVs. `.xlsx` can't be diffed or merged. | Rejected after discussion |

The user picked Django after weighing it against the Excel + GitHub option.

## What the app holds

Each Sheet tab becomes one or more tables. Unless noted, columns match the Sheet's.

| Sheet tab | App model(s) | Notes |
|---|---|---|
| Team | `Role` (role name, person name, responsibilities, contact) | 7 roles today; names are blank. Owners elsewhere point at a Role. |
| Subsystems | `Subsystem` (name, lead → Role, status, scope, notes, requirement ID prefixes, `is_flight`) | Cost, mass and counts are computed, not stored. `is_flight=False` for Test equipment and Ground station: no mass allocation. |
| Mission | `MissionItem` (label, description, order) | Objective, ConOps steps 1–6, assumptions, constraints, out of scope. |
| Requirements | `Requirement` | All 11 columns. `Traced from` becomes parent links (many-to-many, since FSW-1 has two parents). |
| Parts | `Part` | All 13 columns. Total cost and flight mass are computed. |
| Interfaces | `Interface` | From/To point at `Subsystem`; owners point at `Role`. The N² matrix is computed. |
| Risks | `Risk` | Score is computed (likelihood × consequence). |
| Budgets — inputs | `Parameter` (key, label, value, unit, note, source part) | Form factor, cost budget, battery capacity/voltage, depth of discharge, regulator efficiency, LoRa throughput. |
| Budgets — mass | `Subsystem.mass_allocation_g` | Estimates come from Parts. |
| Budgets — power by mode | `PowerLoad` (component, subsystem, idle/detumble/downlink mW, note, optional formula key) | The torquer detumble power is computed from the calculator. |
| Budgets — energy per run | `ModePhase` (mode, duration min, note) | Power comes from the power budget. |
| Budgets — data | `DataSource` (source, channels, bits, rate Hz, note) | |
| Budgets — cost | computed from Parts and Subsystems | |
| Calculators | `Parameter` rows grouped as Torquer, Detumble and Cage inputs | Outputs are computed in Python. Each formula is ported exactly from the Sheet. |
| Schedule | `Milestone` (name, target date, entry criteria, status, notes, `review` = SRR/PDR/CDR/TRR or none) | |
| Software | `SoftwareTool` (phase, tool, owner, status, cost, purpose, notes) | Columns match `software-stack.csv`. |
| Resources | `Resource` (title, URL, use it for, type) | |
| Dashboard | a computed page | Same 20 figures as the Sheet, plus needs-review, rule warnings and open change requests. |

New tables with no Sheet equivalent:

- `Link`: a typed link between any two tracked items (see Links).
- `ChangeEntry`: the change log.
- `ReviewFlag`: a needs-review flag.
- `ChangeRequest` and `SignOff`: change control.
- `Baseline`: the snapshot taken when a review freezes items.
- `Evidence`: a link to a test report or analysis, attached to a requirement.

"Tracked items" are Requirement, Part, Interface, Risk, Parameter, PowerLoad, ModePhase, DataSource, Subsystem (its allocation), MissionItem and Milestone. Role, SoftwareTool and Resource are logged but take no part in links or flags.

## Links

Some links come **from fields**, and the app derives them without the user creating anything:

- Requirement → its parent requirements.
- Part → its subsystem.
- Interface → its From and To subsystems.
- Risk → its subsystem.
- Parameter → its source part (e.g. battery capacity → P-07).
- Computed values → their inputs (e.g. the detumble estimate depends on spacecraft mass, which depends on parts).

The user adds others by hand, each with a kind:

| Kind | Example |
|---|---|
| satisfies | Part P-01 (RM3100) satisfies SYS-F1 |
| constrains | Interface IF-08 constrains FSW-1 |
| mitigates | FSW-1 mitigates risk R-01 |
| affects | Part P-07 affects risk R-05 |
| verifies | Evidence verifies MIS-1 |

The seed also includes hand links the Sheet only implies, so the motivating example works on day one. These are the starting set; the builder adds any others that are just as plain:

- Parts **implement** interfaces:
  - P-07, P-09 → IF-01
  - P-07 → IF-02
  - P-03 → IF-02, IF-05
  - P-01 → IF-03
  - P-02 → IF-04
  - P-06 → IF-01, IF-03, IF-04, IF-05, IF-06, IF-07
  - P-10 → IF-07
  - P-11 → IF-06, IF-10
  - P-15 → IF-10
  - P-05 → IF-05, IF-08
  - P-12 → IF-09, IF-12
  - P-17, P-18, P-19, P-22 → IF-11
  - P-23 → IF-12
- Parts **satisfy** requirements:
  - P-01 → SYS-F1, SYS-P1
  - P-03, P-05 → SYS-F2, SYS-P2
  - P-07, P-08, P-09 → EPS-1
- P-07 and P-20 **affect** R-05 (out of stock). P-07 affects R-07.
- IF-08 **constrains** FSW-1. FSW-1 **mitigates** R-01.
- The battery capacity and voltage parameters take P-07 as their source.

("Implements" is one more link kind beside those in the table above.)

**The acceptance test for the ripple** is the motivating example. Change P-07's unit mass or item name. EPS-1, IF-01, IF-02, the battery-capacity and battery-voltage parameters, R-05, R-07 and the EPS subsystem must each get a flag, and nothing else may.

Every item's page shows **upstream** (what it comes from) and **downstream** (what depends on it), and the user can add or remove a link from that page. Links found in the Sheet's text become real links on import: "Drives requirement FSW-1" on IF-08, "Field uniformity is risk R-04" on IF-11, "see risk R-02" on P-23, "P-07" as the battery-capacity source, "Pairs with P-11" on P-15, and so on.

## Needs-review flags (the ripple)

- When a tracked item is saved and a **significant field** changed, every item linked to it, in **either direction**, gets a `ReviewFlag`. The flag records the change, the changed item, and a plain sentence such as "P-07 unit mass changed 46 → 48 g".
- Significant fields are defined per model. Example: a part's mass, cost, quantity, item name, subsystem or status counts. A part's notes or link do not. This keeps the flags quiet.
- Flags go only to **tracked items that are linked directly**. Subsystem nodes receive flags but **never pass them on**, so one part edit doesn't flag everything in its subsystem. Computed values are not link endpoints at all; their "depends on" chain is shown on the item page for understanding only.
- Flags go **one hop only**. If the reviewer then edits the flagged item, that edit flags its own neighbours. So a real ripple spreads, and a non-event stops at the first check.
- Computed numbers (totals, margins, calculator outputs) are never flagged, because they are always current. Instead, the dashboard shows **rule warnings** when a computed number crosses a threshold:
  - mass margin below 20%
  - cost above budget
  - energy margin below 20%
  - torquer current above the DRV8833's 1.2 A per channel
  - cage current above the DRV8871's 2 A default
  - cage power above the supply rating
  - downlink time per run longer than the downlink phase

  Thresholds are `Parameter` rows, so the team can change them.
- Clearing a flag takes one click, with an optional note: "checked, no change needed" or "updated". Cleared flags stay in the item's history.
- A needs-review list (on the dashboard and on its own page) groups open flags by item and by owner.

## Change log

- Every create, edit and delete of any model is recorded: timestamp, operator name, item, field-by-field old → new values, and a reason.
- The operator name is set once per session, from a picker of Role names or typed. It defaults to the last one used.
- **Reason is required** when editing a Frozen item, and optional otherwise. The edit form always shows the reason box.
- Every item has a History tab. A global Change log page can be filtered by item type, subsystem, date and change request.
- Deletes are soft for tracked items: the item is hidden and kept, so **IDs are never reused** (a playbook rule).

## Lifecycle, freezing and change control

### States

| Item | States | Meaning |
|---|---|---|
| Requirement | Draft → Frozen → Verified | As in the register. Verified needs at least one Evidence link. |
| Interface | Open → Agreed → Changed → Agreed | **Agree** records a sign-off from both owner roles (the playbook's "signed by both owners") and freezes it. Editing an Agreed interface needs a change request. While that change request is Approved, the interface shows **Changed** and its listed fields are editable. Marking the change request Implemented returns it to **Agreed** automatically, because the change request's sign-offs already include both owners. |
| Budget allocations, mass allocations, risk list, MissionItem | Draft → Frozen | |
| Part | Not frozen; its status (Candidate … Built) is purchasing status | A part change still ripples through links. |

### What freezing locks

Freezing locks a model's **controlled fields**, not the whole row. Working fields stay editable without a change request, but every edit is still logged and still ripples.

| Item | Controlled (needs a change request once frozen) | Always editable |
|---|---|---|
| Requirement | ID, text, type, parents, rationale, owner. After CDR, also verification method, level and lead | Status Frozen → Verified (needs Evidence), Evidence, notes |
| Interface | From, To, type, description, connector/protocol, owners, ICD link | Notes |
| Subsystem | Mass allocation | Lead, status, scope, notes |
| Parameter, PowerLoad, ModePhase, DataSource | Every value field | Notes |
| MissionItem | Description | — |
| Risk | Not controlled. PDR records a baseline of the risk list, but the weekly review updates likelihood, consequence, mitigation and status freely. | Everything |

In a frozen category, these also need an Approved change request:

- **Creating** a new item, such as a new SYS- requirement after SRR or a new interface after PDR. The change request lists the IDs it will add.
- **Soft-deleting** an item.

Adding or removing a hand-made link on a frozen item needs no change request. It is logged, and it flags both ends.

### Review gates

The Schedule page has a **Freeze for SRR / PDR / CDR** button on each review milestone. It runs the playbook's freeze table:

| Review | Freezes |
|---|---|
| SRR | MissionItem rows, and requirements of type Objective, Mission, Functional and Performance (the MO-, MIS- and SYS- rows) |
| PDR | Interfaces (each must already be Agreed), mass allocations, `PowerLoad`/`ModePhase`/`DataSource` rows, budget `Parameter` rows; baseline of the risk list |
| CDR | Requirements' verification method, level and lead (the verification matrix); all remaining requirements |
| TRR | Nothing in the app; hardware and procedures live outside. The milestone is just marked Done. |

Before freezing, the app runs a **gate check** and lists any blocker. The operator can't freeze until the list is empty or each blocker is explicitly waived with a reason, which is logged. Blockers:

- A requirement with no parent (except Objectives), or no verification method.
- A requirement still containing `[TBD]`. This is a warning, waivable.
- An interface that isn't Agreed, or is missing an owner on either side. An empty ICD link is a warning at PDR.
- Open needs-review flags on items being frozen.

A freeze writes a `Baseline`: a JSON snapshot of every frozen item, with name, date and review. Any item can be compared with any baseline.

### Change requests

The playbook says: changes that touch a budget or an interface need sign-off from the systems lead and every affected subsystem owner; changes inside one subsystem are the owner's call.

- A frozen item **can't be saved** unless it's edited under an Approved change request that lists it. The form offers a "start a change request" shortcut.
- A `ChangeRequest` has an ID (`CR-001`, …), title, reason, the items it affects, and a state: Draft → Submitted → Approved / Rejected → Implemented.
- On submit, the app computes the **required sign-offs**:
  - If any affected item is an interface, budget allocation, budget parameter or power/data/energy row: the Systems lead **plus** the owner role of every subsystem the CR touches. That's each affected item's subsystem, plus subsystems linked to those items.
  - Otherwise: the owner role of the affected item(s) only.
- A `SignOff` records role, person name, date, decision (approve or reject) and comment. The CR is Approved when every required role has approved. Any reject makes it Rejected.
- While Approved, edits to its listed items are allowed. Each is logged against the CR, and flags ripple as usual. Marking it Implemented locks those items again.
- The CR page shows the before/after of every item it changed.

### Requirement-writing rules (enforced on save)

- ID prefix matches the scheme in `docs/requirements/README.md`: MO-, MIS-, SYS-F, SYS-P, or a subsystem prefix (ADCS-, EPS-, FSW-, OBC-, STR-, THM-, COM-, plus HAR-, GSE- and GS- from the Subsystems tab). The ID is unique and never reused.
- Every non-Objective requirement has at least one parent, and its text contains "shall". A save is refused without either.
- A requirement whose text contains "shall" more than once, or " and " joining two "shall"s, gets a warning, not a refusal.
- A verification method is required to leave Draft.
- Derived requirements need a rationale.

The dashboard also lists, live:
- **Orphans:** non-Objective requirements with no parent.
- **Gaps:** requirements that have no children and nothing that satisfies them (no part, interface or child requirement).

## Pages

A top nav with: Dashboard · Requirements · Parts · Interfaces · Risks · Budgets · Calculators · Schedule · Mission · Team · Software · Resources · Needs review · Change requests · Change log.

- **List pages** are tables like the Sheet's tabs: same column order, sortable, filterable, with a search box. Status columns are coloured like the Sheet's dropdowns.
- **Quick edit** (anti-goal: slower than the Sheet). Click a row to edit it in place, then press Enter to save. If the item is frozen, the row is locked and shows its change request option.
- **Item pages** show the fields, upstream and downstream links (add or remove), open flags, history and baselines.
- **Requirements** has a table view and a tree view (MO-1 → MIS-1 → SYS-F1 → …).
- **Parts** has a table, plus a BOM view grouped by subsystem with flight vs. non-flight totals.
- **Interfaces** has the list plus a computed N² matrix. Clicking a cell lists its interfaces.
- **Risks** has the list plus a 5×5 likelihood × consequence grid.
- **Budgets** has all five budgets as on the Sheet, with editable inputs and computed totals.
- **Calculators** has the three calculators with editable inputs and live outputs.

Sketch of the dashboard:

```
Klapaucius V1 — Demonstrate magnetic detumbling of the CubeSat in a ground Helmholtz cage.

 Total cost $663 | Budget $1,000 | Remaining $337 | Parts received 0 of 23 | Mass 354 g
 Mass margin 82% | Detumble 0.7 min | Energy/run 733 mWh | Runs/charge 8 | Data/run 299 kB
 Reqs 9 | Verified 0 | Interfaces agreed 0 of 12 | Open risks 7 | High risks 1
 Tools ready 0 of 31 | Cage power 13.6 W | Cage current 1.23 A | Dipole 0.219 A·m² | Next: SRR

 NEEDS REVIEW (3)                 RULE WARNINGS (1)            OPEN CHANGE REQUESTS (0)
 EPS-1  ← P-07 mass changed        Requirement MIS-1 has [TBD]
 IF-02  ← P-07 mass changed
 R-05   ← P-07 status changed
```

## Migration from the Sheet

- The team keeps using the Sheet until cutover.
- Two seed files:
  - `tracker/tests/fixtures/sheet_rev12` is fixed at revision 12 and drives the regression tests.
  - `tracker/seed/` is re-captured from the live Sheet at cutover, so edits made during the build aren't lost.
- If the two differ, the regression tests still pass, because they run on the fixed fixture.
- The app ships with an **import** of the Sheet; the first capture is revision 12. All 13 tabs' values are captured in a seed file committed under `tracker/seed/`, and loaded by `python manage.py seed`.
- Sheet formulas become Python code, not stored values. The import is **verified** by tests that check the app's computed numbers against the Sheet's at revision 12:

  | Figure | Sheet value |
  |---|---|
  | total cost | $662.66 |
  | cost remaining | $337.34 |
  | spacecraft mass | 354 g |
  | mass margin vs limit | 82.3% |
  | unallocated reserve | 1040 g |
  | torquer power per coil | 0.6317 W |
  | dipole | 0.21855 A·m² |
  | detumble time | 42.406 s |
  | detumble power | 947.6 mW |
  | total from battery in detumble | 1225.4 mW |
  | energy per run | 732.71 mWh |
  | runs per charge | 8 |
  | data per run | 298.8 kB |
  | time to downlink one run | 7.28 min |
  | cage field per amp | 8.1437e-5 T/A |
  | cage current | 1.2279 A |
  | cage power, 3 axes | 13.647 W |
  | wire needed | 7.02 lb (so P-17 buy qty 8) |

- Formula-driven cells in data tables become computed fields. Example: P-17's buy quantity is `ROUNDUP(wire needed lb)`, so it updates when the cage design changes.
- The app's Software page replaces both the tracker's Software tab and the separate [CubeSat Software Stack sheet](https://claude.ai/artifact/9wvecHn5bqGYvgFxUoHjWH). The tracker's tab is the copy captured. After cutover, `snapshot` owns `software-stack.csv`.
- After import, the Sheet is kept as a read-only reference. The README is updated to point at the app, and "CSVs are snapshots" now means snapshots of the app.

## Keeping the data safe and in the repo

- `tracker/db.sqlite3` is **not** committed. It's binary and doesn't diff.
- `python manage.py snapshot` writes:
  - `docs/requirements/requirements.csv` and `software-stack.csv`, in their exact existing column formats, UTF-8.
  - `tracker/data/*.csv`, one per table, in Sheet column order.
  - `tracker/data/backup.json`, a full sorted, indented dump including links, flags, change log, CRs and baselines, so it diffs sensibly.
- `python manage.py restore` rebuilds the database from `backup.json`. The intended habit: run `snapshot` and commit at the end of a work session. The dashboard shows "last snapshot: N days ago".

## Testing

- pytest + pytest-django.
- Every rule above has tests: freeze blocking, CR sign-off computation, flag ripple (one hop, significant fields only), ID rules and never-reuse, and gate checks.
- The Sheet-value regression table above is a test.
- The snapshot CSV format is tested against the current files' headers.

## Decided by the user

- Replace the Sheet (not sit beside it).
- Enforce the playbook's rules.
- One operator, run locally; no hosting or logins yet.
- Django app rather than Excel + GitHub.
- Core purpose: track work and keep everything consistent when things change, through links, change log and needs-review flags.

## My calls (the user can override)

- The playbook's vocabulary, not Teamcenter's.
- Flags go one hop, on significant fields only, and computed values produce threshold warnings instead of flags.
- Sign-offs are records, not logins.
- Freeze contents per review as in the table above, including the CDR "verification matrix" being the requirements' verification fields.
- Freezing locks controlled fields only. Risks are never change-controlled, only baselined, so the weekly risk review stays quick.
- Verifying a requirement, attaching evidence and editing links on frozen items need no change request. Creating or deleting items in a frozen category does.
- Interfaces are agreed one at a time with both owners' sign-offs. The PDR gate requires all of them Agreed, and they return to Agreed automatically when their change request is Implemented.
- Subsystems take flags but don't pass them on. Hand links seeded from the Sheet make the P-07 example work, and that example is the ripple acceptance test.
- Seeds: a fixed revision-12 fixture for tests, and a fresh capture of the live Sheet at cutover. The app also replaces the separate software-stack sheet.
- Soft delete; IDs never reused.
- The DB is not committed; `backup.json` and CSVs are committed instead.
- Server-rendered Django templates with minimal JavaScript (htmx is acceptable) and plain CSS. No front-end build step.

## Left to the builder

- Exact Django app layout, URL scheme, styling and package choices (for example, a history library vs. hand-rolled logging), provided the behaviour above holds.
- How quick edit is implemented.
- Exact significant-field lists per model, within the spirit above.
- The seed file's format.
