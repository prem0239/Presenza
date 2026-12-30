# Demonstrating Presenza at college

[Launch the live demo](https://presenza-demo.up.railway.app/) · [Source](https://github.com/prem0239/Presenza)

**Intelligent Attendance. Effortless Management.**

Developed by Prem Bhoi

## Two-minute presentation

| Time | Show | Explain |
|---|---|---|
| 0–20 s | Choose **Teacher** and **Run QR demo** | This starts a lecture with a fixed 12-person roster. The QR changes every 30 seconds. |
| 20–45 s | Scan the projected QR with a phone camera and tap **Check in as Learner 01**. With one device, choose **Try as student** and **Check in**. | The system records a single fictional student. A repeated scan cannot create another mark. |
| 45–65 s | In Teacher, open the register and change another student’s status. Check the confirmation box and save. | The teacher confirms corrections and can give a reason. Unmarked students stay unmarked. |
| 65–85 s | Switch to **Student** and open **Reports**. Change the planned lectures and misses, then apply. | The calculator shows the projected rate using recorded decisions. |
| 85–105 s | Open **AI lab**. Raise the minimum score from 75 to 95 and recalculate. | The assignment solver rejects weak and ambiguous matches. Two samples compete for one learner. This is an experiment on invented scores, with no cameras or real identities. |
| 105–120 s | Return to **Teacher → Reports** to export PDF, Excel or CSV. Switch to **Administrator → View audit history**. | Show who changed attendance, then reset for the next demonstration. |

**Suggested opening.** “A register should answer three questions. Who attended? Who still needs a decision? Who made the last change? I built Presenza to answer all three from one class session.”

## Before the competition

- Open the link a few minutes early. Railway may sleep when idle. Confirm the trial or free allocation in your own account before presentation day. No paid hosting is needed for the alternatives below.
- Choose **Reset** after rehearsing. A browser profile shares one temporary classroom across tabs. A new browser normally opens a different classroom. Use the projected QR for a paired phone check-in.
- Keep the projected QR visible until the phone confirms. Only the current and immediately previous 30-second codes qualify for the paired demo. If the code expires, scan again. Use an external camera app on the phone. The site itself has no camera or microphone access.
- The public demonstration uses an isolated SQLite file per visitor, a one-hour session limit and no persistent disk. Reset removes the classroom. Expired workspaces are collected when new sessions start. A server restart discards all demo state. Use fictional records exclusively.
- The phone link identifies only the sample learner in that lecture. It cannot sign anyone in. Anyone seeing the link can mark that fictional learner. A rotating code does not prove physical presence.

## Two offline options

**One HTML file.** Open the generated Presenza_Offline.html directly in Chrome or Edge. Use **Start attendance → Try as Learner 01 → Check in → See the teacher register**. The tabs include the AI lab, local CSV export, print and event history. This single-screen rehearsal contains fixed fictional QR values and precomputed solver outputs. Refresh clears all edits. It has no server, identity checks or phone pairing.

To generate a fresh copy in a configured Python environment, run `python -m scripts.offline Presenza_Offline.html`. Keep it outside version control.

**Full local demo.** On Windows with 64-bit Python 3.12 and the Python launcher, download the repository ZIP and extract it. Double-click **Present.cmd** once with Internet before the event. After dependencies install, the same launcher works offline. It runs a temporary localhost server and opens the browser. Keep the terminal open. Close with Ctrl+C. On other systems install the dependencies in the README and run `python -m scripts.present`. This mode uses the application API and its actual matching solver. It accepts same-screen QR transfer without phone pairing.

## What can be claimed

The demo exercises QR check-in, teacher decisions, role-specific views, duplicate prevention, reports and an audit trail. The full pilot also supports authentication, passkeys on compatible devices, photo review and optional model integrations. Real biometric accuracy and presentation-attack resistance require consented evaluation. Avoid accuracy percentages, claims of guaranteed fraud prevention or production-readiness promises.
