# Klapaucius V1 Project Tracker App Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A local Django app that replaces the Klapaucius V1 Project Tracker Sheet. Everything links, every change is logged, edits flag linked items for review, and the SE playbook's freeze and change-control rules are enforced.

**Architecture:** One Django project (`tracker/klapaucius`) with one app (`tracker/core`).
- **Domain models** share an abstract `TrackedModel` whose `save()` does all of this: validation, freeze guard, change log, ripple flags.
- **Business rules** live in plain modules: `calc`, `links`, `ripple`, `control`, `gates`, `warnings`, `snapshot`. Views stay thin.
- **Pages** are server-rendered templates driven by a kind registry, with a little vanilla JS for quick edit.

**Tech Stack:** Python ≥ 3.12, Django 5.2 LTS, SQLite, pytest + pytest-django. No front-end build step, no CDN.

**Spec:** `docs/superpowers/specs/2026-12-04-project-tracker-app-design.md`. Read it before any task. This plan assumes its definitions: tracked items, controlled vs. significant fields, review gates, sign-off rule and the regression table.

**Seed data:** `tracker/tests/fixtures/sheet_rev12.json` already exists. It holds every Sheet tab at revision 12 as JSON, plus the hand links the spec lists. Role names are already normalized:
- "FSW lead" and "OBC lead" → `OBC / FSW lead`
- "Comms lead" → `Comms and ground station lead`

Keys used by the plan: `roles`, `subsystems`, `mission_items`, `requirements`, `parts`, `interfaces`, `risks`, `parameters`, `power_loads`, `mode_phases`, `data_sources`, `milestones`, `software_tools`, `resources`, `links`. Read the file for the field names. Don't edit it: it is the regression oracle.

## Global Constraints

- All code lives under `tracker/`. Run commands from `tracker/`.
- `requirements.txt`: `Django>=5.2,<5.3`, `pytest>=8`, `pytest-django>=4.9`.
- The database is `tracker/db.sqlite3` and is gitignored. Tests use SQLite in memory.
- Works offline: no CDN links. Static files are served by Django's dev server.
- One operator, no login. The operator's name is kept in the session (default `"Operator"`) and recorded on every change.
- Use the playbook's vocabulary everywhere:
  - Draft / Frozen / Verified
  - Open / Agreed / Changed
  - change request, sign-off, needs review, baseline
- IDs (`code` fields) are never reused and never edited after creation. Deletes of tracked items are soft.
- Every numeric field is a `FloatField`, except counts (`IntegerField`) and likelihood/consequence (`IntegerField`, 1–5).
- Text is UTF-8 end to end. Characters like `±`, `A·m²`, `µT` and `—` must survive forms, the database and CSV exactly.
- Every new test file lives under `tracker/tests/`. Run the full suite with `pytest -q` from `tracker/`.

## Review Focus

Five ways the app could break in normal use that no task's main tests cover, most likely first:

1. **A zero or blank calculator/budget input** (duty cycle 0, regulator efficiency 0, battery capacity 0) → the affected figures are `None`, pages show "—" and a warning, and nothing returns a 500. *Test added to Task 3.*
2. **Unicode in data** (`±[TBD] nT`, `A·m²`) → it round-trips unchanged through an edit form and into `requirements.csv`, which is written as UTF-8 with no BOM. *Test added to Task 10.*
3. **Deleting a requirement that others trace from**, or a subsystem with live parts → refused with a message naming the dependents, instead of creating orphans. *Test added to Task 5.*
4. **`restore` or `seed` run against a database that already has data** → refused unless `--force`, so a typo can't wipe the project. *Test added to Task 10.*
5. **Quick edit of a frozen row without a change request** → a form error naming the locked fields, with a link to start a change request; status 400, never 500, and the row is unchanged. *Test added to Task 11.*

---

## File Structure

```
tracker/
  manage.py
  requirements.txt  pytest.ini  README.md  .gitignore
  klapaucius/        settings.py urls.py wsgi.py __init__.py
  seed/sheet.json    # copy of the rev-12 fixture; re-captured at cutover
  core/
    apps.py  admin.py  urls.py  middleware.py
    context.py       # change_context(): operator / reason / change request for the current edit
    models/
      __init__.py    # re-exports every model
      base.py        # TrackedModel, LiveManager, FrozenError
      domain.py      # Role Subsystem MissionItem Requirement Evidence Part Interface Risk Milestone SoftwareTool Resource
      budgets.py     # Parameter PowerLoad ModePhase DataSource
      tracking.py    # Link ChangeEntry ReviewFlag
      control.py     # ChangeRequest SignOff Baseline
    registry.py      # KIND -> model, ref parsing, resolve(); KindSpec for pages
    calc.py          # compute_figures() -> Figures
    links.py         # derived links, neighbours(), add_link(), remove_link()
    ripple.py        # flags on significant change; clear_flag()
    rules.py         # requirement validation helpers
    control.py       # change requests, sign-offs, freeze guard helpers, agree_interface()
    gates.py         # gate_check(), freeze(), baseline_diff()
    warnings.py      # dashboard_warnings()
    seed.py          # load_seed(path)
    snapshot.py      # write_snapshot(), restore()
    management/commands/  seed.py snapshot.py restore.py
    views/           # pages.py items.py workflow.py budgets.py
    templates/core/  # base.html + one template per page, partials/
    static/core/     # app.css app.js
  tests/
    conftest.py      # `seeded` fixture
    fixtures/sheet_rev12.json
    test_*.py
```

---

### Task 1: Scaffold the project

**Files:**
- Create: `tracker/manage.py`, `tracker/klapaucius/{__init__,settings,urls,wsgi}.py`, `tracker/core/{__init__,apps}.py`, `tracker/core/models/__init__.py`, `tracker/requirements.txt`, `tracker/pytest.ini`, `tracker/.gitignore`, `tracker/tests/__init__.py`, `tracker/tests/test_smoke.py`

**Interfaces:**
- Produces: a Django project `klapaucius` with installed apps `django.contrib.{contenttypes,sessions,messages,staticfiles,admin,auth}` and `core`. Sessions use the database backend. `pytest.ini` sets `DJANGO_SETTINGS_MODULE = klapaucius.settings`.

- [ ] **Step 1:** Create the files above. Settings: `DEBUG=True`, `ALLOWED_HOSTS=["localhost","127.0.0.1"]`, SQLite at `BASE_DIR/"db.sqlite3"`, `TIME_ZONE="America/New_York"`, `USE_TZ=True`. `.gitignore` ignores `db.sqlite3`, `__pycache__/`, `.pytest_cache/`. Admin is kept for maintenance; it needs `auth`, but there are no login screens anywhere else.
- [ ] **Step 2:** Write `test_smoke.py::test_django_boots`: `from django.conf import settings; assert "core" in settings.INSTALLED_APPS`.
- [ ] **Step 3:** Run `pip install -r requirements.txt && pytest -q`. Expected: 1 passed.
- [ ] **Step 4:** Commit: `git add tracker && git commit -m "Scaffold tracker Django project"`.

---

### Task 2: Domain models and the seed loader

**Files:**
- Create: `core/models/base.py`, `core/models/domain.py`, `core/models/budgets.py`, `core/registry.py`, `core/seed.py`, `core/management/commands/seed.py`, `tracker/seed/sheet.json` (a copy of the fixture), `tests/conftest.py`, `tests/test_seed.py`
- Modify: `core/models/__init__.py`

