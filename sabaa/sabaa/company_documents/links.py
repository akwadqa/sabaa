"""The address of a company document on the Company Documents page (design decision 11)."""

from urllib.parse import quote

from frappe.utils import get_url

PAGE_ROUTE = "/app/company-documents"


def get_page_url(name: str) -> str:
	return get_url(f"{PAGE_ROUTE}?document={quote(name)}")
