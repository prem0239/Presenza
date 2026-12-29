# Presenza · handover

Current milestone is a private local pilot. [Readiness and remaining work](docs/READINESS.md) tracks measured results and unresolved requirements. Do not connect the earlier attendance service, credentials or data. No deployment was requested or performed.

| Phase | Delivered and checked | Remaining |
|---|---|---|
| 1 | Read-only review of every source and config file at cb92e03. Findings in docs/ASSESSMENT.md. | No access to live incidents or old database settings. |
| 2 | Evaluated alternatives, primary references and model rights in docs/DECISIONS.md. | Production model selection requires comparative evidence. |
| 3 | Private GitHub project, development branch and PR, Python/JS setup. | Windows device verification. |
| 4 | Two schema migrations, SQLite, PostgreSQL isolation, backup command. CI exercised non-owner PG access. | Backups on production infrastructure and full recovery drill. |
| 5 | Activation, recovery, sessions, role checks and optional TOTP. Revocation and replay tests passed. | SMTP verification, passkeys and account recovery policy. |
| 6–7 | Responsive login, class, attendance, requests, analytics and admin screens. Playwright covered three account types. | Device, accessibility and usability trials. |
| 8 | Unique marks, QR, scheduled windows, teacher review, corrections and rollback tests. | Larger sustained and distributed loads. |
| 9–10 | Pinned CPU models, protected enrollment, quality filters, in-memory analysis, assignment and manual photo merging. CPU smoke and synthetic contract tests passed. | Representative data, threshold review, accuracy and group-photo benchmarks. |
| 11 | Single-use movement prompt with expiry, consistency checks and compulsory review. Replay of a consumed challenge rejected in a synthetic test. | Independent presentation-attack testing. No biometric login. |
| 12 | Optional ECAPA adapter, signal quality checks and additional evidence for review. Silent WAV rejection exercised. | Voice checkpoint and real speech untested. No phrase verification or validated score fusion. |
| 13 | Actual-data reports, low attendance lists, projections, exports and in-app inbox. | Independently reviewed predictive analytics if justified. |
| 14 | Recorded SQLite and vector benchmarks, directory indexes and bounded in-process write locks. | See performance trade-offs in docs/READINESS.md. |
| 15 | 19 local tests, browser, PostgreSQL, CPU and CI integration. | Remaining gates in docs/READINESS.md. |
| 16 | Docker, Compose, cloud and optional GPU templates, operator and user documentation. | No cloud deployment, public URL or SLA. |

## Resume

Review [PR checks](https://github.com/prem0239/Presenza/pull/1/checks), then run the commands in docs/EVALUATION.md. Work from a new feature branch. Keep local models, evaluation manifests, env files and private test captures outside Git. Repeat the relevant automated tests before each merge and record limitations here. Start the next iteration with independent review and a consented adult evaluation plan.

[Run 52602793877](https://github.com/prem0239/Presenza/actions/runs/52602793877) passed all checks, including Docker startup after a retry fix for the initial cold-start connection reset.
