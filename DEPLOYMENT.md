# Deployment runbook

Phase 19 (`D-092`). Closes `SYSTEM_ARCHITECTURE.md` §13: "Provider-specific
deployment runbook (Phase 19)".

**Honesty rule for this document.** Steps marked ✅ were executed in the
authoring sandbox and their output is quoted. Steps marked ⚠️ could **not** be
executed there (no Docker daemon, no public DNS, no certificate authority) and
are written from the configuration in this repo — treat the first run as the
real test and fix this file when it disagrees with reality.

Target: one VPS, Docker Compose, Cloudflare in front (§10).

---

## 0. Prerequisites

| Need | Why | Verified here |
|------|-----|---------------|
| VPS, 2 vCPU / 4 GB, Ubuntu 24.04 | 4 uvicorn workers + Postgres + Redis fit comfortably | ⚠️ |
| Docker Engine + compose plugin | the whole stack | ⚠️ |
| A domain with an A record | TLS | ⚠️ |
| SMTP credentials | password reset links are a release blocker | ⚠️ |
| `rclone` remote for backups | offsite copy | ⚠️ |

Open ports: **80 and 443 only**. Postgres and Redis sit on an `internal`
network in `docker-compose.prod.yml`; there is nothing else to open.

## 1. Host hardening

```bash
adduser --disabled-password deploy && usermod -aG docker deploy
# key-only SSH, no root login
sed -i 's/^#\?PermitRootLogin.*/PermitRootLogin no/' /etc/ssh/sshd_config
sed -i 's/^#\?PasswordAuthentication.*/PasswordAuthentication no/' /etc/ssh/sshd_config
systemctl restart ssh
ufw allow 80,443/tcp && ufw allow from <your-ip> to any port 22 && ufw enable
apt-get install -y unattended-upgrades
```
`ufw` before `enable` or you lock yourself out. This is the one step where a
copy-paste mistake costs a provider console session.

## 2. Get the code

```bash
git clone https://github.com/amritghoga9096/mathtricks.git /opt/mathtricks
cd /opt/mathtricks
git checkout <tag-or-commit>   # never deploy a branch tip you cannot name
```

Deploy a **commit**, not `main`. "It worked yesterday and nothing changed" is a
much shorter conversation when the deployed SHA is recorded.

## 3. Configure secrets

```bash
cp .env.example .env && chmod 600 .env
python3 -c "import secrets; print(secrets.token_urlsafe(48))"   # SECRET_KEY
```

`.env` values that are wrong in a way that only shows up in production:

| Variable | Production value | What happens if wrong |
|----------|------------------|----------------------|
| `ENVIRONMENT` | `production` | RLS startup guard does not run (D-087); HSTS not sent |
| `DEBUG`, `DOCS_ENABLED` | `false` | public Swagger on an admin API |
| `SECRET_KEY` | 48+ random bytes | tokens forgeable from the repo default |
| `DATABASE_URL` | **`mathtricks_app`**, not the owner | RLS silently bypassed (D-087) |
| `POSTGRES_OWNER_PASSWORD` | the owner's password — compose feeds it into the **migrate job's** `DATABASE_URL` (D-155) | migrate cannot connect, or (if it fell back to the app URL) the first new migration fails on DDL the app role must not have |
| `REDIS_URL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` | the compose **service name**: `redis://redis:6379/0` (etc.), never `localhost` | inside a container `localhost` is the container: readiness answers `redis: error` and beat/worker cannot reach the broker (D-156) |
| `CORS_ORIGINS` | exact app/web origins | `*`-ish config + credentials |
| `FRONTEND_BASE_URL` | `https://…` | password-reset links point at localhost; since D-151: `/login` and `/register` render the "app not served here" page instead of redirecting (left at the default, a real visitor would be sent to their own machine — the guard refuses) |
| `REQUIRE_ADMIN_MFA` | `true` | admin accounts without a second factor |
| `EMAIL_BACKEND` | `smtp` | reset emails go to the log, not the user |
| `BACKUP_REMOTE` | an rclone remote | `backup.sh` prints "LOCAL ONLY" |

`DATABASE_URL` is the one that matters most. Everything else fails visibly;
that one fails *silently* — the app works perfectly with no tenant isolation.

## 4. First boot

```bash
docker compose -f docker-compose.prod.yml up -d postgres redis
docker compose -f docker-compose.prod.yml run --rm migrate      # alembic upgrade head
docker compose -f docker-compose.prod.yml exec postgres \
  psql -U mathtricks_owner -d mathtricks -f /docker-entrypoint-initdb.d/10-init.sql  # role
docker compose -f docker-compose.prod.yml exec postgres \
  psql -U mathtricks_owner -d mathtricks -f - < scripts/grant-app-role.sql
```

The grant step is not optional and it is not a migration: it needs the table
owner, and the API must not have that privilege. It **verifies itself**:

```
NOTICE:  app role OK: superuser=f, bypassrls=f, policies=12
```

✅ That exact output was produced in the sandbox against a freshly migrated
database (`D-089`). If it raises instead, do not start the API — fix the role.

The `migrate` job connects as `mathtricks_owner` with
`POSTGRES_OWNER_PASSWORD`; the API connects as `mathtricks_app` with
`DATABASE_URL` — two roles, one `.env` (D-155). On an **existing volume**
initialized before the role split, `init-db.sql` never ran: create
`mathtricks_owner` (login, the password `POSTGRES_OWNER_PASSWORD` names),
transfer `ALTER DATABASE`/schema/table/sequence ownership to it, then run the
two SQL steps above by hand — `10-init.sql` only fires on an empty data
directory.

Then:

