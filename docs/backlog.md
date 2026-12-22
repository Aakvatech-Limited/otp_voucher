# OTP Voucher — Product backlog

Single source of truth for generic SMS-verified voucher issuance, central redemption authorization and implementation readiness. Target: Frappe/ERPNext v16. The companion store app [otp_voucher_client](https://github.com/Aakvatech-Limited/otp_voucher_client) keeps its own backlog with OVC IDs. No tenant-specific defaults or commercial commitments.

## Tracking rules

Stable OV IDs; statuses: Pending assessment, Pending, In progress, Partial, Reported implemented (unverified), Verified, Blocked, Deferred. Existing roadmap checkmarks are historical claims, not verified completion. Additional items may overlap existing capabilities: inspect and reuse before coding; cross-link duplicates instead of implementing twice. For each item maintain priority (initially unassigned), owner, dependencies, PR/commit, test evidence, limitations and acceptance outcome in the item or linked tracking record. No item is Verified without evidence. Configurable policies must be approved before financial posting. Separate reusable app features from site configuration and optional integrations.

## Existing delivery commitments (migrated)

## Phase 1 — Single-use redemption
- **OV-001** — Reported implemented; verification pending — Voucher Batch issues one voucher for each mobile number, with purpose, funder, purchase or approval reference, valid dates and participating stores. Acceptance: demonstrate the stated capability with positive, negative and permission tests as applicable; attach exact commit and test evidence.
- **OV-002** — Reported implemented; verification pending — Allocation import from Excel; the batch lists every invalid or duplicate mobile number by row before submit. Acceptance: demonstrate the stated capability with positive, negative and permission tests as applicable; attach exact commit and test evidence.
- **OV-003** — Reported implemented; verification pending — OTP Voucher with the statuses Active, Reserved, Pending Sale, Redeemed, Expired and Cancelled; an Issuer Administrator can cancel an unused voucher. Acceptance: demonstrate the stated capability with positive, negative and permission tests as applicable; attach exact commit and test evidence.
- **OV-004** — Reported implemented; verification pending — Voucher lookup by normalized mobile number; the voucher that expires first is used, with the earliest issued as tie-breaker. Acceptance: demonstrate the stated capability with positive, negative and permission tests as applicable; attach exact commit and test evidence.
- **OV-005** — Reported implemented; verification pending — Voucher validity and store eligibility are checked before the sale total; the sale total must be strictly greater than the voucher amount; no code is sent if a check fails. Acceptance: demonstrate the stated capability with positive, negative and permission tests as applicable; attach exact commit and test evidence.
- **OV-006** — Reported implemented; verification pending — Voucher OTP Request keeps only a keyed HMAC-SHA256 hash of each code; a new code supersedes the previous code. Acceptance: demonstrate the stated capability with positive, negative and permission tests as applicable; attach exact commit and test evidence.
- **OV-007** — Reported implemented; verification pending — Configurable code length, code validity, resend wait, sends per window, incorrect attempts, lockout and reservation time. Acceptance: demonstrate the stated capability with positive, negative and permission tests as applicable; attach exact commit and test evidence.
- **OV-008** — Reported implemented; verification pending — SMS through the gateway in standard SMS Settings, with configurable issuer name, template, sender ID parameter and sender ID; the code is never written to SMS Log or Error Log. Acceptance: demonstrate the stated capability with positive, negative and permission tests as applicable; attach exact commit and test evidence.
- **OV-009** — Reported implemented; verification pending — Reservation flow Reserved, Pending Sale, Redeemed, with release, abort and expiry, under a row lock with locking reads. Acceptance: demonstrate the stated capability with positive, negative and permission tests as applicable; attach exact commit and test evidence.
- **OV-010** — Reported implemented; verification pending — Store API in `otp_voucher.api.store` (ping, request_otp, verify_otp, start_submission, abort_submission, confirm_redemption, release_redemption) with request and sale references that make retries safe. Acceptance: demonstrate the stated capability with positive, negative and permission tests as applicable; attach exact commit and test evidence.
- **OV-011** — Reported implemented; verification pending — Voucher Store linked to one API user; a store can see and change only its own redemptions; a disabled store is rejected. Acceptance: demonstrate the stated capability with positive, negative and permission tests as applicable; attach exact commit and test evidence.
- **OV-012** — Reported implemented; verification pending — Voucher Purpose master with Gift, Bonus, Reward and Other created at install. Acceptance: demonstrate the stated capability with positive, negative and permission tests as applicable; attach exact commit and test evidence.
- **OV-013** — Reported implemented; verification pending — Voucher Register and Voucher Redemption Reconciliation reports with masked mobile numbers. Acceptance: demonstrate the stated capability with positive, negative and permission tests as applicable; attach exact commit and test evidence.
- **OV-014** — Reported implemented; verification pending — Mobile numbers as Phone fields, validated with `phonenumbers`, region from System Settings, saved as `+<country>-<number>`, higher permission level and masked in lists. Acceptance: demonstrate the stated capability with positive, negative and permission tests as applicable; attach exact commit and test evidence.
- **OV-015** — Reported implemented; verification pending — Roles Voucher Issuer Administrator, Voucher Finance User and Voucher Store Client (no desk access). Acceptance: demonstrate the stated capability with positive, negative and permission tests as applicable; attach exact commit and test evidence.
- **OV-016** — Reported implemented; verification pending — Scheduler expires old reservations every minute and vouchers after their end date every day; a Pending Sale voucher does not expire. Acceptance: demonstrate the stated capability with positive, negative and permission tests as applicable; attach exact commit and test evidence.
- **OV-017** — Reported implemented; verification pending — Desktop entry, Dock item, module Sidebar and Vouchers workspace. Acceptance: demonstrate the stated capability with positive, negative and permission tests as applicable; attach exact commit and test evidence.
- **OV-018** — Reported implemented; verification pending — Generic issuer name with no tenant default; falls back to the default company. Acceptance: demonstrate the stated capability with positive, negative and permission tests as applicable; attach exact commit and test evidence.
- **OV-019** — Reported implemented; verification pending — `version-16-hotfix` branch, ERPNext declared in bench dependencies, pre-commit with ruff, Frappe Semgrep rules and commitlint, and pull request workflows. Acceptance: demonstrate the stated capability with positive, negative and permission tests as applicable; attach exact commit and test evidence.
- **OV-020** — Reported implemented (unverified) — Voucher Batch saves from the form without a currency; the server sets the currency from OTP Voucher Settings (commit `0ceccdf`). Acceptance: demonstrate the stated capability with positive, negative and permission tests as applicable; attach exact commit and test evidence.

## Phase 2 — Partial redemption
- **OV-021** — Pending — Redeem part of a voucher on one sale and keep the remaining balance on the same voucher until its original expiry. Acceptance: demonstrate the stated capability with positive, negative and permission tests as applicable; attach exact commit and test evidence.
- **OV-022** — Pending — Validate the voucher and its remaining balance, then the amount to redeem against the balance and the eligible sale total, before a new code is sent. Acceptance: demonstrate the stated capability with positive, negative and permission tests as applicable; attach exact commit and test evidence.
- **OV-023** — Pending — Reserve the authorized amount, deduct it only when the sale completes, release it on abandonment, prevent concurrent overspend and deduct each confirmed redemption only once on retry. Acceptance: demonstrate the stated capability with positive, negative and permission tests as applicable; attach exact commit and test evidence.
- **OV-024** — Pending — Register shows the original value, each completed redemption and the remaining balance; a zero balance is marked fully redeemed and gets no new code. Acceptance: demonstrate the stated capability with positive, negative and permission tests as applicable; attach exact commit and test evidence.

## Phase 2 — Employer self-service portal
- **OV-025** — Pending — An employer user signs in and views the company's approved batches with purchased, allocated and unallocated amounts. Acceptance: demonstrate the stated capability with positive, negative and permission tests as applicable; attach exact commit and test evidence.
- **OV-026** — Pending — The employer allocates an amount to an employee mobile number from an approved batch; the number is validated and the amount must be positive and within the unallocated balance. Acceptance: demonstrate the stated capability with positive, negative and permission tests as applicable; attach exact commit and test evidence.
- **OV-027** — Pending — A confirmed allocation creates a voucher in the central register and reduces the unallocated balance by the same amount. Acceptance: demonstrate the stated capability with positive, negative and permission tests as applicable; attach exact commit and test evidence.
- **OV-028** — Pending — Retry returns the original allocation; concurrent allocations cannot exceed the batch balance; each employer sees only its own batches and allocations. Acceptance: demonstrate the stated capability with positive, negative and permission tests as applicable; attach exact commit and test evidence.
- **OV-029** — Pending — The employer sees the amount, status and remaining value of each allocation, with who allocated it and when. Acceptance: demonstrate the stated capability with positive, negative and permission tests as applicable; attach exact commit and test evidence.

## Additional requirements

### Foundation and configuration

- **OV-030** — Pending assessment — **SMS provider adapters.** Acceptance: Conditional: a provider that needs a JSON recipient list or nested fields is selected. Send, resend and fail a code through an adapter without changing the store API.
- **OV-031** — Pending assessment — **Gateway response check.** Acceptance: Configure a provider-specific failure rule for gateways that return HTTP 200 with an error body; demonstrate that such a reply shows "SMS could not be sent", applies no discount and counts toward the send limit.
- **OV-032** — Pending assessment — **Gateway transport warning.** Acceptance: Show a warning to the administrator when the SMS gateway URL in SMS Settings does not use https.
- **OV-033** — Pending assessment — **Redeem by phone number or voucher ID.** Acceptance: The cashier enters either the mobile number or the voucher ID. With the mobile number, the default rule applies (OV-004). With the voucher ID, that voucher is used and the code goes to its registered phone. Demonstrate both, and a voucher ID with the wrong store or status rejected. For vouchers that need no SMS code, see OV-041.

### Transactions and finance

- **OV-034** — Pending assessment — **Eligible basket and promotions.** Acceptance: Configure the basis for the eligible sale total and its interaction with other discounts and promotions; demonstrate the rule on mixed baskets.
- **OV-035** — Pending assessment — **Funding and settlement accounting.** Acceptance: Conditional: an approved posting policy. Record purchased batches, issuer-funded vouchers and store settlement; reconcile redemptions to the ledger for a sample period.
- **OV-036** — Pending assessment — **Returns and cancellations.** Acceptance: Configure an approval rule for the return or cancellation of a voucher-paid sale; demonstrate the voucher outcome and the audit record. Automatic reissue stays outside scope (see Scope boundaries).

### Operations and reporting

- **OV-037** — Pending assessment — **Stuck redemption monitoring.** Acceptance: List Pending Sale and Reserved vouchers older than a configured age, by store; notify the Issuer Administrator; resolve one through confirm or release with an audit record.
- **OV-038** — Pending assessment — **Funder reconciliation.** Acceptance: Report issued, redeemed, expired and cancelled amounts by funder, purpose and batch for a period; totals match the Voucher Register.

### Deployment and acceptance

- **OV-039** — Pending assessment — **Production issuer deployment.** Acceptance: Install on the production issuer site with https, a registered sender ID and the scheduler on; complete the documented setup and the first live redemption from a store site.
- **OV-040** — Pending assessment — **Store onboarding procedure.** Acceptance: Follow the documented steps to add, test, disable and rotate the key of a store; demonstrate that a disabled or rotated key is rejected.

### Voucher ID redemption

- **OV-041** — Reported implemented (unverified) — **Redemption method per batch.** Acceptance: A batch is SMS Code or Voucher ID. Voucher ID vouchers get a random 8-character ID that cannot be guessed and need no mobile number; SMS Code vouchers keep the naming series and need a mobile number. Existing records become SMS Code on upgrade. Evidence: branch `version-16-hotfix`, 2026-12-22; `test_voucher_id` 16/16, full issuer suite 57/57, live store-to-issuer run from a v16 and a v15 store.
- **OV-042** — Reported implemented (unverified) — **Redeem by voucher ID in one step.** Acceptance: The store API `redeem_voucher_id` checks the ID, status, dates, store and sale total and reserves the voucher with no SMS; a retry of the same sale returns the same reservation; a second store or sale is refused; an SMS Code voucher is refused with CODE_REQUIRED; the mobile number search does not find a Voucher ID voucher; the redemption records its method. Evidence: branch `version-16-hotfix`, 2026-12-22; `test_voucher_id` 16/16, full issuer suite 57/57, live store-to-issuer run from a v16 and a v15 store.
- **OV-043** — Reported implemented (unverified) — **Unknown voucher ID lockout.** Acceptance: Each unknown ID counts against the store; at Max Incorrect Attempts the store cannot enter voucher IDs for Lockout (Minutes); other stores are not affected. Evidence: branch `version-16-hotfix`, 2026-12-22; `test_voucher_id` 16/16, full issuer suite 57/57, live store-to-issuer run from a v16 and a v15 store.
- **OV-044** — Reported implemented (unverified) — **QR code for print formats.** Acceptance: A print format made on the desk shows a voucher ID as a QR code with `voucher_qr_code(doc.name)`, and the store scans it into the Redeem Voucher window. The app ships no print format; each site designs its own card. Evidence: branch `version-16-hotfix`, 2026-12-22; `test_voucher_id` 16/16, full issuer suite 57/57, live store-to-issuer run from a v16 and a v15 store.

## Mandatory end-to-end acceptance suite

- UAT-01: Bulk issue with an invalid and a duplicate number; the errors show before submit; the corrected batch issues distinct vouchers.
- UAT-02: A qualifying sale gets a code only after voucher validity and the sale total pass; the verified voucher is applied as a locked discount and the redemption matches the submitted sale.
- UAT-03: Equal and lower sale totals pass voucher validity, fail the amount check, send no code and leave the voucher unused.
- UAT-04: Expired and redeemed vouchers are blocked before the amount check; no code is sent.
- UAT-05: Wrong, expired, locked and superseded codes are rejected; the voucher stays unused.
- UAT-06: A basket change below the voucher amount removes the discount; an abandoned draft releases the voucher.
- UAT-07: An SMS failure applies no discount; a lost confirmation after submit keeps the voucher for that sale and the retry records exactly one redemption.
- UAT-08: Two stores verify the same voucher at the same time; only one reserves and redeems it.
- UAT-09: Each purpose records its reference; cash-out is unavailable; each purchase needs its own code.
- UAT-10: Phase 2 partial redemptions and concurrent requests never overspend the balance; retries deduct once.
- UAT-11: Phase 2 employer allocations respect the batch balance and company isolation.
- UAT-12: A Voucher ID batch issues random IDs; a printed card is scanned at a store and redeemed with no SMS; reuse, an SMS voucher ID and unknown IDs are refused; repeated unknown IDs lock only that store.
- UAT-13: Unauthorized modifications, store API calls with a wrong or disabled key, and approval bypasses are rejected.
- UAT-14: Cancellation, concurrent use, clean install, upgrade migration and regression testing.

## Scope boundaries

A lost or stolen Voucher ID card can be spent by whoever holds it; who carries that loss is agreed per deployment. Offline voucher redemption, automatic voucher reissue after a return, cash-out of a voucher, SMS provider accounts, sender ID registration, and SMS gateway hosting are excluded by default. Adapters for non-standard SMS providers and accounting postings need an approved specification. Site-specific commercial terms and support commitments remain outside this public product backlog.

## Release gates

Verify dependency metadata, Python/runtime compatibility, module and controller packaging, clean install and upgrade migration at exact head; role-aware navigation and analytics; CI, permission and concurrency tests; documented onboarding and successful first use; UAT and reconciliation evidence. No claim of deployment readiness from documentation alone.
