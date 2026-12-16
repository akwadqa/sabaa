from dataclasses import dataclass
from datetime import date

from frappe.utils import add_days, getdate

PAPERS = ("QID", "Passport", "Health Card", "Health Certificate", "Insurance", "Driving License")


@dataclass(frozen=True)
class PaperStatus:
	key: str
	label: str
	color: str

	# Lower rank needs action first.
	@property
	def rank(self):
		return STATUS_ORDER.index(self.key)

	@property
	def needs_action(self):
		return self.key in ("expired", "due_30", "due_60")

	@classmethod
	def get(cls, expiry_date, is_pending=False, today: date | None = None):
		if is_pending:
			return STATUSES["pending"]

		if not expiry_date:
			return STATUSES["not_recorded"]

		today = getdate(today)
		expiry = getdate(expiry_date)
		if expiry < today:
			return STATUSES["expired"]

		if expiry <= getdate(add_days(today, 30)):
			return STATUSES["due_30"]

		if expiry <= getdate(add_days(today, 60)):
			return STATUSES["due_60"]

		return STATUSES["valid"]

	@classmethod
	def worst(cls, statuses):
		"""The status of the paper that needs action first, for the Papers column."""
		statuses = list(statuses)
		needing_action = [status for status in statuses if status.needs_action]
		if needing_action:
			return min(needing_action, key=lambda status: status.rank)

		# Without a paper that needs action, show the best state: Valid, then Pending, then Not Recorded.
		best = next((key for key in ("valid", "pending") if STATUSES[key] in statuses), "not_recorded")
		return STATUSES[best]


STATUS_ORDER = ("expired", "due_30", "due_60", "pending", "valid", "not_recorded")
STATUSES = {
	"expired": PaperStatus("expired", "Expired", "red"),
	"due_30": PaperStatus("due_30", "Due in 30 Days", "orange"),
	"due_60": PaperStatus("due_60", "Due in 60 Days", "yellow"),
	"pending": PaperStatus("pending", "Pending Approval", "blue"),
	"valid": PaperStatus("valid", "Valid", "green"),
	"not_recorded": PaperStatus("not_recorded", "Not Recorded", "gray"),
}
