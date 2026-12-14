"""Expiry status of a company legal document, worked out from its expiry date and today.

The thresholds and colours are those of the employee papers. This module is replaced by
PaperStatus once PR #12 is merged (design decision 4).
"""

from dataclasses import dataclass
from datetime import date

from frappe.utils import add_days, getdate

DUE_SOON_DAYS = 30
DUE_LATER_DAYS = 60


@dataclass(frozen=True)
class ExpiryStatus:
	label: str
	color: str


EXPIRED = ExpiryStatus("Expired", "red")
DUE_IN_30_DAYS = ExpiryStatus("Due in 30 Days", "orange")
DUE_IN_60_DAYS = ExpiryStatus("Due in 60 Days", "yellow")
VALID = ExpiryStatus("Valid", "green")


def get_expiry_status(expiry_date, today: date | None = None) -> ExpiryStatus:
	today = getdate(today)
	expiry = getdate(expiry_date)
	if expiry < today:
		return EXPIRED

	if expiry <= getdate(add_days(today, DUE_SOON_DAYS)):
		return DUE_IN_30_DAYS

	if expiry <= getdate(add_days(today, DUE_LATER_DAYS)):
		return DUE_IN_60_DAYS

	return VALID
