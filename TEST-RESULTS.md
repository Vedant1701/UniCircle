# UniCircle verification • 15 December 2026

The application ran locally with Python 3.12, a fresh virtual environment, SQLite, Uvicorn and Chromium controlled by Playwright. Three independent browser contexts represented two students and one administrator. Test data was synthetic.

| Area | Result | Evidence |
| --- | --- | --- |
| Automated suite | 16 passed | Fourteen application tests and two live-mode configuration tests |
| Enrollment | Passed | Unknown, mismatched, inactive and expired identities denied. Import checks the university and exact domain. An invalid import rolls back. |
| Authentication | Passed | Codes expire, rotation invalidates previous codes, five failed attempts exhaust a challenge, replay fails and request limits apply. |
| Authorization | Passed | Guest actions denied. Revocation, session expiry, logout, origin checks, ownership, college, cohort and university restrictions exercised. |
| Notes | Passed | Subject creation and filtering, search, bookmark, text and PDF downloads, PDF conversion, edit, delete, invalid files and moderation |
| Community | Passed | College and network visibility, votes, replies, reports and college-scoped removal |
| Messaging | Passed | Consent, invitation decline, two-way delivery, event rooms, participant restrictions, blocking and unblocking |
| Events | Passed | Proposals, admin review, denial of self-approval, competing last-seat requests, fee confirmation, ticket release, check-in and duplicate rejection |
| Browser | Passed | Sign-in and library at 390, 1120 and 1360 pixels, plus workflows across three sessions. No uncaught page or console errors in the final walkthrough. |
| QR | Passed | An independent jsQR decoder read the rendered ticket image and returned its issued value. The browser test enters the ticket code for attendance. |
| Live-mode wiring | Passed with simulated transport | Imported a disposable CSV roster and checked the SMTP recipient, cookie attributes and live isolation. Unconfigured server startup refused. |

## Corrections verified

- Replaced an unsupported middleware registration method that blocked startup.
- Adjusted the login illustration after a desktop overlap and rechecked the layout.
- Opened the new direct conversation after a user accepts an invitation, including when an event room was already available.
- Gave the pending payment status its own element and reran the fee confirmation sequence.

## Limits of the evidence

No university records, real email delivery, payments, external scanning hardware or public deployment were used. The Windows launcher was prepared on Linux. Browser testing used responsive viewports in Chromium. It did not cover every device, every browser or every possible input. The tests are functional regression checks, not a penetration test or a production security certification.

## Captured automated run

~~~text
test_chat_consent_and_blocks (test_app.TestCampus.test_chat_consent_and_blocks) ... ok
test_community_visibility_votes_replies (test_app.TestCampus.test_community_visibility_votes_replies) ... ok
test_guest_denied_on_all_private_actions (test_app.TestCampus.test_guest_denied_on_all_private_actions) ... ok
test_import_domain_revocation_and_keyed_prns (test_app.TestCampus.test_import_domain_revocation_and_keyed_prns) ... ok
test_invalid_submissions (test_app.TestCampus.test_invalid_submissions) ... ok
test_last_seat_serialized (test_app.TestCampus.test_last_seat_serialized) ... ok
test_notes_ownership_uni_and_age_scoping (test_app.TestCampus.test_notes_ownership_uni_and_age_scoping) ... ok
test_otp_replay_expiry_and_attempts (test_app.TestCampus.test_otp_replay_expiry_and_attempts) ... ok
test_paid_registration_offline_confirmation (test_app.TestCampus.test_paid_registration_offline_confirmation) ... ok
test_pdf_conversion_and_download (test_app.TestCampus.test_pdf_conversion_and_download) ... ok
test_report_routing (test_app.TestCampus.test_report_routing) ... ok
test_review_qr_attendance_rooms (test_app.TestCampus.test_review_qr_attendance_rooms) ... ok
test_revocation_logout_origin (test_app.TestCampus.test_revocation_logout_origin) ... ok
test_roster_match_and_expiry (test_app.TestCampus.test_roster_match_and_expiry) ... ok
test_live_flow (test_live.TestLive.test_live_flow) ... ok
test_refuses_unconfigured_start (test_live.TestLive.test_refuses_unconfigured_start) ... ok

----------------------------------------------------------------------
Ran 16 tests in 5.113s

OK

Notes, downloads, search, saved, edit, report, moderation, delete passed
Feed, vote, comment, invitations and two-way messages passed
Offline fee confirmation and ticket release passed
Proposal, review, registration, QR ticket, check-in, room and logout passed
Browser checks passed
~~~

## 3D redesign verification

The application suite passed again after the redesign. The browser walkthrough passed on the updated student and administrator screens. A separate Chromium run using software WebGL2 exercised the new landing page.

- The 3D canvas rendered, stopped on pause, and changed after resume and drag. The camera and lighting are linked to scroll position. The drawing buffer resized for a phone viewport.
- The layout passed horizontal overflow and heading checks at 320, 360, 390, 540, 768, 800, 810, 960, 1024, 1280, 1440 and 1920 CSS pixels.
- The mobile menu, four feature previews, FAQ panels, and links to the email and PRN form worked.
- A local HTML export rendered interactively with the network offline. A second run with WebGL disabled displayed the static model and kept the feature previews usable.
- No uncaught page or console errors were recorded in the final browser runs. These checks do not measure hardware frame rates or certify performance on physical mobile devices.
