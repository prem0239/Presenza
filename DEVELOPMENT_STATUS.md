# Presenza development log

1. Reviewed source commit cb92e03 without accessing the existing deployment or database. See docs/ASSESSMENT.md. No cause verified against live examples.
2. Recorded stack choices, upstream references and license review gates in docs/DECISIONS.md. Model ranking pending real validation.
3. Created a separate private repository and development branch. No public deployment. Next checkpoint is migrations and authentication.
4–5. Added versioned SQL, isolated local files and a PostgreSQL adapter, account verification, session revocation and TOTP. Six local tests passed including backup and role input rejection. PostgreSQL, mail delivery and Windows remain unverified.
6–8. Backend checkpoint before browser integration. Four workflow tests pass, including 20 concurrent check-ins, stale writes, transaction rollback, expired QR and cross-teacher denial. The UI, model runtime and reports follow.
9–13. Added optional SFace and ECAPA adapters, consent lifecycle, single-use motion prompts, teacher-only reviews, reporting and projections. Sixteen tests pass locally. Synthetic vector checks are not recognition accuracy tests. Real biometric scores, speech quality, PAD and commercial rights are unresolved. Camera review UI follows.
6–7. Integrated role portals and responsive navigation. Node syntax checks passed. Browser checks are included in CI. Local Chromium launcher lacks its executable. Browser and model execution still to verify.
14–15. Ran the disposable scale benchmark and added directory indexes and per-process SQLite write scheduling. Raw post-change numbers in docs/benchmark.json. Seventeen local tests passed. CI run 52601278279 passed browser, CPU model runtime, QR decode and Docker build. PostgreSQL test added for the next run.
15–16. Nineteen local checks passed including consent deletion, no automatic photo writes and one-use challenge consumption with stubbed embeddings. CI run 52601797108 verified the non-owner PostgreSQL path. Added a Windows starter, local Docker Compose and hosted configuration. No credentials or deployments created.
