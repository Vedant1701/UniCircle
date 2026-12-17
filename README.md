# UniCircle

UniCircle brings campus conversations and events together. Each participating college has a private calendar and feed. Students can opt in to intercollege discussions and share subject notes within their university. The browser UI uses HTML, CSS and JavaScript. Python, Starlette, Uvicorn and SQLite serve the app and persist the data. No separate database server or frontend build is needed.

## The 3D landing page

Drag the central loop or swipe horizontally to rotate it. A vertical swipe moves down the page and changes the camera and lighting. You can choose a feature to see its preview, or use the pause control. Reduced-motion preferences and browsers without WebGL2 use a local render of the same sculpture. The WebGL loop stops while the scene is offscreen or the tab is hidden.

The landing page is at `/`. Select **Student login** or **Get started** to open the existing university verification flow at `/app`. No login data is collected in the landing page itself.

- Edit the layout, appearance and Three.js scene in `web/landing.html`, `web/landing.css`, `web/landing.js` and `web/sculpture.js`. The college calendar reuses the same 3D model and loads the renderer on demand.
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

## Update an existing checkout in VS Code

Stop the running server with Ctrl+C. In the project folder on the main branch, open a PowerShell terminal and run the following commands.

~~~powershell
git pull --ff-only origin main
.\Start-UniCircle.cmd
~~~

Reload the browser. On startup, existing databases gain the event category column and indexes. Existing proposals, tickets, accounts and notes stay in place. The demo adds sample campus activities once. Back up your private data directory before upgrading a live installation.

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

- **Community** opens after sign-in. Campus feed is the default for new posts. Select Intercollege to reach students from other institutions in the same age group. Check the audience before posting. The upcoming activities link directly to the corresponding event.
- **Events** includes Upcoming, My events and Past. Search by title, venue, host or description. My events lists your proposals and registrations. Category filters cover general events, guest lectures, workshops and competitions.
- **My college** shows only upcoming approved events and posts for the college and age group assigned by the enrollment roster. College membership is verified on the server. Other colleges cannot join these events. Posts created here always default to the college audience.
- **Attendance** accepts the code typed from a ticket or pasted by an external QR reader. Check-in is single-use. There is no built-in camera scanner.
- **Messages** supports consent-based private chat within the college and private rooms for approved event hosts and confirmed participants. Open conversations refresh every four seconds and display up to 150 messages. Reopen Messages for new invitations. Use the profile menu to unblock a student.
- **Admin** displays proposals and reports routed to the content author's college and cohort. Moderators see a text excerpt of reported content. They cannot browse other people's private chats. Admins have no enrollment editor in the web UI.
- **Notes** is a compact list at the end of the student navigation. Select or type any subject. Share text, a PDF or both. Files are limited to 5 MB and 30 pages. The server renders pages into a new image-only PDF. Links, selectable text and accessibility tags do not carry over, so include an accessible text version. Very complex documents may be rejected. Search, filter, bookmark and download. Only the author can edit a note. A scoped moderator can remove reported content.

## Check a proposal end to end

1. Sign in as Vedant. Select **Events → Propose event**. Use a campus venue and a future time in IST. The form suggests 4 pm tomorrow and accepts times at least one minute ahead and up to 366 days away. Select Competition and keep the fee at zero.
2. Submit and check **My events → Pending approval**. If the date is invalid, correct the highlighted field. Your description stays in the form.
3. In another browser profile sign in as Meera, select **Admin** and review the proposal. Only a different authorized admin from the same college and cohort can approve it.
4. As Anaya, open **My college → Competitions**, register, inspect the QR ticket and join the event room. Reopen the page if it was already open when the event was approved.
5. As Vedant, open **Events → My events → Attendance** and use the ticket code to check in Anaya. A second check-in should fail. Sign in separately as Kabir to see City College’s calendar. The Pune competition should be absent.

For **Reserve · pay at college**, an independent college admin opens Attendance and confirms the fee after offline collection. Provide enough independent reviewers to cover admins who participate or organize events. The online test flow is separate and only the gateway can confirm those reservations.

## Razorpay checkout for paid events