**Interfaces:**
- Produces, `base.py`:
  - `class TrackedModel(models.Model)`. Abstract.
    - Field: `deleted = BooleanField(default=False)`.
    - Managers, declared **in this order**: `all_objects = models.Manager()` (default manager, so dumpdata, admin and related lookups see everything), then `objects = LiveManager()` (excludes `deleted=True`).
    - Class attributes: `KIND: str`, `CODE_FIELD: str`.
    - `ref` property: `f"{KIND}:{code}"`.
    - `code` property: the value of `CODE_FIELD`.
    - `subsystem_name() -> str | None`
    - `owner_role_name() -> str | None`
    - `is_frozen() -> bool`: default False
    - `controlled_fields() -> tuple[str, ...]`: default `()`
    - `SIGNIFICANT_FIELDS: tuple[str, ...]`: default `()`
  - `class FrozenError(ValidationError)`, with attributes `ref` and `fields`.
- In this task, `save()` is still the plain Django save. Task 4 adds the pipeline.
- Produces, `domain.py` and `budgets.py`, models with exactly these fields. `FK` is `ForeignKey(..., on_delete=PROTECT)`; `null=True, blank=True` where marked `?`.

| Model | KIND | CODE_FIELD | Fields |
|---|---|---|---|
| Role | `role` | `name` | name (unique), person, responsibilities, contact |
| Subsystem | `subsystem` | `name` | name (unique), lead FK Role?, status (Not started/Concept/Design/Build/Test/Done), scope, mass_allocation_g float?, is_flight bool, req_prefixes (comma-separated, e.g. `"OBC-,FSW-"`), notes, allocation_frozen bool |
| MissionItem | `mission` | `label` | order int, label (unique), description, frozen bool |
| Requirement | `requirement` | `code` | code (unique), traced_from (char, `"; "`-separated codes), type (Objective/Mission/Functional/Performance/Allocated/Derived), text, rationale, owner FK Role?, verification_method (""/Test/Analysis/Inspection/Demonstration), verification_level (""/System/Subsystem/Component), verification_lead FK Role?, status (Draft/Frozen/Verified), verification_frozen bool, notes |
| Evidence | `evidence` | `pk` | requirement FK, title, url, added date (auto) |
| Part | `part` | `code` | code (unique), item, subsystem FK, buy_qty int?, buy_qty_formula char (`""` or `"cage_wire_lb_roundup"`), unit_cost float, status (Candidate/To source/To buy/Ordered/Received/To build/Built), link url, flight_qty int, unit_mass_g float, supplier, notes |
| Interface | `interface` | `code` | code (unique), from_subsystem FK, to_subsystem FK, type (Power/Data/Mechanical/Magnetic/Thermal/RF), description, connector, owner_from FK Role, owner_to FK Role, status (Open/Agreed/Changed), icd_link url, notes |
| Risk | `risk` | `code` | code (unique), description, subsystem FK, likelihood int 1–5, consequence int 1–5, owner FK Role?, mitigation, status (Open/Mitigating/Closed), notes. Property `score`. |
| Milestone | `milestone` | `name` | order int, name (unique), review (""/SRR/PDR/CDR/TRR), target_date date?, entry_criteria, status (Not started/In progress/Done), notes |
| SoftwareTool | `software` | `tool` | phase, tool (unique), owner char, status (Not started/In progress/Ready/Skipped), cost (Free/Ansys/School license/Check license), purpose, notes |
| Resource | `resource` | `title` | title (unique), url, use_for, type |
| Parameter | `parameter` | `key` | key (unique), label, value float, unit, group (budget/torquer/detumble/cage/threshold), note, source_part FK Part?, frozen bool |
| PowerLoad | `powerload` | `component` | component (unique), subsystem FK, idle_mw float, detumble_mw float?, downlink_mw float, note, formula char (`""` or `"torquers_detumble"`), frozen bool |
| ModePhase | `modephase` | `mode` | mode (unique), order int, duration_min float, note, frozen bool |
| DataSource | `datasource` | `source` | source (unique), channels int, bits int, rate_hz float, note, frozen bool |

- Choice values are stored as the display labels above, e.g. `status="Not started"`, so CSVs match the Sheet. Every text field is `blank=True` except codes and names.
- `subsystem_name()` returns:
  - Requirement: the subsystem whose `req_prefixes` contains the longest prefix the code starts with. `SYS-F1` → Systems.
  - Part, Interface, Risk, PowerLoad: their subsystem. Interface returns `from_subsystem`.
  - Parameter: `source_part`'s subsystem, else None.
  - MissionItem: `"Systems"`.
  - Subsystem: its own name.
  - Others: None.
- `owner_role_name()` returns:
  - Requirement: `owner.name`. Risk: `owner.name`.
  - MissionItem: `"Systems lead"`.
  - Everything else: `subsystem.lead.name`, via `subsystem_name()`.
- Produces, `registry.py`:
  - `MODELS: dict[str, type[TrackedModel]]`, keyed by KIND.
  - `parse_ref(ref: str) -> tuple[str, str]`
  - `resolve(ref: str, include_deleted=False) -> TrackedModel | None`
- Produces, `seed.py`: `load_seed(path: Path, force: bool = False) -> None`.
  - It creates every row in dependency order, then creates `Link` rows. Links come in Task 6, so until then `load_seed` skips the `links` key. Task 6 adds them.
  - It raises `CommandError("Database is not empty; use --force")` if any Requirement exists and `force` is False. With `force` it deletes all domain rows first.
- Command: `python manage.py seed [--file PATH] [--force]`. Default file: `BASE_DIR/"seed"/"sheet.json"`.
- Fixture `seeded` in `tests/conftest.py`: `load_seed(Path(__file__).parent/"fixtures"/"sheet_rev12.json")`. It depends on the `db` fixture.

- [ ] **Step 1:** Write `tests/test_seed.py`:
  - `test_seed_counts(seeded)` asserts counts: Role 7, Subsystem 10, MissionItem 14, Requirement 9, Part 23, Interface 12, Risk 7, Parameter 28, PowerLoad 7, ModePhase 3, DataSource 3, Milestone 7, SoftwareTool 31, Resource 15.
  - `test_refs_and_subsystem_names(seeded)`:
    - `resolve("part:P-07").item == "18650 Li-ion cell, 3.7 V 2200 mAh"`
    - `resolve("requirement:FSW-1").subsystem_name() == "OBC"`
    - `resolve("requirement:SYS-P2").subsystem_name() == "Systems"`
    - `resolve("parameter:battery_capacity_mah").subsystem_name() == "EPS"`
    - `resolve("interface:IF-01").owner_role_name() == "EPS lead"`
  - `test_unicode_preserved(seeded)`: SYS-P2's text contains `"A·m²"`; SYS-P1's text contains `"±[TBD] nT"`.
  - `test_seed_refuses_non_empty(seeded)`: a second `load_seed` raises `CommandError`.
  - `test_live_manager_hides_deleted(seeded)`: after `Part.all_objects.filter(code="P-13").update(deleted=True)`, `Part.objects.count() == 22`.
