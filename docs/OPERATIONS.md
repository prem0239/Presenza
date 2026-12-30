# Operating Presenza

## Disposable Railway classroom

Use a single instance, a Dockerfile build with vision off and a generated Railway HTTPS domain targeting port 8000. Set `PRESENZA_ENV=preview`, `PRESENZA_ORIGIN=https://<your-service-domain>`, `PORT=8000`, `OPENBLAS_NUM_THREADS=1` and `OMP_NUM_THREADS=1`. Keep application sleep enabled. The demonstration uses a temporary directory, no volume, no account registration, no external mail, no enrollment, no recognition uploads and no production credentials. The service rejects database, SMTP host, sender or key configuration in preview. Check `/health` and confirm `/api/config` returns preview true before sharing.

Pin a verified commit and retest the QR flow after every deployment. To roll back, select a previously tested **preview-capable** build in Railway. The original local pilot lacks this mode. New deployments invalidate current demos. On the [free plan](https://docs.railway.com/pricing/free-plan), availability depends on remaining usage allowance. Use the offline option if hosting pauses.

## Security boundary and privacy review

Local mode is for a single trusted computer with synthetic records. It allows HTTP only on the configured loopback origin and writes development emails to a private folder. Do not expose it over the LAN. Local demo identities are fictional and preverified. Use a separate local account, locked device and encrypted disk. Hosted mode requires HTTPS, PostgreSQL, a verified sender, SMTP with STARTTLS and a protected key. Configure the exact public origin without a trailing path. Use separate environments and credentials for development, staging and production. Do not reuse a previous project's database.

Passwords use salted Argon2id with 32 MiB, three iterations and one lane. Sessions use random bearer cookies, keyed digests in the database, a fixed eight-hour lifetime and SameSite Strict. Hosted mode adds Secure and a host-only cookie prefix. POST routes check the exact Origin and a custom header. IP limits are process-local. Five failed sign-ins temporarily lock the account. Email codes expire after 15 minutes. Password reset invalidates sessions and passkeys while retaining the authenticator. Review mail delivery, enumeration timing, brute-force controls, lost-factor recovery and shared campus IP addresses before hosting.

Templates are encrypted with Fernet using keys derived for a specific institution, person, type and model version. Authenticator secrets use a separate derivation context. Passwords use independent salts. Raw photos and audio are processed in memory. Operational logs exclude request bodies. Keep reverse-proxy access logs, terminal transcripts, error trackers and database diagnostics free of payloads and session headers. Disable debug logging. Encrypt disks, database backups and network connections. Ordinary student, attendance and audit fields are not application-encrypted. Host encryption is an operator responsibility. Never mount the data directory as static content.

Withdrawing consent removes the active template, closes the consent record and immediately excludes it from new comparisons. Replacing a template requires new approval. Deactivating biometric policy deletes templates across the institution. Purge expired records daily. Keep a deletion ledger for backup restores. A backup may retain prior encrypted templates until its retention period elapses. Agree retention for student identity, credentials, enrollments, attendance, audit, notifications and backups separately. The app's days setting covers templates, recognition summaries and inbox notices. The pilot does not automate statutory deletion requests across archives.

Obtain local professional review of the [Digital Personal Data Protection Act](https://www.meity.gov.in/static/uploads/2024/06/2bf1f0e9f04e6fb4f8fef35e82c42aa5.pdf), [2025 Rules](https://www.meity.gov.in/static/uploads/2025/11/53450e6e5dc0bfa85ebd78686cadad39.pdf), effective dates, institutional obligations and any limited education exceptions. Review child-specific rules, guardian verification, accessibility, purpose-specific notices in appropriate languages, processor agreements, data location, breach handling, grievance contact and a deletion process. Do not assume a classroom exemption or treat a checkbox as verifiable consent. No verified age or guardian workflow is implemented. Do not use minors' data. Require authorization for everyone in a group photo, including visitors, before capture. A roster filter does not prevent processing a bystander's face. Never penalize refusal. Offer manual attendance and a human appeal.

## Local storage and rollback

Run commands from an activated virtual environment in the project root. Choose an unused protected backup destination outside the repository.

```bash
python -m backend.manage backup campus --output /private/backups/campus-pre-upgrade.sqlite3
python -m backend.manage drill campus
python -m backend.manage migrate campus
python -m backend.manage purge campus
```

On Windows use a protected location such as D:\PresenzaBackups for the output. The SQLite backup command uses the online backup API and checks integrity. Back up the local key separately under equivalent access controls. Do not overwrite an existing key. Restore first to an isolated test directory with its matching key. Check PRAGMA integrity_check and PRAGMA foreign_key_check, apply migrations, confirm counts and test a new login. For disaster recovery stop the app, preserve the original data directory and WAL sidecars together, start with a separate clean directory and a verified copy named org-campus.sqlite3. Reapply deletions, clear outstanding sessions and codes before releasing access. Never mix WAL files between snapshots. Practice restoring on another machine.

Tag a verified release in Git. Record the tag, image digest, migration level and test run. On a failed upgrade stop writes, revert to the last validated image and check schema compatibility. Prefer forward fixes for additive migrations. If an incompatible change requires an earlier backup, reconcile later attendance decisions before reopening. Keep the prior system separate. Do not force-push or use destructive volume cleanup for rollback.

## PostgreSQL staging

1. Use an empty, dedicated Presenza database with a restricted migration owner and a separate runtime login. The runtime must have no superuser, database creation, role creation, table ownership or BYPASSRLS privileges. Revoke public schema creation. Use a TLS connection with certificate verification for remote databases.
2. On the trusted operator host create a unique secret using a secret manager. For a fresh checkout in local mode, `python -m backend.manage key` appends a random value to an untracked .env without displaying it. Do not run it over an established workspace. Preserve the existing key for an upgrade. Rotation requires an explicit decrypt-and-reencrypt migration or re-enrollment and reconfiguration of MFA.
3. Install the core dependencies and `python -m pip install "psycopg[binary]>=3.2,<4"`. Set PRESENZA_DATABASE_URL to the runtime DSN. Supply PRESENZA_MIGRATE_URL only to the operator process with PRESENZA_MODE=operator. Set PRESENZA_ENV=staging, PRESENZA_ORIGIN, PRESENZA_KEY and the SMTP variables in the private environment. The operator must confirm the initial admin email before provisioning.
4. Use `python -m backend.manage init college` for initial provisioning. For subsequent releases run `python -m backend.manage migrate college` for each workspace. As schema owner grant only necessary runtime privileges. For a workspace called college with a runtime role called presence_api the baseline grants are below. Replace hyphens in a workspace code with underscores for its schema name. Repeat grants after new migrations.

```sql
GRANT USAGE ON SCHEMA p_college TO presence_api;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA p_college TO presence_api;
REVOKE UPDATE, DELETE ON p_college.audit FROM presence_api;
REVOKE ALL ON p_college.versions FROM presence_api;
```

5. The web process receives only the runtime DSN. Never include the migration DSN or operator mode in a runtime env file. Use a separate stage and database for every test. Point-in-time recovery and encrypted backups should be configured at the database provider. For a durable logical copy run pg_dump in custom format as an authorized backup operator able to see every tenant, then use pg_restore against a new isolated database. Test data isolation, restored permissions and deletion handling before handover.

## Container and network

The Dockerfile runs as UID 10001. The local Compose service binds to loopback. To stage, build an immutable image, set PRESENZA_IMAGE to its digest, PRESENZA_ENV_FILE to a server-only absolute path and PRESENZA_STAGE to staging. Validate with `docker compose -f infrastructure/cloud.yml config --quiet`. On a separately authorized staging host start with `docker compose -f infrastructure/cloud.yml up -d`. Configure the supplied Caddyfile on the host with a verified domain, HTTPS and trusted forwarding headers. Restrict direct backend traffic to the proxy. Configure the ASGI trusted proxy addresses for the private network so rate limits see the correct clients. Test proxy buffering, upload limits, origin validation, Web camera permissions, mail, rate limits and secure cookies. Repeat against a separate production stack only after a security and privacy review. No cloud deployment or paid resources are created by this repository.

Use GET /health for process liveness. Probe a dedicated test account separately for database availability. Route structured timing logs to a protected collector. Monitor tail latency, status codes, database locks, disk space, failed logins, rejected uploads and verification backlog. Establish service objectives before alert thresholds. Use shared enforcement at the proxy or gateway before adding web replicas. Introduce a bounded inference queue, pooling, precomputed reports and separate CPU/GPU workers only when profiling calls for them.

## Cost planning

Local software hosting has no cloud bill. Account for hardware, electricity and support. The [Railway pricing page](https://railway.com/pricing) and [usage documentation](https://docs.railway.com/pricing) list a Hobby minimum of USD 5 including USD 5 of usage and RAM at USD 10 per GB-month. For illustration, an always-on service averaging 1 GB incurs about USD 10 for RAM alone. A second 1 GB database brings the memory component to about USD 20 combined before CPU, storage, network, taxes, backups or email. Use an initial planning allowance of USD 25–50 per month for a small CPU staging experiment, then price from telemetry. This is an estimate, not a quote or capacity guarantee. Model serving on a GPU needs a separate measured usage estimate. No hosting choice is pre-authorized.

## Troubleshooting

| Symptom | Check |
|---|---|
| 403 on local forms | Use exactly http://127.0.0.1:8000 with the default config. localhost and a different port are different origins. |
| Email never arrives | Check the local development outbox or SMTP sender, STARTTLS and delivery logs. Request a new code. Never paste it in chat. |
| Button to check in is missing | Verify enrollment approval before start, a live window, review or QR mode and no existing mark. Refresh. |
| Conflict while saving | Reopen the roll and compare new decisions. Reapply changes with a reason. |
| Camera permission denied | Use localhost or trusted HTTPS. Check browser permissions. Upload a consenting adult photo or use manual attendance. |
| Recognition unavailable | Verify model checksums, OpenCV import, device, opt-in, active templates, administrator approval and calibration version. |
| Unreadable PDF characters | The compact PDF uses Helvetica with limited glyph coverage. Use UTF-8 CSV or Excel for Gujarati and other scripts. |
| PostgreSQL errors | Check schema creation, runtime grants, non-owner RLS context and a distinct database for this application. |
