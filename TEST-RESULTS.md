# UniCircle verification • 17 December 2026

The application ran locally with Python 3.12, a fresh virtual environment, SQLite, Uvicorn and Chromium controlled by Playwright. Four independent browser contexts represented three students and one administrator from two colleges. Test data was synthetic.

| Area | Result | Evidence |
| --- | --- | --- |
| Automated suite | 34 passed | Eighteen application tests, two live-mode configuration tests and fourteen payment tests |
| Enrollment | Passed | Unknown, mismatched, inactive and expired identities denied. Import checks the university and exact domain. An invalid import rolls back. |
| Authentication | Passed | Codes expire, rotation invalidates previous codes, five failed attempts exhaust a challenge, replay fails and request limits apply. |
| Authorization | Passed | Guest actions denied. Revocation, session expiry, logout, origin checks, ownership, college, cohort and university restrictions exercised. |
| Notes | Passed | Subject creation and filtering, search, bookmark, text and PDF downloads, PDF conversion, edit, delete, invalid files and moderation |
| Community | Passed | College and network visibility, votes, replies, reports and college-scoped removal |
| Messaging | Passed | Consent, invitation decline, two-way delivery, event rooms, participant restrictions, blocking and unblocking |
| My college | Passed | Two separate campus calendars and post feeds, university and cohort isolation, category filters, search, navigation, registration and cancellation |
| Events | Passed | Proposals, admin approval and rejection, denial of self-approval, competing last-seat requests, fee confirmation, ticket release, check-in and duplicate rejection |
| Browser | Passed | Sign-in and the student dashboard at 360, 390, 1120 and 1360 pixels, with additional calendar checks at 320, 768 and 1024 pixels. No uncaught page or console errors in the final walkthrough. |
| QR | Passed | An independent jsQR decoder read the rendered ticket image and returned its issued value. The browser test enters the ticket code for attendance. |
| Live-mode wiring | Passed with simulated transport | Imported a disposable CSV roster and checked the SMTP recipient, cookie attributes and live isolation. Unconfigured server startup refused. |

## Razorpay test checkout

The provider responses and Checkout script were simulated. No Razorpay credentials were available and no payment was sent. The browser ran the application's real checkout page, session, server and SQLite code, using a fixture on each side of the provider boundary.

- Verified the ₹150 workshop preview without keys and the corresponding 15,000-paise order amount with simulated credentials. Checked that the interactive Python launcher hides its secret and rejects a non-test key ID.
- Verified registration scope, denial of guest access, a competing last-seat attempt, double clicks, server-side amounts, mismatched order and payment IDs, invalid signatures, rejected amounts, currency, refund fields and revoked access.
- Tested failed orders and retries, close and resume, authorization pending capture, status lookup after a lost response, an expired hold, withdrawal during checkout, a duplicate signed notification and a notification arriving concurrently with a browser callback. The ticket code remained single-use.
- The checkout was checked at 320, 390, 768 and 1280 CSS pixels. The provider-hosted payment form, real sandbox transactions and external webhook delivery still need an authorized test environment. Live online payments and refunds are disabled.

## Changes verified in this release