- [ ] **Step 2:** Run `pytest tests/test_seed.py -q`. Expected: errors (the models don't exist yet).
- [ ] **Step 3:** Implement the models, registry, seed loader and command. Run `makemigrations core`.
- [ ] **Step 4:** Run `pytest -q`. Expected: all pass.
- [ ] **Step 5:** Commit: `"Add domain models and seed loader"`.

---

### Task 3: Calculations (Figures) and the Sheet regression test

**Files:**
- Create: `core/calc.py`, `tests/test_calc.py`

**Interfaces:**
- Consumes: the models from Task 2.
- Produces: `compute_figures() -> Figures`, a frozen dataclass that reads live rows. Every float attribute is `float | None`: `None` when a division by zero or a missing input makes it undefined. Attributes:
  - **Budget inputs:**
    - `mass_limit_g`: form factor 1→2000, 1.5→3000, 2→4000, else 6000
    - `cost_budget`
  - **Parts and cost:**
    - `total_cost` = Σ part effective buy qty × unit cost, over live parts
    - `cost_remaining`
    - `parts_received` (count with status Received)
    - `parts_total`
    - `cost_by_subsystem: list[tuple[str, float, float | None]]`: name, cost, share; subsystems in seed order
    - helpers `part_buy_qty(part, fig) -> int | None` and `part_total_cost(part, fig) -> float | None`
  - **Mass:**
    - `spacecraft_mass_g` = Σ flight_qty × unit_mass_g, over parts in `is_flight` subsystems
    - `mass_margin` = 1 − mass/limit
    - `mass_rows: list[MassRow(name, allocation_g, estimate_g, margin_g, margin_pct)]`, flight subsystems only; margin_pct is None when the allocation is 0
    - `allocation_total_g`
    - `unallocated_reserve_g` = limit − allocations
    - `reserve_pct`
  - **Torquer** (Sheet "Torquer coil design"):
    - `coil_area_m2` = side²
    - `torquer_wire_length_m` = N·4·side
    - `torquer_resistance_ohm`
    - `torquer_current_a` = V/R
    - `torquer_power_w` = V·I
    - `dipole_am2` = N·I·A
    - `torquer_wire_mass_g`
  - **Detumble:**
    - `inertia_kgm2` = (mass_g/1000)·side²/6
    - `max_torque_nm` = dipole·B·1e-6
    - `effective_torque_nm` = max·duty·geometry
    - `delta_omega_rad_s`
    - `detumble_time_s` = I·Δω/τ_eff
    - `detumble_time_min`
  - **Power:**
    - `power_rows: list[PowerRow(component, subsystem, idle, detumble, downlink, note)]`. The row with formula `torquers_detumble` gets detumble = 3 · torquer_power_w · 1000 · duty.
    - `load_subtotal_mw: dict[str, float]` (keys `"Idle"`, `"Detumble"`, `"Downlink"`)
    - `conversion_losses_mw` = subtotal·(1/eff − 1)
    - `battery_total_mw` = subtotal + losses
  - **Energy:**
    - `phase_rows: list[PhaseRow(mode, duration_min, power_mw, energy_mwh)]`, with power from `battery_total_mw[mode]`
    - `run_minutes`
    - `energy_per_run_mwh`
    - `usable_energy_mwh` = mAh·V·DoD
    - `energy_margin` = 1 − E/usable
    - `runs_per_charge` = floor(usable/E), as an int
  - **Data:**
    - `data_rate_bps` = Σ channels·bits·rate
    - `data_per_run_kb` = rate · Detumble-phase minutes · 60 / 8 / 1000
    - `lora_bps`
    - `downlink_time_min` = kB·1000·8 / lora / 60
  - **Cage** (Sheet "Helmholtz cage"; a = side):
    - `cage_spacing_m` = 0.5445·a
    - `cage_field_per_amp` = 2·µ0·N·a² / (2π·((s/2)² + a²/4)·√((s/2)² + a²/2)), with µ0 = 4π·1e-7
    - `cage_current_a` = target·1e-6/field_per_amp
    - `cage_wire_length_m` = 2·N·4·a
    - `cage_resistance_ohm`
    - `cage_voltage_v`
    - `cage_power_axis_w`
    - `cage_wire_mass_kg` = 3·length·g/m/1000
    - `cage_wire_lb` = kg/0.4536
    - `cage_power_total_w` = 3·axis
  - **Counts:**
    - `requirements_count`
    - `verified_count`
    - `interfaces_agreed`
    - `interfaces_total`
    - `open_risks` (status Open)
    - `high_risks` (score ≥ 15 and status ≠ Closed)
    - `tools_ready`
    - `tools_total`
    - `next_milestone: str` (first by order whose status ≠ Done, else `"All done"`)
  - A part with formula `cage_wire_lb_roundup` has buy qty `ceil(cage_wire_lb)`.

- [ ] **Step 1:** Write `tests/test_calc.py::test_matches_sheet_rev12(seeded)`. Use `pytest.approx(rel=1e-6)` on every value from the spec's regression table:
  - total_cost 662.66
  - cost_remaining 337.34
  - spacecraft_mass_g 354
  - mass_margin 0.823
  - unallocated_reserve_g 1040
  - torquer_power_w 0.6317373006497343
  - dipole_am2 0.2185469580626108
  - detumble_time_s 42.405981809341036
  - power_rows torquer detumble 947.6059509746016
  - battery_total_mw["Detumble"] 1225.4187658524725
  - energy_per_run_mwh 732.7093829262362
  - runs_per_charge 8
  - data_per_run_kb 298.8
  - downlink_time_min 7.283363802559415
  - cage_field_per_amp 8.143717876529194e-05
  - cage_current_a 1.2279403770630057
  - cage_power_total_w 13.64653314010366
  - cage_wire_lb 7.019047619047619
  - P-17 buy qty 8
  - energy_margin 0.8874832028675927
  - counts: requirements 9, verified 0, interfaces agreed 0 of 12, open risks 7, high risks 1, tools ready 0 of 31, parts received 0 of 23
  - next_milestone `"SRR — System Requirements Review"`
- [ ] **Step 2 (Review Focus 1):** Write `test_zero_inputs_give_none(seeded)`. Set parameters `torquer_duty`, `regulator_efficiency` and `battery_capacity_mah` to 0 (via `.update()`). Then `compute_figures()` doesn't raise, and `detumble_time_s is None`, `runs_per_charge is None`, `battery_total_mw["Idle"] is None`.
- [ ] **Step 3:** Run them. Expected: they fail with an ImportError.
- [ ] **Step 4:** Implement `calc.py`. Read parameters by key into a dict once. Wrap every division in a helper `_div(a, b) -> float | None`, which propagates None.
- [ ] **Step 5:** Run `pytest -q`. Expected: all pass.
- [ ] **Step 6:** Commit: `"Port Sheet formulas to calc with regression test"`.

---

### Task 4: The change log and the save pipeline

**Files:**
- Create: `core/context.py`, `core/models/tracking.py` (ChangeEntry only for now), `core/middleware.py`, `tests/test_changelog.py`
- Modify: `core/models/base.py`, `klapaucius/settings.py` (add the middleware)

**Interfaces:**
- Produces, `context.py`:
  - `@dataclass class ChangeCtx(operator: str, reason: str, change_request, suppress_ripple: bool)`
  - `current() -> ChangeCtx`. Defaults: operator `"system"`, reason `""`, change_request None, suppress_ripple False.
  - `@contextmanager change_context(operator=None, reason=None, change_request=None, suppress_ripple=None)`. It overrides only the given values, nests, and uses a `contextvars.ContextVar`.
- Produces, `ChangeEntry`:
  - Fields: timestamp (auto), operator, ref, action (create/update/delete/link/unlink/state/freeze), changes JSON (`{field: [old, new]}`, with FK values as the related object's code), reason, change_request FK? (string reference `"core.ChangeRequest"`, `SET_NULL`; it is defined in Task 7, so add it in Task 7's migration).
  - Ordering: `-timestamp, -id`.
- Produces, `TrackedModel.save()` pipeline, in this order:
  1. `full_clean()`
  2. Load the previous row (`type(self).all_objects`).
  3. Compute the diff over concrete fields, excluding `id`.
  4. Refuse a change to `CODE_FIELD` on an existing row (`ValidationError`).
  5. `self.guard(old, diff)`. A no-op hook here; Task 7 fills it.
  6. `super().save()`
  7. Write a ChangeEntry if the diff is non-empty or the row is new. Action is `create` or `update`; operator, reason and change request come from `current()`.
  8. `self.after_change(old, diff, entry)`. A no-op hook here; Task 6 fills it.
- Produces, `TrackedModel.soft_delete()`:
  - Calls `self.guard_delete()` (a no-op hook here) and `self.check_dependents()`.
  - Sets `deleted=True` through the same pipeline, with action `delete`.
- Produces, `TrackedModel.check_dependents()`: the default is no-op.
- Produces, middleware `OperatorMiddleware`: wraps each request in `change_context(operator=request.session.get("operator", "Operator"))`.

- [ ] **Step 1:** Write `tests/test_changelog.py`:
  - `test_update_logs_diff(seeded)`: inside `change_context(operator="Dalton", reason="price check")`, set P-01 `unit_cost=40.0` and save. The latest ChangeEntry has ref `part:P-01`, action update, changes `{"unit_cost": [39.13, 40.0]}`, operator Dalton, reason "price check".
  - `test_fk_logged_as_code(seeded)`: change P-01's subsystem to EPS. The entry's changes `{"subsystem": ["ADCS", "EPS"]}`.
  - `test_no_entry_when_nothing_changed(seeded)`: save P-01 unchanged. The ChangeEntry count is unchanged.
  - `test_code_cannot_change(seeded)`: setting P-01's code to `"P-99"` and saving raises ValidationError.
  - `test_soft_delete_keeps_code(seeded)`: soft-delete P-13. Then creating a new Part with code `P-13` raises ValidationError (unique), and the latest entry's action is delete.
  - `test_full_clean_runs(seeded)`: a Risk with likelihood 6 raises ValidationError on save.
- [ ] **Step 2:** Run them. Expected: they fail.
- [ ] **Step 3:** Implement. The seed loader must run inside `change_context(operator="import", reason="Seed from Sheet revision 12", suppress_ripple=True)`.
- [ ] **Step 4:** Run `pytest -q`. Expected: all pass, including Tasks 2–3.
- [ ] **Step 5:** Commit: `"Log every change with operator, reason and diff"`.

---

### Task 5: Requirement and dependency rules

**Files:**
- Create: `core/rules.py`, `tests/test_rules.py`
- Modify: `core/models/domain.py` (`Requirement.clean`, `Requirement.check_dependents`, `Subsystem.check_dependents`)

**Interfaces:**
- Produces, `rules.py`:
  - `ID_PATTERN_FOR(prefixes: list[str]) -> re.Pattern`
  - `valid_code(code: str) -> bool`. Matches `^MO-\d+$`, `^MIS-\d+$`, `^SYS-[FP]\d+$`, or `^<prefix>\d+$` for any non-Systems subsystem prefix in the DB.
  - `parent_codes(req) -> list[str]`: split `traced_from` on `;`, strip.
  - `shall_count(text) -> int`: case-insensitive, whole word.
  - `requirement_warnings(req) -> list[str]`. Two messages:
    - `"contains [TBD]"`
    - `"more than one 'shall'"`
- Produces, `Requirement.clean()`. It raises a ValidationError keyed by field when:
  - code is invalid
  - a parent code doesn't exist (live)
  - a non-Objective has no parent
  - a non-Objective's text has no "shall"
  - type is Derived with an empty rationale
  - status ≠ Draft with an empty verification method (except Objectives)
  - status Verified with no Evidence
- Produces, `Requirement.check_dependents()`: raises ValidationError `"Can't delete X: traced from by A, B"` when live requirements list it as a parent.
- Produces, `Subsystem.check_dependents()`: raises when live parts, interfaces, risks or power loads point at it.

- [ ] **Step 1:** Write `tests/test_rules.py`. Each test builds a Requirement from the seeded set and asserts ValidationError on `save()`:
  - `test_bad_code`: `XYZ-1`
  - `test_unknown_parent`: traced_from `NOPE-1`
  - `test_missing_parent`: Functional with traced_from `""`
  - `test_missing_shall`
  - `test_derived_needs_rationale`
  - `test_leave_draft_needs_method`: set SYS-F1 `verification_method=""`, status Frozen
  - `test_verified_needs_evidence`: SYS-F1 → Verified
  - Positive cases:
    - `test_valid_new_requirement`: `EPS-2`, Allocated, traced from `SYS-P2`, "The EPS shall …", saves.
    - `test_objective_needs_no_parent`.
    - `test_warnings`: `requirement_warnings(MIS-1) == ["contains [TBD]"]`.
- [ ] **Step 2 (Review Focus 3):**
  - `test_cannot_delete_parent(seeded)`: `resolve("requirement:SYS-F1").soft_delete()` raises ValidationError whose message contains `SYS-P1` and `FSW-1`.
  - `test_cannot_delete_used_subsystem(seeded)`: soft-deleting EPS raises.
- [ ] **Step 3:** Run them. Expected: they fail.
- [ ] **Step 4:** Implement.
- [ ] **Step 5:** Run `pytest -q`. Expected: all pass.
- [ ] **Step 6:** Commit: `"Enforce requirement-writing and dependency rules"`.

---

### Task 6: Links and needs-review flags

**Files:**
- Create: `core/links.py`, `core/ripple.py`, `tests/test_ripple.py`
- Modify: `core/models/tracking.py` (Link, ReviewFlag), `core/models/base.py` (the `after_change` hook calls ripple), `core/seed.py` (loads `links`), each model's `SIGNIFICANT_FIELDS`

**Interfaces:**
- Produces, models:
  - `Link(kind, source_ref, target_ref, note, created)`
    - kind is one of satisfies/constrains/mitigates/affects/verifies/implements
    - unique on (kind, source_ref, target_ref)
  - `ReviewFlag(target_ref, source_ref, change_entry FK, message, created, cleared_at?, cleared_by, clear_note)`
    - property `is_open`
- Produces, `links.py`:
  - `derived_links(item) -> list[tuple[str, str, str]]`, as (kind, source_ref, target_ref). It returns:
    - `traced_from`: child → parent
    - `in_subsystem`: part, interface (both sides), risk → subsystem
    - `source_of`: parameter → source part
    - `verifies`: evidence → requirement
  - `all_links(ref) -> list[LinkView(kind, other_ref, direction: "upstream" | "downstream", stored: bool, link_id: int | None)]`
    - stored plus derived, both directions
    - direction "upstream" when `ref` is the source
  - `neighbours(ref) -> set[str]`: other refs of all_links, live only
  - `add_link(kind, source_ref, target_ref, note="") -> Link`
  - `remove_link(link: Link) -> None`
    - both validate that the refs resolve
    - both write a ChangeEntry (action link/unlink, ref=source_ref)
    - both flag both ends via `ripple.flag(...)` unless `suppress_ripple`
- Produces, `ripple.py`:
  - `flag(target_ref, source_ref, entry, message) -> ReviewFlag`. If an open flag already exists for (target_ref, source_ref), it updates that flag's message and entry instead of creating a new one.
  - `on_change(item, old, diff, entry) -> list[ReviewFlag]`
    - returns `[]` if suppressed, if the item is new, if it's a Subsystem, or if `diff` has no key in `SIGNIFICANT_FIELDS`
    - otherwise flags every neighbour
    - message: `"{code} {field label} changed {old} → {new}"`, fields joined with `", "`
  - `clear_flag(flag, note="") -> None`: sets cleared_at, cleared_by (the operator) and clear_note
  - `open_flags(ref=None) -> QuerySet`
- `SIGNIFICANT_FIELDS`:

  | Model | Significant fields |
  |---|---|
  | Part | item, subsystem, buy_qty, unit_cost, status, flight_qty, unit_mass_g |
  | Requirement | text, type, traced_from, status, verification_method |
  | Interface | from_subsystem, to_subsystem, type, description, connector, status |
  | Risk | likelihood, consequence, status, mitigation |
  | Parameter | value |
  | PowerLoad | idle_mw, detumble_mw, downlink_mw |
  | ModePhase | duration_min |
  | DataSource | channels, bits, rate_hz |
  | MissionItem | description |
  | Others | `()` |

- [ ] **Step 1:** Write `tests/test_ripple.py`:
  - `test_p07_acceptance(seeded)`: change P-07's `unit_mass_g` to 48 and save. The set of open flag `target_ref`s equals exactly:
    - `requirement:EPS-1`
    - `interface:IF-01`, `interface:IF-02`
    - `parameter:battery_capacity_mah`, `parameter:battery_voltage_v`
    - `risk:R-05`, `risk:R-07`
    - `subsystem:EPS`

    Every flag's source_ref is `part:P-07`, and the message contains `"46"` and `"48"`.
  - `test_notes_change_flags_nothing(seeded)`: change P-07's notes → 0 flags.
  - `test_one_hop(seeded)`: after the P-07 change, editing nothing else gives 0 flags on `requirement:SYS-P2` (two hops away).
  - `test_subsystem_does_not_pass_on(seeded)`: change EPS `mass_allocation_g` → 0 flags.
  - `test_dedupe(seeded)`: change P-07's mass twice → still one open flag on `requirement:EPS-1`, whose message mentions the latest values.
  - `test_clear(seeded)`: clear one flag → `open_flags("requirement:EPS-1").count() == 0`, and the flag keeps cleared_by.
  - `test_add_link_flags_both_ends(seeded)`: `add_link("affects", "part:P-02", "risk:R-03")` creates open flags on both refs and a ChangeEntry with action link.
  - `test_all_links_directions(seeded)`: `all_links("requirement:SYS-F1")` includes upstream `requirement:MIS-1` (traced_from) and downstream `requirement:SYS-P1`, `requirement:FSW-1` and `part:P-01`.
  - `test_seed_creates_no_flags(seeded)`: `ReviewFlag.objects.count() == 0`.
- [ ] **Step 2:** Run them. Expected: they fail.
- [ ] **Step 3:** Implement. The seed loader creates the 43 links from the fixture with `add_link` (ripple is suppressed during seeding).
- [ ] **Step 4:** Run `pytest -q`. Expected: all pass.
- [ ] **Step 5:** Commit: `"Add links and needs-review ripple"`.

---

### Task 7: Change control: freeze guard, change requests, sign-offs, interface agreement

**Files:**
- Create: `core/models/control.py` (ChangeRequest, SignOff, Baseline), `core/control.py`, `tests/test_control.py`
- Modify: `core/models/base.py` (`guard`, `guard_delete`), domain/budget models (`is_frozen`, `controlled_fields`), ChangeEntry (add the `change_request` FK)

**Interfaces:**
- Produces, models:
  - `ChangeRequest`:
    - code (`CR-001`, auto-numbered)
    - title, reason
    - `affected_refs` JSON list. It may include refs not created yet, e.g. a new `requirement:SYS-F3`.
    - state (Draft/Submitted/Approved/Rejected/Implemented)
    - `required_roles` JSON list
    - created, submitted_at?, decided_at?, implemented_at?
  - `SignOff`: change_request FK?, interface FK?, role FK, person, decision (Approve/Reject), comment, date (auto).
  - `Baseline`: review, created, operator, snapshot JSON, waivers JSON. Task 8 uses it.
- Produces, freeze definitions on models:

  | Model | `is_frozen()` | `controlled_fields()` |
  |---|---|---|
  | Requirement | status ∈ {Frozen, Verified} | code, text, type, traced_from, rationale, owner, plus verification_method/level/lead if `verification_frozen` |
  | Interface | status ∈ {Agreed, Changed} | code, from_subsystem, to_subsystem, type, description, connector, owner_from, owner_to, icd_link |
  | Subsystem | allocation_frozen | mass_allocation_g |
  | Parameter | frozen | key, value, unit |
  | PowerLoad | frozen | component, subsystem, idle_mw, detumble_mw, downlink_mw, formula |
  | ModePhase | frozen | mode, duration_min |
  | DataSource | frozen | source, channels, bits, rate_hz |
  | MissionItem | frozen | label, description |
  | Risk, Part, Role, Milestone, SoftwareTool, Resource, Evidence | never frozen | — |

- **Unfreezing counts as a controlled change.** Each of these needs a change request:
  - Requirement Frozen/Verified → Draft
  - Interface Agreed → Open
  - any `frozen`/`allocation_frozen`/`verification_frozen` True → False
- Produces, `core/control.py`:
  - `category_frozen(model_cls, instance) -> bool`:
    - Requirement: a CDR baseline exists, or an SRR baseline exists and type ∈ {Objective, Mission, Functional, Performance}
    - MissionItem: SRR
    - Interface, PowerLoad, ModePhase, DataSource, and Parameter with group ≠ threshold: PDR
    - otherwise False
  - `edit_allowed(item) -> bool`: `current().change_request` is Approved and `item.ref in affected_refs`
  - `TrackedModel.guard(old, diff)`. Raises `FrozenError(ref, fields)` if:
    - (old is frozen and diff touches controlled fields or unfreezes), or
    - (new row and `category_frozen`)

    …and `edit_allowed` is False. Message: `"{ref} is frozen; these fields need a change request: …"`.
  - `TrackedModel.guard_delete()`: the same check, when the item is frozen or its category is frozen.
  - `create_cr(title, reason, refs: list[str]) -> ChangeRequest`
  - `required_roles(cr) -> set[str]`:
    - Let items be the affected refs, resolved where possible. An unresolved requirement ref maps to its subsystem by code prefix.
    - If any item's kind ∈ {interface, parameter, powerload, modephase, datasource, subsystem}: return `{"Systems lead"}` ∪ the leads of every touched subsystem. Touched means each item's `subsystem_name()`, both sides of an interface, and the `subsystem_name()` of each item's neighbours.
    - Otherwise: `{item.owner_role_name()}` for each item.
    - Drop None.
  - `submit(cr)`: Draft → Submitted, and stores `required_roles`.
  - `sign(cr, role_name, person, decision, comment="") -> SignOff`:
    - only on Submitted, and only for roles in `required_roles`
    - Reject → Rejected
    - once every required role has an Approve → Approved; then each Agreed interface in the refs → Changed
  - `implement(cr)`: Approved → Implemented; each Changed interface in the refs → Agreed.
  - `agree_interface(iface, signoffs: list[tuple[str, str]]) -> None`: requires both `owner_from` and `owner_to` role names among the signoffs (one is enough when they are the same role). It creates SignOff rows and sets the status to Agreed.
  - All state transitions go through `save()`, so they are logged. Status fields aren't controlled, so the guard lets them through.
  - Any illegal transition raises `ValidationError`.

- [ ] **Step 1:** Write `tests/test_control.py`. Use a helper `freeze_req(code)` that sets status Frozen.
  - `test_frozen_requirement_blocks_text_edit(seeded)`: editing SYS-F1's text after freezing raises FrozenError listing `text`.
  - `test_frozen_allows_working_fields(seeded)`: editing frozen SYS-F1's notes saves.
  - `test_unfreeze_needs_cr(seeded)`: Frozen → Draft raises.
  - `test_cr_allows_edit(seeded)`: create, submit and sign (ADCS lead, Approve) a CR for SYS-F1. Then an edit inside `change_context(change_request=cr)` saves, and the ChangeEntry has that change request.
  - `test_cr_does_not_cover_other_items(seeded)`: the same CR doesn't allow editing frozen SYS-F2.
  - `test_required_roles_interface(seeded)`: a CR on `interface:IF-02` → `{"Systems lead", "EPS lead", "ADCS lead"}`.
  - `test_required_roles_requirement(seeded)`: CR on `requirement:SYS-F1` → `{"ADCS lead"}`; on `requirement:EPS-1` → `{"EPS lead"}`.
  - `test_required_roles_parameter(seeded)`: CR on `parameter:battery_capacity_mah` → `{"Systems lead", "EPS lead"}`.
  - `test_reject(seeded)`: any Reject → Rejected, and edits stay blocked.
  - `test_sign_requires_listed_role(seeded)`: signing as Structures lead on the SYS-F1 CR raises.
  - `test_interface_lifecycle(seeded)`:
    - `agree_interface(IF-02, [("EPS lead", "A")])` raises (ADCS lead missing).
    - With both roles → Agreed.
    - Editing its description raises FrozenError.
    - A CR is approved by all three roles → IF-02 is Changed, and the description edit saves under the CR.
    - `implement` → Agreed.
  - `test_soft_delete_frozen_needs_cr(seeded)`: deleting an Agreed interface raises.
- [ ] **Step 2:** Run them. Expected: they fail.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run `pytest -q`. Expected: all pass.
- [ ] **Step 5:** Commit: `"Enforce freezing and change requests with sign-offs"`.

---

### Task 8: Review gates and baselines

**Files:**
- Create: `core/gates.py`, `tests/test_gates.py`

**Interfaces:**
- Consumes: `category_frozen`, `Baseline` (Task 7), `requirement_warnings` (Task 5), `open_flags` (Task 6).
- Produces:
  - `@dataclass Blocker(key: str, ref: str, message: str, severity: "blocker" | "warning")`. `key = f"{ref}|{message}"`.
  - `items_frozen_by(review) -> list[TrackedModel]`:
    - SRR: requirements with type ∈ SRR types, plus mission items
    - PDR: interfaces, flight subsystems (allocation), power loads, mode phases, data sources, parameters with group ≠ threshold
    - CDR: all requirements
  - `gate_check(review) -> list[Blocker]`. Over `items_frozen_by(review)`:
    - **Blockers:**
      - requirement non-Objective with no parent
      - requirement non-Objective with no verification method
      - any open flag on the item
      - (PDR) interface not Agreed
      - (PDR) interface missing owner_from/owner_to
    - **Warnings:**
      - requirement `requirement_warnings`
      - (PDR) empty ICD link
  - `freeze(review, waivers: dict[str, str]) -> Baseline`:
    - raises `GateBlocked(blockers)` unless every Blocker key (both severities) is in `waivers` with a non-empty reason
    - then, inside `change_context(reason=f"Freeze for {review}", suppress_ripple=True)`, it freezes:
      - SRR: requirements in scope Draft → Frozen; MissionItem `frozen=True`
      - PDR: Subsystem `allocation_frozen=True` (flight only); PowerLoad, ModePhase, DataSource and non-threshold Parameter `frozen=True`
      - CDR: all requirements Draft → Frozen and `verification_frozen=True`
    - it sets the Milestone whose `review == review` to Done
    - it writes a `Baseline`:
      - `snapshot` = `{ref: {field: value}}` for every item frozen by the review; PDR also includes all live risks
      - `waivers` as given
    - it writes a ChangeEntry with action `freeze` and ref `milestone:<name>`
    - `freeze` refuses TRR (`ValueError`), and refuses a review that already has a Baseline
  - `baseline_diff(baseline, item) -> dict[str, tuple]`: fields whose current value ≠ the snapshot's.

- [ ] **Step 1:** Write `tests/test_gates.py`:
  - `test_srr_gate_on_seed(seeded)`: `gate_check("SRR")` has no severity-"blocker" items, and has warnings for exactly `requirement:MIS-1`, `SYS-P1` and `SYS-P2` (TBD).
  - `test_freeze_requires_waivers(seeded)`: `freeze("SRR", {})` raises GateBlocked.
  - `test_freeze_srr(seeded)`: waive all warnings, then freeze SRR.
    - MO-1, MIS-1, SYS-F1, SYS-F2, SYS-P1 and SYS-P2 are Frozen.
    - ADCS-1, EPS-1 and FSW-1 stay Draft.
    - All MissionItems are frozen.
    - The SRR milestone is Done.
    - The Baseline snapshot has 6 requirement refs plus 14 mission refs.
  - `test_new_system_requirement_after_srr_needs_cr(seeded)`: after the SRR freeze, creating `SYS-F3` raises FrozenError. Creating `ADCS-2` saves.
  - `test_pdr_blocks_unagreed_interfaces(seeded)`: `gate_check("PDR")` has 12 "not Agreed" blockers.
  - `test_open_flag_blocks(seeded)`: change P-07's mass. Then `gate_check("SRR")` is unchanged (EPS-1 isn't in SRR scope), while `gate_check("CDR")` has a blocker for `requirement:EPS-1`.
  - `test_baseline_diff(seeded)`: after the SRR freeze, edit SYS-F1's notes. `baseline_diff` is `{"notes": ("", "x")}`.
  - `test_freeze_twice_refused(seeded)`.
