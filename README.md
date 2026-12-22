# OTP Voucher

Frappe/ERPNext v16 app for the central voucher issuer. It issues vouchers to customer mobile numbers. It also authorizes redemptions that participating stores request with an SMS one-time code (OTP).

Each store site runs the companion app [otp_voucher_client](https://github.com/Aakvatech-Limited/otp_voucher_client). The issuer site keeps the only record of every voucher. Store sites ask the issuer for each step through an API. A store site does not keep its own copy of the vouchers.

This release covers Phase 1: a voucher is used in full on one sale.

## Functional coverage

- **Voucher Batch.** One batch issues one voucher for each allocation row. The batch holds the purpose, the redemption method, the funder, the purchase or approval reference, the valid dates and the participating stores. The allocation table accepts an Excel upload. The batch lists every invalid or duplicate number by row.
- **Redemption Method.** Each batch is **SMS Code** or **Voucher ID**. See [Redemption methods](#redemption-methods).
- **OTP Voucher.** One voucher for each customer, with the status Active, Reserved, Pending Sale, Redeemed, Expired or Cancelled. An Issuer Administrator can cancel an unused voucher.
- **Voucher OTP Request.** One record for each code sent. The app keeps only a hash of the code.
- **Voucher Redemption.** One record for each reservation by a store, with the store, the sale reference and the invoice.
- **Voucher Store.** One record for each participating store, linked to the API user of that store.
- **Voucher Purpose.** Gift, Bonus, Reward and Other are created at install.
- **Reports.** Voucher Register, and Voucher Redemption Reconciliation by store and invoice. Both reports mask the mobile numbers.
- **QR code for print formats.** A print format made on the desk can show a voucher ID as a QR code with `<img src="{{ voucher_qr_code(doc.name) }}">`. The app ships no print format; each site designs its own voucher card.

Navigation includes the Desktop entry, a Dock item, the module Sidebar and the **Vouchers** workspace.

## Redemption methods

| Method | At the till | Voucher ID | Mobile number |
| --- | --- | --- | --- |
| SMS Code | The cashier enters the mobile number. The customer reads out the code from the SMS. | From the naming series, for example `VCH-2026-00032` | Required |
| Voucher ID | The cashier scans or types the voucher ID. There is no SMS. | Random, for example `VCH-7K3Q-9XPM` | Optional |

A Voucher ID voucher works like cash: anyone who has the ID can spend it. Thus:

- The ID has 8 random characters, so it cannot be guessed. The characters 0, O, 1 and I are not used.
- If a store enters too many unknown IDs, voucher ID entry is locked for that store. The limit and the lock time are **Max Incorrect Attempts** and **Lockout (Minutes)** in OTP Voucher Settings.
- An SMS Code voucher is never redeemed by its ID alone. Its IDs are sequential and easy to guess.
- The mobile number search does not find a Voucher ID voucher.
- Give the IDs only to the recipients, for example on a card printed from a print format made on the desk.

The other rules are the same for both methods: the dates, the participating stores, the sale total, the reservation and the confirmation.

## How it works

```
Cashier ─> Store site ──HTTPS + API key──> Issuer site ──> SMS gateway ──> Customer phone
             ▲                                                                  │
             └──────────────── customer reads the code to the cashier ◄────────┘
```

1. The store site sends the mobile number and the sale total to the issuer.
2. The issuer finds the voucher of that number. If the number has more than one voucher, the issuer uses the voucher that expires first.
3. The issuer checks the dates, the store, the sale total and the SMS limits.
4. If all checks pass, the issuer sends a 6-digit code by SMS.
5. The cashier enters the code that the customer reads out.
6. If the code is correct, the issuer sets the voucher to **Reserved** for 10 minutes.
7. When the cashier submits the invoice, the issuer sets the voucher to **Pending Sale**.
8. After the invoice is saved, the store confirms the sale. The issuer then sets the voucher to **Redeemed**.

The voucher returns to **Active** in these cases:

- The store releases it.
- The reservation passes its 10 minutes.
- The invoice submit fails. The voucher then returns to **Reserved** first.

A **Pending Sale** voucher does not expire, because the invoice can already exist. The issuer waits for the store to confirm or release it.

Each status change runs under a row lock on the voucher. The decision reads after the lock are locking reads. Thus two stores cannot reserve or redeem the same voucher.

### Store API

The store sites call these whitelisted POST methods in `otp_voucher.api.store`:

| Method | Use |
| --- | --- |
| `ping` | Test the connection and the store mapping. |
| `request_otp` | Check the voucher and send a code. |
| `verify_otp` | Check the code and reserve the voucher. |
| `redeem_voucher_id` | Check a Voucher ID voucher and reserve it in one step, with no SMS. |
| `start_submission` | Move the voucher to Pending Sale before the invoice is submitted. |
| `abort_submission` | Return the voucher to Reserved if the submit fails. |
| `confirm_redemption` | Mark the voucher as Redeemed. |
| `release_redemption` | Free a reserved voucher. |

Each reply is `{"ok": true, ...}`, or `{"ok": false, "code": "...", "message": "..."}`. The message is the text for the cashier. Examples of codes are `IN_USE`, `EXPIRED`, `SALE_TOTAL_TOO_LOW`, `OTP_EXPIRED`, `RESEND_TOO_SOON`, `LOCKED`, `BUSY`, `NOT_FOUND` and `CODE_REQUIRED`.

### Limits

Set these values in **OTP Voucher Settings**:

| Setting | Default |
| --- | --- |
| Code length | 6 digits |
| Code validity | 5 minutes |
| Wait before a new code | 60 seconds |
| Codes for each number | 3 in 15 minutes |
| Incorrect codes before lock | 5 |
| Lock time | 15 minutes |
| Reservation time | 10 minutes |
| Default voucher validity | 365 days |

The limits apply to each mobile number across all stores. A failed SMS does not start the 60-second wait, but it counts toward the 3 codes.

### SMS

The app uses the gateway in the standard **SMS Settings**: the URL, the parameter names and the static parameters or headers. It sends the code with its own sender, not with the Frappe `send_sms` function. Thus the code does not go to **SMS Log**. If a send fails, the Error Log shows only the error type and the HTTP status.

You can use any SMS provider that has a simple HTTP API with flat parameters. Examples in Tanzania are NextSMS and other bulk SMS aggregators. These providers deliver to all mobile networks. Some providers need a JSON list of recipients or nested fields, for example Beem and Airtel IQ. These providers need a small adapter in `otp_voucher/services/sms.py`.

## Installation

```sh
bench get-app --branch version-16-hotfix https://github.com/Aakvatech-Limited/otp_voucher.git
bench --site YOUR_SITE install-app otp_voucher
bench --site YOUR_SITE migrate
bench --site YOUR_SITE enable-scheduler
```

The app needs ERPNext. The install creates these roles:

| Role | Use |
| --- | --- |
| Voucher Issuer Administrator | Issue and cancel vouchers, and change the settings. |
| Voucher Finance User | Read the vouchers, the redemptions and the reports. |
| Voucher Store Client | For the API user of a store only. This role has no desk access. |

The scheduler must run. Every minute it expires the old reservations. Every day it expires the vouchers after their end date.

## Setup

1. Make sure that **System Settings > Country** is set. A mobile number without a country code, for example `0712345678`, gets the code of this country.
2. Open **OTP Voucher Settings**.
3. Set the issuer name and the currency.
4. Set the SMS template. You can use `{otp}`, `{minutes}` and `{issuer_name}` in it.
5. Set the sender ID parameter and the sender ID that the SMS provider gave you.
6. Open **SMS Settings** and set the gateway of the SMS provider.

Do these steps for each store:

1. Create a **User** for the store, for example `store-branch1@example.com`.
2. Give the user the **Voucher Store Client** role only.
3. In the user, open **Settings > API Access** and click **Generate Keys**.
4. Copy the API Key and the API Secret. Frappe shows the secret one time only.
5. Create a **Voucher Store** with the store name. Set **API User** to the new user and select **Enabled**.
6. Put the key and the secret into **OTP Voucher Client Settings** on the store site.

Use one user and one key pair for each store. The issuer identifies the store from the key. To stop a store, clear **Enabled** on its Voucher Store.

The API secret is kept encrypted with the `encryption_key` of the site. Back up `site_config.json` together with the database.

## Issue vouchers

1. Open **Voucher Batch** and click **New**.
2. Set the purpose, the redemption method, the funder, the reference, the valid dates and the participating stores. If you leave the stores empty, all stores can redeem the vouchers.
3. Add one allocation row for each voucher. For an SMS Code batch, each row needs a mobile number. For many rows, use **Upload**.
4. Submit the batch. The app creates one **Active** voucher for each row.
5. For a Voucher ID batch, print a card for each voucher with your print format and give it to the recipient.

## Security

- The app keeps only an HMAC-SHA256 hash of each code. The site encryption key is the hash key.
- A Voucher ID voucher has a random ID and needs no code. Users who can read OTP Voucher can see these IDs, so give that permission only to issuer staff.
- Mobile numbers are checked with the `phonenumbers` library and saved in the international format, for example `+255-712345678`. The app removes the `+` and the `-` before it sends the SMS.
- The mobile number field has a higher permission level. Lists and reports show a masked number, for example `255******678`.
- A store can see and change only the redemptions of that store.
- Each store API call checks the role and the link to an enabled Voucher Store.

## Not in this release

- Partial redemption of a voucher on more than one sale (Phase 2).
- An employer portal (Phase 2).
- The cancellation or the return of a sale paid with a voucher. The store app blocks both.

The [Product backlog](docs/backlog.md) tracks the delivery status and the acceptance of each item, including the work that is not in this release.

## Development

```sh
cd apps/otp_voucher
bash scripts/setup-git-hooks.sh
bench --site TEST_SITE set-config allow_tests true
bench --site TEST_SITE run-tests --app otp_voucher
```

The pre-commit hooks run ruff, the Frappe Semgrep rules and commitlint. A full repository check runs before each push. The GitHub workflows run the same checks on each pull request.

## License

MIT
