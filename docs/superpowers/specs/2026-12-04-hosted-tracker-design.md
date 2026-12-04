# Hosted tracker with GitHub sign-in: design

Status: drafted 2026-12-04; builder check done; awaiting approval.

## Intent and the why

The team wants to work in the project tracker together, online, the way they use tools like Flux: open a browser, sign in, make changes, and see each other's changes. Today the tracker is a Django app that one person runs on their own computer. This project puts the same app online, for free, with real sign-in, so the change log and sign-offs record who actually did what.

The playbook's rules (freezing, change requests, sign-offs, needs-review flags) stay exactly as they are. The team chose trust over permissions: everyone on the team can see and edit everything, and the audit trail is the safeguard.

## Goals

- The tracker runs online at a free PythonAnywhere address, `https://<account>.pythonanywhere.com/`.
- Team members sign in with their GitHub accounts. Nobody else gets in.
- Every change, sign-off and freeze records the signed-in person's GitHub identity. There is no typed "Working as" name online.
- A sign-off for a role can only be made by someone assigned to that role.
- Each night, the repo receives a snapshot of the data (the CSVs plus `backup.json`) when anything changed, and the public read-only Pages copy is refreshed from it.
- The local app keeps working as it does today, for testing changes before they go online.

## Non-goals

- Per-subsystem edit permissions. These were considered and rejected: anyone on the team may edit anything.
- Paid hosting, a custom domain, or a hosted database server.
- Real-time co-editing (cursors, live updates). People reload pages to see each other's changes.
- Email notifications.

## Anti-goals (failure even if it "works")

- **Someone acts as someone else.** That covers both the change log and sign-offs. Identity comes only from the GitHub sign-in.
- **The audit trail can be quietly changed.** No page in the hosted app edits or deletes change log entries, sign-offs or baselines. The Django admin is off when hosted.
- **Two people's edits overwrite each other without anyone noticing.**
- **A GitHub account that isn't on the team can read or change anything.**
- **The app holds a key that can write to the GitHub repo.**
- **Data loss with no way back.** The nightly snapshot in git is the backup.

## Constraints

- **Hosting:** the PythonAnywhere free plan. Third-party sources from 2026 put its limits at:
  - one web app on `<account>.pythonanywhere.com`
  - 512 MB of disk
  - a daily CPU allowance for consoles and tasks
  - outbound internet only to an allowlist of hosts
  - an unused free web app is switched off after a month unless someone clicks "extend"
  - no MySQL on the free plan, so the database is SQLite
- **The allowlist is unverified.** GitHub sign-in needs the server to reach `github.com` and `api.github.com`, and that is not confirmed. The first step of the build is a check the user runs from a PythonAnywhere console. If it fails, the user asks PythonAnywhere to add GitHub to the allowlist, and nothing else proceeds until it is resolved.
- **Account access:** the session cannot reach the user's PythonAnywhere account or the repo's settings. The user does those steps from a written guide.
- **Stack:** the existing stack (Django 5.2, SQLite, pytest). New dependency: `django-allauth`, with its GitHub provider and whatever it needs. Nothing else new.
- **`main` is not protected:** checked 2026-12-04, with no branch protection and no rulesets. The sync workflow declares `contents: write` itself. `HOSTING.md` says where to look (Settings → Actions → General → Workflow permissions) if GitHub refuses the push.
- **Workflow pushes:** a workflow that pushes with `GITHUB_TOKEN` does not trigger other workflows' `push` events. Dispatching a workflow (`workflow_dispatch`) does work.

## Approaches considered

1. **django-allauth with its GitHub provider (chosen).** A maintained library handles the sign-in handshake and its security checks (state, forged callbacks). It costs one new dependency.
2. **Hand-written GitHub sign-in.** No dependency, about 100 lines, but security-sensitive code the team would own and rarely revisit. Rejected.
3. **Data sync: the app pushes to GitHub.** Rejected: the app would hold a token that can write to the repo (an anti-goal). The chosen direction is that GitHub pulls (below).

## Design (decided)

### Two modes from one codebase

- An environment setting `TRACKER_AUTH` takes the value `none` (the default, local) or `github` (hosted).
  - `none`: exactly today's behaviour, including the typed "Working as" name.
  - `github`: sign-in required, identity from GitHub, admin off.
