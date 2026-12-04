# Klapaucius V1 Project Tracker

A small local web app that keeps the project's systems engineering data in one place: mission, requirements, subsystems, parts and costs, budgets, calculators, interfaces, risks, schedule, team, software stack and resources. It replaces the Project Tracker Sheet, and it enforces the rules in the [SE playbook](../docs/SE-PLAYBOOK.md): every change is logged, linked items get flagged for review, and frozen items change only through an approved change request.

One person runs it on their own computer. There are no logins: you pick a name ("Working as …" at the top right) and every change is recorded under it.

## Setup

You need Python 3.12 or newer.

```bash
cd tracker
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed            # loads the project data from seed/sheet.json
python manage.py runserver
```

Then open <http://127.0.0.1:8000/>.

If someone has already committed a snapshot, start from that instead of the seed, so you keep the history: run `python manage.py restore` in place of `seed`.

## The daily habit

1. Work in the app.
2. Run `python manage.py snapshot`. It writes:
   - `docs/requirements/requirements.csv` and `software-stack.csv` (the same columns as before)
   - one CSV per table in `tracker/data/`
   - `tracker/data/backup.json`, the complete database with its history
3. Commit and push. The CSVs give readable diffs on GitHub, and the backup is what you restore from.

The dashboard shows how long ago the last snapshot was taken.

## Recovery

If the database is lost or broken, rebuild it from the last committed backup:

```bash
python manage.py restore --force
```

`--force` replaces whatever is in the database. Without it, `restore` refuses to overwrite data.

## How it works

**Links and needs-review flags.** Items are linked: a requirement traces from its parent, a part satisfies a requirement, a risk affects a subsystem, and so on. Add links on an item's page. When you change something significant (a part's mass, a requirement's text, an interface's status), every item linked directly to it gets a needs-review flag. Look at each flagged item on the **Needs review** page, edit it if the change breaks it, then clear the flag with a short note. A flag never spreads further than one link, so you see what's affected without a flood.

**Freezing.** A review freezes what the [playbook](../docs/SE-PLAYBOOK.md#what-gets-frozen-and-when) says it freezes. SRR freezes the mission and the system requirements. PDR freezes interfaces, budgets and allocations. CDR freezes all requirements and their verification. Freeze a review from the **Schedule** page. The gate check lists anything that isn't ready, such as a requirement without a parent or an interface that isn't Agreed. Fix each item, or waive it with a reason. The waivers and a snapshot of every frozen item are kept as that review's baseline. An item's page shows what has changed since the baseline. An interface is also frozen as soon as both owners agree it.

**Change requests.** To change a frozen item, open a change request that lists the affected items. Submitting it works out who must sign, following the [playbook's change control rule](../docs/SE-PLAYBOOK.md#what-gets-frozen-and-when): a budget or interface change needs the Systems lead plus the lead of every subsystem it touches, and any other change needs the owner of each item. Once every required role approves, the change request page shows an edit button for each affected item. Edits made through those buttons are logged against the change request. Mark it implemented when you're done, and the affected items are locked again.

**Change log.** Every create, edit, delete, link, sign-off and freeze is recorded with who, when, what changed and why. Each item's page shows its history, and the **Change log** page shows all of it. You can filter the log by kind, subsystem, date or change request.

## Read-only copy on GitHub Pages

A read-only copy of the tracker is published at <https://dgadapee00.github.io/Klapaucius-V1/>, so anyone can browse the dashboard, budgets, requirements, N² diagram and change log without installing anything. It's rebuilt automatically from `tracker/data/backup.json` each time a snapshot is pushed to `main` (the workflow is `.github/workflows/pages.yml`). It has no editing: changes are made in the app, then you take a snapshot, commit and push.

The site is public, like the repo. The change log on it shows the names people type in "Working as".

**One-time setup:** in the repo on GitHub, go to Settings → Pages and set **Source** to **GitHub Actions**. Then run the workflow once from the Actions tab ("Publish tracker to Pages" → Run workflow), or push a snapshot.

To build the site locally: `python manage.py build_site --out ../_site --base /Klapaucius-V1/`.

## Commands

| Command | What it does |
|---|---|
| `python manage.py seed [--force]` | Load `seed/sheet.json` (the data captured from the Sheet) into an empty database |
| `python manage.py snapshot` | Write the CSVs and `data/backup.json` |
| `python manage.py restore [--force]` | Rebuild the database from `data/backup.json` |
| `python manage.py build_site --out DIR --base /PATH/` | Write the read-only static copy |
| `pytest -q` | Run the tests |