```bash
docker compose -f docker-compose.prod.yml up -d
docker compose -f docker-compose.prod.yml ps      # everything healthy
curl -fsS http://localhost:8000/healthz 2>/dev/null || \
  docker compose -f docker-compose.prod.yml exec api curl -fsS localhost:8000/readyz
```

`/readyz` returns 503 with a `checks` map when a dependency is down; it is the
one to watch, not `/healthz`.

**The public site seeds itself on first boot (D-152).** When the `pages`
table is empty, app startup loads the markdown content from
`backend/content/site/` — no manual step, and nothing to forget. It only
ever runs on an *empty* table, so it never overwrites edits made in the
CMS; to re-run it deliberately, use **Admin → CMS → Seed** (`/admin/cms/seed`,
idempotent by slug). If startup logs `first-boot CMS seed failed`, the API
still came up — fix the cause and re-run that button.

## 5. TLS

```bash
docker run --rm -v $PWD/certbot/conf:/etc/letsencrypt \
  -v $PWD/certbot/www:/var/www/certbot certbot/certbot certonly --webroot \
  -w /var/www/certbot -d mathtricks.example --email admin@example --agree-tos
docker compose -f docker-compose.prod.yml restart nginx
```

Renewal: `certbot renew` from cron twice a day plus an nginx reload. The HTTP
block keeps `/.well-known/acme-challenge/` reachable specifically so renewal
works after HTTPS is enforced — if you delete that block, renewal fails 60–90
days later, in production, at night.

**No public domain (local staging on a dev machine)?** nginx only needs the
two files to exist — drop a self-signed pair where `prod.conf` looks for
them (D-159; `certbot/` is gitignored so keys never reach the repo):

```bash
mkdir -p certbot/conf/live/mathtricks
openssl req -x509 -nodes -newkey rsa:2048 -days 365 \
  -keyout certbot/conf/live/mathtricks/privkey.pem \
  -out certbot/conf/live/mathtricks/fullchain.pem \
  -subj "/CN=localhost" -addext "subjectAltName=DNS:localhost,IP:127.0.0.1"
docker compose -f docker-compose.prod.yml restart nginx
```

The browser will warn — that is what a self-signed certificate *should* do.
Real domain: use the certbot command above instead.

⚠️ Not executed here: no public domain or CA in the sandbox.

## 6. Backups

```bash
/etc/cron.d/mathtricks-backup     # see BACKUP_AND_RECOVERY.md §3
/etc/cron.d/mathtricks-rehearsal  # rehearse last night's dump (D-149), same §3
./scripts/backup.sh               # run once by hand first
```

✅ `backup.sh` was exercised in the sandbox: success, failure (leaves **0** files
— see D-091), and rotation (5 runs, retention 3, exactly 3 files).

Then rehearse the restore **before** you need it:

```bash
./scripts/restore_rehearsal.sh mathtricks mathtricks_restore_rehearsal
```

✅ Run end to end: `RLS policies: 12, partial indexes: 3`, row counts matched.

## 7. Post-deploy checks

In order. Each one has caught a real class of problem in this project.

```bash
# 1. Security headers actually reach the client (D-085)
curl -sI https://mathtricks.example/admin/login | grep -iE \
  'content-security-policy|x-frame-options|referrer-policy|strict-transport'

# 2. HSTS is present over TLS and absent over HTTP (D-090)
curl -sI https://mathtricks.example/ | grep -i strict-transport
curl -sI http://mathtricks.example/  | grep -i strict-transport || echo "absent, correct"

# 3. Tenant isolation, from outside
#    Sign in as a tenant admin in one org and request another org's content id.
#    Expect a redirect or 404 — never a page with another school's data.
#    This is the check the whole Phase 18 work exists for; do it by hand once.

# 4. Readiness, not liveness
curl -fsS https://mathtricks.example/readyz

# 5. The dump can be restored (monthly, not once)
./scripts/restore_rehearsal.sh mathtricks mathtricks_restore_rehearsal
```

## 8. Rollback

```bash
git checkout <previous-sha> && docker compose -f docker-compose.prod.yml up -d --build
```

**Migrations are the constraint.** `alembic downgrade` is verified to work
(`D-088` runs a full `downgrade base` → `upgrade head` round trip in CI), but a
downgrade that drops a column loses the data in it. For a release that added a
column, rolling back the image while leaving the schema forward-compatible is
usually safer than downgrading. Decide per release, and write the decision down
before deploying — not during an incident.

## 9. What this runbook does not cover

- **Monitoring / alerting.** Sentry is wired (`SENTRY_DSN`) but nothing pages a
  human. An uptime check on `/readyz` is the minimum before real users.
- **Multi-server.** This is a single VPS by design (§10). Scaling out changes
  the migration story and the rate-limit backend.
- **The Flutter release pipeline.** Store builds are separate.

---

## Appendix: what was verified where

| Claim | Verified in sandbox | How |
|-------|--------------------|-----|
| migration round trip | ✅ | `downgrade base` → `upgrade head`: 38 tables, 12 policies |
| app role is NOBYPASSRLS | ✅ | `rolsuper=f rolbypassrls=f`, DDL refused, row reads work |
| grant script self-checks | ✅ | `app role OK: superuser=f, bypassrls=f, policies=12` |
| restore rehearsal | ✅ | dump → fresh DB → 12 policies, 3 indexes, counts match |
| backup failure leaves nothing | ✅ | 0 files after a failed dump |
| backup rotation | ✅ | 5 runs, retention 3 → 3 files |
| nginx syntax | ⚠️ | braces/directive check only; no `nginx` binary here |
| images build | ⚠️ | no Docker daemon; CI is the first real build |
| TLS issuance | ⚠️ | no domain/CA |