- Reproduced the old “Check starts.” response with missing and past timestamps. The same request succeeded with a valid future timestamp. The screenshot does not include the original date, so its precise value is unknown.
- Verified both allowed date boundaries and invalid inputs. A past date and one more than 366 days ahead triggered feedback beside the field. The form retained the entered description. A browser in Los Angeles submitted a 3.30 pm IST event and a browser in India displayed it at 3.30 pm IST. A second, mobile submission used the suggested time and reached the admin review queue.
- Confirmed that the authenticated roster identity controls access even when the request names a different college. The campus endpoint excludes network posts and pending proposals. Approved activities become visible to the correct audience, and a lapsed proposal cannot be approved.
- Verified **My events** for submissions, approval, rejection and ticket release. Tested the ticket from the same page as the 3D model. The QR code draws in its own dialog. Verified organizer and attendee opened the same named event room in a multi-event calendar.
- Upgraded a disposable database without an event category column twice. The ticket code and record counts remained stable. Demo fixtures are separate from live enrollment.
- Split the dashboard queries by section and batched comment and attendance reads. In the fresh demo, the signed-in Community response was 2,104 bytes versus 5,920 bytes for the combined state of that same account, a 65% reduction in uncompressed JSON bytes. This comparison measures one fixture and does not estimate production latency.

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
test_private_calendar_and_campus_posts (test_app.TestCampus.test_private_calendar_and_campus_posts) ... ok
test_proposal_boundaries_and_feedback (test_app.TestCampus.test_proposal_boundaries_and_feedback) ... ok
test_report_routing (test_app.TestCampus.test_report_routing) ... ok
test_review_qr_attendance_rooms (test_app.TestCampus.test_review_qr_attendance_rooms) ... ok
test_revocation_logout_origin (test_app.TestCampus.test_revocation_logout_origin) ... ok
test_roster_match_and_expiry (test_app.TestCampus.test_roster_match_and_expiry) ... ok
test_schema_upgrade_preserves_tickets_and_demo (test_app.TestCampus.test_schema_upgrade_preserves_tickets_and_demo) ... ok
test_scoped_dashboard_payloads (test_app.TestCampus.test_scoped_dashboard_payloads) ... ok
test_live_flow (test_live.TestLive.test_live_flow) ... ok
test_refuses_unconfigured_start (test_live.TestLive.test_refuses_unconfigured_start) ... ok
test_amount_currency_refund_and_id_mismatch (test_payments.PaymentTests.test_amount_currency_refund_and_id_mismatch) ... ok
test_callback_integrity_and_ownership (test_payments.PaymentTests.test_callback_integrity_and_ownership) ... ok
test_credential_guards_and_preview (test_payments.PaymentTests.test_credential_guards_and_preview) ... ok
test_double_click_last_seat_and_network_lock (test_payments.PaymentTests.test_double_click_last_seat_and_network_lock) ... ok
test_gateway_failure_releases_hold_and_retry_is_safe (test_payments.PaymentTests.test_gateway_failure_releases_hold_and_retry_is_safe) ... ok
test_https_contract_and_error_redaction (test_payments.PaymentTests.test_https_contract_and_error_redaction) ... ok
test_inconsistent_create_response_frees_seat (test_payments.PaymentTests.test_inconsistent_create_response_frees_seat) ... ok
test_late_capture_cannot_claim_new_seat (test_payments.PaymentTests.test_late_capture_cannot_claim_new_seat) ... ok
test_recovery_after_authorization_or_dismissal (test_payments.PaymentTests.test_recovery_after_authorization_or_dismissal) ... ok
test_revoked_student_not_fulfilled (test_payments.PaymentTests.test_revoked_student_not_fulfilled) ... ok
test_scope_and_reservation_boundaries (test_payments.PaymentTests.test_scope_and_reservation_boundaries) ... ok
test_server_amount_and_single_ticket (test_payments.PaymentTests.test_server_amount_and_single_ticket) ... ok
test_webhook_signature_replay_and_race (test_payments.PaymentTests.test_webhook_signature_replay_and_race) ... ok
test_withdrawn_event_during_checkout (test_payments.PaymentTests.test_withdrawn_event_during_checkout) ... ok

----------------------------------------------------------------------
Ran 34 tests in 4.343s

OK
College-only feeds, events, search, categories, cancellation, mobile layouts and agenda passed
Notes, downloads, search, saved, edit, report, moderation, delete passed
Feed, vote, comment, invitations and two-way messages passed
Offline fee confirmation and ticket release passed
Default mobile proposal, rejection, vote changes, moderation and blocking passed
Proposal, review, registration, QR ticket, check-in, room and logout passed
Browser checks passed
Independent QR decode matches the issued ticket.
Checkout, dismissal, resume, retry, delayed capture, My events and demo QR passed
~~~

## 3D redesign verification

The application suite passed again after the redesign. The browser walkthrough passed on the updated student and administrator screens. A separate Chromium run using software WebGL2 exercised the new landing page.

- The 3D canvas rendered, stopped on pause, and changed after resume and drag. The camera and lighting are linked to scroll position. The stage stayed centered for the first 200 pixels of a desktop scroll. The drawing buffer resized for a phone viewport. A separate 390 × 844 Chromium touch emulation captured four horizontal moves with no page scroll. A vertical swipe over the model scrolled the page by 175 pixels.
- The layout passed horizontal overflow and heading checks at 320, 360, 390, 540, 768, 800, 810, 960, 1024, 1280, 1440 and 1920 CSS pixels.
- The mobile menu, five feature previews, FAQ panels, and links to the email and PRN form worked.
- A local HTML export rendered interactively with the network offline. A second run with WebGL disabled displayed the static model and kept the feature previews usable.
- No uncaught page or console errors were recorded in the final browser runs. These checks do not measure hardware frame rates or certify performance on physical mobile devices.