- [ ] **Step 2:** Run them. Expected: they fail.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run `pytest -q`. Expected: all pass.
- [ ] **Step 5:** Commit: `"Add review gates and baselines"`.

---

### Task 9: Dashboard warnings

**Files:**
- Create: `core/warnings.py`, `tests/test_warnings.py`

**Interfaces:**
- Produces: `@dataclass Warning(kind: str, ref: str | None, message: str)` and `dashboard_warnings(fig: Figures) -> list[Warning]`. The kinds:
  - `threshold`: the seven checks from the spec, against the Parameter thresholds:
    - mass_margin < min_mass_margin
    - total_cost > cost_budget
    - energy_margin < min_energy_margin
    - torquer_current_a > torquer_driver_max_a
    - cage_current_a > cage_driver_max_a
    - cage_power_total_w > cage_supply_max_w
    - downlink_time_min > the Downlink phase's duration_min

    Also: any figure that is None → `"X can't be computed (check inputs)"`.
  - `orphan`: non-Objective requirements with no live parent
  - `gap`: requirements with no child requirements and no stored link of kind satisfies/implements/constrains targeting them
  - `requirement`: `requirement_warnings` for each requirement

- [ ] **Step 1:** Write `tests/test_warnings.py`:
  - `test_seed_warnings(seeded)`:
    - no threshold or orphan warnings
    - gap refs == `{"requirement:ADCS-1"}`
    - requirement-kind refs == `{MIS-1, SYS-P1, SYS-P2, ADCS-1, EPS-1, FSW-1}`
  - `test_threshold_trips(seeded)`: set parameter `cost_budget` to 500 → one threshold warning mentioning cost.
  - `test_torquer_current(seeded)`: set `torquer_drive_v` to 30 → a threshold warning mentioning the torquer driver.
