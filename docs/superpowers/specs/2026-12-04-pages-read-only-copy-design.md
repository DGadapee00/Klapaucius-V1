# Read-only copy of the tracker on GitHub Pages: design

Approved 2026-12-04. Short design for a small change.

## Intent

The team wants to look at the tracker from any browser without running the app: the dashboard, budgets, requirements, N² diagram and change log. Editing stays in the local app. A hosted, editable app with logins is a separate, later project.

## Goals, non-goals, anti-goals

- **Goals:** a public, read-only copy of every page a person browses, rebuilt automatically when the snapshot on `main` changes.
- **Non-goals:** editing, sign-offs, change requests, or filters that need a server.
- **Anti-goals:**
  - figures on the site that differ from the app's
  - edit buttons or forms that look usable but do nothing

## Constraints

- The repo is public, so the site is public. The data is already public in the CSVs. The change log shows the names people type in "Working as".
- GitHub Pages serves files only, under `/<repo>/`.
- Pages must be switched on by the user (Settings → Pages → Source: GitHub Actions). The session cannot do it.

## Approaches

1. **Render the app's own pages to static HTML (chosen).** A management command loads `backup.json`, renders every page through the real views and templates in read-only mode, and writes HTML. A GitHub Action builds and deploys it. The figures come from the same code as the app.
2. **Commit the generated HTML to the repo.** Rejected: every snapshot would add a wall of noisy diffs.
3. **A separate JavaScript site that reads the CSVs.** Rejected: it would duplicate `calc.py`, and its numbers could drift from the app's.

## Design

- **`python manage.py build_site --out DIR --base /Klapaucius-V1/`:**
  - Crawls the app with Django's test client in read-only mode, starting from `/` and following every internal link.
  - Writes each page as `<path>/index.html`.
  - A URL with a query string (a filtered list, or a page of the change log) gets its own directory.
  - Every internal link is rewritten to its file location under the base path.
  - Copies the static CSS and JS.
- **Read-only mode** (the `TRACKER_READ_ONLY` setting):
  - Templates hide edit, add, delete, link, evidence, clear-flag, sign, submit, implement, agree and gate controls, plus the "Working as" box and the filter forms that need a server.
  - Quick edit is off.
  - The search box at the top of each list still works.
  - A banner says it's a read-only copy, gives the date of the last recorded change, and says to edit in the local app.
  - Any POST is refused with 403.
- **Workflow `.github/workflows/pages.yml`:**
  - Runs on a push to `main` that touches `tracker/**`, or on manual dispatch.
  - Steps: install, `migrate`, `restore`, `build_site`, upload the Pages artifact, deploy.

## Left to the builder

The exact URL-to-directory naming for query strings, the banner wording, and which links the crawler skips (edit, new, agree, gate, and POST-only URLs).