- Hosted settings come from environment variables, which the PythonAnywhere WSGI file loads from a `.env` file kept outside the repo:
  - `DEBUG` off
  - `SECRET_KEY`
  - `ALLOWED_HOSTS`
  - secure cookies, with HTTPS forced
  - the GitHub OAuth client ID and secret
  - the export token
- Static files are collected to a folder PythonAnywhere serves.

### Team membership

- A new **team member** record holds:
  - the GitHub login (unique)
  - a display name
  - the roles the person holds (several allowed; a role can have several people)
  - an active flag
- Membership changes are logged in the change log like any other edit.
- Signing in:
  - A GitHub account with no active member record is refused after sign-in, with the message "@login isn't on the Klapaucius team yet. Ask a Systems lead to add you."
  - A member whose record is made inactive loses access at their next request.
- Who manages members:
  - People holding the **Systems lead** role add, edit and deactivate members on the Team page.
  - Bootstrapping: a management command `add_member <login> --name "…" --role "Systems lead"` creates the first members from the PythonAnywhere console.
- **Self-granted roles (decided by the user: trust plus the audit trail).**
  - A Systems lead may change anyone's roles, their own included, and may then sign for a role they gave themselves.
  - Every role change is logged.
  - A change a member makes to **their own** roles is also shown on the dashboard's warnings panel for 14 days, for example: "Dalton Gadapee (@DGadapee00) gave themselves EPS lead on 2026-12-05".
- **A required role nobody holds.** If a submitted change request needs a role with no active holder, it can't be approved yet. Its page says "No one holds the EPS lead role. Ask a Systems lead to assign it." Nothing else changes.
- The existing Role list stays. The Team page shows which members hold each role.
- *Builder's call, settled:* when hosted, a role's "Name" field (`Role.person`) is filled in automatically from the active members who hold it, comma-separated, and can't be typed. This keeps `roles.csv` and the public Pages copy showing who can actually sign. Locally it stays free text.

### Identity and the audit trail

- When hosted, the operator recorded on every ChangeEntry is the signed-in member: display name plus GitHub login, for example `Dalton Gadapee (@DGadapee00)`. The "Working as" box is not shown.
- There is no page for editing or deleting change log entries, sign-offs or baselines. The hosted app has no Django admin.
- Sign-ins are not logged, which is a non-goal. Changes are.

### Sign-offs by role holders

- **Change requests:**
  - The sign-off form offers only the required roles that the signed-in member holds and hasn't signed yet.
  - The person recorded is the signed-in member, not a typed name.
  - Signing for a role you don't hold is refused (403), even by a crafted request.
  - A member holding two required roles signs for each separately.
- **Interface agreement becomes two separate sign-offs.**
  - The owner of each end signs on the interface's page.
  - The interface becomes Agreed when both owner roles have signed.
  - Until then the page shows which side is waiting.
  - When one member holds both owner roles, they sign twice, once per role.
  - Locally (`TRACKER_AUTH=none`), today's single form with two typed names stays.
  - *Builder's call, settled:*
    - An owner can **Approve** or **Reject**. A Reject is recorded and the interface stays Open.
    - If a controlled field of the interface changes while one side has signed, that earlier sign-off is marked **superseded**: a new timestamp field, never deleted. It is shown struck through with "the interface changed after this sign-off", and that side must sign again.
    - Sign-offs can't be withdrawn. An edit or a Reject is the way to undo agreement.

### Everyone edits everything

- Any signed-in member can:
  - create, edit and delete any item, link or evidence
  - clear any needs-review flag
  - open, submit and implement change requests
  - run gate checks and freezes
- All the existing freeze and change-request rules still apply.

### Edits that would overwrite someone else's

- Every edit form, both the full form and quick edit, carries the version of the item it was opened from, taken from the item's last-change time.
- If the item has changed since the form was opened, the save is refused with "Someone else changed P-07 while you were editing (Avery, 2 minutes ago). Your changes weren't saved: reload to see theirs." It also offers a link that reopens the edit.
- Both modes do this, because two browser tabs can collide locally too.
- *Builder's call, settled:*
  - When hosted, a save without a version is refused, like a stale one.
  - Locally, a missing version skips the check. This keeps hand-built test requests and the existing tests working.
  - Every form the app renders carries the version in both modes.

