# Security review & threat model

**Phase 18 pre-production gate** (`SYSTEM_ARCHITECTURE.md` §8: "Threat model +
security review before production").

Written **against the running code**, not against the architecture table. Every
"verified" line below is either a test name you can run or a command whose
output I checked; anything I could not verify is listed in §5 as unverified
rather than assumed.

Last updated: Phase 18 (`D-085`), backend 241 tests passing.

---

## 1. What this system is

Multi-tenant SaaS: a FastAPI backend serving both a JSON API (Flutter app) and
server-rendered admin/website pages, Postgres for data, Redis for rate limits
and leaderboards. Tenants are `organizations`; content is either platform-owned
(`organization_id IS NULL`) or tenant-owned.

Trust boundaries:

```
Flutter app ──HTTPS──►  API (JWT bearer)        ─┐
Browser     ──HTTPS──►  Admin UI (session cookie)├──► Postgres (RLS + repo scoping)
Browser     ──HTTPS──►  Public site (anonymous)   ┘
```

The one that matters most: **the browser is untrusted, and so is the app.** Both
send ids (org, node, level, session, question) that the server must re-check
against the caller's tenant on every request.

---

## 2. Assets, ranked by what an attacker wants

| Asset | Why | Where it lives |
|-------|-----|----------------|
| Student answers/progress | Personal data, and answer keys sit next to it | `attempts`, `questions.answer` |
| Other tenants' content | Commercial value; a leak is a breach of a school's trust | `content_nodes`, `questions`, `levels` |
| Admin sessions & password hashes | Full tenant takeover | `admin_sessions`, `users.password_hash` |
| Invite tokens | Join a tenant as a member | `invitations`, URL path |
| Refresh tokens | Long-lived account access | `refresh_tokens`, Flutter storage |
| Audit log | Integrity of the record after an incident | `audit_logs` |

---

## 3. Threats and current state

Severity is about *this* system, pre-production, single VPS.

### T1 — Cross-tenant read/write (severity: critical) · **found and fixed**

*Attack:* a tenant-A admin or student supplies a tenant-B uuid and reads or
mutates the row.

*State:* this was the real finding of Phase 18. Attack tests written as attacks
found it in **six** places (`D-080` … `D-083`): node pages, question page, level
page, `/admin/orgs/{uuid}`, badge/achievement pages, and
`POST /progress/sessions` accepting a foreign `level_id`. All fixed.

*Defence in depth, in the order a request traverses it:*

1. Repository scoping — `get_node`/`get_question`/`get_level`/`get_badge`/
   `get_achievement` all take `organization_id`; `None` means **platform-only**,
   never "unscoped". Enforced by
   `test_every_tenant_scoped_getter_takes_an_organization_argument`.
2. RBAC on the actor — `require_admin_permission(...)`, which alone was **not
   enough** because it proves the actor holds a permission somewhere, not that
   the object is theirs.
3. Postgres RLS (`D-079`) — `FORCE ROW LEVEL SECURITY` policies on 12 tables,
   GUC set per transaction with `is_local => true`. Verified from a
   **non-superuser role**: without a tenant the query returns platform rows
   only; with a tenant, exactly that tenant's rows; a foreign write is refused.

*Tests:* `tests/test_tenant_isolation.py` (27), `tests/test_rls.py` (7).

*Residual risk:* RLS is **not** a substitute for (1). The app connects as a
superuser in the test DB; production must use a `NOBYPASSRLS` role or the net is
absent. Recorded in §5.

### T1b — Cross-tenant *write* through the admin panel (severity: critical) · **found and fixed**

The read side of the admin org page was guarded (D-080: tenant staff may only
open their own org). The six write routes beside it were not — `require_
admin_permission("org.manage")` only asks whether the permission is held
*somewhere*. An `org_owner` of one school could invite members into another
school, suspend it, change its plan, and change the **role of its members**.
Verified end to end; fixed in D-107 with a single guard every org-scoped write
calls, plus a table-driven test that enumerates the routes.

Notable because Phase 18 attacked cross-tenant *reads* thoroughly and this was
the write mirror of an already-known-bad pattern — the guard existed and simply
was not applied to the mutations. See also T6b/D-103 for the same "one half of a
pair" shape.

### T2 — The app sends credentials or ids it was given (severity: high) · **verified**

Ids arrive in JSON bodies (`level_id`, `node_id`), paths (`/admin/content/{id}`)
and headers (`X-Organization-Id`). Every one is re-resolved server-side;
`X-Organization-Id` is checked against real memberships and a non-member gets
`403`, not a silent fallback (`D-071`).

### T3 — Session and token theft (severity: high) · **verified, one gap**

* Admin session cookie: `HttpOnly`, `SameSite`, server-side revocation.
* Refresh tokens: rotated, family-revoked on reuse, partial index on the active
  slice.
* Invite/reset tokens: single-use with `used_at IS NULL` predicate.
* **Gap:** the Flutter app stores tokens via `flutter_secure_storage`
  (Keychain/Keystore). That is correct on a non-rooted device and is *not*
  protection on a rooted one — accepted, documented, not fixable in-app.

### T4b — Stored XSS in the admin tenant switcher (severity: high) · **found and fixed**

`/admin/switch-org` GET is the only admin page built with string concatenation
instead of Jinja, and therefore the only one without autoescaping. It
interpolated an organization name — text any org owner can set, rendered in
every other admin's browser — directly into a `<button>`, and a `next` parameter
directly into a `value="..."` attribute. Fixed in D-108 with explicit escaping
in all three slots.

Same class as T12 (the CMS markdown renderer): the escaping was right everywhere
except the one path that bypassed the template engine. Also fixed on the same
page: it answered 500 to every request, and the dashboard's tenant switcher was
missing because its route used a dependency that never sets
`request.state.admin_user`.

### T4 — XSS in server-rendered pages (severity: high) · **found and fixed**

*Attack:* content titles, org names and question statements are admin-supplied
and rendered into HTML.

*State:* Jinja2 autoescape covers the templates. **Correction (D-094):** an
earlier revision of this line claimed "no `|safe` on user data — grepped". That
was wrong; there are three (`body_html`, `jsonld`, `jsonld_extra`). The claim
survived because none of them is *user* data in the narrow sense — and one of
them still shipped a stored XSS, see T12. But **no CSP was sent at all** before `D-085`. Now: `script-src
'self' https://cdn.jsdelivr.net 'unsafe-eval'` with **no `unsafe-inline` for
scripts**, `object-src 'none'`, `base-uri 'self'`. Inline `<style>` blocks are
why `style-src` allows `unsafe-inline`; there are no inline `<script>` blocks,
which is what makes the strict script policy possible.

*Tests:* `tests/test_security_headers.py` (6).

*Residual risk:* `unsafe-eval` is required by Tailwind's browser build. Moving
Tailwind to a build step removes it — a Phase 19 task, listed in §5.

### T5 — Transport and framing (severity: medium) · **fixed**

`X-Frame-Options: DENY` + `frame-ancestors 'none'`; `nosniff`;
`Referrer-Policy: strict-origin-when-cross-origin` (invite tokens live in the
URL path); HSTS **only when the request arrived over TLS** — sending it over
plain-HTTP localhost would force HTTPS on every other localhost project.

### T6 — Credential stuffing / brute force (severity: medium) · **verified**

`rate_limit(...)` on login, registration, password reset, admin login, and
invite acceptance; per-IP and per-account. Login failures return one generic
message (`{"code":"unauthorized","message":"Invalid email or password"}`)
verified live, so the response is not an account-existence oracle. Argon2id
hashing.

### T6a — Account enumeration by timing (severity: medium) · **found and fixed**

The invite page carries a comment saying it must not become an
account-existence oracle, and its response text is identical either way. Its
*clock* was not: 113 ms for a real address, 8.8 ms for an unknown one (12.8x),
because Argon2 never runs when there is no hash. Fixed in D-102 with the same
dummy-verify equaliser the login paths use.

The general lesson is recorded because this is a class, not a page: a "generic
error message" mitigates the *response* only. Every branch on account existence
must also make the *work* indistinguishable. Re-audited across `login`,
`register`, `forgot-password`, `resend-verification`, `admin/login` — all
equalise.

### T6b — Misstated consent on the invitation page (severity: medium) · **found and fixed**

With two live invitations the landing page named the *most recent* pending
invitation rather than the one the token belonged to, while `accept_invite`
used the token's own organization (D-096). Result: "Join Org B as a student"
followed by membership as a **teacher in Org A** — the page understated the
access granted, in the wrong organization, and the person entered their
password on the strength of it. Fixed in D-103; the test now asserts that the
page and the action agree, which is the property D-096 should have added.

### T7a — Reset did not undo the intruder's access (severity: high) · **found and fixed**

Requesting a reset leaves previous links live for an hour (by design). Completing
a reset spent only the token presented, so an attacker holding an earlier link
could set the password again *after* the victim had recovered — and lock them
back out. Verified end to end; fixed in D-104 by spending every outstanding
reset token in the same transaction as the change.

Worth stating plainly because it inverts the usual calculus: this is not an
attacker costing the victim a session, it is the **remedy failing while the
victim believes it worked**. A user who follows the advice and still loses the
account has no path left to try.

Verified as *not* broken while fixing it: reset revokes all API sessions, the
admin web cookie, and leaves MFA enabled. Recovery cannot be used to strip a
second factor.

### T7 — Phishing the reset flow (severity: medium) · **accepted**

Reset emails point at the web origin; the token is single-use and expiring. Not
in scope to harden further before launch.

### T8 — Admin MFA bypass (severity: medium) · **closed (D-124)**

TOTP MFA exists for admin roles. It was **not enforced** for every admin — a
role without MFA enrolled could still sign in. (Closed since: D-141..145 made
`REQUIRE_ADMIN_MFA` default-on, so a privileged account without an enrolled
factor is refused at login; §5's closed table, row 4.)

**Fixed in D-101:** a code could be *replayed*. The same six digits with the
same `mfa_pending` token minted a second, independent session family on both
MFA entry points (API challenge and admin website login). A one-time password
that works twice is a password; the attack is eavesdropping, not cryptanalysis.
Codes are now single-use per `(user, time-step)` in `mfa_used_steps`, claimed by
an INSERT so the database serialises it across workers.

**Both items once listed here are now closed** (D-153 triage found them stale):
MFA for privileged roles — D-141..145, default `True`, first-boot warning for
privileged accounts still missing a factor; *setup/enable/disable* confirmation
codes — D-124/125 routed every enrolment operation through
`mfa.verify_or_raise`, so one code can no longer both enable and disable a
factor. What genuinely remains open is §5's list: CAPTCHA and third-party
authentication, both deliberately unbuilt (D-093).

### T9 — Secrets at rest (severity: medium) · **verified**

Integration secrets are AES-256-GCM with the master key from env, never beside
ciphertext; admin fields are write-only. `.env` is not in Git.

### T10 — SQL injection (severity: high) · **verified**

SQLAlchemy bound parameters throughout. `text()` appears in migrations and in
index predicates (developer-authored constants), not in request paths.

### T12 — Stored XSS via CMS markdown (severity: high) · **found and fixed**

*Attack:* an admin-authored CMS body contains `[click](javascript:...)`. Admin
accounts are what an attacker wants; a CMS body is a stored-XSS delivery
vehicle on the most public surface in the product.

*State:* raw HTML fragments were correctly escaped since D-059, which is why
this looked safe. Markdown's own link syntax builds a real `<a href>` and the
`markdown` library does not vet schemes, so six payloads executed:
`javascript:`, mixed case, `java\tscript:` (browsers strip control characters
inside a scheme), `data:text/html`, `vbscript:`, and `![x](...)` producing
`<img src="javascript:...">`.

*Fixed (D-094):* URLs are normalised (control characters stripped, lowercased)
and `javascript/vbscript/data/file/blob` are rewritten to `#`, for `href` **and**
`src`. The `src` half was missed by the first fix and found by a second round of
payloads.

*Tests:* `tests/test_markdown_safety.py` (25).

### T11a — Silent loss of verification/reset mail (severity: medium) · **found and fixed**

`drain` commits `status='sending'` before the SMTP call and restores it only in
the `except` arm. A process death during that call leaves the row `sending`
forever — `drain` selects only `queued`/`failed`, so it is never retried, and
the admin retry button cannot tell a dead claim from a live one. For a
verification or password-reset email that is a user locked out with no error
anywhere. Fixed in D-109 by ageing claims out after 15 minutes.

Recorded as a security item rather than an ops nit because the lost mail is a
*recovery* mail: the failure mode is "account inaccessible, nobody knows".

### T11 — Denial of service (severity: low, pre-launch) · **accepted**

Single VPS, no CDN/WAF yet (Phase 19, deployment). Rate limits blunt the cheap
attacks. A determined flood takes the box down; that is a deployment-tier
mitigation.

---

## 4. Deliberate non-goals (so nobody assumes they are done)

* **Payments** — no billing integration exists; "plans" are a catalogue only
  (`D-070`). Payment security is untested because there is no payment code.
* **Per-tenant SSO / custom domains** — not built.
* **File uploads** — the §8 table has a row for them; nothing in this codebase
  accepts an upload. The row describes a future feature.

---

## 5. Open items, ranked by what would bite first

**This section was re-verified by measurement (Phase 35), not by reading.** Six of
its ten entries described work that had already been done — three of them by
phases that were recorded as closing them, which makes the list actively harmful:
a reader planning a launch budgets for work that is finished and cannot tell
which part of the list is real. Every remaining item names the artefact that
would close it, so the next person can check rather than trust.

### Closed — verified, not assumed

| Item | Closed by | How it was verified |
|---|---|---|
| 0. Lockout has no way out | D-127 (verified reset clears the counters) | `tests/test_lockout_recovery.py`; the *product* decisions below are separate |
| 1. Production must not connect as `BYPASSRLS` | D-087 | `assert_rls_is_effective` refuses to boot; `tests/test_rls.py::test_startup_guard_refuses_a_bypassrls_role` fails if the guard is removed |
| 2. `unsafe-eval` / CDN `script-src` | D-093 (vendored assets) + the CSP-build Alpine | `tests/test_static_assets.py` asserts `'unsafe-eval' not in CSP`, `script-src == [" script-src 'self'"]` and no CDN origin; the vendored Alpine is the CSP build, so `new Function` is never needed |
| 4. Require admin MFA (the code half) | D-141 (both doors) + D-142 (page) + D-144 (bootstrap) + D-145 (default) | field default is `True` (pinned by `test_the_setting_defaults_to_on`); with it on, a correct password routes to `/admin/mfa` on a pass that opens nothing else and dies on enrolment (`tests/test_admin_mfa_gate.py`, 6); API still `403` |
| 3. Restore rehearsal | D-086 (script) + D-146 (schedule) + D-149 (the artifact) | `scripts/restore_rehearsal.sh` **run end to end**: `rc=0`, row counts match, `RLS policies: 12, partial indexes: 3` travel inside the dump; `.github/workflows/restore-rehearsal.yml` runs it nightly, on demand, and on any change to `scripts/**`, and since D-149 in **all three modes** — self-dump, `--from-dump`, `--from-latest`; the artifact modes were exercised in the sandbox across 9 scenarios (fresh/corrupt/missing/stale/override/newest/empty/unset) run twice, and a `pipefail`+`grep -q` race found and removed there |
| 1a. Lockout policy: escalating cost + owner notification | D-147 | backoff disabled → `tests/test_lockout_backoff.py` fails 3 (escalation, cap, cooldown); wiring removed → the email test fails; one email per trip per 4h asserted against the outbox, ghost accounts asserted to produce **zero** rows, a broken notifier asserted not to eat the 429; `identity_scope` allowlist now 18 sites / 8 modules with the reason in the D-147 section below |

### Still open — each with its closing artefact

1. **CAPTCHA — the remaining half of the lockout policy** (the buildable
   half shipped as D-147: escalating backoff + owner notification, closed
   above as 1a; the per-account budget is D-098/D-126 and the exit is D-127).
   What is still missing is something a *human* passes and a script does not,
   and `CAPTCHA` is constrained by the no-third-party/CDN posture (D-093):
   any answer has to be self-hosted, and none is. Until that decision is
   made, a determined attacker can still spend an account's budget — they
   just pay more for it every window and the owner hears about it.
   `tests/test_login_lockout.py` states what is and is not covered.
2. **Third-party review before production.** This document is a self-review and
   cannot substitute for someone hostile reading the code. Worth stating plainly:
   six stale entries in this very section is evidence for why.

### What this section is for

Not a wish list. An entry that stays here without a date and a verification
method is indistinguishable from a rumour — which is exactly how half of this
list survived to be re-discovered by measurement.


### D-142 — the MFA endpoints existed and nothing could reach them (functional, **found and fixed**)

D-141 made the admin UI honour `REQUIRE_ADMIN_MFA`. That exposed the next
problem, which is not a bypass but a dead end:

```
REQUIRE_ADMIN_MFA=true, admin without MFA
  -> POST /admin/login      403/200 "you must enable multi-factor first"
  -> GET  /admin/mfa        404, no such page
  -> /api/v1/auth/admin/mfa/{setup,enable,disable}   routes exist, no UI
```

So the deployment item "require MFA for admins" could not be carried out from
the product at all. An operator who turned it on locked every admin out, and the
refusal message sent them to a surface that did not exist. The three API routes
have existed since Phase 4; no template has ever called them.

**Fixed** with `/admin/mfa`: enrol (setup key + otpauth URI, shown once), confirm
with a real TOTP code, and turn off — every dangerous transition behind a code.
Added to the sidebar as *Two-factor*.

**A defect inside the fix.** `mfa_setup` wrote a new pending secret over whatever
was there and set `mfa_enabled = False`. On an enrolled account that is a silent
**downgrade**: one request from the account owner turns the second factor off,
and with `REQUIRE_ADMIN_MFA` on it is a self-inflicted lockout. `mfa_setup` now
answers `409` while a factor is live; re-enrolling has to go through `disable`
first, which costs a code.

**A second one, found by the test rather than by reading.** A wrong code
re-rendered the page as *"Not enabled"* while the pending secret was still
stored, so the user was told nothing was in progress and offered to start over —
losing the half-done attempt. The page now says *"Setup started, not
confirmed"* and explains that a new key replaces the old one.

**Tests** (`tests/test_admin_mfa_page.py`, 5): the page is reachable; enrolment
completes end to end with a **real** `pyotp` code and sets the flag in the
database; a wrong code leaves the account unenrolled *and* keeps the pending
state visible; setup is refused while a factor is live; turning it off requires a
code and the one that enabled it is spent. Removing the `409` guard fails exactly
one test. Full suite 517.

**Not done here:** flipping `require_admin_mfa` to `True` by default — later
closed by D-145, once D-144 made the bootstrap (correct password → enrolment
pass → `/admin/mfa`) possible; without that flip, a fresh install with the
default on could never enrol anyone.

---

## 6. How to re-run this review

```bash
cd backend
../.venv/bin/python -m pytest tests/test_tenant_isolation.py tests/test_rls.py \
    tests/test_security_headers.py tests/test_indexes.py -v
```

If those four suites pass and §5 item 1 is solved in the deployment config, the
claims above hold. If any of them starts failing, this document is out of date
before the code is.

---

## 7. Post-Phase-19 update (D-093)

The CSP tightened after Phase 18: assets are now vendored (`D-093`), so
`script-src` is `'self'` with **no** `cdn.jsdelivr.net` and **no**
`'unsafe-eval'`. §5 item 3 is therefore closed, and T4's residual risk drops to
`style-src 'unsafe-inline'` only.

T4's claim about `|safe` was corrected, and T12 was added: the vendoring work
turned out to be the thing that surfaced a stored XSS that predated it.

Remaining, unchanged:
- Tailwind's runtime build still generates CSS in the browser. A build step
  would remove `'unsafe-inline'` for styles too — see
  `backend/app/static/vendor/VENDOR.md` "Known limitation".
- Everything else in §5.

---

## 8. Post-Phase-24 update (D-110)

Phase 24 turned the audit on the **client** for the first time (Phases 2–23 were
server-only), starting from the question "which state does the app decide late?"

**Verified clean on the client:** tokens live only in the platform keystore /
keychain, never in SQLite; the active tenant is cleared with the tokens on logout
and on refresh failure; the interceptor refreshes single-flight and retries once;
`rejected` events are quarantined rather than retried in a loop; `in_flight` rows
are reset to `pending` on the next drain so a killed process does not strand a
row.

**D-110 (functional gap, not a cross-tenant leak — data-loss consequence).** A
queued event carried no tenant; the tenant was attached at *send* time from
whatever was active then. Offline in school A → switch to school B → drain: A's
events arrive as B's, the level is `not_found`, and `rejected` is quarantined, so
the student's completed practice is silently discarded. The declared tenant is
membership-checked, so this is never a path to reading another tenant's data —
the harm is loss and misattribution of the user's own work.

**Residual:** clients older than this change never declare `organization_id`;
they keep the previous (header) behaviour by design, and remain exposed to the
same switch-window loss until they upgrade. Nothing server-side can distinguish
"wrong tenant" from "not found" on their behalf without guessing.

### D-111 — an unrelated refusal stopped a school's sync (functional gap)

D-110 introduced per-tenant batches; D-111 is the failure mode those batches
created. A user removed from school A kept work queued for A, and A's `403`
aborted the whole drain — school B's batch was never posted, the changes feed
never ran, and the engine reported "offline" while online. Nothing leaked: the
server refuses correctly. The harm was an indefinite stall of *valid* work plus
a status that pointed the user at the wrong problem. Refused groups are now
parked as `blocked` with the reason, retried only by an explicit sync, and
counted separately so the client can say "could not be sent" rather than
"pending" forever — and so a local session is never marked `synced` for answers
the server never took.

### D-114 — level list and content-version list were not tenant-scoped

Severity: **low-to-medium, disclosure**. `GET /progress/levels` and
`GET /sync/changes` both enumerated every published level, node and question in
the database, so any authenticated user could read the names and ids of other
schools' curriculum. No escalation was possible — the session entry points had
been tenant-scoped since D-105 and refused foreign levels with `not_found` — but
disclosure of another tenant's catalogue is still a cross-tenant event, and the
UI faithfully offered levels that could not be opened.

The asymmetry is the interesting part: the *enforcement* half had been fixed and
the *listing* half had not, so the two disagreed loudly enough for a user to see
it as a bug before anyone looked at it as a security issue.

Residual: `content_versions` is still a full list of what the tenant may see,
and it is meant to be — it is the client's cache-invalidation feed. Its size
grows with the tenant's own content, not with the platform's.

### D-115 — rewards were read across tenants

Severity: **medium, integrity of displayed data**. Balances, badges and
achievements were selected by `user_id` alone; `last_balance` took the newest
ledger row globally, so the tenant the XP was earned in was silently replaced by
whichever school wrote last. It is never another user's data — it is the user's
own rewards, mis-attributed — but the result is that a student cannot see what
they earned in the school they are looking at, and a school's badge appears
inside another school. No escalation: nothing is writable through these paths.

Note the difference from D-114, which disclosed foreign *titles*. A wrong number
in the place a right number belongs is harder to notice and harder to file as a
bug, which is why it is rated higher despite leaking nothing new.

### D-116 — sessions were never stamped with a tenant

Severity: **low, functional with an information side-effect**. A session opened
in one school blocked every new session in another (`409 session_in_progress`)
and the refusal body contained the other school's session id. No cross-user
access, no data destroyed.

The instructive part is that the fix is a *write*. The tenant column had existed
on `practice_sessions` since the table was created and was simply never filled,
so the read-side guard could not have been written correctly — and
`complete_session`'s existing `get_level(..., session.organization_id)` call had
been silently degrading to the platform view for every session ever run. A
filter that is always handed `None` looks like a filter and behaves like
nothing. Same shape as D-110 (queue) and D-113 (cache): the fact was missing at
capture time, not at read time.

---

## 9. Post-Phase-25 update (D-120)

### D-120 — a tenant admin could edit and delete platform content (integrity, **found and fixed**)

Severity: **high**. Not a data leak — the opposite, a shared-resource integrity
break — which is why it survived an audit that was looking for leaks.

`get_node(db, node_id, organization_id)` answers *"may this org see this row?"*
and correctly returns **yes** for platform content, since the shared curriculum
is the product. Five **write** paths used the same call:

```
update_node, set_node_status, delete_node, create_question, update_question
```

so any school admin could rename, publish, unpublish or **hard-delete** platform
content. Confirmed by doing it: a school `org_admin` deleted a platform node
through `POST /admin/content/<id>/delete`, and the row was gone.

The mirror half: `create_node` never set `organization_id`, so a node created by
a school's **teacher** (all three tenant roles hold `content.manage`) was stored
as platform-wide — visible to every tenant, and deletable by every tenant
including its creator.

**Fixed** with an explicit write predicate (`writable_by=`, plus
`platform_only=` for platform staff) so the two questions can never be confused
again by shape, and `create_node` now derives ownership from the parent or from
the request's tenant. Verified: 380 passed on both database shapes; 4 of 5 new
tests fail on revert.

**Residual:** platform content is now read-only for tenant admins. Per-tenant
overrides of shared topics are a product decision that is not built — if a
school needs to change the shared curriculum, that needs a modelling decision,
not a permission.

**What to check in the next module you touch:** grep for a scoping helper whose
parameter is named after the *subject* (`organization_id`) and ask of each call
site — read or write? The name will not tell you, and four of the findings in
this audit (D-114, D-115, D-116, D-120) lived in that gap.

---

### D-121 — questions: another school's answers, and the platform's questions (leak + integrity, **found and fixed**)

Severity: **high**. Two defects stacked, each hiding the other.

1. **Leak.** `GET /admin/questions` was unscoped — every school admin could read
   every school's question statements, answers and explanations. That is the
   content a school pays for, and a question's `answer` is the thing you least
   want another tenant to have.
2. **Integrity.** `create_question` stored no owner, so a school's question
   became platform-wide. Combined with write paths that resolved to *platform
   rows only*, the result was that a school admin could publish and
   **hard-delete platform questions** — removing content for every tenant.

**Fixed:** write paths use the `writable_by` predicate (D-120), ownership is
inherited from the node, the list and detail pages are tenant-scoped. Verified:
390 passed on both database shapes; 6 of 10 new tests fail on revert.

**Left open, deliberately:** a tenant admin who writes directly to a
tenant-owned question is not restricted to questions on their *own* nodes (the
ownership check is on the question's row, not the node's). With questions now
always inheriting their node's owner, reaching that state from the UI is not
possible; it would need a crafted row. Tightening it is a one-line join, but it
would be a guard against a state the application cannot produce, so it belongs
with the same modelling decision as platform-content overrides (D-120 residual).

---

### D-122 — bulk import: writing into another school's topic (integrity + leak, **found and fixed**)

Severity: **high**. The last unscoped write path in content, and the one that had
been sitting in the open-leads list since the Phase 24 sweep.

A CSV's `node_path` is free text. `_resolve_node_path` resolved it with no tenant
filter, so naming another school's topic wrote the row there — and the imported
question inherited no owner, so it became platform content: injected into another
school and immediately readable by every school.

**Fixed:** the path resolves only within the importing tenant's writable set
(platform tree for platform staff); imported questions inherit the node's owner.
Sibling slug uniqueness is now per owner, which is what the index allows — the
old global check could refuse a school a name the database would have accepted,
and did so based on another tenant's row.

Verified: 394 passed on both database shapes; 2 of 4 new tests fail on revert.

---

### D-123 — a mechanical guard for the predicate that produced half this review (**preventive**)

Six of the twelve findings here (D-114, D-115, D-116, D-120, D-121, D-122) are one
mistake: authorising a write with a visibility predicate. Instance fixes do not
stop the seventh, so `tests/test_tenant_scope_discipline.py` now enforces, by AST
over `app/`, that a write-named function's row lookups pass `writable_by=`.

It is honest about its own limits: prefix-matched function names, a fixed set of
lookup helpers, and no visibility into inline queries. It is a net for the class
that produced half of this document, not a proof of correctness — and it reports
8 violations against the pre-D-120 tree, which is the only reason to believe it
works.

---

### D-124 — a code could enable MFA and then disable it (MFA bypass, **found and fixed**)

Severity: **high**. T8 (admin MFA bypass) is reopened and closed.

D-101 made TOTP codes single-use so they could not mint session after session,
and `auth/mfa.py` was written as the one place that does the claiming. Two of the
four code-verifying paths were migrated. `mfa_enable` and `mfa_disable` were not:
they called `pyotp.TOTP(secret).verify(code, valid_window=1)` directly.

Demonstrated: one code enables MFA, and the same digits — same 30-second step,
inside the 90-second validity window — disable it again. An attacker who sees a
code during enrolment can turn MFA **off** on the account being protected.

**Fixed:** both operations use `mfa_guard.verify_or_raise`; all four call sites
now share the implementation. Verified: 407 passed on both database shapes; 3 of
4 new tests fail on revert.

**What this says about the review itself:** T8 was marked "partial, one hole
closed". The hole that remained was not in the verification logic — it was in the
*count of call sites*. When a security control is centralised, the audit question
is not "is the control correct" but "is the control reached from everywhere",
and that requires grepping for the primitive (`TOTP(...).verify`, in this case)
rather than inspecting the abstraction. The abstraction looked right because it
was right; it was just not called.

---

### D-126 — the lockout weapon, closed on one route of three (security control scope, **found and fixed**)

Severity: **medium-high**. A denial-of-service against specific accounts, and the
second finding in a row where the control was correct but under-applied.

D-098 identified IP-only rate limiting as a lockout weapon and gave the limiter a
`subject` so a route could count against the account too. The API login adopted
it. **The admin website login and the MFA challenge did not**, so:

- an attacker spends the admin-login budget and a *different* admin on the same
  address — school lab, office NAT — cannot sign in with the correct password;
- five wrong codes against one `mfa_token` spend a bucket keyed only by IP, for
  every admin behind that address.

**Fixed** by scoping both, which required fixing the reader twice: it parsed JSON
only (so forms silently fell back to IP-only — the defect wearing the fix's
costume), and `await request.body()` raises `Stream consumed` once `Form(...)`
has parsed the body. It now reads `request._form` first, falls back to the body,
and **logs** any failure instead of degrading silently.

Verified: 415 passed on both database shapes; 2 of 4 new tests fail on revert.

**Standing lesson for this document:** this is the fourteenth finding on the same
axis, and the third that is about *scope of a control* rather than correctness of
one (D-098 → three credential routes, D-124 → four TOTP verifiers, D-126 → three
credential routes again). Every one was found by counting the primitive
(`.verify(`, `Form(...)`, `rate_limit_dependency(...)`) rather than reading the
abstraction, because an abstraction that is right looks right from the inside.

---

### D-137 — the level form's topic was never checked, and NULL means "everyone" (cross-tenant write, **found and fixed**)

Severity: **high**. A school admin could write levels into the shared curriculum,
and move an existing level onto another school's topic.

`create_level` resolved the node with the right predicate
(`get_node(..., writable_by=org)`) and then used the answer only to derive the
owner:

```python
owner_org = None
node = get_node(db, node_id, writable_by=getattr(ctx, "organization_id", None))
if node is not None:
    owner_org = node.organization_id
```

The `if` is the whole bug. "Not yours" and "no owner" collapse to the same
branch, and in this schema `organization_id IS NULL` does not mean *nobody* — it
means *platform*, the widest visibility in the product. So a school admin posting
a **platform** topic id, or **another school's**, got the level created as shared
curriculum:

```
POST /admin/levels/new  node_id=<platform topic>    -> 303, saved
level.organization_id == None                        # platform-wide

school B's own /admin/levels page lists it:          True
```

`update_level` never resolved the topic at all — `level.node_id = node_id` — so
a level could be **moved onto another school's topic**, and a dangling id reached
the database as an unhandled `IntegrityError` → **500**.

**Fixed:** the node must be writable by the caller or the write is refused with
404, and `update_level` resolves its target the same way.

Verified: 480 passed on both database shapes; 6 of 10 new tests fail on revert
(the other 4 are over-correction guards).

**Why this is a *null semantics* finding, not a missing-filter one.** The last
five findings in the same family (D-120, D-121, D-130, D-131, D-137) are all "the
owner was not set". The first four were an omission; this one is an *inversion*.
Because `NULL` is overloaded to mean platform, `if x is not None:` reads like a
defensive guard and is in fact an authorization decision — and it grants the
broadest outcome. Every `is not None` that gates an owner assignment in this
codebase should be read as "if I could not verify this, give it to everyone", and
the answer is always to raise instead.

**A guard worth *not* writing.** A static sweep for "writes a node_id without
calling a resolver" was built and discarded: the vulnerable function *does* call
`get_node`, so the check passes on the broken code. This is the third time in
this review that the instinct to mechanise a guard produced one that could not
fail on the real instance (see D-123's name list, D-136's text search); the
replacement is behavioural — one test per input channel, plus a coverage
assertion over the handler set so a new route cannot be added without deciding
its scope.

---

### D-138 — the verification link redeemed itself on the first GET (functional, privacy side-effect, **found and fixed**)

Severity: **low-to-medium**. Not an escalation; a state transition on a request
the account owner did not make, plus a reliably broken link for a whole class of
customers.

Two of the three links this product emails already keep the first request
read-only — `/reset-password` renders a form, `/invite` renders a confirmation,
and both spend the token on POST. `GET /verify-email` called
`auth_service.verify_email(...)` directly.

Mail-security gateways and link previews fetch every URL in an arriving message
before the recipient opens it (Defender Safe Links, Proofpoint, Mimecast, Gmail's
link checks). A single-use token redeemed by GET is spent by the scanner, and the
person's own click is then told the link is invalid or expired.

**Fixed:** the GET renders a confirm button and changes nothing; the POST
redeems. A sweep test fails any emailed-link GET that *calls* a state-changing
function.

Verified: 489 passed; 8 of 9 new tests fail on revert.

**The guard, written twice.** The first version matched text, and flagged the
*fixed* handler because its docstring names the function it no longer calls.
Third occurrence of the same lesson in this review (D-123, D-136, now D-138): a
string search over source is not a detector. The replacement inspects `Call`
nodes, and its meta-test asserts both directions — a call is caught, a mention is
not.

---

### D-139 — a suite that went red because of the weekday (test defect, **found and fixed**)

One test failed after a change that could not have affected it. The assertion was
`current_weekly == 1` after a ten-day activity gap, but the counter is ISO-week
based: ten days crosses two week boundaries when the suite runs Mon–Wed and one
on Thu–Sun. The hardcoded expectation was right three days a week and wrong four,
and had been green only because the suite last ran on a Wednesday.

**The production rule was correct.** My first hypothesis was that it was not, and
I wrote a fix plus tests asserting a ten-day gap must reset — the tests failed
against my own fix, which is what prompted checking the premise:

```
old expression vs exact ISO-week comparison: 0 disagreements in 64,605 day-pairs
```

The fix was reverted; the assertion now derives its expectation from the calendar
(`_iso_weeks_between`), and replaying it over all 364 days gives one consistent
answer. The old form fails on 208 of them.

**Why it belongs in a security review.** A suite with a calendar-dependent test
is a suite whose failures cannot be trusted. This one would have surfaced on a
Thursday, on someone else's PR, looking like their regression — and the fastest
way to "fix" it is to loosen the assertion or the rule it guards.

---

### D-140 — the RLS-enforcing role cannot read the row it needs to log in (availability, **fixed**)

Severity: **high**, availability not disclosure. Every login in production failed.

`users` is RLS-protected with `organization_id IS NULL OR organization_id =
<GUC>`. Before authentication there is no GUC, so the policy was "platform rows
only", and every member of a school has an organization. Both login flows start
with `get_user_by_email`, which therefore returned `None`.

Measured through the real endpoints with the suite's `mathtricks_app`
(`NOBYPASSRLS`) role:

| request | superuser | `NOBYPASSRLS` (before) | `NOBYPASSRLS` (after 0016) |
|---|---|---|---|
| `POST /admin/login`, valid credentials | `303` | **`401`** | `303` |
| `POST /api/v1/auth/login`, valid credentials | `200` | **`401`** | `200` |
| `POST /api/v1/auth/admin/login`, valid credentials | `200` | **`401`** | `200` |

Everyone in *any* organization was locked out — admin and student alike; an
account with `organization_id IS NULL` still signed in, which is what made the
defect look selective. Invisible to the suite because it connects as `postgres`,
which bypasses RLS — the false confidence D-079 and D-087 were written about.
D-087's guard refuses to boot on that role, so the failing configuration was the
only deployable one.

**The fix is a named window, not a wider role.** Migration `0016` adds
`OR current_setting('app.identity_unbound', true) = 'on'` to the policy on the
three tables that must be readable *before* a tenant can be bound — `users` (who
is this), `user_roles` (may they act here, and in which tenants), `org_members`
(their membership). `app/db/rls.identity_scope` sets that GUC with
`is_local => true` for the thirteen identity-resolution call sites, so it dies
with the transaction, cannot ride the pool into the next request, and is
re-armed per transaction because a login commits mid-flow. Everything else keeps
the original policy: the net is unchanged for any request that has resolved a
tenant, and no other table was touched.

**The name matters, and it changed.** It was `preauth_scope`, which described
the login *moment*; the window is actually about the *state* of having no tenant
yet, which every authenticated request passes through. Under the wrong name the
first fix looked complete while every request after login still failed:

| on `NOBYPASSRLS`, after fixing login only | result |
|---|---|
| `GET /admin/` with a valid admin cookie | `303` → back to `/admin/login` |
| `GET /api/v1/auth/me` with a valid access token | `401` |
| `/admin/` after also fixing session resolution | `403` "Insufficient permissions" |
| `/admin/` after also binding the tenant in the gate | `200` |

The third row is the one worth keeping: `get_user_organizations` answered `[]`,
so a school admin resolved to the *platform* view and lost the grants their own
role carries. That is a silent privilege **drop**, not an escalation — and it is
the reason the admin gate now calls `set_tenant`, because it was checking the
permission against a tenant it never bound while each page opened its own
session.

The exemption is the new risk surface, so it is pinned statically:
`test_the_identity_exemption_is_confined_to_identity_resolution` fails if the
call-site list grows or appears outside the five identity modules.

**Three things the fix found, all worth keeping:** widening `users` alone still
answered `401`, because "may this account sign in" is itself a tenant read;
`POST /admin/login` is a **second implementation** in
`app/modules/admin/router.py`, so fixing `auth.service.admin_login` left the form
customers actually use broken; and fixing login is not fixing sign-in, because
session restoration resolves the same identity rows. Two implementations of one
security decision is its own finding, and it is not closed by this fix.

**The invitation link was a fourth face of the same defect.** An invitee follows
a link from their mail with no session, so the landing page's three reads —
token, pending membership, organization — are all identity reads, and all three
are tenant-scoped. Measured on `NOBYPASSRLS` before the fix:

| request | before | after |
|---|---|---|
| `GET /invite?token=<valid>` | **`400` "This invitation link is invalid or has expired"** | `200`, names the org and role |
| `POST /invite`, correct password | wrong-password message, blank org and role | `200` "You have joined the organization" |
| `POST /invite`, replay of the same token | — | `400`, still single-use |

The failure text is the damaging part: it told a real invitee their valid link
had expired, and the retry form came back as *"You have been invited as ."* — a
blank organization and a blank role, which is exactly D-103's consent defect
(the page must state what is being agreed to) returning by a different route.
Acceptance now runs inside the same window, in one transaction with the reads
that justify it.

**Correction — the "companion role" gap is not a gap.** Earlier revisions of
this entry said the un-scoped companion role `app/db/rls.py` describes was
"still open" and that the outbox drain needed it. Measured on the deployed role
instead of inferred from the docstring:

```
outbox.drain()  on mathtricks_app -> {'sent': 1, 'failed': 0, 'skipped': 0, 'recovered': 0}
write_audit()   on mathtricks_app -> OK
```

Both work, because `email_outbox` and `audit_log` are **not tenant-owned** — they
carry no `organization_id` and are not in `TENANT_TABLES`, so no policy applies
to them — and migrations run as the owner, which bypasses RLS by design. The
docstring's mention of an un-scoped role for that work was describing redundancy
that was never needed. No companion role is required; the one genuinely exposed
population was identity resolution, which is what `identity_scope` covers.

**§5 item 1 stays qualified**: it is closed for the schema posture, and it is now
known that enforcing that posture opened an availability defect the same
module's docstring had already imagined a (non-existent) remedy for.

### D-147 — escalating lockout cost and owner notification (security control, **found and fixed**)

The §5 "lockout policy" item in the only shape D-093 allows. Full decision
record in `PROJECT_DECISIONS.md`; the security-relevant details:

- **Escalating cost.** Each tripped window doubles the account's next one
  (60→120→240→480, clamped at 900s, remembered a sliding day). The state is
  read with `_MemoryStore.peek`, never `hit` — a read that increments would
  make the window escalate because the *victim* kept trying. `Retry-After`
  reports the tripped key's window, so the client is told the truth. The
  D-127 exit clears it: the memory path matches the `:acct:` suffix and
  `_redis_subject_keys` yields the lock and cooldown shapes (D-143's rule —
  a reset hook must target the stores the code actually reads).
- **Owner notification, with three failure modes priced in.** (a) The
  throttle must not become a *relay*: ghost accounts are throttled on
  purpose but never emailed, so an attacker cannot mint one message per
  window to any address they name. (b) The lookup runs inside
  `identity_scope`, same as the login lookups it serves — outside it the
  tenant policies hide the row in production and the feature dies silently
  while every test stays green (this is the reason recorded for the guard
  below). (c) The hook is injected and wrapped: core does not import the
  email modules, and a failing notifier costs one email, never the 429.
- **Guard growth, stated because the guard demands it.** The
  `identity_scope` allowlist (`tests/test_login_under_rls.py::
  test_the_identity_exemption_is_confined_to_identity_resolution`) goes
  from 17 to 18 sites and from 7 to 8 modules:
  `modules/auth/lockout_notify.py`. It belongs with the logins: it answers
  "which tenant may this address be read in" before any tenant is bound,
  for the same reason `auth/service.py` does.

Discrimination, all probes restored from file copies: escalation disabled →
`test_tripped_window_escalates_the_next_one`, `test_escalation_is_capped`
and `test_notification_fires_once_per_cooldown` fail; the
`on_account_lockout` wiring removed → `test_failed_logins_email_the_owner_once`
fails; the `/forgot-password` GET removed → the page test fails.

### D-148 — no browser page could ask for a reset link (functional gap, **found and fixed**)

Found while writing D-147's email: the notification tells the owner to reset
their password, but requesting that link was API-only — so the documented
exit (D-127) and the new notification both dead-ended for anyone without
`curl`. `GET/POST /forgot-password` closes the loop with the existing reset
form. It shares the `auth_forgot` bucket with the API (one budget, not
two), answers byte-identically for known and unknown addresses (the test
compares `r.text`), and validates syntax only through the API's own
`ForgotPasswordIn`. Full record in `PROJECT_DECISIONS.md`, including the
`/login` and `/register` 404s found alongside and why they are recorded
rather than fixed here.

