# Requirements

[`requirements.csv`](requirements.csv) is the requirements register. The rows filled in today are a worked example (the detumble chain); every `[TBD]` is a decision for the team.

## Columns

| Column | What goes in it | Accounting equivalent |
|---|---|---|
| ID | Unique ID (see scheme below) | Workpaper reference |
| Traced from | Parent ID(s), separated by `;` | Cross-reference to source schedule |
| Type | Objective, Mission, Functional, Performance, Allocated, or Derived | — |
| Requirement | One "shall" statement | — |
| Rationale | Why it exists, assumptions, and why other options were ruled out | Memo supporting a position |
| Owner | Who writes and approves changes | Preparer |
| Verification method | Test, Analysis, Inspection, or Demonstration | How the number was tested |
| Verification level | System, Subsystem, or Component | Account vs. consolidated level |
| Verification lead | Who proves it | Reviewer |
| Status | Draft, Frozen, or Verified | — |
| Evidence | Link to the test report or analysis that closes it | Tickmark to support |

## Types (from the handbook's flowdown, Figure 4.2-3)

- **Functional** — what the spacecraft must do.
- **Performance** — how well it must do it.
- **Allocated** — a share of a parent; the shares must add up to the parent.
- **Derived** — a new requirement created by a design choice. Its rationale names that choice.

## ID scheme

`MO-n` mission objective · `MIS-n` mission · `SYS-Fn` / `SYS-Pn` system functional / performance · subsystem prefix for everything below (`ADCS-`, `EPS-`, `FSW-`, `STR-`, `THM-`, `COM-`, `OBC-`). IDs are never reused, even if a requirement is deleted.

## Writing a good requirement

- One "shall" per requirement; no "and" joining two needs.
- Measurable: a number with units, or a clear pass/fail.
- States *what*, not *how*. If it must say how, the rationale explains why.
- Every requirement has a parent (except objectives) and a verification method.
- Full checklist: handbook Appendix C, printed page 236.

## Rules

- A requirement with no parent is scope creep; a parent nothing satisfies is a gap.
- If a subsystem can't meet its allocation, raise it and renegotiate the parent. Don't quietly miss it.
- Once **Frozen** (at SRR for mission and system requirements), changes follow the change-control rule in the [playbook](../SE-PLAYBOOK.md).