### Getting data into the repo (GitHub pulls)

- **The app's side:** it serves `GET /export/backup.json`. This needs `Authorization: Bearer <export token>` and works without a sign-in, because it is meant for the workflow. A wrong or missing token gets 404, so it doesn't reveal that the endpoint exists. The response is the same dump that `snapshot` writes.
- **The workflow `sync.yml`:**
  - Runs nightly at a time chosen by the builder, outside 06:00–09:00 Pacific, and on manual dispatch ("snapshot now").
  - Reads the repo secret `TRACKER_EXPORT_TOKEN` and the repo variable `TRACKER_URL`.
  - Steps:
    1. Download the backup.
    2. Restore it into a fresh database.
    3. Run `snapshot` to regenerate the CSVs.
    4. Commit to `main` only if anything changed, with the message "Nightly snapshot from the hosted tracker".
    5. Dispatch the Pages workflow, because its own push won't trigger it.
  - If the app is unreachable or the token is refused, the run fails visibly. It never commits an empty or partial snapshot.
- **The Pages workflow** gains a `workflow_dispatch` trigger. It already has one.

### Going live and updating

- **Guide:** `tracker/HOSTING.md` walks the user through these steps:
  1. Create the PythonAnywhere account.
  2. Run the allowlist check.
  3. Create a GitHub OAuth app (callback URL given exactly).
  4. Clone the repo and set up a virtualenv on PythonAnywhere.
  5. Write the `.env` file.
  6. Configure the web app (the WSGI file, the static mapping, force HTTPS).
  7. Run `migrate`, then `restore` from the committed snapshot, then `add_member` for the first Systems lead.
  8. Add the repo secret and variable for the sync workflow.
  9. Set a monthly reminder to click "extend" on the web app.
- **Updates:** a script, `tracker/deploy/update.sh`, runs in a PythonAnywhere console. It does `git pull`, `pip install`, `migrate`, `collectstatic`, then reloads the web app (by touching the WSGI file). It refuses to run if the tests fail.
- **Cutover:**
  - The hosted database starts from the current committed snapshot.
  - From then on the hosted app is the source of truth. People should not run `snapshot` locally and push, because the nightly sync would overwrite it. The README says so.
  - Local use stays for testing, via `restore` from the repo.

### Tests the builder must include

- Signed-out requests redirect to sign-in. A non-member GitHub login is refused. An inactive member is refused.
- A ChangeEntry made while signed in records the member's name and login.
- Signing for a role the member doesn't hold is refused. Interface agreement needs both owner roles, signed separately.
- A stale edit is refused and the item is unchanged, for both the full form and quick edit.
- The export endpoint returns 404 without the right token. With it, it returns a backup that `restore` accepts.
- With `TRACKER_AUTH=none`, the whole existing suite passes unchanged.
- Hosted settings refuse to start if `SECRET_KEY` or the OAuth settings are missing.

GitHub's side of sign-in is exercised with allauth's test helpers or a mocked provider response, not the real GitHub.

## Left to the builder

- allauth configuration details: settings, templates and the sign-in page look.
- The exact team member model and field names, and how the Team page lays out members against roles.
- The version field used for stale-edit detection.
- The nightly cron time (within the constraint above), the workflow file names, and how the sync job decides "changed". Comparing the regenerated CSVs plus backup content, ignoring dump ordering, is fine.
- The wording of `HOSTING.md`, as long as every step a person must do in someone else's UI is spelled out click by click.

## Risks

- **GitHub not on PythonAnywhere's free allowlist.** Mitigated by the first-step check and an allowlist request. If GitHub is refused, the fallback is the user's choice, either a paid month or a different free host, and this design pauses.
- **The free web app expiring after a month of no clicks on "extend".** Mitigated by the monthly reminder in the guide. Nothing is lost if it lapses; the site just goes offline until extended.
- **SQLite under a few simultaneous writers.** Fine at this team size. Writes are short, and the stale-edit check covers conflicting edits.
