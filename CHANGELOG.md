# Changelog

## 0.2.0 · 30 December 2026 · College demonstration

- Added an isolated, one-hour preview mode with a teacher, a student and an administrator. Real identity, media and email routes stay disabled.
- Added phone and same-screen QR check-in, report exports, a synthetic matching lab and an offline rehearsal generator.
- Implemented WebAuthn registration, login and revocation for the full pilot. Run the third migration before updating existing workspaces.
- Bound movement prompts to the issuing session and rechecked approved enrollment before processing proof.
- Count distinct students on the dashboard, with full course-level details in reports. Added a local SQLite restore drill.

## 0.1.0 · 30 December 2026 · Private pilot

- Created a standalone application and data model independent of the earlier attendance project.
- Added institution-level separation, five account roles, emailed activation, TOTP, enrollment and a transactional attendance register.
- Added class QR and teacher review workflows, local multi-photo tagging, review requests, reports, announcements and the student calculator.
- Added optional supervised evidence adapters with encrypted templates, consent deletion and model calibration tooling. Disabled by default.
- Added browser, database, concurrency, model runtime and container checks. See the readiness report for boundaries.