- [ ] **Step 2:** Run them. Expected: they fail.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run `pytest -q`. Expected: all pass.
- [ ] **Step 5:** Commit: `"Add dashboard warnings"`.

---

### Task 10: Snapshot and restore

**Files:**
- Create: `core/snapshot.py`, `core/management/commands/{snapshot,restore}.py`, `tests/test_snapshot.py`

**Interfaces:**
- Produces, `write_snapshot(repo_root: Path) -> list[Path]`. Files are UTF-8 with no BOM, `\n` line endings, written with the `csv` module (minimal quoting). It writes:
  - `repo_root/docs/requirements/requirements.csv`
    - header exactly `ID,Traced from,Type,Requirement,Rationale,Owner,Verification method,Verification level,Verification lead,Status,Evidence`
    - Owner and Verification lead are role names
    - Evidence is the URLs joined with `"; "`
    - live rows in code order: MO, MIS, SYS-F, SYS-P, then the rest alphabetically
  - `repo_root/software-stack.csv`, header exactly `Phase,Tool,Owner,Status,Cost,Purpose,Notes`, in seed order
  - `repo_root/tracker/data/<kind>.csv` for every KIND except evidence. Headers are the model's field verbose names; computed columns are included for parts (Total cost ($), Flight mass (g)) and risks (Score).
  - `repo_root/tracker/data/backup.json` = `dumpdata core --indent 2` (includes deleted rows, links, flags, log, CRs and baselines)
