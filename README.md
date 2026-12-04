# Klapaucius V1

Student CubeSat project.

## Software stack

[`software-stack.csv`](software-stack.csv) lists the tools for end-to-end CubeSat development, grouped by phase (mission design, systems engineering, mechanical, thermal, electrical, RF, ADCS, flight software, ground segment), with owner, setup status, cost (free / Ansys / school license), purpose, and notes.

The software stack is now kept in the [project tracker app](tracker/) (Software page). This CSV is a snapshot the app writes; edit it there, not here.

## Project tracker

[`tracker/`](tracker/) is the project tracker: a small web app you run locally (see [`tracker/README.md`](tracker/README.md) for setup). It holds the dashboard, mission and ConOps, requirements, subsystems, parts and costs with purchase links, mass / power / energy / data / cost budgets, torquer and Helmholtz cage calculators, interfaces with an N² diagram, risks, schedule, team, software stack, and resources. It also enforces the [SE playbook](docs/SE-PLAYBOOK.md): every change is logged, linked items get flagged for review, and frozen items change only through an approved change request.

A read-only copy is published at <https://dgadapee00.github.io/Klapaucius-V1/> and updates every time a snapshot is pushed to `main`.

The CSV files in this repo (`docs/requirements/requirements.csv`, `software-stack.csv`, and the tables in `tracker/data/`) are snapshots written by the app with `python manage.py snapshot`. Edit the data in the app, not in the CSVs.

The old [Klapaucius V1 Project Tracker Sheet](https://claude.ai/artifact/R267hCXntkgy2kePJooYAJ) is read-only until cutover. After its last capture it stays only as a reference.

## How we work

[`docs/SE-PLAYBOOK.md`](docs/SE-PLAYBOOK.md) is the team's one-page systems engineering process: phases and reviews, what gets frozen when, change control, core documents, and which handbook sections to read.

[`docs/requirements/`](docs/requirements/) holds the requirements register (`requirements.csv`) and a guide to filling it in. It starts with one worked example chain for the detumble demo.

## References

- [NASA Systems Engineering Handbook, SP-2016-6105 Rev 2](docs/references/NASA_SP-2016-6105_Rev2_Systems_Engineering_Handbook.pdf): NASA's reference for requirements, interfaces, verification, technical reviews, and risk management. U.S. Government work, public domain. Source: [NASA Technical Reports Server](https://ntrs.nasa.gov/citations/20170001761).
