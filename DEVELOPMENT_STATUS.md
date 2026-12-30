# Presenza · handover

Current milestone is the [college demo](https://presenza-demo.up.railway.app/) and an independently configurable local pilot. [Readiness and remaining work](docs/READINESS.md) tracks measured results and unresolved requirements. Do not connect the earlier attendance service, credentials or data. The owner made this repository public and authorized a free demonstration with fictional accounts.

| Phase | Delivered and checked | Remaining |
|---|---|---|
| 1 | Read-only review of every source and config file at cb92e03. Findings in docs/ASSESSMENT.md. | No access to live incidents or old database settings. |
| 2 | Evaluated alternatives, primary references and model rights in docs/DECISIONS.md. | Production model selection requires comparative evidence. |
| 3 | Public GitHub project, development branch and PR, Python/JS setup. | Windows device verification. |
| 4 | Three schema migrations, SQLite, PostgreSQL isolation, local backup and restore drill. CI exercised non-owner PG access. | Backups on production infrastructure and full recovery drill. |
| 5 | Activation, recovery, sessions, role checks, WebAuthn and optional TOTP. Revocation and replay tests passed. | SMTP verification, hardware authenticators and account recovery policy. |
| 6–7 | Responsive login, class, attendance, requests, analytics and admin screens. Playwright covered three account types. | Device, accessibility and usability trials. |
| 8 | Unique marks, QR, scheduled windows, teacher review, corrections and rollback tests. | Larger sustained and distributed loads. |
| 9–10 | Pinned CPU models, protected enrollment, quality filters, in-memory analysis, assignment and manual photo merging. CPU smoke and synthetic contract tests passed. | Representative data, threshold review, accuracy and group-photo benchmarks. |
| 11 | Single-use movement prompt with expiry, consistency checks and compulsory review. Replay of a consumed challenge rejected in a synthetic test. | Independent presentation-attack testing. No biometric login. |
| 12 | Optional ECAPA adapter, signal quality checks and additional evidence for review. Silent WAV rejection exercised. | Voice checkpoint and real speech untested. No phrase verification or validated score fusion. |
| 13 | Actual-data reports, low attendance lists, projections, exports and in-app inbox. | Independently reviewed predictive analytics if justified. |
| 14 | Recorded SQLite and vector benchmarks, directory indexes and bounded in-process write locks. | See performance trade-offs in docs/READINESS.md. |
| 15 | 22 core and five preview tests, browser, PostgreSQL, CPU and CI integration. | Remaining gates in docs/READINESS.md. |
| 16 | Docker, Compose, Railway demo, offline option and operator documentation. | Production operations and uptime guarantees remain outside the preview. |

## Competition release

[Run 52706145464](https://github.com/prem0239/Presenza/actions/runs/52706145464) verified the shorter demo phone QR by decoding it, the one-student limit, browser role switching, virtual WebAuthn, offline Chromium, PostgreSQL, CPU smoke and Docker startup. Earlier testing caught an ambiguous reset assertion and a long QR URL that could not be decoded. The current version uses a short, temporary token. The first Railway build also passed an interactive teacher-to-student check-in over HTTPS.

[Rehearse the presentation](docs/COMPETITION.md). Back up local data and migrate before opening an existing institution. The public service has no persistent database or real accounts. Pin the Railway source to a tested commit. Do not deploy new commits automatically.

## Resume

Review [PR checks](https://github.com/prem0239/Presenza/pull/2/checks), then run the commands in docs/EVALUATION.md. Work from a new feature branch. Keep local models, evaluation manifests, env files and private test captures outside Git. Repeat the relevant automated tests before each merge and record limitations here. Start the next iteration with independent review and a consented adult evaluation plan.

[Run 52602793877](https://github.com/prem0239/Presenza/actions/runs/52602793877) passed all checks, including Docker startup after a retry fix for the initial cold-start connection reset.