- Produces, `restore(path: Path, force: bool = False) -> None`:
  - refuses (`CommandError`) if any Requirement exists unless `force`
  - with force, it flushes the `core` tables first
  - then runs `loaddata` (raw saves; no guards, no log)
- Commands:
  - `snapshot [--repo PATH]`. Default: `BASE_DIR.parent`.
  - `restore [--file PATH] [--force]`. Default: `BASE_DIR/"data"/"backup.json"`.
- `last_snapshot_age_days() -> float | None`: from the mtime of `backup.json`.

- [ ] **Step 1:** Write `tests/test_snapshot.py`, using `tmp_path` as `repo_root`:
  - `test_requirements_csv_header_and_rows(seeded, tmp_path)`: the header matches; there are 9 rows; FSW-1's "Traced from" is `SYS-F1; SYS-F2`.
  - `test_software_csv_header(seeded, tmp_path)`: the header matches; there are 31 rows.
  - `test_unicode_bytes(seeded, tmp_path)` (Review Focus 2):
    - Save SYS-P2 with a new rationale that keeps `A·m²`.
    - Snapshot. (Task 11 covers the form round trip.) The raw bytes don't start with `b"\xef\xbb\xbf"`, and they contain `"A·m²".encode()` and `"±[TBD] nT".encode()`.
  - `test_round_trip(seeded, tmp_path)`: snapshot, then `restore(backup, force=True)`. Part and Link counts and P-07's mass are unchanged.
  - `test_restore_refuses_non_empty(seeded, tmp_path)` (Review Focus 4): `restore(backup)` without force raises CommandError, and the data is unchanged.
