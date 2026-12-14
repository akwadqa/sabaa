# Company Legal Documents: Test Plan

**Spec:** [design.md](design.md) · **Plan:** [plan.md](plan.md)

Backend tests use `FrappeTestCase`; each test makes its own records and leaves nothing behind.

## Data model

- A new document gets status Current.
- Expiry date and Company / Document are required; issue date after expiry date is refused.
- Saving a changed status directly is refused.
- Renew makes a new Current copy linked to the old one, sets the old copy to Renewed, and keeps the old attachment on the old copy.
- Renew of a Renewed or Cancelled document is refused; a second Renew of the same copy is refused.
- Cancel Document sets Cancelled; cancelling a Renewed document is refused.
- Permissions: a `Company Documents Manager` user can read, create, write and renew; an HR User without the role gets "not found" on read and is refused on renew; only System Manager can delete.

## Reminders

- The notifications fire for a Current document whose expiry date is 60 or 30 days ahead, and not for a Renewed or Cancelled one (run `frappe.email.doctype.notification.notification.trigger_daily_alerts` with a fixed date).
- Saving `Company Document Settings` writes its roles and users into both notifications; users go in as CC emails.
- `after_migrate` writes them again after the notification files are re-imported.
- Employee Workspace Settings still writes into its four notifications after the shared module move (its existing tests).
- The fill patch adds only users that exist and does nothing when the table has rows.
- A recipient row with both role and user, or neither, is refused.
- P1 if approved: the weekly email lists only Current documents that are expired or due within 30 days, and is not sent when the list is empty.

## Report and screens

- The report has one row per Company / Document and puts each date in its type's column; counts per status match the records.
- With the 46 CSV records and today = 2026-12-11, the counts are Expired 9, Due in 30 Days 2, Due in 60 Days 3 and Valid 32. The PDF has no 60-day level, so its 35 Valid are 3 + 32.
- Every new string has an Arabic entry (translation test).
- By hand, with screenshots: list indicator colours and text, Renew dialog, report print, workspace counts; desktop and phone width; English and Arabic; a user without the role cannot open any of it.
