<p align="center"><img src="frontend/mark.svg" width="68" alt=""></p>

# Presenza

**Intelligent Attendance. Effortless Management.**
Developed by Prem Bhoi · College demonstration · v0.2.0

**[Open the live demonstration](https://presenza-demo.up.railway.app/) · [Two-minute competition walkthrough](docs/COMPETITION.md)**

Choose **Teacher → Run QR demo**. Scan the projected code with a phone camera or select **Try as student** on the same screen. View the roll, download a report, then try **AI lab**. All public accounts are fictional. The demonstration is temporary and has no real biometric capture, student registration or email delivery.

A teacher can start a lecture, display a rotating QR, accept review requests, tag a classroom photo or fill the register manually. Students see confirmed outcomes and can challenge mistakes. Missing faces never create absences. Each decision belongs to one student and one lecture.

[Run locally](#run-on-windows-11) · [Role walkthrough](docs/GUIDE.md) · [Test results and limits](docs/READINESS.md) · [Development log](DEVELOPMENT_STATUS.md)

## Present offline

Double-click **Present.cmd** on Windows with Python 3.12. Run it once online to install dependencies. To create a smaller, browser-only rehearsal with the sample attendance flow, use `python -m scripts.offline Presenza_Offline.html` in the configured environment. You can open that output without a server.

## Run on Windows 11

Install Git and 64-bit Python 3.12 with the Windows launcher. Open PowerShell in a directory where you keep projects, for example on the D drive. Sign in to GitHub through Git Credential Manager if prompted.

```powershell
git clone https://github.com/prem0239/Presenza.git
Set-Location Presenza
.\start.ps1
```

If script execution is restricted, use these individual commands instead. The demo command is for the first run only.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m backend.manage demo campus
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

Open [Presenza on this computer](http://127.0.0.1:8000). The institution code is **campus**. Try **teacher@example.org**, **student@example.org** and **admin@example.org** in separate browser profiles. The first run generates a random local demo passphrase and prints it once in your terminal. Use only fictional data. To start again, run the demo command with another unused code. Never share your passphrase. Stop with Ctrl+C. On subsequent runs start the server only.

## Linux and macOS

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m backend.manage demo campus
.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

## Docker Desktop

Use a current Compose v2 with optional environment file support. The Docker volume is independent of the local Python demo.

```bash
docker compose build
docker compose run --rm app python -m backend.manage demo campus
docker compose up
```

For a blank institution use `python -m backend.manage init college` in the virtual environment. The operator confirms the initial administrator's identity offline. Subsequent invitations and password resets use one-time codes. Local mail without SMTP goes to the private **data/outbox** directory. For the Docker volume, inspect that folder inside the container. Use a new code and separate data for each institution.

For existing local workspaces, first [back up and migrate](docs/OPERATIONS.md) before starting this version. To test passkeys on a laptop, use the localhost setup in the [account guide](docs/GUIDE.md).

## What is enabled in the full pilot

| Area | Pilot behavior |
|---|---|
| Identity | Email activation and recovery, Argon2id, optional TOTP and WebAuthn passkeys, role checks, session list, all-device logout |
| Class operations | Class codes, enrollment decisions, lectures, review queue, leave, corrections and in-app announcements |
| Register | Teacher decisions, live QR, self-check-in for review, local multi-photo tagging, optimistic concurrency, audit history |
| Reports | Date and class filters, trends, shortage calculator, CSV, Excel and PDF |
| Administration | Five roles, people and CSV import, academic catalog, holidays, retention, recognition summaries, operator backups |
| Experimental evidence | YuNet/SFace and optional ECAPA adapters. Disabled by default. Human approval, separate adult opt-in and a reviewed calibration file are required for matching. |

**The public deployment is a disposable classroom.** Do not enroll real students or minors in this pilot. Recognition accuracy, anti-spoofing robustness, cloud operations and legal readiness remain unverified. Mode switches and enrollment gates are described in [biometric evaluation](docs/EVALUATION.md). No sample images, models, production records or keys come with the repository.

## Engineering reference

- [Review of the predecessor](docs/ASSESSMENT.md) and [technology choices](docs/DECISIONS.md)
- [Architecture, data model and API](docs/ARCHITECTURE.md)
- [Administration, teaching and student guide](docs/GUIDE.md)
- [Testing, evaluation protocol and GPU setup](docs/EVALUATION.md)
- [Security, privacy, operations and rollback](docs/OPERATIONS.md)
- [Readiness, measured performance and roadmap](docs/READINESS.md)
- [Changes](CHANGELOG.md) and [development status](DEVELOPMENT_STATUS.md)

Make changes on a feature branch, include a test, update the development log and open a pull request. CI runs on the pull request. Merging never deploys the application.