- [ ] **Step 2:** Run them. Expected: they fail.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run `pytest -q`. Expected: all pass.
- [ ] **Step 5:** Commit: `"Add snapshot and restore commands"`.

---

### Task 11: The page shell, list pages, quick edit and item pages

**Files:**
- Create: `core/urls.py`, `core/views/items.py`, `core/templates/core/{base,list,detail,form}.html`, `core/templates/core/partials/{row,row_form,links,history,flags}.html`, `core/static/core/{app.css,app.js}`, `tests/test_views_items.py`
- Modify: `klapaucius/urls.py`, `core/registry.py` (add `KindSpec`)

**Interfaces:**
- Produces, `registry.py`:
  - `@dataclass KindSpec(kind, model, label, plural, slug, list_fields: list[str], form_fields: list[str], computed: list[tuple[str, str]])`. `computed` is a list of (column label, attribute or `calc` helper name).
  - `KINDS: dict[str, KindSpec]`, keyed by slug, for all 14 kinds except evidence.
  - List columns follow the Sheet tabs' column order (see the spec's table). Computed columns: part Total cost ($) and Flight mass (g); risk Score.
- URLs, all by primary key:

  | URL | Purpose |
  |---|---|
  | `/<slug>/` | list |
  | `/<slug>/new/` | create |
  | `/<slug>/<pk>/` | detail |
  | `/<slug>/<pk>/edit/` | GET full form, or with `?row=1` the row form fragment; POST |
  | `/<slug>/<pk>/delete/` | POST |
  | `/<slug>/<pk>/links/` | POST: add a link (kind, other ref, direction) |
  | `/links/<id>/remove/` | POST |
  | `/operator/` | POST: sets `session["operator"]` |
  | `/<slug>/<pk>/evidence/` | POST: requirements only; adds Evidence |

- Detail and edit URLs use `<int:pk>`, so the fixed paths in Task 12 (`/requirements/tree/` and others) don't collide.
- `Interface.status` is **not** in its `form_fields`. Only the Agree page (Task 13) and change requests change it, so an interface can't be marked Agreed without both sign-offs. Requirement `status` is editable; the guard and `clean()` police its transitions.
- Every POST form has a `reason` field. Views wrap the save in `change_context(reason=..., change_request=<CR from ?cr=CR-00N if Approved>)`.
- `FrozenError` and `ValidationError` are rendered as form errors with HTTP 400. A FrozenError message includes a link to `/cr/new/?ref=<ref>`.
- List page:
  - a sortable table (client-side sort in `app.js`) with a search box (client-side filter)
  - status cells get a CSS class `st-<slugified status>`, coloured like the Sheet's dropdowns
  - frozen rows show a lock marker
  - clicking a row fetches `?row=1` and swaps in the form; Enter submits via `fetch`; the response replaces the row (200) or shows errors (400)
- Detail page:
  - the fields
  - links: upstream and downstream from `all_links`, with add/remove
  - open flags, with a clear button (Task 13 adds the URL; until then show them read-only)
  - history (ChangeEntry for this ref)
  - baseline diffs (`baseline_diff` against each Baseline that contains the ref)
- `base.html` has the nav from the spec, the operator picker, and Django messages.

- [ ] **Step 1:** Write `tests/test_views_items.py` (Django `client`, `seeded`):
  - `test_every_list_page_renders`: GET `/<slug>/` is 200 for every KINDS slug.
  - `test_part_list_has_sheet_columns`: the response contains `"Unit cost ($)"` and `"P-07"`.
  - `test_quick_edit_saves_and_logs`: POST `/parts/<P-01 pk>/edit/?row=1` with the row fields and `unit_cost=41`, `reason=quote` → 200; P-01 unit_cost is 41; the latest ChangeEntry reason is "quote"; the operator is the session operator after POST `/operator/` with `name=Dalton`.
  - `test_detail_shows_links_and_history`: GET P-07 detail contains `IF-01`, `EPS-1`, `R-05` and `Seed from Sheet revision 12`.
  - `test_add_link_via_page`: POST a link P-02 → R-03 (affects) → it exists.
  - `test_frozen_quick_edit_is_400` (Review Focus 5): freeze SYS-F1 (status Frozen via `.update()`), then POST a text change → 400; the body contains `"change request"` and `/cr/new/?ref=requirement:SYS-F1`; the text is unchanged.
  - `test_unicode_form_round_trip` (Review Focus 2): POST SYS-P2's edit form unchanged with a new reason → its text still contains `"A·m²"`.
  - `test_delete_with_dependents_shows_error`: POST delete on SYS-F1 → 400 with `SYS-P1` in the body.
- [ ] **Step 2:** Run them. Expected: they fail.
- [ ] **Step 3:** Implement. Keep `app.js` dependency-free (sort, filter, quick-edit swap). Keep `app.css` plain: readable table density, sticky header, status colours.
- [ ] **Step 4:** Run `pytest -q`. Expected: all pass.
- [ ] **Step 5:** Run `python manage.py migrate && python manage.py seed && python manage.py runserver`. Load `/parts/` and `/requirements/`. Edit a row with the keyboard only, and confirm it's about as quick as a Sheet row.
- [ ] **Step 6:** Commit: `"Add list, quick-edit and item pages"`.

---

### Task 12: Dashboard, budgets, calculators and the special views

**Files:**
- Create: `core/views/pages.py`, `core/views/budgets.py`, and templates `dashboard.html`, `req_tree.html`, `bom.html`, `n2.html`, `risk_grid.html`, `budgets.html`, `calculators.html`, `mission.html`; `tests/test_views_pages.py`
- Modify: `core/urls.py`

**Interfaces:**
- Consumes: `compute_figures`, `dashboard_warnings`, `open_flags`, `ChangeRequest`, `last_snapshot_age_days`.
- URLs:

  | URL | Page |
  |---|---|
  | `/` | dashboard |
  | `/requirements/tree/` | requirements tree |
  | `/parts/bom/` | BOM |
  | `/interfaces/n2/` | N² matrix |
  | `/risks/grid/` | risk grid |
  | `/budgets/` | budgets |
  | `/calculators/` | calculators |
  | `/mission/` | mission (MissionItem rows, editable like a list) |

- **Dashboard:**
  - Title, plus MO-1's text.
  - The Sheet's 20 figures, in its four rows and order (spec sketch), formatted as the Sheet does: `$663`, `82%`, `0.7`, `733`, `8`, `299`, `0 of 23`, `13.6`, `1.23`, `0.219`. None shows `—`.
  - Then three panels: Needs review (open flags grouped by target, with the source and message), Rule warnings (`dashboard_warnings`), and Open change requests (state Submitted or Approved).
  - Then "Last snapshot: N days ago", or "never".
