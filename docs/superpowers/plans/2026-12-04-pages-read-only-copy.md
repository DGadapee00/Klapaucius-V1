# Read-only Pages Copy Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Publish a public, read-only copy of the tracker to GitHub Pages, rebuilt from the committed snapshot on every push to `main`.

**Architecture:** A `TRACKER_READ_ONLY` setting switches templates into read-only mode. A `build_site` command crawls the app with Django's test client, writes each page as static HTML, and rewrites internal links under the Pages base path. A GitHub Actions workflow runs `migrate`, `restore` and `build_site`, then deploys.

**Tech Stack:** Django 5.2, pytest-django, GitHub Actions (`actions/upload-pages-artifact`, `actions/deploy-pages`).

**Spec:** `docs/superpowers/specs/2026-12-04-pages-read-only-copy-design.md`

## Global Constraints

- No new Python dependencies.
- Figures come only from the app's own views and templates, rendered unchanged.
- The read-only site contains no `<form method="post">` and no edit, add or delete links.
- The site lives under the base path `/<repo>/` (for this repo, `/Klapaucius-V1/`).

## Review Focus

1. **Item and subsystem names with spaces or slashes** ("Test equipment", "OBC / FSW lead") in query-string links → they map to valid directory names, and the links resolve.
2. **A link the crawler skips** (for example, an edit URL left in some template) → it is never written as a dead link to a missing file. The test checks that every internal href resolves to a written file.
3. **The change log with more than 100 entries** → the `?page=2` pages are crawled and linked.
4. **The live app is unaffected** → with `TRACKER_READ_ONLY` off, every existing test still passes, and POST still works.
5. **Static assets under the base path** → the CSS and JS load from `/<repo>/static/…`.

---

### Task 1: Read-only mode and the `build_site` command

**Files:**
- Modify:
  - `tracker/klapaucius/settings.py`: add `TRACKER_READ_ONLY = False`
  - `core/context_processors.py`: add `read_only` and `data_as_of`
  - `core/middleware.py`: return 403 on a non-GET request when read-only
  - templates: `base.html`, `list.html`, `partials/row.html`, `detail.html`, `dashboard.html`, `review.html`, `cr_list.html`, `cr_detail.html`, `log.html`, `schedule.html`, `budgets.html`, `calculators.html`
- Create:
  - `core/site_builder.py`
  - `core/management/commands/build_site.py`
  - `tests/test_site_builder.py`

**Interfaces:**
- Produces:
  - `build_site(out_dir: Path, base: str) -> list[Path]`, which renders with `override_settings(TRACKER_READ_ONLY=True)`
  - the command `build_site --out DIR --base /X/`
  - the helper `page_path(url: str) -> str`, which maps a URL to a relative directory: `/parts/` → `parts`, `/` → `""`, `/interfaces/?from_subsystem=Test equipment&to_subsystem=ADCS` → `interfaces/q/from_subsystem-test-equipment--to_subsystem-adcs`, using slugified pairs joined by `--`

- [ ] **Step 1:** Write `tests/test_site_builder.py`. Each test uses the `seeded` fixture and `tmp_path`.
  - `test_page_path`:
    - `page_path("/") == ""`
    - `page_path("/parts/") == "parts"`
    - the interfaces example above
  - `test_site_has_core_pages`:
    - `index.html` contains "$663" and "Read-only copy"
    - `parts/index.html`, `interfaces/n2/index.html`, `calculators/index.html` and `log/index.html` all exist
  - `test_site_has_no_edit_controls`: no written file contains `method="post"`, `/edit/`, `/new/` or `data-edit-url`.
  - `test_every_internal_link_resolves`: every `href` or `src` that starts with the base resolves to a written file (`<dir>/index.html` or a static file).
  - `test_n2_filtered_page_written`: the N² page links to an `interfaces/q/…` directory that exists and lists IF-03.
  - `test_log_pagination`: after 120 part edits, `log/q/page-2/index.html` exists.
  - `test_read_only_refuses_post`: with `override_settings(TRACKER_READ_ONLY=True)`, a POST to `/operator/` returns 403.
- [ ] **Step 2:** Run `pytest -q tests/test_site_builder.py`. Expected: FAIL (import error).
- [ ] **Step 3:** Implement read-only mode in the settings, context processor, middleware and templates. In read-only mode:
  - wrap every editing control in `{% if not read_only %}`
  - leave `data-edit-url` out of rows
  - hide the "Working as" form
  - show the banner "Read-only copy · data as of <date of the latest ChangeEntry> · edit in the local app (see tracker/README.md)"
- [ ] **Step 4:** Implement `site_builder.build_site`:
  - Crawl with a queue starting from `/`.
  - Parse hrefs with a regex.
  - Skip external links, `#` anchors, and any path containing `/edit/`, `/new/`, `/agree/`, `/gate/`, `/operator/`, `/links/` or `/clear/`.
  - Strip skipped links from the HTML.
  - Rewrite every kept link to `base + page_path + "/"`.
  - Copy `core/static` to `out/static`.
  - Rewrite `/static/` to `base + "static/"`.
  - Write a 404.html.
- [ ] **Step 5:** Run `pytest -q`. Expected: all pass.
- [ ] **Step 6:** Commit with the message "Add read-only mode and a static site builder".

### Task 2: Pages workflow and docs

**Files:**
- Create: `.github/workflows/pages.yml`
- Modify: `tracker/README.md`, `README.md`

- [ ] **Step 1:** Write the workflow:
  - Triggers: `push` to `main` with `paths: [tracker/**]`, plus `workflow_dispatch`.
  - Permissions: `contents: read`, `pages: write`, `id-token: write`.
  - Concurrency group: `pages`.
  - Job `build`:
    - checkout
    - setup-python 3.12
    - `pip install -r tracker/requirements.txt`
    - `migrate`
    - `restore`
    - `build_site --out _site --base /${{ github.event.repository.name }}/`
    - `upload-pages-artifact` (path `_site`)
  - Job `deploy`: uses `deploy-pages`, with environment `github-pages`.
- [ ] **Step 2:** Validate the workflow locally:
  - Parse it with `python -c "import yaml…"`, or with Python's json if yaml isn't installed.
  - Run the job's shell steps by hand against a fresh clone.
  - Expected: `_site/index.html` exists, and a Playwright load of the built site (served by `python -m http.server`, with the base path mounted) shows no console errors and no 404s.
- [ ] **Step 3:** Docs:
  - `tracker/README.md`: a "Read-only copy on GitHub Pages" section covering the one-time Settings step, the URL `https://dgadapee00.github.io/Klapaucius-V1/`, and the fact that it updates on each push of a snapshot.
  - Root README: one line linking the site.
- [ ] **Step 4:** Run `pytest -q`, then commit with the message "Publish a read-only copy to GitHub Pages".