**Test mode only.** The checkout integration runs against the isolated demo database. The institutional application still uses offline fees. The demo refuses live keys, and the institutional server rejects test payment configuration. No money is collected or settled.

### Preview with no keys

Start the demo normally. Sign in as Vedant and open **Events → Studio sessions • Sound design → Preview checkout**. The ₹150 preview will show the fee without contacting Razorpay or holding a seat. The sample workshop is seeded once for both new and existing demo databases. You can also use any approved future paid event organized by another student.

### Try a test transaction

1. Stop the local server. In the project folder, open a VS Code terminal and run the following command on Windows.

   ~~~powershell
   .\Start-UniCircle.cmd --razorpay-test
   ~~~

   With the Python environment already activated, the equivalent command on any supported platform is `python demo.py --razorpay-test`.

2. Use an authorized Razorpay **test** key ID beginning with `rzp_test_` and its test secret at the local prompts. The secret is hidden. Keep all secrets out of chat, GitHub, screenshots and browser code. For an automated test environment the server can instead read `UC_RAZORPAY_KEY_ID` and `UC_RAZORPAY_KEY_SECRET`. Use the same test account while there are open orders.
3. Open [UniCircle locally](http://127.0.0.1:8080/app) and sign in with the demo identity above. Select the workshop, **Pay online · Test**, then **Pay ₹150 · Test**. Use only the provider's [test checkout options](https://razorpay.com/docs/payments/payment-gateway/web-integration/standard/integration-steps/). The gateway needs network access.
4. After capture, open **My events → My ticket** for the labeled test QR. If authorization is pending, wait for capture and use **Check payment status**. Reopen **Resume test checkout** after an interrupted session to reconcile the same order. The app does not initiate manual capture.
5. The hold ends after 15 minutes or at the event start, whichever comes first. Closing the payment window keeps the hold available for a retry. The next availability check releases expired holds. If a verified capture arrives too late or the student loses access, the order goes to `review` and cannot issue a replacement ticket.

### Verification and limits

- The server creates an INR order from the approved fee in paise. The browser receives the public key ID and order details. The app does not send student names, PRNs or university email addresses to the gateway as prefill data.
- The server checks the [checkout signature](https://razorpay.com/docs/payments/payment-gateway/web-integration/standard/integration-steps/) against the stored order and independently checks the [payment status](https://razorpay.com/docs/api/payments/fetch-with-id/), amount, currency and refund fields. It can also [fetch payments for the order](https://razorpay.com/docs/api/orders/fetch-payments/) when a browser callback is missing.
- The optional `POST /webhooks/razorpay` handler accepts signed `payment.captured` and `order.paid` notifications. It verifies the [original request bytes](https://razorpay.com/docs/webhooks/validate-test/) with a separate `UC_RAZORPAY_WEBHOOK_SECRET`. The endpoint is disabled when that secret is absent. The local server is not publicly reachable. Use status checks locally and keep the demo on loopback.
- Booking, callback and notification tests use disposable data and controlled provider responses. Actual sandbox checkout, external webhook delivery, bank settlements, disputes, refunds and production payment operations remain unverified or unimplemented. Never use demo tickets for real admission.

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
python -m unittest -v test_app test_live test_payments
python -m playwright install chromium
python browser_test.py
python payment_browser_test.py
python landing_test.py
~~~

The tests use temporary data. Live-mode tests use a mocked SMTP transport. The browser test launches a temporary demo server on port 8080. See TEST-RESULTS.md for coverage.

## Scope before a real launch

This is an MVP for local evaluation. It uses SQLite and loads the user's visible feed and library in one response. It needs load testing, pagination, backups, operational monitoring and an independent security and privacy review before wider use. Isolate PDF processing with infrastructure-level resource limits and malware screening. Set campus policies for moderation, age transitions, retention, account erasure, fee disputes, refunds and organizer approval. This build does not connect to a university SIS, collect government ID documents, process online payments, or include voice/video, travel matching or AI recommendations.

The included DM Sans fonts are distributed under the license in web/OFL.txt.


Set `UC_MODEL=1` for the optional browser walkthrough with software WebGL enabled in My college. The default browser run tests the fallback. Read `TEST-RESULTS.md` for the tested scope and limitations.
