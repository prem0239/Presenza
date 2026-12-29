# Using Presenza

## First five minutes

1. Start the sample workspace using the [README](../README.md). Use three different browser profiles for the three roles. Two tabs in one profile share a session.
2. As teacher, choose **Start attendance**, select the first computer science class, type a lecture name and choose **Student request with teacher review**. Leave start time blank and create the session.
3. As student, refresh the overview, choose **Check in** for that lecture and send a request. The state is pending.
4. As teacher, return to **Attendance** and reopen the roll to load the latest changes. Choose **Present** beside the student, select the confirmation checkbox and save. Unmarked people stay unmarked.
5. Refresh the student's overview. Compare **Reports** with the teacher's CSV export. The admin can inspect **Administration → Recent audit history**.

## Administrator and department head

- An operator can create an isolated local organization with `python -m backend.manage init college --operator`. This account can create additional local institutions through Administration. A hosted operator creates each institution using the CLI with separate migration privileges. There is no global cross-institution student list.
- In **Administration → Policy**, set the institution name, IANA timezone, attendance target and evidence retention. Keep biometric enrollment off for ordinary use. Turning it off deletes templates for that institution.
- Add your departments, courses, semesters, years, subject names, rooms and holidays. Use a full ISO date such as 2027-01-26 for a holiday. Holiday dates block new sessions on that local day. A subject name is copied into the class. Removing a catalog subject preserves historical labels.
- Invite a teacher, head or student using the verified email. Only a super administrator can invite another organization administrator. Recipients choose **Use invitation code** and set their own passphrase. For a bulk import, upload a UTF-8 CSV with exactly the columns **name,email**, maximum 500 rows and 200 KB. A duplicate rejects the batch. Imported users choose **Forgot password?** to request activation. No bulk emails go out during import.
- Suspend access from **Manage**. Saving revokes current credentials. Suspension or changing role removes enrolled templates. Members with academic history require operator review to change role. The department head sees institution-wide academic records read-only. Restrict invitations accordingly. Granular department scoping is pending.
- Review pending adult enrollment only after witnessing capture and verifying identity. The panel never displays the underlying biometric template. Contact the operator for backup and restore. Audit entries are recent events, not a tamper-proof ledger.

## Teacher

1. Create a class. Share its unique code privately. Open **Classes → Class list** to approve, decline or remove members. Replacing the code retires the old invitation. Approve students before the lecture starts.
2. Start now or pick a date and time in your device timezone. The schedule is displayed in the institution timezone. Use a separate session for each lecture. Concurrent overlapping windows in the same class are rejected.
3. Choose a method. **Teacher register or photos** accepts teacher decisions only. **Student request** queues submissions. **Rotating QR** shows a new eight-digit code every 30 seconds using **Attendance → Show QR**. The current code accepts an enrolled student's own check-in. A forwarded code remains a risk. Use supervised review for high-stakes records.
4. For classroom photos, open a live roll and choose **Review photos**. Add up to eight consenting-adult views or use the camera. Click a face to tag it manually. On a configured evaluation system, consent confirmation enables server analysis. Green marks a suggestion, amber needs review, red means unknown and grey means inadequate quality. Cosine scores are similarities, not probabilities. Correct names in the list, remove tags or skip a face. One identity may appear in several photos but counts once.
5. **Apply to draft** returns to the register. Check each proposed status, resolve conflicting evidence, select the confirmation box and save. Closing a dialog discards its unsaved draft. Close the session to end check-in. A missing face never marks anyone absent.
6. Refresh if someone else updated the roster. Reopen the roll to correct a saved mark. Supply a reason. For leave and corrections, use **Requests → Review**. An approval updates the register and notifies the student.
7. Use **Reports** to select a class and a date range. Select matching dates for a day or span a week or month. Filters use UTC date boundaries. Exported times use the institution timezone. Download the full register with CSV or Excel if a long name is truncated in print.

## Student

1. Choose **Create student account** with the institution code and your own email. Verify the emailed one-time code and set a private passphrase of at least 15 characters. If invited, use the invitation link on the sign-in screen instead. In local test mode the server stores mail in the private development outbox.
2. Sign in, choose **Join class** and submit the teacher's code. Wait for approval. Use refresh to see a new session. A teacher-controlled session has no self check-in button.
3. For QR, enter the current eight digits or scan when supported. For a review session, send a request. Any biometric evidence is optional. If the camera is unavailable or you prefer a non-biometric route, ask the teacher for manual attendance.
4. Use **Attendance → Request** to report an incorrect decision or request leave. Future lectures accept leave only. Check Notifications for responses.
5. **Reports** shows subject totals, target, how many upcoming classes you need to attend, how many you may miss and how planned lectures affect the projection. A blank rate means no counted outcomes. Late counts as attended. Excused, On leave, pending, review and unmarked records stay outside the denominator.
6. **My account** controls display name, authenticator setup, login history, sessions and consent withdrawal. Use a fresh authenticator code after setup. Password recovery does not turn off MFA. Retain access to the authenticator. There is no automated lost-factor recovery.
