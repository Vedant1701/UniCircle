# UniCircle

A local-first student community pilot with a university notes library. The browser UI uses HTML, CSS and JavaScript. Python, Starlette, Uvicorn and SQLite serve the app and persist the data. No separate database server or frontend build is needed.

## The 3D landing page

Open the homepage and drag the iridescent loop to turn it. Scroll to move the camera and lighting, choose a feature to see its preview, or use the pause control. Reduced-motion preferences and browsers without WebGL2 use a local render of the same sculpture. The WebGL loop stops while the scene is offscreen or the tab is hidden.

The landing page is at `/`. Select **Student login** or **Get started** to open the existing university verification flow at `/app`. No login data is collected in the landing page itself.

- Edit the layout, appearance and Three.js scene in `web/landing.html`, `web/landing.css` and `web/landing.js`.
- Run `python export_landing.py` to create a standalone `UniCircle-3D.html` with the code, graphics, font and notices embedded. Open it directly in a browser to preview offline. Its login buttons explain how to reach the separate local app.
- Three.js 0.180.0 and Plus Jakarta Sans are included locally. See `web/THIRD-PARTY.txt` for their licenses. No Node.js installation, graphics downloads or API keys are needed to view the page.

## Run the demo on Windows

1. Install 64-bit Python 3.12 and extract the whole ZIP.
2. Double-click **Start-UniCircle.cmd**. The first run downloads dependencies into a local virtual environment. Leave that window open.
3. Visit [http://127.0.0.1:8080](http://127.0.0.1:8080). Use that exact address. Click **Student login**.
4. Enter **vedant@sppu.example** and **20260001**. Click **Send verification code**. Read the six-digit code from the terminal and enter it within five minutes.
5. Stop the server with Ctrl+C. Local data persists across restarts.

The demo uses simulated enrollments. Never enter real PRNs or private material into the demo. Anyone with access to the terminal can see demo codes. Keep it on loopback.

For manual startup on Windows, open PowerShell in the extracted project folder.

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe demo.py
~~~

On macOS or Linux with Python 3.12, open a terminal in the project folder.

~~~sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python demo.py
~~~

## Try the workflows

Use separate browser profiles or a private window for simultaneous logins. Tabs in one browser profile share the active session.

| Demo university email | PRN | Role and scope |
| --- | --- | --- |
| vedant@sppu.example | 20260001 | Student, Pune Engineering College |
| anaya@sppu.example | 20260002 | Same college, sample event host |
| kabir@sppu.example | 20260003 | City College, same university |
| meera@sppu.example | 20260004 | Pune Engineering College student admin |
| sam@mu.example | 20260005 | Separate university |
| ira@sppu.example | 20260006 | Separate junior cohort |
| riya@sppu.example | 20260007 | City College student admin |

- **Notes** opens first. Select or type any subject. Share text, a PDF or both. Files are limited to 5 MB and 30 pages. The server renders pages into a new image-only PDF. Links, selectable text and accessibility tags do not carry over, so include an accessible text version. Very complex documents may be rejected. Search, filter, bookmark and download. Only the author can edit a note. A scoped moderator can remove reported content.
- **Community** has college and intercollege conversations, votes, comments, reports and blocking. The network feed crosses university boundaries within an age cohort. Notes stay within one university and cohort.
- **Events** lets a student propose an event for their college. A different admin in the same college and cohort reviews the organizer and venue. This is a human review. Arrange at least two reviewers per cohort if admins will participate. After approval, the proposer can manage attendance. A free registration issues an immediate QR ticket. A fee reservation holds one seat until canceled or confirmed. The college collects fees separately. An independent admin opens Attendance and confirms receipt. There is no payment processor, automated reconciliation or refund system.
- **Attendance** accepts the code typed from a ticket or pasted by an external QR reader. Check-in is single-use. There is no built-in camera scanner.
- **Messages** supports consent-based private chat within the college and private rooms for approved event hosts and confirmed participants. Open conversations refresh every four seconds and display up to 150 messages. Reopen Messages for new invitations. Use the profile menu to unblock a student.
- **Admin** displays proposals and reports routed to the content author's college and cohort. Moderators see a text excerpt of reported content. They cannot browse other people's private chats. Admins have no enrollment editor in the web UI.

## How university access works

The institution supplies a complete, approved roster. A student enters the university-issued email and PRN at every sign-in. The server checks the exact normalized pair against current enrollment, then sends a five-minute, single-use code to that registered email. The first successful sign-in activates browser access to the pre-provisioned profile. Sign-in returns a generic challenge even for unmatched details, to avoid disclosing enrollment. A domain match alone cannot grant access.

The server stores keyed PRN digests and session token digests. It rechecks active enrollment, expiry and current role on protected requests. Sessions last up to eight hours. Live cookies require HTTPS and use HttpOnly and SameSite Strict. Login attempts and writes are rate limited. The app checks the request origin and a custom header and uses parameterized database operations. No client-supplied role, owner or university sets permissions.

## Configure an institutional pilot

Keep all real roster files, server secrets, backups and databases outside shared source folders. Use an isolated service account. Do not enable demo mode in a deployed environment.

1. Leave UC_MODE unset or use live. Set UC_DATA to a private data directory for both roster import and server startup. Demo and live data have separate subdirectories.
2. Prepare two UTF-8 CSV files from approved university records. Column names and examples follow. Preserve leading zeros. Use a current end date within 366 days. The example date is illustrative.

~~~csv
uni,domain
University A,students.college.example
~~~

~~~csv
email,prn,name,uni,college,cohort,role,until
student@students.college.example,00123456,Example Student,University A,College A,adult,student,2027-06-30
moderator@students.college.example,00123457,Example Moderator,University A,College A,adult,admin,2027-06-30
~~~

3. Run `python roster.py domains.csv students.csv` using the configured virtual environment. This is a **full replacement**. It disables omitted people and revokes existing sessions and codes in a transaction. Back up the live data, including its key, before importing. Role must be student or admin. Assign admin only to vetted student moderators. The institution assigns junior or adult cohorts. Review identity, college or cohort changes manually before migration. Roster updates do not automatically erase old contributions.
4. Configure UC_ORIGIN with the exact external HTTPS origin without a trailing slash, UC_SMTP with the TLS mail host, UC_PORT with the implicit TLS port (default 465), UC_FROM with the sender address, UC_USER and UC_PASSWORD with mail credentials through the server's secrets manager.
5. Run `python app.py` in the same environment. The service binds to 127.0.0.1 port 8080. Place an HTTPS reverse proxy on that host, preserve Host, overwrite forwarded client IP headers, and allow requests up to 7 MB. Test a real mailbox and enrollment revocation in staging before any rollout.

## Verification

With the demo stopped and the virtual environment active, run the following from the extracted project folder.

~~~sh
python -m pip install -r requirements-test.txt
python -m unittest -v test_app test_live
python -m playwright install chromium
python browser_test.py
python landing_test.py
~~~

The tests use temporary data. Live-mode tests use a mocked SMTP transport. The browser test launches a temporary demo server on port 8080. See TEST-RESULTS.md for coverage.

## Scope before a real launch

This is an MVP for local evaluation. It uses SQLite and loads the user's visible feed and library in one response. It needs load testing, pagination, backups, operational monitoring and an independent security and privacy review before wider use. Isolate PDF processing with infrastructure-level resource limits and malware screening. Set campus policies for moderation, age transitions, retention, account erasure, fee disputes, refunds and organizer approval. This build does not connect to a university SIS, collect government ID documents, process online payments, or include voice/video, travel matching or AI recommendations.

The included DM Sans fonts are distributed under the license in web/OFL.txt.
