# Employee Request: Test Plan

Tests use `FrappeTestCase`, create their own users, employees and requests, and remove them. No test sends
real email or push. Names follow the HighClass tests so the two apps can be compared.

| Area | Test |
|---|---|
| Flow | Full flow ends submitted, with every signature set. |
| Flow | An employee sends their own request. |
| Flow | No step can be skipped or done by another party. |
| Flow | Accounts sends to the GM instead of approving. |
| Flow | Reject needs a reason, returns to Draft and clears signatures. |
| Locks | Status and request fields change only through the flow. |
| Locks | Each party writes its comment only at its step. |
| Locks | A comment saves when the form sends the date as text. |
| Access | An employee sees only their own requests (list and record). |
| Access | A user without an Employee record sees none and cannot create. |
| Access | Hooks return `True` or `False`, never `None`. |
| Cash advance | The latest paid in 3 months is used; older, other employee, other type, cancelled and future payments are ignored; the request itself is ignored. |
| Cash advance | A new request gets the previous advance on save. |
| Payment | Only an Approved request can be paid. |
| Payment | Paying sets Paid, the Payment Entry and the amount; cancelling the payment reverts. |
| Payment | Cancelling a request sets Cancelled and waits for its Payment Entry. |
| Notifications | Each step notifies the next party by email and bell. |
| Notifications | The message has request ID, type, date, employee, details and link. |
| Notifications | An Arabic user gets Arabic only. |
| Notifications | Rejection reaches the requester side and earlier signers; payment reaches the requester side. |
| Permissions | Every whitelisted method has a permission-denied test. |
| Regression | A test for each bug HighClass fixed in its follow-up commits (date as text, Administrator seeing Submit). |

Manual checks (screenshots): the form at each step, the list indicators, the print in English and
Arabic, the phone width, and a non-admin user for each role.