- **N²:** rows and columns are the subsystems that appear in any interface, in seed order. Each cell is the count of interfaces from row to column, linking to a filtered interface list (`/interfaces/?from=X&to=Y`; the list view supports `?field=value` filters).
- **Risk grid:** a 5×5 grid (likelihood rows 5→1, consequence columns 1→5) listing risk codes. Cells with score ≥ 15 are red, ≥ 8 amber, else green.
- **Requirements tree:** nested lists from the Objectives down via `traced_from`. A requirement with two parents appears under each, marked `(also under …)`.
- **BOM:** parts grouped by subsystem, with subtotals of cost and flight mass, flight subsystems first.
- **Budgets:** the five Sheet budget tables, with the same rows and computed columns. Input cells (allocations, power mW values, durations, data rows, budget parameters) are quick-editable rows reusing Task 11's partials.
- **Calculators:** three sections (Torquer, Detumble, Cage). Each input row is a Parameter (quick-editable), and output rows come from Figures with the Sheet's units and notes.

- [ ] **Step 1:** Write `tests/test_views_pages.py`:
  - `test_dashboard_figures`: GET `/` contains `$663`, `$1,000`, `$337`, `0 of 23`, `354`, `82%`, `0.7`, `733`, `8`, `299`, `0 of 12`, `0 of 31`, `13.6`, `1.23`, `0.219` and `SRR — System Requirements Review`.
  - `test_dashboard_panels`: after changing P-07's mass, GET `/` contains `EPS-1` under "Needs review"; it always contains `ADCS-1` (gap) under "Rule warnings".
  - `test_n2_counts`: the response context's `matrix["OBC"]["ADCS"] == 3`, `["EPS"]["OBC"] == 1` and `["ADCS"]["ADCS"] == 1`.
  - `test_risk_grid`: R-01 is in the cell (4, 4), with class `risk-high`.
  - `test_tree_shows_fsw1_under_both_parents`: FSW-1 appears twice.
  - `test_budgets_and_calculators_render`: both 200; the calculators page contains `0.2185` (dipole, 4 significant figures) and `42.4`.
  - `test_zero_input_page_renders`: set `regulator_efficiency` to 0 → `/` and `/budgets/` are 200 and contain `—`.
- [ ] **Step 2:** Run them. Expected: they fail.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run `pytest -q`. Expected: all pass.
- [ ] **Step 5:** Commit: `"Add dashboard, budgets, calculators and matrix views"`.

---

### Task 13: Workflow pages: needs review, change requests, change log, schedule and freeze, interface agreement

**Files:**
- Create: `core/views/workflow.py`, and templates `review.html`, `cr_list.html`, `cr_detail.html`, `cr_form.html`, `log.html`, `schedule.html`, `gate.html`, `agree.html`; `tests/test_views_workflow.py`
- Modify: `core/urls.py`, `detail.html` (the clear-flag button, and an "Agree" button on interfaces)

**Interfaces:**
- URLs:

  | URL | Purpose |
  |---|---|
  | `/review/` | open flags grouped by target, filterable by owner role (`owner_role_name()` of the target) |
  | `/review/<id>/clear/` | POST, with a note |
  | `/cr/` | change request list |
  | `/cr/new/?ref=…` | form: title, reason, refs (pre-filled; one ref per line, validated as resolvable **or** a well-formed code for a new item) |
  | `/cr/<code>/` | change request detail |
  | `/cr/<code>/submit/` | POST |
  | `/cr/<code>/sign/` | POST: role, person, decision, comment |
  | `/cr/<code>/implement/` | POST |
  | `/log/` | change log |
  | `/schedule/` | schedule |
  | `/schedule/gate/<review>/` | GET: blocker list with waiver inputs; POST: freeze |
  | `/interfaces/<pk>/agree/` | GET form for the two owner sign-offs; POST |

- **CR detail:** the state, required roles with their sign-offs, the affected items (each linking to its edit page with `?cr=<code>` when Approved), and the before/after of every ChangeEntry with this change request.
- **Change log:** ChangeEntry rows, newest first, paginated at 100, with filters `kind`, `subsystem` (via the resolved item's `subsystem_name()`), `since` (date) and `cr`.
- **Schedule:** the Milestone list (editable like other lists), plus a "Gate check / Freeze for SRR | PDR | CDR" button on each review milestone without a Baseline.

- [ ] **Step 1:** Write `tests/test_views_workflow.py`:
  - `test_clear_flag_page`: change P-07's mass; POST clear on EPS-1's flag → it's not in `/review/`.
  - `test_cr_end_to_end`:
    - Agree IF-02 via `/interfaces/<pk>/agree/` (EPS lead + ADCS lead).
    - Create a CR for IF-02 via `/cr/new/`; submit; sign as Systems lead, EPS lead and ADCS lead → Approved.
    - POST an edit to IF-02 with `?cr=CR-001` → 200.
    - Implement → IF-02 Agreed.
    - The CR detail shows the edited description before and after.
  - `test_gate_page_lists_warnings_and_freezes`: GET `/schedule/gate/SRR/` lists MIS-1; POST with waiver reasons for every key → redirect; SYS-F1 is Frozen.
  - `test_gate_without_waivers_400`: POST with no waivers → 400, and nothing is frozen.
  - `test_log_filters`: after two edits on different parts, `/log/?kind=part&since=<today>` shows both, and `?cr=CR-999` shows none.
- [ ] **Step 2:** Run them. Expected: they fail.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run `pytest -q`. Expected: all pass.
- [ ] **Step 5:** Commit: `"Add review, change request, log and gate pages"`.

---

### Task 14: Docs and an end-to-end check

**Files:**
- Create: `tracker/README.md`
- Modify: `README.md` (repo root)

- [ ] **Step 1:** Write `tracker/README.md` with:
  - Setup: venv, `pip install -r requirements.txt`, `python manage.py migrate`, `python manage.py seed`, `python manage.py runserver`.
  - The daily habit: work, then `python manage.py snapshot`, then commit.
  - Recovery: `python manage.py restore --force`.
  - How flags, freezing and change requests work, as one short paragraph each, linking to the SE playbook.
- [ ] **Step 2:** Update the root README:
  - The "Project tracker" section points at `tracker/`.
  - It says the CSVs are now snapshots of the app.
  - It says the Sheet is read-only until cutover.
- [ ] **Step 3:** End-to-end check, from a fresh clone:
  - In a temp directory: `migrate`, `seed`, `runserver`.
  - Use Playwright to load `/`, `/parts/`, `/interfaces/n2/` and `/calculators/`; screenshot each at deviceScaleFactor 1; check for no 500s and no console errors.
  - Run `snapshot` against a temp copy of the repo, and `git diff` the two CSVs against the committed ones.
  - Expected: no change to the header or column order. The only differences are places where the Sheet is newer than the committed CSV:
    - requirements.csv: FSW-1's Owner `FSW lead` → `OBC / FSW lead`, and the SYS-F2 and SYS-P2 rationale wording
    - software-stack.csv: the notes on NASA DAS, Budget spreadsheets, Basilisk and SatNOGS
  - List every other difference in the report.
- [ ] **Step 4:** Run `pytest -q`. Expected: all pass.
- [ ] **Step 5:** Commit: `"Document the tracker app and point the README at it"`.

---

## Cutover (after the build; done by the session, not a task)

1. Re-read every tab of the live Sheet with the Claude Docs connector. Regenerate `tracker/seed/sheet.json` with the same shape as the fixture. Keep the hand links, and add any new ones the Sheet text implies.
2. Run `seed --force` locally, then `snapshot`, and commit the CSVs.
3. Tell the user that the Sheet is now a read-only reference.
