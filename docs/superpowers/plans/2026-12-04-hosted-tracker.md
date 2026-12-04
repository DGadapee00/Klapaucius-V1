# Hosted Tracker Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Run the tracker online on PythonAnywhere's free plan, where team members sign in with GitHub, everyone edits everything, identity drives the audit trail and sign-offs, conflicting edits are refused, and GitHub pulls a nightly snapshot.

**Architecture:**
- One codebase with two modes, set by the `TRACKER_AUTH` environment variable: `none` (local, today's behaviour) and `github` (hosted).
- **Sign-in:** django-allauth's GitHub provider, plus a membership gate (a `TeamMember` record) and a login-required middleware.
- **Identity:** flows into the existing `change_context(operator=…)`.
- **Sign-offs:** take the member from the request.
- **Stale edits:** detected with a per-item version, which is the id of its latest ChangeEntry.
- **Snapshot:** a token-protected export endpoint feeds a scheduled GitHub Action, which commits the snapshot and dispatches the Pages workflow.

**Tech Stack:** Django 5.2, django-allauth `>=65.23,<66` (`[socialaccount]`), SQLite, pytest-django, GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-12-04-hosted-tracker-design.md`

## Global Constraints

- With `TRACKER_AUTH=none`, every existing test passes unchanged. The local behaviour, including the "Working as" box, is unchanged.
- In hosted mode:
  - Identity comes only from the signed-in member.
  - Nothing in the app edits or deletes ChangeEntry, SignOff or Baseline rows. Supersession is a new timestamp, not a deletion.
  - The Django admin is not routed.
- The only new dependency is `django-allauth[socialaccount]`.
- The app never holds a token that can write to GitHub.
- Operator label format: `"<display name> (@<login>)"`.
- Refusal message for a non-member: `"@<login> isn't on the Klapaucius team yet. Ask a Systems lead to add you."`
- Stale-edit message: `"Someone else changed <code> while you were editing (<operator>, <timesince> ago). Your changes weren't saved: reload to see theirs."`
- Message for a required role nobody holds: `"No one holds the <role> role. Ask a Systems lead to assign it."`

## Review Focus

1. **GitHub logins differ in case** (`DGadapee00` vs `dgadapee00`). Membership matching is case-insensitive, and a member can't be added twice under different cases.
2. **A crafted POST** that signs for a role the member doesn't hold, signs twice, or signs a superseded interface → 403 or 400, never recorded.
3. **A save with no version, or a stale one, from quick edit** → refused with the stale message in the row form, status 409, and the item unchanged. Hosted mode refuses a missing version; local mode allows it.
4. **An export request** with a wrong token, with no token, or as a GET from a signed-in browser → 404. The correct token yields a dump that `restore` loads.
5. **A deactivated member with an open session** → refused on their next request, and nothing they had pending is saved.

---

### Task 0: The user checks GitHub reachability (gate)

This task is done by the user, not in code.

- [ ] **Step 1:** Give the user the commands to run in a PythonAnywhere Bash console on a free account:
  - `curl -sS -o /dev/null -w "%{http_code}\n" -X POST https://github.com/login/oauth/access_token`
  - `curl -sS -o /dev/null -w "%{http_code}\n" https://api.github.com/user`

  Expected: each prints an HTTP status from GitHub (for example 404, 401 or 422). A failure looks like `curl: (56) CONNECT tunnel failed, response 403`.
- [ ] **Step 2:** If both reach GitHub, record that in the ledger and continue. If not, stop: the user requests an allowlist addition or chooses a fallback, per the spec's Risks.

### Task 1: Hosted settings and the two modes

**Files:**
- Modify: `tracker/klapaucius/settings.py`, `tracker/klapaucius/urls.py`, `tracker/requirements.txt`
- Create: `tracker/klapaucius/hosted.py`, `tests/test_settings_modes.py`

**Interfaces:**
- Produces:
  - `hosted.load(env: Mapping[str, str]) -> dict`. It returns the hosted overrides:
    - `SECRET_KEY`, `DEBUG=False`, `ALLOWED_HOSTS`
    - `CSRF_TRUSTED_ORIGINS`
    - `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, `SECURE_PROXY_SSL_HEADER`
    - `STATIC_ROOT`
    - `SOCIALACCOUNT_PROVIDERS` with the GitHub app id and secret
    - `TRACKER_EXPORT_TOKEN`

    It raises `ImproperlyConfigured` naming each missing variable. Required variables: `TRACKER_SECRET_KEY`, `TRACKER_HOST`, `TRACKER_GITHUB_CLIENT_ID`, `TRACKER_GITHUB_SECRET`, `TRACKER_EXPORT_TOKEN`.
  - `settings.TRACKER_AUTH in {"none", "github"}`, read from the environment, defaulting to `"none"`.
  - The allauth apps, middleware and authentication backends are always installed, so migrations are identical in both modes. `admin/` is routed only when `TRACKER_AUTH == "none"`.

- [ ] **Step 1:** Write the tests:
  - `test_hosted_requires_each_variable`: for each required variable, `load` without it raises, with the variable's name in the message.
  - `test_hosted_settings_are_secure`: `DEBUG` is False, the secure cookie flags are True, and `ALLOWED_HOSTS == [host]`.
  - `test_local_mode_is_default`: `settings.TRACKER_AUTH == "none"`.
- [ ] **Step 2:** Run `pytest -q tests/test_settings_modes.py`. Expected: FAIL (`hosted` doesn't exist yet).
- [ ] **Step 3:** Implement:
  - `pip install "django-allauth[socialaccount]>=65.23,<66"` and add it to `requirements.txt`.
  - Settings: when `TRACKER_AUTH == "github"`, apply `hosted.load(os.environ)`.
  - Run `makemigrations` only if allauth needs nothing beyond its own migrations.
- [ ] **Step 4:** Run `pytest -q`. Expected: all pass.
- [ ] **Step 5:** Commit: `"Add hosted settings and the local/github modes"`.

### Task 2: Team members, GitHub sign-in and identity

**Files:**
- Create:
  - `core/models/team.py` (`TeamMember`) and its migration
  - `core/auth.py` (the allauth adapter and helpers)
  - `core/management/commands/add_member.py`
  - templates `core/templates/account/login.html` and `core/refused.html`
  - `tests/test_auth.py`
- Modify: `core/middleware.py`, `core/context_processors.py`, `core/templates/core/base.html`, `core/registry.py` (a `member` kind for refs and logs, but no generic list page)

**Interfaces:**
- **`TeamMember(TrackedModel)`:**
  - Fields:
    - `KIND="member"`, `CODE_FIELD="github_login"`
    - `github_login`, unique, and stored with a case-insensitive unique constraint (`Lower`)
    - `display_name`
    - `roles`: a ManyToMany to Role
    - `active`: bool, default True
    - `user`: a OneToOne to `auth.User`, null, set on first sign-in
  - `label` property: `"<display_name> (@<github_login>)"`.
- **`core.auth`:**
  - `member_for(user) -> TeamMember | None`: returns an active member only.
  - `SocialAdapter.pre_social_login` matches GitHub `extra_data["login"]` case-insensitively to an active member. On no match it raises an immediate response that renders `refused.html` with the refusal message and status 403. On a match it links `member.user`.
- **Middleware**, when `TRACKER_AUTH == "github"`:
  - An unauthenticated request → redirect to the allauth login page. Exempt: `/accounts/…`, `/static/…` and `/export/backup.json`.
  - An authenticated user without an active member → log out and render `refused.html` with status 403.
  - Otherwise the operator is `member.label`, and `request.member` is set.
  - When `TRACKER_AUTH == "none"`, behaviour is unchanged.
- **`add_member <login> --name NAME [--role ROLE ...]`:** creates or reactivates a member and logs it with operator `"console"`.
- **Template:** in github mode, `base.html` shows "Signed in as <label> · Sign out" instead of "Working as".

- [ ] **Step 1:** Write the tests:
  - `test_signed_out_redirects_to_login` (github mode, via `override_settings`)
  - `test_member_label_recorded_on_change`: sign in as a member via `client.force_login`, edit P-01, and check that `ChangeEntry.operator == "Avery Ng (@averyng)"`
  - `test_non_member_refused`: call `pre_social_login` with a fake sociallogin whose login is `"stranger"`, and expect a 403 response
  - `test_login_match_is_case_insensitive`
  - `test_inactive_member_refused_next_request`
  - `test_add_member_command_creates_and_reactivates`
  - `test_export_path_exempt_from_login`: it reaches the view, whose own check is Task 5
  - `test_local_mode_keeps_working_as_box`
- [ ] **Step 2:** Run them. Expected: FAIL.
- [ ] **Step 3:** Implement as specified above.
- [ ] **Step 4:** Run `pytest -q`. Expected: all pass.
- [ ] **Step 5:** Commit: `"Sign in with GitHub; record members on every change"`.

### Task 3: The Team page, role holders, and self-granted roles

**Files:**
- Modify:
  - `core/views/items.py`, or create `core/views/team.py` with `/team/members/`
  - `core/models/domain.py` (`Role.person` filled from members in github mode)
  - `core/warnings.py` (the self-grant warning)
  - templates
- Create: `tests/test_team.py`

**Interfaces:**
- `/team/members/` lists members with their roles. Only members who hold "Systems lead" can POST add, edit or deactivate; anyone else gets 403.
- A change to a member's roles is logged as `ChangeEntry(ref="member:<login>", action="update", changes={"roles": [old_list, new_list]})`.
- `sync_role_names()`: in github mode, sets each `Role.person` to a comma-joined list of the active holders' display names, saved as a logged change. It runs after any membership or role change.
- `dashboard_warnings` adds kind `"self-grant"` for role changes made in the last 14 days where the entry's operator login equals the member's login. Message: `"<label> gave themselves <role> on <YYYY-MM-DD>"`.

- [ ] **Step 1:** Write the tests:
  - `test_only_systems_lead_manages_members`
  - `test_role_change_logged`
  - `test_role_person_follows_members`
  - `test_self_grant_warning_shown_for_14_days` (use `freezegun`-free time: set the entry timestamp directly)
  - `test_member_cannot_be_added_twice_by_case`
- [ ] **Step 2:** Run them. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run `pytest -q`. Expected: all pass.
- [ ] **Step 5:** Commit: `"Team page with role holders; surface self-granted roles"`.

### Task 4: Sign-offs by role holders, and two-sided interface agreement

**Files:**
- Modify:
  - `core/models/control.py`: `SignOff.member` (FK to TeamMember, null) and `SignOff.superseded_at` (null), plus a migration
  - `core/control.py`
  - `core/models/base.py`, or the Interface model's `after_change`, for supersession
  - `core/views/workflow.py`
  - templates `cr_detail.html`, `agree.html`, `detail.html`
- Create: `tests/test_signoff_roles.py`

**Interfaces:**
- **`control.sign(cr, role_name, person, decision, comment="", member=None)`:** if `member` is given and `role_name` is not among `member.roles`, it raises `PermissionDenied`. The person recorded is `member.label`.
- **`control.sign_interface(iface, role_name, decision, member) -> SignOff`.** Rules:
  - Only an Open interface can be signed.
  - The role must be `owner_from` or `owner_to`, and the member must hold it. Otherwise it raises `PermissionDenied`.
  - A role that already has a non-superseded Approve is refused.
  - A Reject is recorded and the interface stays Open.
  - When both owner roles have a non-superseded Approve, the status becomes Agreed (`action="state"`).
- **Supersession:** saving an Open interface with a change to any field in `controlled_fields()` sets `superseded_at=now` on its non-superseded sign-offs.
- **`control.agree_interface`:** unchanged, and still used in local mode.
- **CR detail when hosted:**
  - The role choices are the member's held roles that are required and not yet signed.
  - A required role with no active holder shows the no-holder message.
- **Views:** in github mode, a `PermissionDenied` → 403 error page.

- [ ] **Step 1:** Write the tests:
  - `test_sign_requires_holding_role`
  - `test_sign_records_member_label`
  - `test_interface_needs_both_sides`: one Approve leaves it Open; the second makes it Agreed
  - `test_same_member_signs_both_roles_separately`
  - `test_edit_supersedes_pending_signoff`: after a supersede, the second side signing doesn't make it Agreed, and the first must sign again
  - `test_reject_keeps_open`
  - `test_no_holder_message`
  - `test_local_agree_unchanged`
- [ ] **Step 2:** Run them. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run `pytest -q`. Expected: all pass.
- [ ] **Step 5:** Commit: `"Sign-offs by role holders; two-sided interface agreement"`.

### Task 5: Stale-edit detection

**Files:**
- Modify:
  - `core/models/base.py`: `TrackedModel.version` property, the id of the latest ChangeEntry for `self.ref`, or 0
  - `core/forms.py`: a hidden `version` field
  - `core/views/items.py`: the edit views
  - templates `form.html` and `partials/row_form.html`
- Create: `tests/test_stale_edit.py`

**Interfaces:**
- `edit_view` compares the POSTed `version` with `obj.version` before validating.
  - On a mismatch, or on a missing version when `TRACKER_AUTH == "github"`, it returns status 409. The row or full form shows the stale-edit message, and nothing is saved.
  - A missing version in local mode skips the check.

- [ ] **Step 1:** Write the tests:
  - `test_stale_full_edit_refused`: open the form, make another edit to the same item, then POST the old version → 409 with the message, and the field is unchanged
  - `test_stale_quick_edit_refused`
  - `test_missing_version_refused_when_hosted`
  - `test_missing_version_allowed_locally`
  - `test_fresh_version_saves`
- [ ] **Step 2:** Run them. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run `pytest -q`. Expected: all pass.
- [ ] **Step 5:** Commit: `"Refuse edits that would overwrite someone else's"`.

### Task 6: Export endpoint and nightly sync workflow

**Files:**
- Create: `core/views/export.py`, `.github/workflows/sync.yml`, `tests/test_export.py`
- Modify: `core/urls.py` (add `export/backup.json` before the generic patterns), `core/snapshot.py` (share the dump function)

**Interfaces:**
- **`GET /export/backup.json`:**
  - Requires the header `Authorization: Bearer <TRACKER_EXPORT_TOKEN>`, compared with `hmac.compare_digest`.
  - Returns `application/json`, the same dump as `snapshot` writes.
  - Returns 404 otherwise, including when the token setting is empty.
- **`sync.yml`:**
  - Triggers: a schedule (`cron: "17 3 * * *"` UTC, outside 06:00–09:00 Pacific) and `workflow_dispatch`.
  - Permissions: `contents: write`, `actions: write`.
  - Steps:
    1. Checkout and set up Python.
    2. `curl --fail` with the secret `TRACKER_EXPORT_TOKEN` against `${{ vars.TRACKER_URL }}/export/backup.json`, saving to `tracker/data/backup.json`.
    3. `migrate`, then `restore --force` into a fresh database, then `snapshot`.
    4. Commit, only if `git status --porcelain` shows changes, with the message "Nightly snapshot from the hosted tracker", and push to `main`.
    5. `gh workflow run pages.yml`.
  - Any failed step fails the run before the commit.

- [ ] **Step 1:** Write the tests:
  - `test_export_requires_token` (none, or wrong → 404)
  - `test_export_404_when_unconfigured`
  - `test_export_roundtrips_through_restore`
  - `test_export_ignores_signed_in_session`
- [ ] **Step 2:** Run them. Expected: FAIL.
- [ ] **Step 3:** Implement. Validate the YAML with `yaml.safe_load`.
- [ ] **Step 4:** Run `pytest -q`. Expected: all pass. Then run the workflow's shell steps by hand against a local `runserver` with a token set. Expected: the CSVs are regenerated, and there is no diff when nothing changed.
- [ ] **Step 5:** Commit: `"Nightly snapshot pulled from the hosted tracker"`.

### Task 7: Deployment kit and docs

**Files:**
- Create: `tracker/HOSTING.md`, `tracker/deploy/update.sh`, `tracker/deploy/wsgi_pythonanywhere.py` (a template the user pastes)
- Modify: `tracker/README.md`, `README.md`

- [ ] **Step 1:** Write `HOSTING.md` as numbered, click-by-click steps:
  1. Create the free PythonAnywhere account.
  2. Run the Task 0 check.
  3. Create a GitHub OAuth App. Homepage `https://<account>.pythonanywhere.com/`; callback `https://<account>.pythonanywhere.com/accounts/github/login/callback/`.
  4. In a PythonAnywhere Bash console:
     - `git clone https://github.com/DGadapee00/Klapaucius-V1.git`
     - `mkvirtualenv --python=python3.12 tracker`
     - `pip install -r requirements.txt`
  5. Write `~/tracker.env`, with every variable and how to generate the secret key and export token: `python -c "import secrets; print(secrets.token_urlsafe(48))"`.
  6. Web tab: manual configuration, Python 3.12.
     - Virtualenv path.
     - Paste the WSGI template.
     - Static mapping `/static/` → `.../tracker/staticfiles`.
     - Force HTTPS on.
  7. Run, in order:
     - `python manage.py migrate`
     - `collectstatic`
     - `restore`
     - `add_member <your login> --name "…" --role "Systems lead"`
     - Then reload.
  8. In the repo on GitHub:
     - Add the secret `TRACKER_EXPORT_TOKEN` and the variable `TRACKER_URL`.
     - Check Settings → Actions → General → Workflow permissions if the first sync can't push.
     - Run the sync workflow once.
  9. Set a monthly calendar reminder to click "Run until 1 month from today" on the Web tab.
  10. Cutover rules: edit only online from now on, and don't push local snapshots.
  11. Optional: pin the tracker in a Microsoft Teams channel. In the channel, click **+**, choose **Website**, and paste the hosted address (or the Pages address for read-only).
- [ ] **Step 2:** Write `update.sh`:
  - Use `set -euo pipefail`.
  - Run `git pull --ff-only`, `pip install -r requirements.txt`, `pytest -q` (abort on failure), `migrate`, `collectstatic --noinput`, then `touch` the WSGI file path given in `$TRACKER_WSGI`.
- [ ] **Step 3:** End-to-end check, locally, in github mode:
  - Run `runserver` with the env variables set and a dummy GitHub app. allauth's login page renders, and an unauthenticated `/` redirects to it.
  - Use `force_login` via the shell to check a member session reaches the dashboard with "Signed in as".
  - The export with the token works.
  - Use Playwright to load `/accounts/login/` and confirm the GitHub button is present and there are no console errors.
  - The real GitHub round trip is tested by the user after deploy, as step 11 of `HOSTING.md`: "Sign in; your name appears top right; edit something; see it in the change log."
- [ ] **Step 4:** Run `pytest -q`. Expected: all pass.
- [ ] **Step 5:** Commit: `"Deployment guide and update script for PythonAnywhere"`.
