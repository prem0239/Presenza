# Architecture and API

## Trust boundaries

```mermaid
flowchart TD
  UI["Browser · same-origin UI"] -->|HTTPS| Proxy["TLS proxy"]
  Proxy --> App["FastAPI · validated requests"]
  App --> Auth["Session, role and class checks"]
  Auth --> Service["Class and attendance service"]
  Auth --> Media["Optional in-memory inference"]
  Media -->|Suggestions| UI
  UI -->|Teacher confirmation| App
  Service --> Store["Institution store"]
  Store --> Local["SQLite file per institution"]
  Store --> Cloud["PostgreSQL schema plus RLS"]
  Auth --> Mail["Verification email or private local outbox"]
```

The browser never connects to the database. Credential cookies contain an institution code and an opaque token. The institution selects a constrained physical namespace. Inside it the server checks a keyed digest, expiry, activation and current role. Authentication does not rely on the displayed portal. Schema names use a strict lowercase slug allowlist. PostgreSQL transactions set the search path and a local institution setting. Every business table has a forced row-level policy comparing that setting with its owning institution. The runtime role must have no ownership or bypass permissions. The custom setting is application-controlled and is not protection against arbitrary SQL execution by a compromised runtime. Prefer separate credentials or databases for higher isolation needs.

## Relational map

One institution occupies each namespace. Cross-namespace foreign keys are unnecessary. User roles are a constrained value on people, with access rules in identity.py and school.py. Students and staff are role projections of people. The catalog stores typed reference values. A scheduled lecture is the timetable entry and the attendance window.

```mermaid
erDiagram
  PEOPLE ||--o{ CREDENTIALS : holds
  PEOPLE ||--o{ CLASSES : teaches
  CATALOG }o--o{ CLASSES : classifies
  PEOPLE ||--o{ ENROLLMENT : joins
  CLASSES ||--o{ ENROLLMENT : admits
  CLASSES ||--o{ LECTURES : schedules
  LECTURES ||--o{ ROLL : freezes
  PEOPLE ||--o{ ROLL : appears
  ROLL ||--o| MARKS : receives
  ROLL ||--o{ REQUESTS : concerns
  PEOPLE ||--o{ NOTIFICATIONS : receives
  PEOPLE ||--o{ CONSENT : grants
  CONSENT ||--o| TEMPLATES : authorizes
  LECTURES ||--o{ RECOGNITION : summarizes
  LECTURES ||--o{ CHALLENGES : issues
  PEOPLE ||--o{ CHALLENGES : answers
  PEOPLE o|--o{ AUDIT : performs
```

See [core tables](../database/001_core.sql) and [indexes](../database/002_directory.sql). Times are UTC epoch seconds. IDs are random UUIDs except institution slugs, template keys, roll pairs, unique join codes and credential digests. A new migration file uses the next numerical prefix. The simple runner executes semicolon-delimited statements once in order, records a version and provisions PostgreSQL policies for new tables. Use simple statements only. A migration containing functions or triggers needs a parser upgrade first.

## Integrity

- Scheduling keys are unique per creator and request. The same key with changed parameters conflicts. A lecture snapshots approved active members. Future scheduling tracks subsequent approvals until start.
- Marks have the primary key (lecture, student) and a composite FK to the roster. Check-in inserts use conflict-do-nothing. An existing teacher decision cannot be overwritten by self-service. Closing ends student submissions. A teacher may still correct with a recorded reason.
- A teacher batch validates confirmation, unique students and expected revisions. It writes decisions, audit entries and inbox messages in one transaction. Repeating the same state has no attendance side effects. A stale competing state returns 409. A failed batch rolls back entirely.
- SQLite WAL and an immediate write transaction arbitrate concurrent writers. A fixed collection of in-process locks reduces retry contention. PostgreSQL uses a transaction advisory lock per institution for writes. This favors simple correctness and caps per-institution throughput. Move to narrower locks only with stress and isolation tests.
- A photograph generates suggestions only. Neither the browser draft nor the recognition summary is an attendance record. Manual and QR remain useful with no biometric enrollment.

## API reference

Local mode exposes [OpenAPI JSON](http://127.0.0.1:8000/openapi.json). All routes below use the /api prefix except health. POST requests use JSON, the exact configured Origin, X-Presenza set to 1 and an explicit Content-Length. Empty bodies may use an empty object. Send the HttpOnly cookie with authenticated requests. No bearer token in local storage. Untrusted inputs use bound SQL parameters. All responses are no-store.

| Routes | Operations and scope |
|---|---|
| GET /health and /api/config | Process liveness and local delivery mode. Liveness does not imply external service health. |
| POST /register, /recover, /activate, /login | Institution and email. Activation adds code, name and password. Login accepts optional otp. |
| GET /me · POST /profile, /mfa, /logout, /read | Account, sessions, notifications, profile, authenticator and sign-out. Set everywhere=true on logout to end all sessions. |
| GET /admin · POST /policy, /people, /people/{id}, /import | Admin only. Directory search q and zero-based page. CSV import receives content as a string. |
| POST /institutions, /catalog, /catalog/{id}/remove | Isolated local operator provisioning and admin reference data. |
| GET or POST /classes · POST /join | Scoped class listing, class creation and student request with a joining code. |
| GET /classes/{id}/members · POST /classes/{id}/members/{student}, /rotate, /announce | The last two suffixes follow the class ID. A teacher manages owned classes. |
| GET or POST /lectures | Optional zero-based page. Create with class_id, title, method, minutes, request_id and optional starts. |
| GET or POST /lectures/{id}/roll | Read frozen roster or submit confirmed marks with student, status, revision, source and correction reason. |
| GET /lectures/{id}/qr · POST /lectures/{id}/checkin, /lectures/{id}/close | Teacher rotation, self-service and closing. QR is time-limited evidence of access to the code. |
| GET or POST /requests · POST /requests/{id} | Submit, inspect and decide correction or leave requests. |
| GET /stats, /export/{fmt} | cid, since, until. Optional stats target, future, missed. Format csv, xlsx or pdf. Export limit 20,000 rows. |
| POST /biometrics/{kind}/enroll, /revoke, /approve/{pid} | All three suffixes follow the kind. Three samples, explicit adult consent, own withdrawal or admin approval. |
| POST /photos/{id}, /challenge/{id}, /challenge/{id}/verify | Lecture-scoped adult classroom image or single-use evidence sequence. The payload uses base64, without the data URI prefix. |

Sign-in failure or expiry returns 401, access denial 403, missing rows 404, stale versions or duplicates 409, excess body size 413, invalid fields 422 and throttling 429. Refresh conflicts before reapplying changes. On 503 use the manual register. Unexpected errors should be investigated from server logs without sending raw photos or credentials.
