# Copyright (c) 2026, Akwad Programming and Contributors
# See license.txt

from frappe.tests.utils import FrappeTestCase

from sabaa.sabaa.employee_workspace.paper_status import STATUSES, PaperStatus

TODAY = "2026-11-29"


class TestPaperStatus(FrappeTestCase):
	def assert_status(self, expiry, key):
		self.assertEqual(PaperStatus.get(expiry, today=TODAY).key, key)

	def test_boundaries(self):
		self.assert_status("2026-11-28", "expired")
		self.assert_status("2026-11-29", "due_30")
		self.assert_status("2026-12-29", "due_30")
		self.assert_status("2026-12-30", "due_60")
		self.assert_status("2027-01-28", "due_60")
		self.assert_status("2027-01-29", "valid")

	def test_empty_date_is_not_recorded(self):
		self.assert_status(None, "not_recorded")

	def test_pending_wins_over_expiry(self):
		self.assertEqual(PaperStatus.get("2026-01-01", is_pending=True, today=TODAY).key, "pending")

	def test_worst_picks_the_most_urgent(self):
		statuses = [STATUSES["valid"], STATUSES["due_60"], STATUSES["expired"], STATUSES["due_30"]]
		self.assertEqual(PaperStatus.worst(statuses).key, "expired")

	def test_worst_ignores_missing_and_pending_papers(self):
		statuses = [STATUSES["not_recorded"], STATUSES["pending"], STATUSES["valid"]]
		self.assertEqual(PaperStatus.worst(statuses).key, "valid")

	def test_worst_without_any_paper_is_not_recorded(self):
		self.assertEqual(PaperStatus.worst([STATUSES["not_recorded"]] * 6).key, "not_recorded")
