# Engineering readiness · v0.1.0 pilot

**Decision** — suitable for a supervised demonstration with fictional accounts. Real student use, unattended biometric decisions, commercial sale and production hosting are not approved by these tests.

## Evidence and limitations

| Area | Evidence | Boundary or next gate |
|---|---|---|
| Core register | Tests create and approve membership, start a lecture, check in concurrently, reject stale updates, roll back a failed batch, close the window and correct with a reason. Twenty retries produced one row. | More long-duration multi-worker and failure injection tests are needed. |
| Browser and accessibility | Playwright ran desktop teacher and administrator workflows and a 390 px student view. Checks cover class approval, two manual tags merged across synthetic photos, an attendance update, report download, target projection, theme switching and audit visibility. | Manual screen-reader testing, actual mobile cameras, keyboard-only use, device permissions and poor networks remain. |
| Recognition | CI loaded the pinned YuNet and SFace files and ran CPU inference. The first recorded cold blank 640 × 640 detector call took 185.3 ms including initialization. A constant input yielded a 128-value descriptor. Synthetic tests cover duplicate suppression, low confidence, small margins and one-to-one assignment. | Blank-image timing cannot predict real group latency. No consented benchmark, calibrated policy, comparative model ranking, real-world precision, recall, FAR, FRR, EER, duplicate rate, identification or attendance error estimate is available. No test of real voice, CUDA, occlusion or convincing spoofs. |
| Privacy and access | Session expiry, wrong passwords, temporary lockout, revocation, role input rejection, cross-teacher and cross-institution denials, code replay, template deletion and one-use challenges are exercised. CI tested PostgreSQL with a non-owner API role and cross-schema row filtering. | Synthetic tests are not a penetration test. Independent threat modeling, consent verification, legal review, shared rate limiting, secret rotation, lost MFA recovery, mail delivery and disaster recovery exercises remain. |
| Reports | Unit tests read CSV, PDF and XLSX output signatures, reject spreadsheet formulas and check target math. The browser downloaded a report with the saved lecture. | Review Unicode PDF output, report completeness and school-specific definitions of absence. Actual delivery of notifications outside the app is out of scope. |
| Scalability | Disposable SQLite benchmarks below and a PostgreSQL smoke test with two institutions. | No guarantee of 100,000 concurrent users. Large histories, distributed locks, slow email, multiple application instances, simultaneous photo batches, contention, GPU RAM and sustained load need measurement. |
| Code and maintenance | Separate domain modules, versioned SQL, data-bound tests, scoped Git commits, deployment templates and a documented API. | Frontend is plain JavaScript. Add static checks, dependency lockfiles, reproducible builds, visual regression testing and smaller UI modules. |
| Operations | [CI run 52602793877](https://github.com/prem0239/Presenza/actions/runs/52602793877) tested clean dependency installation, SQLite, PostgreSQL, Chromium, CPU inference, QR decoding, Compose validation, Docker build, container startup, sign-in HTML and an in-container migration. See [pull request checks](https://github.com/prem0239/Presenza/pull/1/checks). | Windows starter and GPU overlay require device validation. SMTP, TLS proxy and cloud operation were not exercised. No paid resources or public deployment. |
| Commercial readiness | [Licensing assessment](DECISIONS.md), human review, an opt-out route and [security runbook](OPERATIONS.md) are present. | No commercial rights certification, compliance finding, service-level commitment or independently validated biometric model. |

## Benchmark

One local Linux run on Python 3.12.16, single-thread OpenBLAS, in-process FastAPI test clients, no external network. Full results are in [benchmark.json](benchmark.json). Directory sizes are synthetic student accounts plus one operator. Each size uses 500 warm indexed lookups and 30 warm first-page API calls, including role counts. The API times include test-client overhead. A single short run does not establish sustained production capacity.

| Synthetic directory | Indexed lookup p95 ms | Admin page p50 ms | p95 ms | p99 ms |
|---:|---:|---:|---:|---:|
| 100 | 0.004 | 8.637 | 20.209 | 21.851 |
| 1,000 | 0.002 | 9.617 | 31.937 | 50.572 |
| 10,000 | 0.005 | 20.074 | 31.102 | 39.868 |
| 100,000 | 0.003 | 23.680 | 39.787 | 45.787 |

**Writes.** At the largest directory size, 100 distinct authenticated submissions over two concurrent lectures with 12 worker threads resulted in 100 database records. P50 was 193.1 ms, p95 was 303.2 ms, p99 was 309.9 ms and throughput was 56.7 requests/s. Peak process RSS was 153.6 MiB. The prior run without directory indexes and process-level SQLite write scheduling had p50 36.0 ms, p95 747.7 ms and 80.3 requests/s. The revised run had lower tail latency and slower median and throughput. Shared-machine variability and the simultaneous changes prevent attributing the differences to a single optimization.

**Assignment only.** Sixty repetitions for each size using random 128-dimensional probes and three references per synthetic identity. P95 timings for 10, 30, 50, 100 and 200 probes were 0.428, 0.802, 0.815, 1.810 and 9.248 ms. This excludes photos, face detection, alignment, neural feature extraction, I/O and template decryption. No accuracy follows from random vectors.

## Open work in priority order

1. Before any real pilot, arrange governance, adult consent and accessibility testing, a security review, a tested mail service, secret recovery, an encrypted restore exercise and policy-specific retention. Validate role boundaries and backups with the deploying institution.
2. Evaluate candidate detectors, embeddings and presentation-attack defenses on independently annotated, representative, consented data. Calibrate thresholds, margins and quality gates separately for enrollment, group identification and one-to-one verification. Introduce short-lived signed evidence and independently tested replay defense. Never grant entry on a still image or a voice score.
3. Add department-specific head scope, finer delegated permissions, passkeys and step-up reauthentication. Evaluate voice phrase and replay protection before considering any fusion beyond the existing review flags. Location attendance is omitted to minimize sensitive data collection.
4. Load-test PostgreSQL with long histories. Add indexes or aggregate snapshots based on query plans. Move SMTP to a transactional outbox, add bounded background inference with true batched features, authenticated live updates, page large rosters and automate recovery drills. Recognition presently encodes one crop at a time and vectorizes comparison only.
5. Validate real-world usefulness of anomaly alerts before adding predictive models. The current signals are counted shortages, simple what-if projections, repeated check-in audit events and interaction-level review flags. There are no fabricated ML forecasts.
