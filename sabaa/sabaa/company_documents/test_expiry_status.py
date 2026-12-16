from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, getdate

from sabaa.sabaa.company_documents.expiry_status import (
	DUE_IN_30_DAYS,
	DUE_IN_60_DAYS,
	EXPIRED,
	VALID,
	get_expiry_status,
)

TODAY = getdate("2026-12-14")


class TestExpiryStatus(FrappeTestCase):
	def assert_status(self, days_from_today, expected):
		expiry_date = add_days(TODAY, days_from_today)
		self.assertEqual(get_expiry_status(expiry_date, today=TODAY), expected)

	def test_thresholds(self):
		cases = {
			-1: EXPIRED,
			0: DUE_IN_30_DAYS,
			30: DUE_IN_30_DAYS,
			31: DUE_IN_60_DAYS,
			60: DUE_IN_60_DAYS,
			61: VALID,
		}
		for days_from_today, expected in cases.items():
			with self.subTest(days_from_today=days_from_today):
				self.assert_status(days_from_today, expected)

	def test_defaults_to_today(self):
		self.assertEqual(get_expiry_status(add_days(getdate(), -1)), EXPIRED)
