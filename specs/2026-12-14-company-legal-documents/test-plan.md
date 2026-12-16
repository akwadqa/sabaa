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
- Permissions: an HR Manager can read, create, write and renew, but not delete; a user without a permitted role gets Frappe's "not permitted" (403) on read, renew and cancel, and the record does not change (design decision 7).
- Expiry status: the day before today is Expired; today and today + 30 are Due in 30 Days; today + 31 and today + 60 are Due in 60 Days; today + 61 is Valid.

## Reminders

- Both notifications carry the four addresses as CC and have the condition `doc.status == "Current"`.
- The notifications fire for a Current document whose expiry date is 60 or 30 days ahead, and not for a Renewed or Cancelled one (daily alerts run with a fixed date).
- The weekly email lists only Current documents that are expired or due within 30 days, goes to the CC addresses of the 30-day notification, and is not sent when the list is empty.

## Company and the Company Documents page

- Company is required; Document is optional; Title joins Company with Document, or with Document Type when Document is empty. Renew copies Company.
- The page's list: only documents the user may read, by company and nearest expiry, counts per expiry status over Current documents, filters by company, type, status and search.
- One document: every copy, newest first, and the field changes of this copy from its version history.
- Add and Edit set only the allowed fields; Status, Previous Document and Title are refused. Renew and Cancel go through the controller.
- An HR Manager may open the page and edit; a user without access is refused the page, the list, a document, add, edit, renew and cancel, and the record does not change.
- By hand, with screenshots: counts as filters, search, add, edit, renew, history, Open Report, opening a document from its address; desktop and phone width, light and dark.

## Report and screens

- The report has one row per Company and Document, grouped by company, and puts each date in its type's column; counts per status match the records.
- With a fixed today, records on each side of the 30 and 60-day limits fall in the right status count, and Renewed and Cancelled records are left out under the default filter.
- By hand, with screenshots: list indicator colours and text, Renew dialog, report print; desktop and phone width; a user without access cannot open the list or the report.
- After PR #12 is merged: every new string has an Arabic entry (translation test), and the pages are checked in Arabic.
